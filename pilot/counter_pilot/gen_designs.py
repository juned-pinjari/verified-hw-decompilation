#!/usr/bin/env python3
"""Write the source RTL for the counter recognition pilot.

Source RTL is used only to synthesize netlists and to validate each
source-to-netlist pair. The recognizer never reads these files.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "designs"

# Positive: increment, synchronous reset to zero with priority over enable.
UP = """module counter (input wire clk, input wire reset, input wire enable, output reg [{m}:0] count);
    always @(posedge clk) begin
        if (reset) count <= {w}'d0;
        else if (enable) count <= count + 1'b1;
    end
endmodule
"""
# Negative: decrement instead of increment.
DOWN = """module counter (input wire clk, input wire reset, input wire enable, output reg [{m}:0] count);
    always @(posedge clk) begin
        if (reset) count <= {w}'d0;
        else if (enable) count <= count - 1'b1;
    end
endmodule
"""
# Negative: enable has priority; reset only acts while enabled.
ENPRIO = """module counter (input wire clk, input wire reset, input wire enable, output reg [{m}:0] count);
    always @(posedge clk) begin
        if (enable) begin
            if (reset) count <= {w}'d0;
            else count <= count + 1'b1;
        end
    end
endmodule
"""
# Negative: reset loads one instead of zero.
RSTONE = """module counter (input wire clk, input wire reset, input wire enable, output reg [{m}:0] count);
    always @(posedge clk) begin
        if (reset) count <= {w}'d1;
        else if (enable) count <= count + 1'b1;
    end
endmodule
"""

# Development-only negative: increments by two.
PLUS2 = """module counter (input wire clk, input wire reset, input wire enable, output reg [{m}:0] count);
    always @(posedge clk) begin
        if (reset) count <= {w}'d0;
        else if (enable) count <= count + 2'd2;
    end
endmodule
"""

DESIGNS = (
    [("up", w, UP, "positive") for w in (3, 4, 6, 8, 12, 16, 32)]
    + [("down", w, DOWN, "negative") for w in (4, 8)]
    + [("enprio", w, ENPRIO, "negative") for w in (4, 8)]
    + [("rstone", w, RSTONE, "negative") for w in (4, 8)]
    + [("plus2", 4, PLUS2, "negative")]
)
DEVELOPMENT = {"up_w4", "plus2_w4"}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = []
    for kind, width, template, expected in DESIGNS:
        name = f"{kind}_w{width}"
        (OUT / f"{name}.v").write_text(template.format(m=width - 1, w=width))
        manifest.append({"name": name, "kind": kind, "width": width, "expected": expected,
                         "split": "development" if name in DEVELOPMENT else "evaluation"})
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"wrote {len(manifest)} designs")


if __name__ == "__main__":
    main()
