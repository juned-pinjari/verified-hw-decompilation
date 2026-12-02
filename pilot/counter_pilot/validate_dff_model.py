#!/usr/bin/env python3
"""Qualify models/DFF_X1.v against the Nangate45 Liberty definition and Yosys's import of it.

Checks:
  1. The Liberty DFF_X1 text has the expected shape (ff IQ/IQN, next_state D,
     clocked_on CK, no clear/preset, Q = IQ, QN = IQN, pins D CK Q QN).
  2. Model vs Liberty import, single cell, any initial state: Q and QN agree at
     every step after the first clock edge (unbounded induction, first step excluded).
  3. The QN == ~Q invariant: always holds in the model; can fail before the
     first clock edge in the Liberty import (the spurious second state bit).
  4. DFF_X1 is the only sequential cell instantiated in the pilot netlists.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import flows  # noqa: E402

OUT = HERE / "results/dff_model_validation"
LIBERTY = f"read_liberty -ignore_miss_func -ignore_buses {flows.LIB}; "
MODEL = f"read_verilog {flows.rel(flows.DFF_MODEL)}; "
WRAP = "module wrap(input D, input CK, output Q, output QN); DFF_X1 u(.D(D), .CK(CK), .Q(Q), .QN(QN)); endmodule\n"
PROP = ("module prop(input D, input CK, output ok); wire Q, QN; DFF_X1 u(.D(D), .CK(CK), .Q(Q), .QN(QN)); "
        "assign ok = (QN == ~Q); endmodule\n")


def sat(script, label):
    code, out, _ = flows.yosys(script, OUT / f"{label}.log")
    if code == 0 and "Induction step proven: SUCCESS!" in out:
        return "proven"
    if code == 0 and "model found for base case: FAIL!" in out:
        return "counterexample"
    return f"inconclusive (exit {code})"


def liberty_shape():
    text = flows.LIB.read_text()
    start = text.index("cell (DFF_X1)")
    body = text[start:text.index("cell (", start + 10)]
    pins = re.findall(r"^\s*pin \((\w+)\)", body, re.M)
    funcs = dict(re.findall(r"pin \((\w+)\)[^}]*?function\s*:\s*\"(\w+)\"", body, re.S))
    ff = re.search(r"ff \(\"(\w+)\"\s*,\s*\"(\w+)\"\)\s*\{(.*?)\}", body, re.S)
    attrs = dict(re.findall(r"(\w+)\s*:\s*\"([^\"]*)\"", ff.group(3))) if ff else {}
    checks = {
        "pins_are_D_CK_Q_QN": sorted(pins) == ["CK", "D", "Q", "QN"],
        "ff_state_vars_IQ_IQN": bool(ff) and ff.group(1, 2) == ("IQ", "IQN"),
        "next_state_D": attrs.get("next_state") == "D",
        "clocked_on_CK": attrs.get("clocked_on") == "CK",
        "no_clear_or_preset": not ({"clear", "preset"} & set(attrs)),
        "Q_is_IQ_and_QN_is_IQN": funcs.get("Q") == "IQ" and funcs.get("QN") == "IQN",
    }
    return checks, attrs


def main():
    flows.check_pins()
    OUT.mkdir(parents=True, exist_ok=True)
    wrap, prop = OUT / "wrap.v", OUT / "prop.v"
    wrap.write_text(WRAP)
    prop.write_text(PROP)
    shape, ff_attrs = liberty_shape()
    miter = (LIBERTY + f"read_verilog {flows.rel(wrap)}; hierarchy -top wrap; flatten; rename wrap gold; design -stash g; "
             + MODEL + f"read_verilog {flows.rel(wrap)}; hierarchy -top wrap; proc; flatten; rename wrap gate; "
             "design -copy-from g gold; miter -equiv -flatten -make_outputs gold gate miter; hierarchy -top miter; "
             "proc; opt_clean; sat -tempinduct -prove trigger 0 -maxsteps 10 ")
    invariant = f"read_verilog {flows.rel(prop)}; hierarchy -top prop; proc; flatten; opt_clean; sat -tempinduct -prove ok 1 -maxsteps 10 "
    cells = {}
    for netlist in sorted((HERE / "results/netlists").glob("*.v")):
        for cell in re.findall(r"^\s+([A-Z][A-Z0-9]*_X\d+)\s", netlist.read_text(), re.M):
            cells[cell] = cells.get(cell, 0) + 1
    sequential = {c: n for c, n in cells.items() if re.search(r"DFF|LATCH|TLAT|SDFF", c)}
    result = {
        "dff_model_sha256": flows.sha256(flows.DFF_MODEL),
        "liberty_sha256": flows.sha256(flows.LIB),
        "liberty_shape": shape,
        "liberty_ff_attributes": ff_attrs,
        "model_vs_liberty_from_step_1": sat(miter + "-seq 0", "miter_seq0"),
        "model_vs_liberty_after_first_clock": sat(miter + "-seq 1", "miter_seq1"),
        "invariant_QN_eq_not_Q_model_from_step_1": sat(MODEL + invariant + "-seq 0", "inv_model"),
        "invariant_QN_eq_not_Q_liberty_from_step_1": sat(LIBERTY + invariant + "-seq 0", "inv_liberty_seq0"),
        "invariant_QN_eq_not_Q_liberty_after_first_clock": sat(LIBERTY + invariant + "-seq 1", "inv_liberty_seq1"),
        "sequential_cells_in_pilot_netlists": sequential,
        "note": ("model_vs_liberty_from_step_1 is expected to fail: the two sides are separate flip-flops with "
                 "independent initial values. The qualifying claim is agreement after the first clock edge."),
    }
    expected = {
        "model_vs_liberty_from_step_1": "counterexample",
        "model_vs_liberty_after_first_clock": "proven",
        "invariant_QN_eq_not_Q_model_from_step_1": "proven",
        "invariant_QN_eq_not_Q_liberty_from_step_1": "counterexample",
        "invariant_QN_eq_not_Q_liberty_after_first_clock": "proven",
    }
    result["passed"] = (all(shape.values()) and all(result[k] == v for k, v in expected.items())
                        and set(sequential) == {"DFF_X1"})
    (OUT / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
