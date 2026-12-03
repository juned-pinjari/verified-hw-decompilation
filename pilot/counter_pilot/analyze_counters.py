#!/usr/bin/env python3
"""Post-hoc diagnosis of the frozen counter-rules-v2 evaluation (results_counters/evaluation.json).

This is NOT source-free recovery. It uses source register names to explain
errors after the evaluation was run; it changes none of the frozen scores.

  python3 pilot/counter_pilot/analyze_counters.py

Runs after the evaluation and changes none of its results. The exact-register
score in evaluation.json stays the headline. This script adds:
  - partial recovery: for each target, the recovered register with the most of
    its flip-flops, how many it covers, and whether those bits are a
    contiguous, in-order part of the target (a valid sub-counter is NOT a
    recovery of the intended word);
  - a cause for each missed target. Checks that cannot run or do not finish
    are classified first, before any semantic cause:
      unsupported_netlist  the recognizer refused the whole netlist;
      inconclusive         an exact R1/R2 check on the full target could not
                           run or did not finish (error, timeout, unsupported
                           logic); no semantic cause is claimed;
      mixed_async_reset    the target's bits do not share one async reset (rule V1);
      outside_definition   an exact check establishes a violation (R1 or R2
                           proved false on the full target word); the failing
                           query and a named counterexample are kept;
      grouping             both exact checks prove the full target qualifies,
                           but the chains built did not produce it;
  - a type for each false positive: sub_word (all bits inside one target),
    crosses_words (bits from several registers or outside every target), or
    unlabelled (bits in no target);
  - proof outcomes and run times per row.
Register names choose the target bits here, for diagnosis only.
Writes results_counters/analysis.json.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import recognize_counters  # noqa: E402
import flows  # noqa: E402
import run_real  # noqa: E402
from run_counters import NET, OUT, register_bits  # noqa: E402

WORK = OUT / "analysis_checks"
# Extra witnesses restricted to values the source can reach (post-hoc, from reading the source):
# DlyCrcCnt counts 0..9, so R1's first counterexample may use an unreachable value.
REACHABLE = {("eth_rxcounters", "DlyCrcCnt"): "-set qa 3 -set qb 9"}


def contiguous_in_order(sub, word):
    if not sub:
        return False
    i = word.index(sub[0]) if sub[0] in word else -1
    return i >= 0 and word[i:i + len(sub)] == sub


def witness(query, top, names, extra=""):
    """Counterexample for a failing exact check, with netlist names. extra: more -set options."""
    prove = "sat -prove ok 1" if top == "r1" else "sat -prove wit 0"
    show = "qa,qb,a_n,b_n,a_load,b_load,a_count,b_count" if top == "r1" else "qlo,qhi,a_n,b_n,a_count,b_count"
    log = query.with_name(f"{query.stem}_{top}_witness{'_' + re.sub(r'[^0-9a-z]+', '_', extra) if extra else ''}.log")
    code, out, _ = flows.yosys(f"read_verilog {flows.rel(query)}; hierarchy -top {top}; flatten; "
                               f"{prove} {extra} -show-inputs -show {show} {top}", log)
    if "model found: FAIL!" not in out:
        return {"query": flows.rel(query), "found": False}
    vals = {}
    for m in re.finditer(r"^\s+\\(\S+)\s+(\d+)\s+\S+\s+([01]+)\s*$", out, re.M):
        vals[m.group(1)] = m.group(3)
    named = {names.get(k, k): v for k, v in vals.items() if names.get(k, k) is not None}
    return {"query": flows.rel(query), "check": top, "options": extra, "found": True,
            "values": {k: v for k, v in named.items() if not re.fullmatch(r"(di|s)\d+", k)},
            "inputs_set": sorted(k for k, v in named.items() if v == "1" and k not in
                                 ("a_load", "b_load", "a_count", "b_count"))}


def diagnose(row, module, targets):
    regs = register_bits(module)
    recovered = [(r["q_bits"], "up" if r["step"] == 1 else "down") for r in row["recognition"].get("registers", [])]
    net = None
    out = {}
    for name, direction in targets:
        want = regs.get(name, [])
        best = max(recovered, key=lambda r: len(set(r[0]) & set(want)), default=([], None))
        common = [b for b in best[0] if b in want]
        entry = {"width": len(want), "exact": row["targets"][name]["recovered"],
                 "best_overlap_bits": len(common),
                 "best_is_contiguous_part": contiguous_in_order(common, want) and len(common) == len(best[0]),
                 "best_extra_bits": len(best[0]) - len(common), "best_direction": best[1]}
        if not entry["exact"]:
            if "unsupported" in row["recognition"]:
                entry["cause"] = "unsupported_netlist"
            else:
                if net is None:
                    net = recognize_counters.NetlistV2(module)
                    clock = net.ffs[0][0]
                    data = [b for _, _, b in net.inputs if b != clock]
                    qs = [q for _, q, _ in net.ffs]
                    bitname = {}
                    for pname, p in module["ports"].items():
                        for i, b in enumerate(p["bits"]):
                            bitname[b] = f"{pname}[{i}]"
                    for rname, bits in regs.items():
                        for i, b in enumerate(bits):
                            bitname.setdefault(b, f"{rname}[{i}]")
                    base_names = {f"di{i}": bitname.get(b, str(b)) for i, b in enumerate(data)}
                    base_names.update({f"s{j}": bitname.get(q, str(q)) for j, q in enumerate(qs)})
                # The target's own flip-flops are replaced by qa/qb in the query; their s inputs
                # are unconnected there, so leave them out of witnesses.
                names = {**base_names, **{f"s{j}": None for j, q in enumerate(qs) if q in want}}
                if len({net.arst.get(q, (None, None, None))[:2] for q in want}) != 1:
                    entry["cause"] = "mixed_async_reset"
                else:
                    tag = f"{row['library']}_{row['design']}_{row['config']}_{name}"
                    try:
                        r1, r2 = recognize_counters.exact(net, data, qs, want, 1 if direction == "up" else -1,
                                                          WORK, tag)
                    except Exception as e:          # unsupported logic in the query: cannot run
                        r1 = r2 = f"error ({type(e).__name__}: {e})"
                    entry["exact_on_target"] = [r1, r2]
                    if r1 not in ("holds", "fails") or r2 not in ("holds", "fails"):
                        entry["cause"] = "inconclusive"
                    elif r1 == "fails" or r2 == "fails":
                        entry["cause"] = "outside_definition"
                        query = WORK / f"{tag}.v"
                        entry["witnesses"] = [witness(query, top, names)
                                              for top, r in (("r1", r1), ("r2", r2)) if r == "fails"]
                        if (row["design"], name) in REACHABLE and r1 == "fails":
                            entry["witnesses"].append(witness(query, "r1", names, REACHABLE[(row["design"], name)]))
                    else:
                        entry["cause"] = "grouping"
        out[name] = entry
    fps = []
    words = {n: set(b) for n, b in regs.items()}
    tnames = {n for n, _ in targets}
    for fp_bits, d in recovered:
        if any(fp_bits == regs.get(n) for n in tnames):
            continue
        owners = {n for n, b in words.items() if set(fp_bits) & b}
        if len(owners) == 1 and set(fp_bits) <= words[next(iter(owners))]:
            kind = "sub_word" if owners <= tnames else "unlabelled"
        else:
            kind = "crosses_words"
        fps.append({"width": len(fp_bits), "direction": d, "registers": sorted(owners), "kind": kind})
    return out, fps


NOTE = ("Post-hoc diagnosis using source register names; not source-free recovery. Frozen scores are in "
        "evaluation.json and are unchanged; partial coverage is reported beside them. Accepted recovery = exact "
        "recovery with the lifted module proven equivalent. Rows whose source-vs-netlist check is inconclusive are "
        "not formally validated ground truth. eth_rxcounters was exposed during development.")


# Modules whose source was read during v2 development (see COUNTERS.md); not independent held-out evidence.
DEVELOPMENT_EXPOSED = {"eth_rxcounters"}


def counts(rows):
    t = [(r, e) for r in rows for e in r["targets"].values()]
    return {"rows": len(rows), "targets": len(t),
            "exact_recovered": sum(e["exact"] for _, e in t),
            # accepted = exact AND the lifted module proven equivalent (inconclusive is not verified)
            "accepted_recovered": sum(e["exact"] and r["proof"] == "equivalent" for r, e in t),
            "false_positives": sum(len(r["false_positives"]) for r in rows),
            "lifted_proofs": dict(Counter(str(r["proof"]) for r in rows))}


def summarize(rows, ev):
    all_t = [e for r in rows for e in r["targets"].values()]
    validated = [r for r in rows if r["source_vs_netlist"] == "equivalent"]
    configs = sorted({(r["library"], r["config"]) for r in rows})
    decisions = {}
    for r in rows:
        key = json.dumps({n: [e["exact"], e["best_overlap_bits"], e["best_extra_bits"]] for n, e in r["targets"].items()}
                         | {"fp": [(f["width"], f["kind"]) for f in r["false_positives"]]}, sort_keys=True)
        decisions.setdefault(r["design"], set()).add(key)
    return {
        "all_rows": counts(rows),
        "source_proven_rows": counts(validated),
        "source_proven_rows_excluding_development_exposed":
            counts([r for r in validated if r["design"] not in DEVELOPMENT_EXPOSED]),
        "source_not_proven": sorted({f"{r['design']} ({r['source_vs_netlist']})" for r in rows
                                     if r["source_vs_netlist"] != "equivalent"}),
        "development_exposed": sorted(DEVELOPMENT_EXPOSED),
        "partial_contiguous_not_exact": sum((not e["exact"]) and e["best_overlap_bits"] > 0
                                            and e["best_is_contiguous_part"] for e in all_t),
        "bits_covered": f"{sum(e['best_overlap_bits'] for e in all_t)}/{sum(e['width'] for e in all_t)}",
        "miss_causes": dict(Counter(e["cause"] for e in all_t if not e["exact"])),
        "false_positive_kinds": dict(Counter(f["kind"] for r in rows for f in r["false_positives"])),
        "per_configuration": {f"{lib}/{cfg}": {
            "lifted_proofs": dict(Counter(str(r["proof"]) for r in rows if (r["library"], r["config"]) == (lib, cfg))),
            "source_vs_netlist": dict(Counter(r["source_vs_netlist"] for r in rows
                                              if (r["library"], r["config"]) == (lib, cfg))),
            "recognition_seconds": round(sum(r["recognition_seconds"] for r in rows
                                             if (r["library"], r["config"]) == (lib, cfg))),
            "lifted_proof_seconds": round(sum(r["proof_seconds"] for r in rows
                                              if (r["library"], r["config"]) == (lib, cfg)))}
            for lib, cfg in configs},
        "modules_with_different_recovery_decisions_across_configurations":
            sorted(d for d, k in decisions.items() if len(k) > 1),
        "recognition_minutes": round(sum(r["recognition_seconds"] for r in rows) / 60, 1),
        "proof_minutes": round(sum(r["proof_seconds"] for r in rows) / 60, 1),
        "evaluation_minutes": ev["minutes"]}


def main():
    ev = json.loads((OUT / "evaluation.json").read_text())
    if "--resummarize" in sys.argv:       # reuse the saved per-row diagnosis, recompute the summary only
        old = json.loads((OUT / "analysis.json").read_text())
        rows = old["rows"]
        summary = summarize(rows, ev)
        old.update(summary=summary, note=NOTE)
        (OUT / "analysis.json").write_text(json.dumps(old, indent=2) + "\n")
        print(json.dumps(summary, indent=2))
        return
    rows = []
    for row in ev["rows"]:
        tag = f"{row['library']}_{row['design']}_{row['config']}"
        module = json.loads((NET / f"{tag}_model.json").read_text())["modules"]["counter"]
        targets = [(n, "down" if "down" in t["features"] else "up")
                   for n, t in ((t["reg"], t) for t in run_real.MODULES[row["design"]]["targets"]
                                if t["kind"] == "counter")]
        tg, fps = diagnose(row, module, targets)
        lift = row.get("lifted_vs_netlist", {})
        rows.append({"library": row["library"], "design": row["design"], "config": row["config"],
                     "source_vs_netlist": run_real.verdict(row["source_vs_netlist"]),
                     "proof": row["proof"], "proof_methods": {k: v["status"] for k, v in lift.items()},
                     "proof_seconds": round(sum(v.get("seconds", v.get("proof_seconds", 0)) for v in lift.values()), 1),
                     "recognition_seconds": row["recognition_seconds"],
                     "unsupported": row["recognition"].get("unsupported"),
                     "targets": tg, "false_positives": fps})
        print(f"{tag:40} proof={row['proof']} " + " ".join(
            f"{n}:{'ok' if e['exact'] else e.get('cause')}({e['best_overlap_bits']}/{e['width']})"
            for n, e in tg.items()) + (f" fp={[f['kind'] for f in fps]}" if fps else ""), flush=True)
    summary = summarize(rows, ev)
    (OUT / "analysis.json").write_text(json.dumps({"note": NOTE, "frozen_summary": ev["summary"],
                                                   "summary": summary, "rows": rows}, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
