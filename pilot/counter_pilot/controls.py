#!/usr/bin/env python3
"""Near-miss controls for the counter pilot (checker side only).

Recognizers v1 and v2 are not modified. This script:
  1. builds near-miss negatives whose dependency structure is a counter's
     (they pass R5) but whose behavior differs in one rare state;
  2. runs the frozen v2 recognizer on them under both mappings;
  3. replaces the old forced controls with a correctly ordered near-miss:
     the ordinary up-counter of the same width, proved against each negative
     netlist (new negatives here and the v2 wrap/terminal-hold netlists);
  4. reports, for every check, equivalent / inequivalent / inconclusive, and,
     when both proofs are inconclusive, looks for a concrete witness by
     directed simulation from reset with enable held high.

  python3 pilot/counter_pilot/controls.py
Outputs go to results_controls/ (Git-ignored: contains library-derived netlists).
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import flows  # noqa: E402
import recognize_v2  # noqa: E402
import reset_proof  # noqa: E402
import run_pilot  # noqa: E402

OUT = HERE / "results_controls"
NET, LOGS, LIFT, SIM = OUT / "netlists", OUT / "logs", OUT / "lifted", OUT / "sim"
SIM_TIMEOUT = 300
SIM_LIMIT_BITS = 26          # directed simulation attempted only if the witness can need <= 2^26 cycles

UP = """module counter (input wire clk, input wire reset, input wire enable, output reg [{m}:0] count);
    always @(posedge clk) begin
        if (reset) count <= {w}'d0;
        else if (enable) count <= count + 1'b1;
    end
endmodule
"""
# Bit k never clears: identical to a counter except when bits 0..k are all one.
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


def sticky_bit(kind, w):
    return w - 1 if kind == "msb_sticky" else w // 2


def designs():
    rows = []
    for w in (5, 9, 24, 40):
        for kind in ("msb_sticky", "mid_sticky"):
            k = sticky_bit(kind, w)
            name = f"nm_{kind}_w{w}"
            (HERE / "designs" / f"{name}.v").write_text(STICKY.format(m=w - 1, w=w, k=k))
            # First differing cycle from reset with enable high: bits 0..k all one after 2^(k+1)-1 increments.
            rows.append({"name": name, "kind": kind, "width": w, "sticky_bit": k,
                         "witness_depth_bits": k + 1})
        up = HERE / "designs" / f"v2_up_w{w}.v"
        if not up.is_file():
            up.write_text(UP.format(m=w - 1, w=w))
    return rows


def both_proofs(gold, candidate_file, width, label):
    cand = f"read_verilog {flows.rel(candidate_file)}; "
    return {"matched_state": run_pilot.prove(gold, cand, width, label),
            "reset_based": reset_proof.check(gold, cand, {"reset": 1}, label)}


def directed_witness(mapped, candidate_file, width, depth_bits, label):
    """Simulate netlist and candidate from reset with enable high; report the first output mismatch."""
    if depth_bits > SIM_LIMIT_BITS:
        return {"status": "not attempted", "reason": f"needs about 2^{depth_bits} cycles"}
    gold_v, gate_v, tb = SIM / f"{label}_gold.v", SIM / f"{label}_gate.v", SIM / f"{label}_tb.v"
    code, _, _ = flows.yosys(flows.read_mapped(mapped, "model") + "flatten; proc; opt_clean; rename counter gold; "
                             f"write_verilog -noattr {flows.rel(gold_v)}", LOGS / f"{label}_simgold.log")
    code2, _, _ = flows.yosys(f"read_verilog {flows.rel(candidate_file)}; rename counter gate; proc; "
                              f"write_verilog -noattr {flows.rel(gate_v)}", LOGS / f"{label}_simgate.log")
    if code or code2:
        return {"status": "error", "reason": "could not export simulation models"}
    cycles = (1 << depth_bits) + 4
    tb.write_text(f"""`timescale 1ns/1ns
module tb;
  reg clk = 0, reset = 1, enable = 1;
  wire [{width - 1}:0] a, b;
  gold g(.clk(clk), .reset(reset), .enable(enable), .count(a));
  gate h(.clk(clk), .reset(reset), .enable(enable), .count(b));
  integer i;
  initial begin
    #1 clk = 1; #1 clk = 0; reset = 0;
    for (i = 0; i < {cycles}; i = i + 1) begin
      if (a !== b) begin $display("MISMATCH cycle=%0d netlist=%0d candidate=%0d", i, a, b); $finish; end
      #1 clk = 1; #1 clk = 0;
    end
    $display("NOMISMATCH cycles=%0d", {cycles});
    $finish;
  end
endmodule
""")
    exe = SIM / f"{label}.vvp"
    comp = subprocess.run(["iverilog", "-g2005", "-o", str(exe), str(tb), str(gold_v), str(gate_v)],
                          capture_output=True, text=True)
    if comp.returncode:
        (LOGS / f"{label}_iverilog.log").write_text(comp.stdout + comp.stderr)
        return {"status": "error", "reason": "iverilog failed"}
    start = time.monotonic()
    try:
        run = subprocess.run(["vvp", "-n", str(exe)], capture_output=True, text=True, timeout=SIM_TIMEOUT)
    except subprocess.TimeoutExpired:
        return {"status": "inconclusive", "reason": f"simulation timeout {SIM_TIMEOUT} s"}
    secs = round(time.monotonic() - start, 2)
    (LOGS / f"{label}_vvp.log").write_text(run.stdout + run.stderr)
    m = re.search(r"MISMATCH cycle=(\d+) netlist=(\d+) candidate=(\d+)", run.stdout)
    if m:
        return {"status": "inequivalent", "evidence": "directed simulation from reset, enable held high",
                "first_mismatch_cycle_after_reset": int(m.group(1)), "netlist_value": int(m.group(2)),
                "candidate_value": int(m.group(3)), "seconds": secs}
    return {"status": "no mismatch found", "cycles": cycles, "seconds": secs}


def verdict(proofs, witness=None):
    statuses = {p["status"] for p in proofs.values()}
    if "inequivalent" in statuses:
        return "inequivalent (formal counterexample)"
    if statuses == {"equivalent"}:
        return "equivalent"
    if witness and witness.get("status") == "inequivalent":
        return "inequivalent (simulation witness)"
    return "inconclusive"


def outcome(rec, lifted_verdict):
    if rec.get("recognized") != "counter":
        return "rejected by recognizer (" + (rec.get("reason") or rec.get("unsupported") or "?") + ")"
    return {"equivalent": "accepted",
            "inconclusive": "recognized, not accepted: proofs inconclusive"}.get(
        lifted_verdict, f"recognized, not accepted: {lifted_verdict}")


def main():
    pins = flows.check_pins()
    for d in (NET, LOGS, LIFT, SIM):
        d.mkdir(parents=True, exist_ok=True)
    run_pilot.RES, run_pilot.LOGS = OUT, LOGS
    reset_proof.OUT = LOGS
    rows = []
    for design in designs():
        w = design["width"]
        for config in flows.CONFIGS:
            tag = f"{design['name']}_{config}"
            src = HERE / "designs" / f"{design['name']}.v"
            mapped = NET / f"{tag}.v"
            flows.synthesize(src, config, mapped, LOGS / f"{tag}_synth.log")
            norm = NET / f"{tag}_model.json"
            flows.normalize(mapped, norm, LOGS / f"{tag}_norm.log", "model")
            gold = flows.read_mapped(mapped, "model") + "flatten; "
            row = {"design": design["name"], "kind": design["kind"], "config": config, "width": w,
                   "sticky_bit": design["sticky_bit"], "source_vs_netlist": both_proofs(gold, src, w, f"{tag}_pair")}
            lifted = LIFT / f"{tag}.v"
            row["recognition"] = recognize_v2.lift(norm, lifted)
            lifted_proofs = both_proofs(gold, lifted, w, f"{tag}_lift")
            row["lifted_vs_netlist"] = lifted_proofs
            lv = verdict(lifted_proofs)
            if lv == "inconclusive" and row["recognition"].get("recognized") == "counter":
                row["lifted_witness"] = directed_witness(mapped, lifted, w, design["witness_depth_bits"], f"{tag}_lift")
                lv = verdict(lifted_proofs, row["lifted_witness"])
            row["lifted_verdict"] = lv
            row["outcome"] = outcome(row["recognition"], lv)
            # Correctly ordered near-miss control: the plain up-counter of the same width.
            up = HERE / "designs" / f"v2_up_w{w}.v"
            ctrl = both_proofs(gold, up, w, f"{tag}_nearmiss")
            witness = None
            if verdict(ctrl) == "inconclusive":
                witness = directed_witness(mapped, up, w, design["witness_depth_bits"], f"{tag}_nearmiss")
            row["nearmiss_control"] = {"candidate": flows.rel(up), "proofs": ctrl, "witness": witness,
                                       "verdict": verdict(ctrl, witness)}
            rows.append(row)
            print(tag, "|", row["outcome"], "|", lv, "| near-miss:", row["nearmiss_control"]["verdict"], flush=True)
    # Corrected controls on the existing v2 negatives (read-only use of results_v2 netlists).
    v2_rows = []
    for kind in ("wrap", "terminal_hold"):
        for w in (5, 9, 24, 40):
            for config in flows.CONFIGS:
                tag = f"v2_{kind}_w{w}_{config}"
                mapped = HERE / "results_v2/netlists" / f"{tag}.v"
                gold = flows.read_mapped(mapped, "model") + "flatten; "
                up = HERE / "designs" / f"v2_up_w{w}.v"
                ctrl = both_proofs(gold, up, w, f"{tag}_nearmiss")
                witness = None
                if verdict(ctrl) == "inconclusive":
                    # wrap diverges at 2^w - 2 increments, terminal hold at 2^w - 1: both need ~2^w cycles.
                    witness = directed_witness(mapped, up, w, w, f"{tag}_nearmiss")
                v2_rows.append({"design": f"v2_{kind}_w{w}", "config": config, "candidate": flows.rel(up),
                                "proofs": ctrl, "witness": witness, "verdict": verdict(ctrl, witness)})
                print(tag, "| near-miss:", v2_rows[-1]["verdict"], flush=True)
    out = {"pins": pins, "recognize_v2_sha256": flows.sha256(HERE / "recognize_v2.py"),
           "recognize_v1_sha256": flows.sha256(HERE / "recognize.py"),
           "near_miss_designs": rows, "v2_negative_controls": v2_rows}
    (OUT / "summary.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    main()
