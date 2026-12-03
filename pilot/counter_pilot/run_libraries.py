#!/usr/bin/env python3
"""Mixed-design recovery on two cell libraries and two mappings (issue #4).

  python3 pilot/counter_pilot/run_libraries.py --development   # widths 4/4
  python3 pilot/counter_pilot/run_libraries.py --freeze        # record code hashes; refuses to overwrite
  python3 pilot/counter_pilot/run_libraries.py                 # fresh widths; refuses if code changed
Outputs: results_sky130/ (only the summary JSON files are kept in Git).

Designs, recognizer and proofs are the ones from issue #3 (run_multi.py,
recognize_multi.py), unchanged. New here: the Sky130 HD library, its
flip-flop model, and the forbidden-cell list from its platform config.

Expected results are fixed below, before the run. Each row also checks them
against the netlist: the number of flip-flops must equal the sum of the
expected register widths plus the unrelated register. If it does not, the
row is reported as "expected_unverified" and is not scored.
"""
import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks  # noqa: E402
import flows  # noqa: E402
import library  # noqa: E402
import pdr_proof  # noqa: E402
import recognize_multi  # noqa: E402
import reset_proof  # noqa: E402
import run_multi  # noqa: E402

OUT = HERE / "results_sky130"
NET, LOGS, LIFT, DESIGNS = OUT / "netlists", OUT / "logs", OUT / "lifted", OUT / "designs"
FREEZE = HERE / "FREEZE_LIBRARIES.json"
FROZEN_FILES = ("run_libraries.py", "library.py", "run_multi.py", "recognize_multi.py", "recognize_v3.py",
                "checks.py", "flows.py", "reset_proof.py", "pdr_proof.py", "models/DFF_X1.v",
                "models/sky130_fd_sc_hd__dfxtp_1.v")


def expected(kind, wc, wa):
    """(expected sorted [kind, width] list or None for stress rows, expected flip-flop total)."""
    other = 8 if kind == "mix3" else 4
    if kind == "mix2":
        # Only the low min(wc, wa) bits of count and acc reach an output; synthesis removes the rest.
        k = min(wc, wa)
        return sorted([["counter", k], ["accumulator", k]]), 2 * k + other
    regs = run_multi.design(kind, wc, wa)[1]
    return regs, wc + wa + other


def proofs(gold, cand, n_out, label):
    c = f"read_verilog {flows.rel(cand)}; "
    return {"matched_state": checks.prove_matched(gold, c, n_out, label, LOGS),
            "reset_based": reset_proof.check(gold, c, {"reset": 1}, label),
            "pdr_zero": pdr_proof.check(gold, c, label, LOGS)}


def run(lib, name, kind, wc, wa, config):
    tag = f"{lib.name}_{name}_{config}"
    src, mapped, norm = DESIGNS / f"{name}.v", NET / f"{tag}.v", NET / f"{tag}_model.json"
    library.synthesize(lib, src, config, mapped, LOGS / f"{tag}_synth.log")
    cells = library.cell_counts(lib, mapped, NET / f"{tag}_cells.json", LOGS / f"{tag}_cells.log")
    library.normalize(lib, mapped, norm, LOGS / f"{tag}_norm.log")
    module = json.loads(norm.read_text())["modules"]["counter"]
    n_out = sum(len(p["bits"]) for p in module["ports"].values() if p["direction"] == "output")
    n_ff = sum(1 for c in module["cells"].values() if c["type"] in ("$dff", "$_DFF_P_"))
    want, want_ff = expected(kind, wc, wa)
    gold = library.read_mapped(lib, mapped) + "flatten; "
    row = {"library": lib.name, "design": name, "kind": kind, "config": config, "expected": want,
           "flip_flops": n_ff, "expected_flip_flops": want_ff,
           "only_known_flip_flop": cells.get(lib.ff_cell, 0) == n_ff,
           "forbidden_cells_used": sorted(c for c in cells if c.startswith(
               tuple(p.rstrip("*") for p in lib.dont_use))) if lib.dont_use else [],
           "logic_cells": sum(v for k, v in cells.items() if k != lib.ff_cell), "cells": cells,
           "source_vs_netlist": proofs(gold, src, n_out, f"{tag}_pair")}
    lifted = LIFT / f"{tag}.v"
    t = time.monotonic()
    row["recognition"] = recognize_multi.lift(norm, lifted)
    row["recognition_seconds"] = round(time.monotonic() - t, 2)
    if lifted.is_file() and "unsupported" not in row["recognition"]:
        row["lifted_vs_netlist"] = proofs(gold, lifted, n_out, f"{tag}_lift")
    proof = run_multi.proven(row["lifted_vs_netlist"]) if "lifted_vs_netlist" in row else None
    row["proof"] = proof
    row["recovered"] = row["recognition"].get("recognized")
    if want is None:
        row["status"] = "stress"
    elif n_ff != want_ff or not row["only_known_flip_flop"] or row["forbidden_cells_used"]:
        row["status"] = "expected_unverified"
    else:
        row["status"] = "correct" if row["recovered"] == want and proof == "equivalent" else "wrong"
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--development", action="store_true")
    ap.add_argument("--freeze", action="store_true")
    args = ap.parse_args()
    pins = [library.check_pins(lib) for lib in library.LIBRARIES]
    hashes = {f: flows.sha256(HERE / f) for f in FROZEN_FILES}
    if args.freeze:
        if FREEZE.exists():
            raise SystemExit("FREEZE_LIBRARIES.json exists; do not overwrite it")
        FREEZE.write_text(json.dumps(dict(hashes, frozen_at=time.strftime("%Y-%m-%dT%H:%M:%S%z")), indent=2) + "\n")
        print("frozen")
        return
    if not args.development:
        frozen = json.loads(FREEZE.read_text()) if FREEZE.exists() else {}
        if {k: frozen.get(k) for k in FROZEN_FILES} != hashes:
            raise SystemExit("code differs from FREEZE_LIBRARIES.json; evaluation refused")
    for d in (NET, LOGS, LIFT, DESIGNS):
        d.mkdir(parents=True, exist_ok=True)
    reset_proof.OUT = LOGS
    sizes = [(4, 4)] if args.development else [(5, 7), (10, 13), (16, 20)]
    rows, start = [], time.monotonic()
    for wc, wa in sizes:
        for kind in run_multi.KINDS:
            name = f"{kind}_c{wc}_a{wa}"
            (DESIGNS / f"{name}.v").write_text(run_multi.design(kind, wc, wa)[0])
            for lib in library.LIBRARIES:
                for config in flows.CONFIGS:
                    r = run(lib, name, kind, wc, wa, config)
                    rows.append(r)
                    lp = r.get("lifted_vs_netlist", {})
                    print(f"{lib.name:9} {name:20} {config:7} ff={r['flip_flops']:3}/{r['expected_flip_flops']:<3} "
                          f"logic={r['logic_cells']:4} pair={run_multi.proven(r['source_vs_netlist']):12} "
                          f"recovered={r['recovered']} "
                          f"proofs={'/'.join(lp.get(k, {}).get('status', '-')[:5] for k in ('matched_state', 'reset_based', 'pdr_zero'))} "
                          f"{r['status']}", flush=True)
    qualification = None
    if args.development:
        # Controls, per library: (1) the proofs must reject a wrong design whose registers are
        # hidden (mix2 with acc - x); (2) for Nangate45, library.py must give the same netlist
        # as flows.py, the path used by all earlier runs.
        wc, wa = sizes[0]
        wrong = DESIGNS / "qual_mix2_wrong.v"
        wrong.write_text(run_multi.design("mix2", wc, wa)[0].replace("acc + x", "acc - x"))
        qualification = {}
        for lib in library.LIBRARIES:
            mapped = NET / f"{lib.name}_mix2_c{wc}_a{wa}_default.v"
            p = proofs(library.read_mapped(lib, mapped) + "flatten; ", wrong, 1 + min(wc, wa), f"qual_{lib.name}")
            qualification[f"{lib.name}_rejects_wrong_mix2"] = {
                "proofs": {k: v["status"] for k, v in p.items()},
                "passed": run_multi.proven(p) == "inequivalent"}
        for config in flows.CONFIGS:
            old = NET / f"qual_flows_{config}.v"
            flows.synthesize(DESIGNS / f"mix1_c{wc}_a{wa}.v", config, old, LOGS / f"qual_flows_{config}.log")
            new = NET / f"nangate45_mix1_c{wc}_a{wa}_{config}.v"
            qualification[f"nangate45_same_netlist_as_flows_{config}"] = {
                "passed": old.read_text() == new.read_text()}
        print("qualification:", json.dumps(qualification, indent=2))
    summary = {}
    for r in rows:
        s = summary.setdefault(f"{r['library']}/{r['config']}", {})
        s[r["status"]] = s.get(r["status"], 0) + 1
    out = OUT / ("development.json" if args.development else "evaluation.json")
    out.write_text(json.dumps({"pins": pins, "hashes": hashes, "abc_sha256": pdr_proof.ABC_SHA256,
                               "minutes": round((time.monotonic() - start) / 60, 1),
                               "summary": summary, "qualification": qualification, "rows": rows}, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
