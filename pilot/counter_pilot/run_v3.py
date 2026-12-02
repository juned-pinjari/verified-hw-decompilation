#!/usr/bin/env python3
"""Recognizer v3 experiment. v1, v2 and their results are not modified.

  python3 pilot/counter_pilot/run_v3.py --development   # every design already seen (existing netlists)
  python3 pilot/counter_pilot/run_v3.py --freeze        # record hashes; refuses to overwrite
  python3 pilot/counter_pilot/run_v3.py                 # fresh evaluation; refuses if code changed

Proofs: checks.prove_matched (ports-only matched-state) and reset_proof.check (reset-based).
Outputs: results_v3/ (Git-ignored: contains library-derived netlists).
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
import recognize_v3  # noqa: E402
import reset_proof  # noqa: E402

OUT = HERE / "results_v3"
NET, LOGS, LIFT = OUT / "netlists", OUT / "logs", OUT / "lifted"
FREEZE = HERE / "FREEZE_V3.json"
FROZEN_FILES = ("recognize_v3.py", "run_v3.py", "checks.py", "flows.py", "reset_proof.py", "models/DFF_X1.v")

UP = """module counter (input wire clk, input wire reset, input wire enable, output reg [{m}:0] count);
    always @(posedge clk) begin
        if (reset) count <= {w}'d0;
        else if (enable) count <= count + 1'b1;
    end
endmodule
"""
STICKY = """module counter (input wire clk, input wire reset, input wire enable, output reg [{m}:0] count);
    wire [{m}:0] inc = count + 1'b1;
    always @(posedge clk) begin
        if (reset) count <= {w}'d0;
        else if (enable) begin
            count <= inc;
            count[{k}] <= count[{k}] | inc[{k}];
        end
    end
endmodule
"""
# New kind for evaluation only: the top bit also toggles when bits w-2..1 are one and bit 0 is zero.
EARLY = """module counter (input wire clk, input wire reset, input wire enable, output reg [{m}:0] count);
    wire [{m}:0] inc = count + 1'b1;
    wire early = ~count[0] & (&count[{m1}:1]);
    always @(posedge clk) begin
        if (reset) count <= {w}'d0;
        else if (enable) begin
            count <= inc;
            count[{m}] <= inc[{m}] ^ early;
        end
    end
endmodule
"""


def fresh_designs():
    rows = []
    for w in (7, 13, 28, 48):
        texts = {"up": UP.format(m=w - 1, w=w),
                 "msb_sticky": STICKY.format(m=w - 1, w=w, k=w - 1),
                 "mid_sticky": STICKY.format(m=w - 1, w=w, k=w // 2),
                 "msb_early": EARLY.format(m=w - 1, m1=w - 2, w=w)}
        for kind, text in texts.items():
            name = f"v3_{kind}_w{w}"
            (HERE / "designs" / f"{name}.v").write_text(text)
            rows.append({"name": name, "kind": kind, "width": w,
                         "expected": "positive" if kind == "up" else "negative"})
    return rows


def seen_designs():
    """Every design whose netlists already exist (v1, v2, near-miss controls)."""
    rows = []
    for results in ("results", "results_v2", "results_controls"):
        for norm in sorted((HERE / results / "netlists").glob("*_model.json")):
            tag = norm.name[: -len("_model.json")]
            name, config = tag.rsplit("_", 1)
            width = int(name.rsplit("_w", 1)[1])
            positive = name.startswith(("up_", "v2_up_"))
            rows.append({"name": name, "config": config, "width": width, "netlist_dir": HERE / results / "netlists",
                         "expected": "positive" if positive else "negative"})
    return rows


def both(gold, cand_file, width, label):
    cand = f"read_verilog {flows.rel(cand_file)}; "
    return {"matched_state": checks.prove_matched(gold, cand, width, label, LOGS),
            "reset_based": reset_proof.check(gold, cand, {"reset": 1}, label)}


def verdict(proofs):
    s = {p["status"] for p in proofs.values()}
    return "equivalent" if s == {"equivalent"} else "inequivalent" if "inequivalent" in s else "inconclusive"


def evaluate(name, config, width, netlist_dir, expected, source=None):
    tag = f"{name}_{config}"
    mapped = netlist_dir / f"{tag}.v"
    norm = netlist_dir / f"{tag}_model.json"
    gold = flows.read_mapped(mapped, "model") + "flatten; "
    row = {"design": name, "config": config, "width": width, "expected": expected}
    if source:
        row["source_vs_netlist"] = both(gold, source, width, f"{tag}_pair")
    lifted = LIFT / f"{tag}.v"
    t = time.monotonic()
    row["recognition"] = recognize_v3.lift(norm, lifted)
    row["recognition_seconds"] = round(time.monotonic() - t, 2)
    recognized = row["recognition"].get("recognized") == "counter"
    if lifted.is_file() and "unsupported" not in row["recognition"]:
        row["lifted_vs_netlist"] = both(gold, lifted, width, f"{tag}_lift")
    lv = verdict(row.get("lifted_vs_netlist", {"x": {"status": "inconclusive"}}))
    if not recognized:
        row["outcome"] = "rejected by recognizer"
    else:
        row["outcome"] = "accepted" if lv == "equivalent" else f"recognized, not accepted ({lv})"
    row["correct_decision"] = (row["outcome"] == "accepted") == (expected == "positive")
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
            raise SystemExit("FREEZE_V3.json exists; do not overwrite it")
        FREEZE.write_text(json.dumps(dict(hashes, frozen_at=time.strftime("%Y-%m-%dT%H:%M:%S%z")), indent=2) + "\n")
        print("frozen", hashes)
        return
    if not args.development:
        frozen = json.loads(FREEZE.read_text()) if FREEZE.exists() else {}
        if {k: frozen.get(k) for k in FROZEN_FILES} != hashes:
            raise SystemExit("v3 code differs from FREEZE_V3.json; evaluation refused")
    for d in (NET, LOGS, LIFT):
        d.mkdir(parents=True, exist_ok=True)
    reset_proof.OUT = LOGS
    rows = []
    if args.development:
        for d in seen_designs():
            rows.append(evaluate(d["name"], d["config"], d["width"], d["netlist_dir"], d["expected"]))
            r = rows[-1]
            print(r["design"], r["config"], r["outcome"], r["recognition"].get("reason", ""), flush=True)
    else:
        for d in fresh_designs():
            src = HERE / "designs" / f"{d['name']}.v"
            for config in flows.CONFIGS:
                tag = f"{d['name']}_{config}"
                flows.synthesize(src, config, NET / f"{tag}.v", LOGS / f"{tag}_synth.log")
                flows.normalize(NET / f"{tag}.v", NET / f"{tag}_model.json", LOGS / f"{tag}_norm.log", "model")
                rows.append(evaluate(d["name"], config, d["width"], NET, d["expected"], source=src))
                r = rows[-1]
                print(r["design"], config, "| pair:", verdict(r["source_vs_netlist"]), "|", r["outcome"], "|",
                      r["recognition"].get("reason", ""), flush=True)
    out = OUT / ("development.json" if args.development else "evaluation.json")
    out.write_text(json.dumps({"pins": pins, "hashes": hashes, "rows": rows}, indent=2, default=str) + "\n")
    print("correct decisions:", sum(r["correct_decision"] for r in rows), "of", len(rows))


if __name__ == "__main__":
    main()
