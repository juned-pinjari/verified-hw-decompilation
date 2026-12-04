#!/usr/bin/env python3
"""Counter rules v3 (candidate generation): develop, freeze, evaluate once on fresh cases.

  python3 pilot/counter_pilot/run_counters_v3.py --development [--set generated|regression|all] [--only NAME]
  python3 pilot/counter_pilot/run_counters_v3.py --freeze      # code + fresh-case manifest hashes; refuses to overwrite
  python3 pilot/counter_pilot/run_counters_v3.py               # fresh cases only; refuses if anything changed
Outputs: results_counters_v3/ (only the summary JSON files are kept in Git).

Development cases: v2's generated designs and negatives, v3's new designs and
negatives (counter_designs_v3.py), and as regression the 12 real modules of the
v2 evaluation (already inspected, so no longer held out). Fresh cases
(counter_fresh_v3.py) are only run by the evaluation.

Per row, as in v2: source vs netlist proofs, recognition, lifted module vs
netlist proofs, exact-register score. Added: solver queries by purpose and
result, unknowns, unresolved candidates, ambiguous extensions, and accepted
recovery (exact AND lifted module proven equivalent).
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
import counter_designs_v3  # noqa: E402
import counter_fresh_v3  # noqa: E402
import flows  # noqa: E402
import library  # noqa: E402
import pdr_proof  # noqa: E402
import recognize_counters_v3 as v3  # noqa: E402
import reset_proof  # noqa: E402
import run_real  # noqa: E402
from run_counters import register_bits, score  # noqa: E402

OUT = HERE / "results_counters_v3"
SOURCES, NET, LOGS, LIFT = OUT / "sources", OUT / "netlists", OUT / "logs", OUT / "lifted"
FREEZE = HERE / "FREEZE_COUNTERS_V3.json"
FROZEN_FILES = ("recognize_counters_v3.py", "recognize_counters.py", "run_counters_v3.py", "run_counters.py",
                "counter_designs_v3.py", "counter_designs.py", "counter_fresh_v3.py", "qualify_v3.py",
                "recognize_v3.py", "run_real.py", "cell_models.py", "library.py", "flows.py", "checks.py",
                "reset_proof.py", "pdr_proof.py",
                *[f"models/{c}.v" for cells in cell_models.EXPECTED.values() for c in cells])


def run(name, src, targets, avoid, reset, reset_na, lib, config):
    """targets: [(reg, direction)]; avoid: registers that must not be recovered (labelled out of definition)."""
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
    rec = v3.lift(norm, lifted)
    row["recognition_seconds"] = round(time.monotonic() - t, 2)
    if "queries" in rec:                                 # keep the full query log out of the summary row
        (LOGS / f"{tag}_queries.json").write_text(json.dumps(rec["queries"]["log"], indent=1) + "\n")
        rec["queries"] = {k: v for k, v in rec["queries"].items() if k != "log"}
    row["recognition"] = rec
    if lifted.is_file() and "unsupported" not in rec:
        row["lifted_vs_netlist"] = run_real.proofs(gold, lifted, n_out, f"{tag}_lift", reset, reset_na)
    row["proof"] = run_real.verdict(row["lifted_vs_netlist"]) if "lifted_vs_netlist" in row else None
    row["source_proof"] = run_real.verdict(row["source_vs_netlist"])
    row["targets"], row["false_positives"] = score(module, rec, targets)
    regs = register_bits(module)
    found = [r["q_bits"] for r in rec.get("registers", [])]
    for fp in row["false_positives"]:
        fp["labelled_out_of_definition"] = sorted(set(fp["overlaps"]) & set(avoid))
    row["avoid_recovered"] = sorted(a for a in avoid if regs.get(a) in found)
    for t_ in row["targets"].values():
        t_["accepted"] = t_["recovered"] and row["proof"] == "equivalent"
    row["correct"] = (all(t_["recovered"] for t_ in row["targets"].values()) and not row["false_positives"]
                      and row["proof"] == "equivalent")
    return row


def cases(kind):
    """(name, source path, targets, avoid, reset, group)."""
    out = []

    def generated(name, text, targets, group):
        path = SOURCES / f"{name}.v"
        path.write_text(text.lstrip())
        out.append((name, path, targets, [], {"rst_n": 0} if "rst_n" in text else {"rst": 1}, group))
    if kind in ("generated", "all"):
        for name, (text, targets) in counter_designs.DESIGNS.items():
            generated(name, text, targets, "v2 development")
        for name, text in counter_designs.NEGATIVES.items():
            generated(f"neg_{name}", text, [], "v2 development")
        for name, (text, targets) in counter_designs_v3.DESIGNS.items():
            generated(name, text, targets, "v3 development")
        for name, (text, targets) in counter_designs_v3.NEGATIVES.items():
            generated(f"neg_{name}", text, targets, "v3 development")
    if kind in ("regression", "all"):
        for name, spec in run_real.MODULES.items():
            src = run_real.prepare(name, spec)
            targets = [(t["reg"], "down" if "down" in t["features"] else "up")
                       for t in spec["targets"] if t["kind"] == "counter"]
            out.append((name, src, targets, [], spec["reset"], "regression (v2 real modules)"))
    if kind == "fresh":
        for name, spec in counter_fresh_v3.REAL.items():
            src = run_real.prepare(name, spec)
            targets = [(r, d) for r, d, _ in spec["targets"]] + [(r, d) for r, d, _ in spec.get("exposed", [])]
            out.append((name, src, targets, [r for r, _ in spec["out_of_definition"]], spec["reset"], "fresh real"))
        for name, (text, targets) in counter_fresh_v3.GENERATED.items():
            generated(name, text, targets, "fresh generated")
    return out


def summarize(rows):
    def part(rs):
        t = [(r, n, x) for r in rs for n, x in r["targets"].items()]
        q = [r["recognition"].get("queries", {}) for r in rs]
        return {"rows": len(rs), "correct_rows": sum(r["correct"] for r in rs), "targets": len(t),
                "exact_recovered": sum(x["recovered"] for _, _, x in t),
                "accepted_recovered": sum(x["accepted"] for _, _, x in t),
                "false_positives": sum(len(r["false_positives"]) for r in rs),
                "out_of_definition_recovered": sum(len(r["avoid_recovered"]) for r in rs),
                "lifted_proofs": {s: sum(str(r["proof"]) == s for r in rs)
                                  for s in ("equivalent", "inconclusive", "inequivalent", "None")},
                "source_proofs": {s: sum(r["source_proof"] == s for r in rs)
                                  for s in ("equivalent", "inconclusive", "inequivalent")},
                "unsupported": sum("unsupported" in r["recognition"] for r in rs),
                "rows_with_unresolved_candidates": sum(not r["recognition"].get("candidate_search_complete", True)
                                                       for r in rs),
                "ambiguous_extensions": sum(r["recognition"].get("ambiguous_extensions", 0) for r in rs),
                "solver_queries": sum(x.get("count", 0) for x in q),
                "solver_unknown": sum(v.get("unknown", 0) for x in q for v in x.get("by_purpose", {}).values()),
                "solver_seconds": round(sum(x.get("seconds", 0) for x in q), 1),
                "recognition_minutes": round(sum(r["recognition_seconds"] for r in rs) / 60, 1)}
    groups = sorted({r["group"] for r in rows})
    return {"all": part(rows), **{g: part([r for r in rows if r["group"] == g]) for g in groups}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--development", action="store_true")
    ap.add_argument("--set", default="all", choices=("generated", "regression", "all"))
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--only", help="development: run one case")
    args = ap.parse_args()
    pins = [library.check_pins(lib) for lib in library.LIBRARIES]
    hashes = {f: flows.sha256(HERE / f) for f in FROZEN_FILES}
    if args.freeze:
        if FREEZE.exists():
            raise SystemExit(f"{FREEZE.name} exists; do not overwrite it")
        FREEZE.write_text(json.dumps(dict(hashes, prediction=counter_fresh_v3.PREDICTION,
                                          frozen_at=time.strftime("%Y-%m-%dT%H:%M:%S%z")), indent=2) + "\n")
        print("frozen")
        return
    if not args.development:
        frozen = json.loads(FREEZE.read_text()) if FREEZE.exists() else {}
        if {k: frozen.get(k) for k in FROZEN_FILES} != hashes:
            raise SystemExit(f"code or manifest differs from {FREEZE.name}; evaluation refused")
    for d in (SOURCES, NET, LOGS, LIFT):
        d.mkdir(parents=True, exist_ok=True)
    run_real.SOURCES, run_real.LOGS = SOURCES, LOGS
    reset_proof.OUT = LOGS
    rows, start = [], time.monotonic()
    for name, src, targets, avoid, reset, group in cases(args.set if args.development else "fresh"):
        if args.only and name != args.only:
            continue
        reset_na = run_real.reset_applicable(name, src, reset)
        for lib in library.LIBRARIES:
            for config in flows.CONFIGS:
                r = run(name, src, targets, avoid, reset, reset_na, lib, config)
                r["group"] = group
                rows.append(r)
                rec = r["recognition"]
                q = rec.get("queries", {})
                print(f"{lib.name:9} {name:22} {config:7} pair={r['source_proof']:12} "
                      f"recovered={rec.get('recognized')} unsupported={rec.get('unsupported', '-')} "
                      f"targets={sum(t['recovered'] for t in r['targets'].values())}/{len(r['targets'])} "
                      f"fp={len(r['false_positives'])} proof={r['proof']} queries={q.get('count')} "
                      f"unresolved={len(rec.get('unresolved', []))} t={r['recognition_seconds']}s "
                      f"{'correct' if r['correct'] else 'WRONG'}", flush=True)
    summary = summarize(rows)
    name = ("evaluation.json" if not args.development else
            f"development_{args.set}.json" if not args.only else None)
    if name:
        (OUT / name).write_text(json.dumps({
            "prediction": None if args.development else counter_fresh_v3.PREDICTION, "pins": pins,
            "hashes": hashes, "cell_models": cell_models.hashes(), "abc_sha256": pdr_proof.ABC_SHA256,
            "query_timeout_s": v3.QUERY_TIMEOUT, "minutes": round((time.monotonic() - start) / 60, 1),
            "summary": summary, "rows": rows}, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
