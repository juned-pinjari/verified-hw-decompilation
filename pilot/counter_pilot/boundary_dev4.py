#!/usr/bin/env python3
"""Day-4 development run: full pipeline (classify, reset traces, replay, proofs of forms) on the
development designs (boundary_dev.DEV, 4 configurations) and the exposed v3 netlists (Nangate45 default),
plus a negative control: every merge that is NOT admissible is also emitted as class-C RTL and must not
be proven equivalent (otherwise the proofs would not test the class-C claim).

Output: results_boundary/development_day4.json (summary).
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import boundary_dev as D  # noqa: E402
import boundary_trace as T  # noqa: E402
import cell_models  # noqa: E402
import flows  # noqa: E402
import library  # noqa: E402
import recognize_counters as v2  # noqa: E402
import reset_proof  # noqa: E402
import run_boundary as RB  # noqa: E402
import run_real  # noqa: E402
from run_counters import register_bits  # noqa: E402

OUT = HERE / "results_boundary" / "dev4"
BOUND = 40


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    run_real.LOGS, reset_proof.OUT = OUT, OUT
    libs = {lib.name: lib for lib in library.LIBRARIES}
    cases = []
    for name, (_, words) in D.DEV.items():
        src = D.OUT / f"{name}.v"
        reset = {"rst_n": 0} if "rst_n" in src.read_text() else {"rst": 1}
        reset_na = run_real.reset_applicable(name, src, reset)
        for lib in library.LIBRARIES:
            for config in flows.CONFIGS:
                tag = f"{lib.name}_{name}_{config}"
                norm = D.OUT / f"{tag}_model.json"
                regs = register_bits(json.loads(norm.read_text())["modules"]["counter"])
                bits = [([b for r in names for b in regs[r]], s) for names, s in words]
                cases.append((tag, lib, D.OUT / f"{tag}.v", norm, bits, reset, reset_na))
    v3src = HERE / "results_counters_v3" / "sources"
    for name, words in D.EXPOSED.items():
        tag = f"nangate45_{name}_default"
        src = v3src / f"{name}.v"
        reset = {"rst_n": 0} if "rst_n" in src.read_text() else {"rst": 1}
        if name == "uart_tx":
            continue
        reset_na = run_real.reset_applicable(name, src, reset)
        net_dir = HERE / "results_counters_v3" / "netlists"
        module = json.loads((net_dir / f"{tag}_model.json").read_text())["modules"]["counter"]
        qs = [q for _, q, _ in v2.NetlistV2(module).ffs]
        cases.append((tag, libs["nangate45"], net_dir / f"{tag}.v", net_dir / f"{tag}_model.json",
                      [(b, s) for b, s in words], reset, reset_na))
    report, start = [], time.monotonic()
    for tag, lib, mapped, norm, words, reset, reset_na in cases:
        row = RB.evaluate(tag, lib, mapped, norm, words, reset, reset_na, BOUND, OUT)
        module = json.loads(Path(norm).read_text())["modules"]["counter"]
        net = v2.NetlistV2(module)
        gold = cell_models.read_mapped(lib, mapped) + "hierarchy -check -top counter; flatten; proc; async2sync; "
        n_out = sum(len(p["bits"]) for p in module["ports"].values() if p["direction"] == "output")
        summary = []
        for (bits, s), r in zip(words, row["results"]):
            m = r["merge"]
            neg = None
            if m["admissible"] == "no" and "structural" not in m:   # negative control
                path = OUT / f"{tag}_negmerge.v"
                path.write_text(T.emit_c(net, net.ffs[0][0], [(bits, s)]))
                p = run_real.proofs(gold, path, n_out, f"{tag}_negmerge", reset, reset_na)
                neg = {"verdict": run_real.verdict(p), "methods": {k: v["status"] for k, v in p.items()}}
            tr = m.get("reset_trace", {})
            summary.append({
                "bits": r["bits"], "merge": m["admissible"], "merge_failure": m.get("failure"),
                "merge_proof": m.get("proof", {}).get("verdict"),
                "trace": tr.get("result"), "replay": tr.get("replay"),
                "cuts": [(c["k"], c["verdict"], c.get("proof", {}).get("verdict")) for c in r["cuts"]],
                "negative_control": neg, "seconds": r["seconds"]})
        report.append({"case": tag, "words": summary, "queries": row["queries"]["count"],
                       "unknown": row["queries"]["unknown"]})
        for w in summary:
            print(tag, "merge", w["merge"], w["merge_failure"], w["merge_proof"], "trace", w["trace"],
                  (w["replay"] or {}).get("solver"), "neg", (w["negative_control"] or {}).get("verdict"),
                  "cuts", [(k, v[:5], p) for k, v, p in w["cuts"] if v != "neither"], f"{w['seconds']}s", flush=True)
    (HERE / "results_boundary" / "development_day4.json").write_text(json.dumps(
        {"bound": BOUND, "minutes": round((time.monotonic() - start) / 60, 1), "cases": report}, indent=1) + "\n")


if __name__ == "__main__":
    main()
