#!/usr/bin/env python3
"""Regression for checks.prove_matched (ports-only equivalence points).

  python3 pilot/counter_pilot/qualify_checks.py
Results: results_checks/summary.json (Git-ignored). Exit code 1 on any unexpected outcome.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks  # noqa: E402
import flows  # noqa: E402

OUT = HERE / "results_checks"


def netlist(path):
    return flows.read_mapped(path, "model") + "flatten; "


def main():
    flows.check_pins()
    OUT.mkdir(exist_ok=True)
    cases, failures = [], []

    def case(name, gold, cand_file, width, expected):
        r = checks.prove_matched(gold, f"read_verilog {flows.rel(cand_file)}; ", width, name, OUT / "logs")
        cases.append({"case": name, "expected": expected, "status": r["status"], "reason": r.get("reason")})
        if r["status"] != expected:
            failures.append(cases[-1])

    # 1. The internal-name case that was inconclusive before the fix.
    for kind in ("msb_sticky", "mid_sticky"):
        for w in (5, 9, 24, 40):
            case(f"fixed_{kind}_w{w}_amap", netlist(HERE / f"results_controls/netlists/nm_{kind}_w{w}_amap.v"),
                 HERE / f"designs/nm_{kind}_w{w}.v", w, "equivalent")
    # 2. Interface mismatch still rejected.
    src = HERE / "designs/up_w4.v"
    extra = OUT / "extra_output.v"
    extra.write_text(src.read_text().replace("output reg [3:0] count", "output wire extra, output reg [3:0] count")
                     .replace("endmodule", "assign extra = 1'b0;\nendmodule"))
    case("extra_output", f"read_verilog {flows.rel(src)}; hierarchy -top counter; ", extra, 4, "inconclusive")
    # 3. A wrong counter (+2) still disproved, against a mapped netlist.
    wrong = OUT / "up_w4_plus2.v"
    wrong.write_text(src.read_text().replace("count + 1'b1", "count + 2'd2"))
    case("wrong_plus2", netlist(HERE / "results/netlists/up_w4_default.v"), wrong, 4, "inequivalent")
    # 4. Agreement with every earlier source/netlist verdict (v1 and v2).
    for results, designs in ((HERE / "results", ("development", "evaluation")),
                             (HERE / "results_v2", ("development", "evaluation"))):
        for split in designs:
            for row in json.loads((results / f"{split}.json").read_text())["rows"]:
                tag = f"{row['design']}_{row['config']}"
                case(f"agree_{results.name}_{tag}", netlist(results / "netlists" / f"{tag}.v"),
                     HERE / "designs" / f"{row['design']}.v", int(row["design"].rsplit("_w", 1)[1]),
                     row["source_vs_netlist"]["status"])
    summary = {"cases": len(cases), "failures": failures, "results": cases}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({"cases": len(cases), "failures": failures}, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
