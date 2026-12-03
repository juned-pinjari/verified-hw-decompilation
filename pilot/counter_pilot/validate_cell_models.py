#!/usr/bin/env python3
"""Check every project flip-flop model against its Liberty definition.

  python3 pilot/counter_pilot/validate_cell_models.py

For each cell in cell_models.EXPECTED:
  1. Liberty shape: signal pins, ff attributes (next_state, clocked_on,
     clear/preset) and Q = IQ are exactly as expected.
  2. Model vs Yosys's Liberty import, one cell, any initial state, all inputs
     free (including async clear/preset): every output agrees at every step
     after the first clock edge (unbounded induction). For a cell with a
     built-in enable, the first clock edge must have the enable on. Async controls are
     turned into equivalent synchronous logic with `async2sync` on both sides.
  3. Control: the same check from step 1 must fail (the two sides start
     independently), which shows the check can see a difference.
Output: results_real/cell_models.json (kept in Git; logs are not).
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cell_models  # noqa: E402
import flows  # noqa: E402
import library  # noqa: E402

OUT = HERE / "results_real"
LOGS = OUT / "logs"


def liberty_cell(lib, cell):
    text = lib.liberty.read_text()
    m = re.search(rf'cell \("?{cell}"?\)', text)
    body = text[m.start():text.index("cell (", m.start() + 10)]
    pins = sorted(re.findall(r'^\s*pin\s*\("?(\w+)"?\)', body, re.M))
    ff = re.search(r'ff\s*\(\s*"(\w+)"\s*,\s*"(\w+)"\s*\)\s*\{(.*?)\}', body, re.S)
    attrs = dict(re.findall(r'(\w+)\s*:\s*"([^"]*)"', ff.group(3))) if ff else {}
    q = re.search(r'pin\s*\("?Q"?\)\s*\{.*?function\s*:\s*"(\w+)"', body, re.S)
    outputs = [p for p in pins if p in ("Q", "QN")]
    inputs = [p for p in pins if p not in outputs]
    return pins, (ff.group(1) if ff else None), attrs, (q.group(1) if q else None), inputs, outputs


def sat(script, label):
    code, out, _ = flows.yosys(script, LOGS / f"cell_{label}.log")
    if code == 0 and "Induction step proven: SUCCESS!" in out:
        return "proven"
    if code == 0 and "model found for base case: FAIL!" in out:
        return "counterexample"
    return f"inconclusive (exit {code})"


def check(lib, cell, want):
    pins, state, attrs, q, inputs, outputs = liberty_cell(lib, cell)
    shape = {"pins": pins == want["pins"], "ff_state_IQ": state == "IQ", "ff_attributes": attrs == want["ff"],
             "Q_is_IQ": q == "IQ"}
    wrap = LOGS / f"cell_{cell}_wrap.v"
    ports = ", ".join([f"input {p}" for p in inputs] + [f"output {p}" for p in outputs])
    conns = ", ".join(f".{p}({p})" for p in inputs + outputs)
    wrap.write_text(f"module wrap({ports}); {cell} u({conns}); endmodule\n")
    load = f"read_verilog {flows.rel(wrap)}; hierarchy -top wrap; proc; flatten; async2sync; "
    miter = (f"read_liberty -ignore_miss_func -ignore_buses {lib.liberty}; " + load + "rename wrap gold; design -stash g; "
             f"read_verilog {flows.rel(cell_models.model_path(cell))}; " + load + "rename wrap gate; "
             "design -copy-from g gold; miter -equiv -flatten -make_outputs gold gate miter; hierarchy -top miter; "
             "opt_clean; sat -tempinduct -prove trigger 0 -maxsteps 10 ")
    load_at_1 = f"-set-at 1 in_{want['load']} 1 " if "load" in want else ""
    after = sat(miter + load_at_1 + "-seq 1", f"{cell}_seq1")
    control = sat(miter + "-seq 0", f"{cell}_seq0")
    return {"library": lib.name, "model_sha256": flows.sha256(cell_models.model_path(cell)), "liberty_ff": attrs,
            "shape": shape, "model_vs_liberty_after_first_clock": after, "control_from_step_1": control,
            "passed": all(shape.values()) and after == "proven" and control == "counterexample"}


def main():
    LOGS.mkdir(parents=True, exist_ok=True)
    result = {}
    for name, cells in cell_models.EXPECTED.items():
        lib = cell_models.LIBS[name]
        library.check_pins(lib)
        for cell, want in cells.items():
            result[cell] = check(lib, cell, want)
            print(f"{cell:28} shape={all(result[cell]['shape'].values())} "
                  f"after_first_clock={result[cell]['model_vs_liberty_after_first_clock']} "
                  f"control={result[cell]['control_from_step_1']} passed={result[cell]['passed']}")
    (OUT / "cell_models.json").write_text(json.dumps(result, indent=2) + "\n")
    return 0 if all(r["passed"] for r in result.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
