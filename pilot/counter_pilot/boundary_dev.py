#!/usr/bin/env python3
"""Day-3 development of the boundary checker: SAT verdicts vs brute-force enumeration.

Development designs only (DEV below, written for this purpose, plus the exposed netlists from v3
development). For every candidate word and every slice (merge and each cut's L and U), the step
rule and the carry witness are decided twice: by boundary_check (Yosys SAT) and by enumerating every
assignment of the slice's logic-cone inputs (only when that cone has at most MAX_ENUM bits). Any
disagreement is a checker bug.

Candidate words for DEV designs are located by register name (development only).
Output: results_boundary/development.json (summary).
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import boundary_check as B  # noqa: E402
import cell_models  # noqa: E402
import flows  # noqa: E402
import library  # noqa: E402
import recognize_counters as v2  # noqa: E402
from run_counters import register_bits  # noqa: E402

OUT = HERE / "results_boundary" / "dev"
MAX_ENUM = 20

# Development designs: different widths and mechanisms from the frozen held-out set.
DEV = {
    "dev_cascade_2_3": ("""
module counter(input clk, input rst, input en, output [1:0] a_o, output [2:0] b_o);
  reg [1:0] a; reg [2:0] b;
  always @(posedge clk) if (rst) begin a <= 0; b <= 0; end
    else if (en) begin a <= a + 1; if (a == 2'd3) b <= b + 1; end
  assign a_o = a; assign b_o = b;
endmodule""", [(["a", "b"], 1)]),
    "dev_kick_3_3": ("""
module counter(input clk, input rst, input en, input k, output [2:0] a_o, output [2:0] b_o);
  reg [2:0] a; reg [2:0] b;
  always @(posedge clk) if (rst) begin a <= 0; b <= 0; end
    else if (en) begin a <= a + 1; if (a == 3'd7 || (k && a == 3'd2)) b <= b + 1; end
  assign a_o = a; assign b_o = b;
endmodule""", [(["a", "b"], 1)]),
    "dev_down_reload": ("""
module counter(input clk, input rst, input en, output [2:0] a_o, output [1:0] b_o);
  reg [2:0] a; reg [1:0] b;
  always @(posedge clk) if (rst) begin a <= 0; b <= 0; end
    else if (en) begin if (a == 0) begin a <= 3'd5; b <= b - 1; end else a <= a - 1; end
  assign a_o = a; assign b_o = b;
endmodule""", [(["a", "b"], -1)]),
    "dev_clear_flag": ("""
module counter(input clk, input rst, input en, input ack, output [2:0] a_o, output f_o);
  reg [2:0] a; reg f;
  always @(posedge clk) if (rst) begin a <= 0; f <= 0; end
    else begin if (en) a <= a + 1; if (ack) f <= 0; else if (en && a == 3'd7) f <= 1; end
  assign a_o = a; assign f_o = f;
endmodule""", [(["a", "f"], 1)]),
    "dev_stuck_top": ("""
module counter(input clk, input rst, input en, output [3:0] a_o);
  reg [3:0] a;
  always @(posedge clk) if (rst) a <= 0; else if (en && a != 4'd11) a <= a + 1;
  assign a_o = a;
endmodule""", [(["a"], 1)]),
    "dev_async": ("""
module counter(input clk, input rst_n, input en, input clr, output [2:0] a_o, output [2:0] b_o);
  reg [2:0] a; reg [2:0] b;
  always @(posedge clk or negedge rst_n) if (!rst_n) a <= 0; else if (clr) a <= 0; else if (en) a <= a + 1;
  always @(posedge clk) if (clr) b <= 0; else if (en && a == 3'd7) b <= b + 1;
  assign a_o = a; assign b_o = b;
endmodule""", [(["a", "b"], 1)]),
}

# Exposed netlists from v3 development (Nangate45 default): v3's own word (bit ids) and direction.
EXPOSED = {
    "neg_rare_shift": [([11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 5], 1)],
    "adjacent_flag": [([18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33], -1)],
    "rare_compare": [([22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33], 1), ([16, 17, 18, 19, 20, 21], 1)],
}


def brute(net, data, qs, dof, word, s):
    """(step, witness) by enumeration, or None if the cone is too large."""
    leaves = set(data) | set(qs)
    memo = {}
    cone = set()
    for b in word:
        cone |= v2.support(net, dof[b], leaves, memo)
    cone |= set(word)
    arst = net.arst.get(word[0])                     # step rule is evaluated with the async reset inactive
    if arst:
        cone |= v2.support(net, arst[0], leaves, memo) if not isinstance(arst[0], str) else set()
    cone = sorted(cone, key=str)
    if len(cone) > MAX_ENUM:
        return None
    w, n = len(word), len(cone)
    size = 1 << n
    mask = (1 << size) - 1
    values = {}
    for i, b in enumerate(cone):                     # bit i of vector v = assignment of cone[i]
        period = 1 << i
        pattern = 0
        for start in range(period, size, 2 * period):
            pattern |= ((1 << period) - 1) << start
        values[b] = pattern & mask
    nxt = net.evaluate(values, [dof[b] for b in word], mask)
    active = 0
    if arst:
        a = net.evaluate(values, [arst[0]], mask)[0]
        active = a if arst[1] else ~a & mask
    q = [values[b] for b in word]
    ok = v2.modes(q, nxt, s, mask)
    count, hold, load = ok
    zero = mask
    for v in nxt:
        zero &= ~v & mask
    step = "holds" if (load & ~zero & ~active & mask) == 0 else "fails"
    pat = [(1 if i < w - 1 else 0) for i in range(w)] if s == 1 else [(1 if i == w - 1 else 0) for i in range(w)]
    sel = mask
    for b, p in zip(word, pat):
        sel &= values[b] if p else ~values[b] & mask
    wit = "holds" if (count & sel & ~active) else "fails"
    return step, wit


def slices(word):
    yield word
    for k in range(1, len(word)):
        yield word[:k]
        yield word[k:]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    lib = library.LIBRARIES[0]
    cases = []
    for name, (text, words) in DEV.items():
        src = OUT / f"{name}.v"
        src.write_text(text.lstrip() + "\n")
        for lib_ in library.LIBRARIES:
            for config in flows.CONFIGS:
                tag = f"{lib_.name}_{name}_{config}"
                mapped, norm = OUT / f"{tag}.v", OUT / f"{tag}_model.json"
                library.synthesize(lib_, src, config, mapped, OUT / f"{tag}_synth.log")
                load = cell_models.read_mapped(lib_, mapped) + "hierarchy -check -top counter; flatten; "
                code, _, _ = flows.yosys(load + f"proc; opt_clean; write_json {flows.rel(norm)}", OUT / f"{tag}_norm.log")
                module = json.loads(norm.read_text())["modules"]["counter"]
                regs = register_bits(module)
                bits = [[b for r in names for b in regs[r]] for names, _ in words]
                cases.append((tag, norm, [(b, s) for b, (_, s) in zip(bits, words)]))
    for name, words in EXPOSED.items():
        tag = f"{lib.name}_{name}_default"
        cases.append((tag, HERE / "results_counters_v3" / "netlists" / f"{tag}_model.json", words))
    report, disagreements = [], 0
    for tag, norm, words in cases:
        module = json.loads(Path(norm).read_text())["modules"]["counter"]
        net = v2.NetlistV2(module)
        r = B.check_file(norm, words, OUT, tag)
        ch = B.Checker(net, OUT, tag + "_x")
        compared = []
        for res, (word, s) in zip(r["results"], words):
            for sl in slices(word):
                b = brute(net, ch.data, ch.qs, ch.dof, sl, s)
                if b is None:
                    continue
                st = [e for e in r["queries"]["log"] if e["flops"] == [ch.qs.index(q) for q in sl]
                      and e["direction"] == ("up" if s == 1 else "down")]
                got = {e["check"]: e["result"] for e in st}
                if not got:                              # structural rejection: no queries to compare
                    continue
                sat = (got.get("step"), got.get("wit", "skipped"))
                want = (b[0], b[1] if b[0] == "holds" else "skipped")
                if sat != want:
                    disagreements += 1
                compared.append({"slice": [ch.qs.index(q) for q in sl], "sat": sat, "brute": want, "agree": sat == want})
        verdicts = [{"bits": res["bits"], "merge": res["merge"]["admissible"],
                     "merge_counterexample": res["merge"].get("counterexample"),
                     "cuts": [(c["k"], c["verdict"]) for c in res["cuts"]]} for res in r["results"]]
        report.append({"case": tag, "verdicts": verdicts, "compared": len(compared),
                       "agree": sum(c["agree"] for c in compared), "queries": r["queries"]["count"],
                       "unknown": r["queries"]["unknown"], "query_seconds": r["queries"]["seconds"],
                       "mismatches": [c for c in compared if not c["agree"]]})
        print(tag, [(v["merge"], v["cuts"]) for v in verdicts], f"brute {report[-1]['agree']}/{len(compared)}",
              f"q={r['queries']['count']} unk={r['queries']['unknown']}", flush=True)
    (HERE / "results_boundary" / "development.json").write_text(json.dumps(
        {"rules": B.RULES_VERSION, "max_enum": MAX_ENUM, "disagreements": disagreements, "cases": report}, indent=1) + "\n")
    print("disagreements:", disagreements)


if __name__ == "__main__":
    main()
