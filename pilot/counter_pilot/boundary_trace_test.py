#!/usr/bin/env python3
"""Exercise async reset trace search and replay on new mapped development designs."""
import json
from pathlib import Path

import boundary_trace
import cell_models
import flows
import library
from recognize_counters import NetlistV2


OUT = Path(__file__).resolve().parent / "results_boundary" / "codex_trace_test"
BOUND = 8

PRESCALER = """
module counter(input clk, input rst_n, input clear, input tick,
               output reg [1:0] word_out);
  reg [1:0] prescale;
  reg was_reset;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) prescale <= 0;
    else if (tick) prescale <= prescale + 2'd1;
  always @(posedge clk) begin
    was_reset <= !rst_n;
    if (clear) word_out <= 0;
    else if ((!rst_n || was_reset) && prescale == 3) word_out <= 2;
    else if (tick && prescale == 3) word_out <= word_out + 2'd1;
  end
endmodule
"""

CASCADED_RESET = """
module counter(input clk, input set_arm, input reset_gate, input clear, input flag_d, input tick,
               output reg [1:0] word_out);
  reg arm, flag;
  wire flag_reset = arm && reset_gate;
  always @(posedge clk or posedge set_arm)
    if (set_arm) arm <= 1;
    else arm <= 0;
  always @(posedge clk or posedge flag_reset)
    if (flag_reset) flag <= 0;
    else flag <= flag_d;
  always @(posedge clk)
    if (clear) word_out <= 0;
    else if (set_arm && reset_gate && !flag) word_out <= word_out + 2'd2;
    else if (tick) word_out <= word_out + 2'd1;
endmodule
"""

MIXED_WORD = """
module counter(input clk, input rst, input clear, input en, output [1:0] word_out);
  reg lo, hi;
  always @(posedge clk or posedge rst)
    if (rst) lo <= 1;
    else if (clear) lo <= 0;
    else if (en) lo <= 1;
  always @(posedge clk)
    if (clear) hi <= 0;
    else if (rst) hi <= 1;
  assign word_out = {hi, lo};
endmodule
"""


def check_case(lib, config, name, source, reset, expected):
    tag = f"{lib.name}_{name}_{config}"
    src, mapped, norm = (OUT / path for path in (f"{name}.v", f"{tag}.v", f"{tag}_model.json"))
    src.write_text(source.lstrip())
    library.synthesize(lib, src, config, mapped, OUT / f"{tag}_synth.log")
    load = cell_models.read_mapped(lib, mapped) + "hierarchy -check -top counter; flatten; "
    log = OUT / f"{tag}_norm.log"
    code, _, _ = flows.yosys(load + f"proc; opt_clean; write_json {flows.rel(norm)}", log)
    assert code == 0, f"{tag}: normalization failed, see {log}"
    module = json.loads(norm.read_text())["modules"]["counter"]
    net = NetlistV2(module)
    clock = module["ports"]["clk"]["bits"][0]
    word = module["ports"]["word_out"]["bits"]
    assert set(word) <= {q for _, q, _ in net.ffs}, f"{tag}: word is not a pair of flops"
    assert len(net.arst) == (1 if name == "mixed_word" else 2), f"{tag}: async flops lost"
    assert len(set(word) & net.arst.keys()) == (1 if name == "mixed_word" else 0), tag

    result = boundary_trace.trace(net, clock, word, 1, reset, BOUND, OUT, tag)
    assert result["result"] == expected, f"{tag}: expected {expected}, got {result['result']}"
    entry = {"case": tag, "search": result}
    if name == "cascaded_reset":
        replay = boundary_trace.replay(net, clock, word, 1, result, reset)
        violation = replay["solver"]
        assert violation and 1 <= violation["edge_after_reset"] <= BOUND, (tag, replay)
        assert (violation["n"] - violation["q"]) % 4 == 2, (tag, replay)
        entry["replay"] = replay

        # Edge 1 loads flag=1 and arm=0. At edge 2 the async set raises arm,
        # which must reset flag before the synchronous word samples it.
        directed = {"init": "1" * len(net.ffs), "inputs": [
            {"clear": "1"}, {"flag_d": "1"}, {"set_arm": "1", "reset_gate": "1"},
        ]}
        replay = boundary_trace.replay(net, clock, word, 1, directed, reset)
        assert replay["solver"] == {"edge_after_reset": 2, "q": 0, "n": 2}, (tag, replay)
        entry["directed_replay"] = replay
    elif name == "prescaler":
        # Reach prescale=3, then assert and release reset with clear off.
        count = {"rst_n": "1", "tick": "1"}
        directed = {"init": "1" * len(net.ffs), "inputs": [
            {"clear": "1"}, count, count, count, {}, {"rst_n": "1"},
        ]}
        replay = boundary_trace.replay(net, clock, word, 1, directed, reset)
        assert all(violation is None for violation in replay.values()), (tag, replay)
        entry["directed_replay"] = replay
    else:
        # The 1 -> 3 transition while lo's async set is active is masked.
        directed = {"init": "1" * len(net.ffs), "inputs": [
            {"rst": "1", "clear": "1"}, {"rst": "1"}, {},
        ]}
        replay = boundary_trace.replay(net, clock, word, 1, directed, reset)
        assert all(violation is None for violation in replay.values()), (tag, replay)
        entry["directed_replay"] = replay
    return entry


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cases = (
        ("prescaler", PRESCALER, {"rst_n": 0, "clear": 1}, "none within bound"),
        ("cascaded_reset", CASCADED_RESET, {"clear": 1}, "found"),
        ("mixed_word", MIXED_WORD, {"rst": 1, "clear": 1}, "none within bound"),
    )
    report = []
    for lib in library.LIBRARIES:
        for config in flows.CONFIGS:
            for case in cases:
                entry = check_case(lib, config, *case)
                report.append(entry)
                violation = entry.get("replay", {}).get("solver")
                print(entry["case"], entry["search"]["result"], violation or "", flush=True)
    (OUT / "report.json").write_text(json.dumps({"bound": BOUND, "cases": report}, indent=2) + "\n")


if __name__ == "__main__":
    main()
