#!/usr/bin/env python3
"""Accumulator operand-discovery experiment.

  python3 pilot/counter_pilot/run_acc.py --development   # 4-bit designs
  python3 pilot/counter_pilot/run_acc.py --freeze        # record code hashes; refuses to overwrite
  python3 pilot/counter_pilot/run_acc.py                 # widths 6, 12, 24; refuses if code changed
Outputs: results_acc/ (only the summary JSON files are kept in Git).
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
import recognize_acc  # noqa: E402
import reset_proof  # noqa: E402

OUT = HERE / "results_acc"
NET, LOGS, LIFT = OUT / "netlists", OUT / "logs", OUT / "lifted"
FREEZE = HERE / "FREEZE_ACC.json"
FROZEN_FILES = ("recognize_acc.py", "run_acc.py", "recognize_v3.py", "checks.py", "flows.py", "reset_proof.py",
                "models/DFF_X1.v")

HEAD = "module counter (input wire clk, input wire reset, input wire enable, {xports}, output reg [{m}:0] acc);"
BODY = """
    always @(posedge clk) begin
        if (reset) acc <= {w}'d0;
        else if (enable) acc <= {nxt};
    end
endmodule
"""


def design_text(kind, w):
    m, h = w - 1, w // 2
    x = f"input wire [{m}:0] x"
    nxt = {"acc": "acc + x",
           # Operand bits wired in reverse order: the port's bit order is not the operand's.
           "acc_perm": "acc + {" + ", ".join(f"x[{i}]" for i in range(w)) + "}",
           # Operand split across two ports.
           "acc_split": "acc + {xb, xa}",
           "acc_sub": "acc - x",
           # Wrong in one state only: holds instead of wrapping when acc is all ones and x is 1.
           # The compare touches every bit, so the dependency structure changes too.
           "acc_hold": f"(acc == {{{w}{{1'b1}}}} && x == {w}'d1) ? acc : acc + x",
           # Wrong in one state only, in the top bit only, so the structure still looks like an adder.
           "acc_rare": f"(acc + x) ^ {{(acc == {{{w}{{1'b1}}}}) && (x == {w}'d1), {m}'d0}}",
           "acc_xor": "acc ^ x"}[kind]
    xports = f"input wire [{h - 1}:0] xa, input wire [{w - h - 1}:0] xb" if kind == "acc_split" else x
    return HEAD.format(xports=xports, m=m) + BODY.format(w=w, nxt=nxt)


KINDS = {"acc": "positive", "acc_perm": "positive", "acc_split": "positive",
         "acc_sub": "negative", "acc_hold": "negative", "acc_rare": "negative", "acc_xor": "negative"}


def both(gold, cand_file, width, label):
    cand = f"read_verilog {flows.rel(cand_file)}; "
    return {"matched_state": checks.prove_matched(gold, cand, width, label, LOGS),
            "reset_based": reset_proof.check(gold, cand, {"reset": 1}, label)}


def verdict(p):
    s = {v["status"] for v in p.values()}
    return "equivalent" if s == {"equivalent"} else "inequivalent" if "inequivalent" in s else "inconclusive"


def run(name, kind, w, config):
    tag = f"{name}_{config}"
    src, mapped, norm = HERE / "designs" / f"{name}.v", NET / f"{tag}.v", NET / f"{tag}_model.json"
    flows.synthesize(src, config, mapped, LOGS / f"{tag}_synth.log")
    flows.normalize(mapped, norm, LOGS / f"{tag}_norm.log", "model")
    gold = flows.read_mapped(mapped, "model") + "flatten; "
    row = {"design": name, "kind": kind, "width": w, "config": config, "expected": KINDS[kind],
           "source_vs_netlist": both(gold, src, w, f"{tag}_pair")}
    lifted = LIFT / f"{tag}.v"
    t = time.monotonic()
    row["recognition"] = recognize_acc.lift(norm, lifted)
    row["recognition_seconds"] = round(time.monotonic() - t, 2)
    if lifted.is_file() and "unsupported" not in row["recognition"]:
        row["lifted_vs_netlist"] = both(gold, lifted, w, f"{tag}_lift")
    recognized = row["recognition"].get("recognized") == "accumulator"
    lv = verdict(row.get("lifted_vs_netlist", {"x": {"status": "inconclusive"}}))
    row["outcome"] = ("accepted" if recognized and lv == "equivalent" else
                      f"recognized, not accepted ({lv})" if recognized else "rejected by recognizer")
    row["correct_decision"] = (row["outcome"] == "accepted") == (KINDS[kind] == "positive")
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--development", action="store_true")
    ap.add_argument("--freeze", action="store_true")
    args = ap.parse_args()
    pins = flows.check_pins()
    hashes = {f: flows.sha256(HERE / f) for f in FROZEN_FILES}
    if args.freeze:
        if FREEZE.exists():
            raise SystemExit("FREEZE_ACC.json exists; do not overwrite it")
        FREEZE.write_text(json.dumps(dict(hashes, frozen_at=time.strftime("%Y-%m-%dT%H:%M:%S%z")), indent=2) + "\n")
        print("frozen")
        return
    if not args.development:
        frozen = json.loads(FREEZE.read_text()) if FREEZE.exists() else {}
        if {k: frozen.get(k) for k in FROZEN_FILES} != hashes:
            raise SystemExit("code differs from FREEZE_ACC.json; evaluation refused")
    for d in (NET, LOGS, LIFT):
        d.mkdir(parents=True, exist_ok=True)
    reset_proof.OUT = LOGS
    widths = (4,) if args.development else (6, 12, 24)
    rows = []
    for w in widths:
        for kind in KINDS:
            name = f"{kind}_w{w}"
            (HERE / "designs" / f"{name}.v").write_text(design_text(kind, w))
            for config in flows.CONFIGS:
                r = run(name, kind, w, config)
                rows.append(r)
                rc = r["recognition"]
                print(f"{name:14} {config:7} pair={verdict(r['source_vs_netlist']):12} {r['outcome']:38} "
                      f"{rc.get('vector_mode', '')}  {rc.get('reason') or rc.get('unsupported') or ''}", flush=True)
    out = OUT / ("development.json" if args.development else "evaluation.json")
    out.write_text(json.dumps({"pins": pins, "hashes": hashes, "rows": rows}, indent=2) + "\n")
    print("correct decisions:", sum(r["correct_decision"] for r in rows), "of", len(rows))


if __name__ == "__main__":
    main()
