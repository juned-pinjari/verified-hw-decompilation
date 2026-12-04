#!/usr/bin/env python3
"""Qualify counter rules v3's solver checks (run after --development has made the netlists).

  python3 pilot/counter_pilot/qualify_v3.py

1. Same definition: v3's query text is byte-identical to v2's exact() file for
   every target word of the v3 development designs and for two negatives.
2. Same verdicts: v3's bounded solver gives v2's results on the v2 qualification
   chains (R1 must fail on the XOR-load register, R2 on the plain data register)
   and holds/holds on a real counter.
3. Unknown is kept distinct: with a process time limit too short to finish, the
   result is 'unknown', it is logged as a timeout, and the candidate is listed as
   unresolved instead of being rejected silently.
Writes results_counters_v3/qualification.json.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import library  # noqa: E402
import recognize_counters as v2  # noqa: E402
import recognize_counters_v3 as v3  # noqa: E402
from run_counters import register_bits  # noqa: E402

OUT = HERE / "results_counters_v3"
NET = OUT / "netlists"
WORK = OUT / "qualification_checks"


def load(lib, design):
    module = json.loads((NET / f"{lib}_{design}_default_model.json").read_text())["modules"]["counter"]
    net = v2.NetlistV2(module)
    clock = net.ffs[0][0]
    data = [b for _, _, b in net.inputs if b != clock]
    return module, net, data, [q for _, q, _ in net.ffs]


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    out = {"same_text": {}, "same_verdicts": {}, "unknown_kept": {}}
    import counter_designs_v3
    cases = [(d, r, s) for d, (_, t) in counter_designs_v3.DESIGNS.items() for r, s in t]
    cases += [("neg_xor_load", "c", "up"), ("neg_shift_data", "dr", "up")]
    for lib in (x.name for x in library.LIBRARIES):
        for design, reg, direction in cases:
            module, net, data, qs = load(lib, design)
            chain, s = register_bits(module)[reg], 1 if direction == "up" else -1
            label = f"text_{lib}_{design}_{reg}"
            v2.exact(net, data, qs, chain, s, WORK, label)
            same = (WORK / f"{label}.v").read_text() == v3.query_text(net, data, qs, chain, s)
            out["same_text"][f"{lib}_{design}_{reg}"] = same
        for design, reg, want in (("neg_xor_load", "c", ("fails", "skipped")),
                                  ("neg_shift_data", "dr", ("holds", "fails")),
                                  ("rare_prescaled", "slow", ("holds", "holds"))):
            module, net, data, qs = load(lib, design)
            solver = v3.Solver(net, data, qs, WORK, f"verdict_{lib}_{design}")
            got = solver.exact(register_bits(module)[reg], 1, "qualification")
            out["same_verdicts"][f"{lib}_{design}_{reg}"] = {"expected": list(want), "got": list(got),
                                                             "passed": got == want}
    module, net, data, qs = load("nangate45", "rare_prescaled")
    saved = v3.PROCESS_TIMEOUT
    v3.PROCESS_TIMEOUT = 0.001
    try:
        solver = v3.Solver(net, data, qs, WORK, "unknown")
        r = solver.check(register_bits(module)["slow"], 1, "r2", "qualification")
        out["unknown_kept"] = {"result": r, "logged": solver.log[-1], "passed": r == "unknown"
                               and "timeout" in solver.log[-1]["purpose"]}
    finally:
        v3.PROCESS_TIMEOUT = saved
    out["passed"] = (all(out["same_text"].values()) and all(v["passed"] for v in out["same_verdicts"].values())
                     and out["unknown_kept"]["passed"])
    (OUT / "qualification.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
