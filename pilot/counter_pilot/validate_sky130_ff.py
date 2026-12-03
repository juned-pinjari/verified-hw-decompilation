#!/usr/bin/env python3
"""Qualify models/sky130_fd_sc_hd__dfxtp_1.v against the Sky130 HD Liberty definition.

  python3 pilot/counter_pilot/validate_sky130_ff.py

Checks:
  1. The Liberty text has the expected shape: ff("IQ","IQ_N"), next_state D,
     clocked_on CLK, no clear or preset, Q = IQ, signal pins CLK D Q only.
  2. Model vs Yosys's Liberty import, one cell, any initial state: Q agrees at
     every step after the first clock edge (unbounded induction).
  3. Control: the same check from step 1 must fail, because the two sides are
     separate flip-flops with independent initial values. This shows the check
     can find a difference.
Output: results_sky130/ff_validation.json (kept in Git; logs are not).
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import flows  # noqa: E402
import library  # noqa: E402

LIB = library.SKY130HD
OUT = HERE / "results_sky130"
LOGS = OUT / "logs"
CELL = LIB.ff_cell
LIBERTY = f"read_liberty -ignore_miss_func -ignore_buses {LIB.liberty}; "
MODEL = f"read_verilog {flows.rel(LIB.ff_model)}; "
WRAP = f"module wrap(input D, input CLK, output Q); {CELL} u(.D(D), .CLK(CLK), .Q(Q)); endmodule\n"


def sat(script, label):
    code, out, _ = flows.yosys(script, LOGS / f"ff_{label}.log")
    if code == 0 and "Induction step proven: SUCCESS!" in out:
        return "proven"
    if code == 0 and "model found for base case: FAIL!" in out:
        return "counterexample"
    return f"inconclusive (exit {code})"


def liberty_shape():
    text = LIB.liberty.read_text()
    start = text.index(f'cell ("{CELL}")')
    body = text[start:text.index("cell (", start + 10)]
    signal_pins = re.findall(r'^\s*pin \("?(\w+)"?\)', body, re.M)
    q_func = re.search(r'pin \("?Q"?\)\s*\{.*?function\s*:\s*"(\w+)"', body, re.S)
    ff = re.search(r'ff \("(\w+)"\s*,\s*"(\w+)"\)\s*\{(.*?)\}', body, re.S)
    attrs = dict(re.findall(r'(\w+)\s*:\s*"([^"]*)"', ff.group(3))) if ff else {}
    return {
        "signal_pins_are_CLK_D_Q": sorted(signal_pins) == ["CLK", "D", "Q"],
        "ff_state_vars_IQ_IQ_N": bool(ff) and ff.group(1, 2) == ("IQ", "IQ_N"),
        "next_state_D": attrs.get("next_state") == "D",
        "clocked_on_CLK": attrs.get("clocked_on") == "CLK",
        "no_clear_or_preset": not ({"clear", "preset"} & set(attrs)),
        "Q_is_IQ": bool(q_func) and q_func.group(1) == "IQ",
    }, attrs


def main():
    library.check_pins(LIB)
    LOGS.mkdir(parents=True, exist_ok=True)
    wrap = LOGS / "ff_wrap.v"
    wrap.write_text(WRAP)
    shape, attrs = liberty_shape()
    miter = (LIBERTY + f"read_verilog {flows.rel(wrap)}; hierarchy -top wrap; proc; flatten; rename wrap gold; "
             "design -stash g; " + MODEL + f"read_verilog {flows.rel(wrap)}; hierarchy -top wrap; proc; flatten; "
             "rename wrap gate; design -copy-from g gold; miter -equiv -flatten -make_outputs gold gate miter; "
             "hierarchy -top miter; proc; opt_clean; sat -tempinduct -prove trigger 0 -maxsteps 10 ")
    result = {
        "ff_model_sha256": flows.sha256(LIB.ff_model),
        "liberty_sha256": LIB.liberty_sha256,
        "liberty_shape": shape,
        "liberty_ff_attributes": attrs,
        "model_vs_liberty_after_first_clock": sat(miter + "-seq 1", "seq1"),
        "control_model_vs_liberty_from_step_1": sat(miter + "-seq 0", "seq0"),
    }
    result["passed"] = (all(shape.values()) and result["model_vs_liberty_after_first_clock"] == "proven"
                        and result["control_model_vs_liberty_from_step_1"] == "counterexample")
    (OUT / "ff_validation.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
