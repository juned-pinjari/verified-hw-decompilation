#!/usr/bin/env python3
"""Counter rules v2: develop on generated designs, evaluate once on real modules.

  python3 pilot/counter_pilot/run_counters.py --development   # generated designs (counter_designs.py)
  python3 pilot/counter_pilot/run_counters.py --freeze        # record code hashes; refuses to overwrite
  python3 pilot/counter_pilot/run_counters.py                 # the 12 real modules; refuses if code changed
Outputs: results_counters/ (only the summary JSON files are kept in Git).

Each design is run on both libraries and both mappings. For every row:
  - prove source vs netlist, run recognize_counters.py, prove its output vs netlist
    (same three proofs and harness as run_real.py);
  - score against the labels. Register names are used here only, to map
    recovered flip-flops to labelled registers; the recognizer never sees them.
A target counts as recovered when one recovered register has exactly the
target's flip-flops, in index order, and the labelled direction. A recovered
register that matches no target is a false positive.
"""
import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cell_models  # noqa: E402
import counter_designs  # noqa: E402
import flows  # noqa: E402
import library  # noqa: E402
import pdr_proof  # noqa: E402
import recognize_counters  # noqa: E402
import reset_proof  # noqa: E402
import run_real  # noqa: E402

OUT = HERE / "results_counters"
SOURCES, NET, LOGS, LIFT = OUT / "sources", OUT / "netlists", OUT / "logs", OUT / "lifted"
FREEZE = HERE / "FREEZE_COUNTERS.json"
FROZEN_FILES = ("recognize_counters.py", "run_counters.py", "counter_designs.py", "recognize_v3.py", "run_real.py",
                "cell_models.py", "library.py", "flows.py", "checks.py", "reset_proof.py", "pdr_proof.py",
                *[f"models/{c}.v" for cells in cell_models.EXPECTED.values() for c in cells])
PREDICTION = ("Real modules: all 14 labelled counters recovered with the labelled direction; the dct_mac "
              "accumulator not recovered (out of scope); no false positives; every lifted module proven or "
              "inconclusive, none inequivalent.")


def register_bits(module):
    """Name -> list of flip-flop Q bits (index order), from the netlist's net names."""
    qbits = {b for c in module["cells"].values() if c["type"] in ("$dff", "$adff") for b in c["connections"]["Q"]}
    out = {}
    for name, info in module["netnames"].items():
        if not name.startswith(("_", "$")):
            bits = [b for b in info["bits"] if b in qbits]
            if bits:
                out.setdefault(name, bits)
    return out


def score(module, report, targets):
    regs = register_bits(module)
    found = [(r["q_bits"], "up" if r["step"] == 1 else "down") for r in report.get("registers", [])]
    hits, matched = {}, set()
    for name, direction in targets:
        want = regs.get(name)
        hit = next((i for i, (bits, d) in enumerate(found) if want and bits == want and d == direction), None)
        hits[name] = {"recovered": hit is not None, "flip_flops": len(want or [])}
        if hit is not None:
            matched.add(hit)
    false_pos = []
    for i, (bits, d) in enumerate(found):
        if i not in matched:
            names = sorted({n for n, b in regs.items() if set(bits) & set(b)})
            false_pos.append({"width": len(bits), "direction": d, "overlaps": names})
    return hits, false_pos


def run(name, src, targets, reset, reset_na, lib, config):
    tag = f"{lib.name}_{name}_{config}"
    mapped, norm = NET / f"{tag}.v", NET / f"{tag}_model.json"
    library.synthesize(lib, src, config, mapped, LOGS / f"{tag}_synth.log")
    cells = library.cell_counts(lib, mapped, NET / f"{tag}_cells.json", LOGS / f"{tag}_cells.log")
    load = cell_models.read_mapped(lib, mapped) + "hierarchy -check -top counter; flatten; "
    code, _, _ = flows.yosys(load + f"proc; opt_clean; write_json {flows.rel(norm)}", LOGS / f"{tag}_norm.log")
    if code != 0:
        raise RuntimeError(f"normalization failed for {tag}")
    module = json.loads(norm.read_text())["modules"]["counter"]
    n_out = sum(len(p["bits"]) for p in module["ports"].values() if p["direction"] == "output")
    seq = {c: n for c, n in cells.items() if c in cell_models.EXPECTED[lib.name]}
    gold = load + "proc; async2sync; "
    row = {"library": lib.name, "design": name, "config": config, "sequential_cells": seq,
           "unmodeled_cells": {c: n for c, n in cells.items() if c in run_real.sequential_cells(lib) and c not in seq},
           "source_vs_netlist": run_real.proofs(gold, src, n_out, f"{tag}_pair", reset, reset_na)}
    lifted = LIFT / f"{tag}.v"
    t = time.monotonic()
    row["recognition"] = recognize_counters.lift(norm, lifted)
    row["recognition_seconds"] = round(time.monotonic() - t, 2)
    if lifted.is_file() and "unsupported" not in row["recognition"]:
        row["lifted_vs_netlist"] = run_real.proofs(gold, lifted, n_out, f"{tag}_lift", reset, reset_na)
    row["proof"] = run_real.verdict(row["lifted_vs_netlist"]) if "lifted_vs_netlist" in row else None
    row["targets"], row["false_positives"] = score(module, row["recognition"], targets)
    row["correct"] = (all(t["recovered"] for t in row["targets"].values()) and not row["false_positives"]
                      and row["proof"] == "equivalent")
    return row


def designs(development):
    """(name, source path, targets [(reg, direction)], reset protocol)."""
    out = []
    if development:
        for name, (text, targets) in counter_designs.DESIGNS.items():
            out.append((name, text, targets))
        for name, text in counter_designs.NEGATIVES.items():
            out.append((f"neg_{name}", text, []))
        rows = []
        for name, text, targets in out:
            path = SOURCES / f"{name}.v"
            path.write_text(text.lstrip())
            reset = ({"rst_n": 0} if "rst_n" in text else {"rst": 1})
            rows.append((name, path, targets, reset))
        return rows
    rows = []
    for name, spec in run_real.MODULES.items():
        src = run_real.prepare(name, spec)
        targets = [(t["reg"], "down" if "down" in t["features"] else "up")
                   for t in spec["targets"] if t["kind"] == "counter"]
        rows.append((name, src, targets, spec["reset"]))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--development", action="store_true")
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--only", help="development: run one design")
    args = ap.parse_args()
    pins = [library.check_pins(lib) for lib in library.LIBRARIES]
    hashes = {f: flows.sha256(HERE / f) for f in FROZEN_FILES}
    if args.freeze:
        if FREEZE.exists():
            raise SystemExit("FREEZE_COUNTERS.json exists; do not overwrite it")
        FREEZE.write_text(json.dumps(dict(hashes, frozen_at=time.strftime("%Y-%m-%dT%H:%M:%S%z")), indent=2) + "\n")
        print("frozen")
        return
    if not args.development:
        frozen = json.loads(FREEZE.read_text()) if FREEZE.exists() else {}
        if {k: frozen.get(k) for k in FROZEN_FILES} != hashes:
            raise SystemExit("code differs from FREEZE_COUNTERS.json; evaluation refused")
    for d in (SOURCES, NET, LOGS, LIFT):
        d.mkdir(parents=True, exist_ok=True)
    run_real.SOURCES, run_real.LOGS = SOURCES, LOGS
    reset_proof.OUT = LOGS
    rows, start = [], time.monotonic()
    for name, src, targets, reset in designs(args.development):
        if args.only and name != args.only:
            continue
        reset_na = run_real.reset_applicable(name, src, reset)
        for lib in library.LIBRARIES:
            for config in flows.CONFIGS:
                r = run(name, src, targets, reset, reset_na, lib, config)
                rows.append(r)
                rec = r["recognition"]
                print(f"{lib.name:9} {name:22} {config:7} pair={run_real.verdict(r['source_vs_netlist']):12} "
                      f"recovered={rec.get('recognized')} unsupported={rec.get('unsupported', '-')} "
                      f"targets={sum(t['recovered'] for t in r['targets'].values())}/{len(r['targets'])} "
                      f"fp={len(r['false_positives'])} proof={r['proof']} t={r['recognition_seconds']}s "
                      f"{'correct' if r['correct'] else 'WRONG'}", flush=True)
    qualification = None
    if args.development and not args.only:
        # The exact checks themselves must reject negatives (not only the random screen):
        # R1 must fail on the XOR-load register, R2 on the plain data register.
        qualification = {}
        for design, reg, rule in (("neg_xor_load", "c", 0), ("neg_shift_data", "dr", 1)):
            for lib in library.LIBRARIES:
                norm = NET / f"{lib.name}_{design}_default_model.json"
                module = json.loads(norm.read_text())["modules"]["counter"]
                net = recognize_counters.NetlistV2(module)
                clock = net.ffs[0][0]
                data = [b for _, _, b in net.inputs if b != clock]
                qs = [q for _, q, _ in net.ffs]
                r = recognize_counters.exact(net, data, qs, register_bits(module)[reg], 1, LIFT / "exact_checks",
                                             f"qual_{lib.name}_{design}")
                qualification[f"{lib.name}_{design}_{reg}"] = {"r1": r[0], "r2": r[1],
                                                                 "passed": r[rule] == "fails"}
        print("qualification:", json.dumps(qualification))
    summary = {"rows": len(rows), "correct_rows": sum(r["correct"] for r in rows),
               "targets": sum(len(r["targets"]) for r in rows),
               "targets_recovered": sum(t["recovered"] for r in rows for t in r["targets"].values()),
               "false_positives": sum(len(r["false_positives"]) for r in rows),
               "lifted_proofs": {s: sum(r["proof"] == s for r in rows)
                                 for s in ("equivalent", "inconclusive", "inequivalent", None)}}
    summary["lifted_proofs"]["none"] = summary["lifted_proofs"].pop(None)
    out = OUT / ("development.json" if args.development else "evaluation.json")
    if not args.only:
        out.write_text(json.dumps({"prediction": None if args.development else PREDICTION, "pins": pins,
                                   "hashes": hashes, "cell_models": cell_models.hashes(),
                                   "abc_sha256": pdr_proof.ABC_SHA256,
                                   "minutes": round((time.monotonic() - start) / 60, 1),
                                   "summary": summary, "qualification": qualification, "rows": rows},
                                  indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
