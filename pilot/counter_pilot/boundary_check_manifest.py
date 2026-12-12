#!/usr/bin/env python3
"""Day-2 manifest qualification (before any boundary checker exists).

1. QUALIFY designs: run FROZEN counter-v3 on all four configurations and report which words it returns,
   to confirm that bnd_kick is a near-miss v3 actually merges. (No boundary checking here.)
2. REAL modules: only check that they prepare and synthesize, and prove source vs netlist (Nangate45 default).
   Frozen v3 is NOT run on them (that is day 7).

Output: results_boundary/manifest_check.json (summary only).
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import boundary_manifest as M  # noqa: E402
import cell_models  # noqa: E402
import flows  # noqa: E402
import library  # noqa: E402
import reset_proof  # noqa: E402
import run_counters_v3 as rc  # noqa: E402
import run_real  # noqa: E402
from run_counters import register_bits  # noqa: E402

OUT = HERE / "results_boundary" / "manifest_check"


def main():
    frozen = json.loads(rc.FREEZE.read_text())
    if {k: frozen.get(k) for k in rc.FROZEN_FILES} != {f: flows.sha256(HERE / f) for f in rc.FROZEN_FILES}:
        raise SystemExit("counter-v3 code differs from its freeze; refusing")
    rc.SOURCES, rc.NET, rc.LOGS, rc.LIFT = OUT / "sources", OUT / "netlists", OUT / "logs", OUT / "lifted"
    for d in (rc.SOURCES, rc.NET, rc.LOGS, rc.LIFT):
        d.mkdir(parents=True, exist_ok=True)
    run_real.SOURCES, run_real.LOGS, reset_proof.OUT = rc.SOURCES, rc.LOGS, rc.LOGS
    report = {"qualify": [], "real": []}
    for name, (text, spec) in M.QUALIFY.items():
        src = rc.SOURCES / f"{name}.v"
        src.write_text(text.lstrip())
        reset_na = run_real.reset_applicable(name, src, spec["reset"])
        for lib in library.LIBRARIES:
            for config in flows.CONFIGS:
                row = rc.run(name, src, [], [], spec["reset"], reset_na, lib, config)
                module = json.loads((rc.NET / f"{lib.name}_{name}_{config}_model.json").read_text())["modules"]["counter"]
                inv = {b: f"{r}[{i}]" for r, bs in register_bits(module).items() for i, b in enumerate(bs)}
                words = [{"step": g["step"], "bits": [inv.get(b, str(b)) for b in g["q_bits"]]}
                         for g in row["recognition"].get("registers", [])]
                report["qualify"].append({"design": name, "library": lib.name, "config": config, "v3_words": words,
                                          "source_proof": row["source_proof"], "lift_proof": row["proof"]})
                print(name, lib.name, config, row["source_proof"], row["proof"], words, flush=True)
    lib = library.LIBRARIES[0]
    for name, spec in M.REAL.items():
        src = run_real.prepare(name, spec)
        tag = f"{lib.name}_{name}_default"
        mapped = rc.NET / f"{tag}.v"
        library.synthesize(lib, src, "default", mapped, rc.LOGS / f"{tag}_synth.log")
        load = cell_models.read_mapped(lib, mapped) + "hierarchy -check -top counter; flatten; "
        norm = rc.NET / f"{tag}_model.json"
        code, _, _ = flows.yosys(load + f"proc; opt_clean; write_json {flows.rel(norm)}", rc.LOGS / f"{tag}_norm.log")
        module = json.loads(norm.read_text())["modules"]["counter"]
        regs = {r: len(b) for r, b in register_bits(module).items()}
        n_out = sum(len(p["bits"]) for p in module["ports"].values() if p["direction"] == "output")
        reset_na = run_real.reset_applicable(name, src, spec["reset"])
        proof = run_real.verdict(run_real.proofs(load + "proc; async2sync; ", src, n_out, f"{tag}_pair",
                                                 spec["reset"], reset_na))
        missing = [r for c in spec["chains"] for r in c[0] if r not in regs]
        report["real"].append({"design": name, "registers": regs, "source_proof": proof, "missing_chain_regs": missing})
        print(name, proof, regs, "missing:", missing, flush=True)
    (HERE / "results_boundary").mkdir(exist_ok=True)
    (HERE / "results_boundary" / "manifest_check.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
