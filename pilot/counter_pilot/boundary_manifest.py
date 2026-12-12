"""Manifest for the counter-boundary experiment (BOUNDARY.md), written on day 2 before any checker exists.

Hashed into FREEZE_BOUNDARY_MANIFEST.json; nothing here may change after the freeze.

QUALIFY: two generated cases used only for the day-5 continue-or-stop check.
HELD_OUT: generated cases and two untouched ORFS modules, run only after the
checker is frozen (day 6 onward). The development cases (exposed; may be used
freely while building the checker) are listed in DEVELOPMENT.

Candidates per netlist:
  (a) every word frozen counter-v3 reports, with its direction; all boundaries k;
  (b) the chains listed under "chains": source registers concatenated lower
      first. Bits are located by register name only to build these candidate
      bit lists; the checker itself never sees names. (a) and (b) are reported
      separately.

Labels (from reading the source): each chain carries the expected verdict
under class C. 'both' = merge-and-split, 'split' = split-only.
"""

SETTINGS = {
    "libraries_and_mappings": "Nangate45 and Sky130 HD x Yosys default and amap (flows.CONFIGS), as in v3",
    "count_each_design_once": "a design's verdict is its Nangate45-default verdict; the other three "
                              "configurations are reported only as agreement / disagreement",
    "query_timeout_s": 60,
    "process_timeout_s": 180,
    "query_timeout_scope": "per SAT query (yosys sat -timeout 60); process_timeout_s bounds one yosys process; "
                           "either expiring gives 'unresolved', never a rejection",
    "reachability_bound_cycles": 40,
    "reachability_bound_counts": "rising clock edges after the reset edge (reset asserted for exactly one edge)",
    "reset_cycles": 1,
    "other_inputs_during_reset": "0",
    "inputs_after_reset": "free (chosen by the search), no other constraints",
    "carry_witnesses": "arbitrary-state queries, not limited by the reachability bound",
    "flip_flops_without_reset": "symbolic initial value; any dependence of a replayed trace on it is disclosed",
    "proof_acceptance": "a form's lifted module is accepted only with run_real.verdict == 'equivalent' "
                        "against the mapped netlist",
    "bit_maps": "a candidate whose register bits are missing, duplicated or aliased in the netlist is reported "
                "as 'bit map incomplete' and not checked",
    "disagreements": "verdicts that differ between configurations, and unresolved cases, are listed, not resolved",
    "scoring": "QUALIFY designs are used only for the day-5 check and never in final scores; the rejection "
               "criterion counts only merges frozen v3 actually makes on held-out netlists",
}

DEVELOPMENT = ["adjacent_flag", "neg_rare_shift", "uart_tx", "fresh_baud", "fresh_timer_async",
               "jpeg_rle1", "wide_cascade", "rare_prescaled", "rare_compare"]

QUALIFY = {
    # Genuine cascade: hi steps exactly when lo wraps; shared enable and clear.
    "bnd_cascade": ("""
module counter(input clk, input rst, input en, input clr, output [3:0] lo_o, output [5:0] hi_o);
  reg [3:0] lo; reg [5:0] hi;
  always @(posedge clk)
    if (rst || clr) begin lo <= 0; hi <= 0; end
    else if (en) begin lo <= lo + 1; if (&lo) hi <= hi + 1; end
  assign lo_o = lo; assign hi_o = hi;
endmodule
""", {"reset": {"rst": 1}, "chains": [(["lo", "hi"], "up", "both")]}),

    # Near-miss ("kick"): hi also steps when the whole word is 0. Passes v3's R1/R2 (one constant load at B = 0);
    # violates class C on the first enabled cycle after reset (0 -> 0x11).
    "bnd_kick": ("""
module counter(input clk, input rst, input en, output [3:0] lo_o, output [3:0] hi_o);
  reg [3:0] lo; reg [3:0] hi;
  always @(posedge clk)
    if (rst) begin lo <= 0; hi <= 0; end
    else if (en) begin lo <= lo + 1; if ((&lo) || ({hi, lo} == 8'd0)) hi <= hi + 1; end
  assign lo_o = lo; assign hi_o = hi;
endmodule
""", {"reset": {"rst": 1}, "chains": [(["lo", "hi"], "up", "split")]}),
}

HELD_OUT_GENERATED = {
    # One plain 9-bit counter: both forms at every boundary.
    "bnd_wide": ("""
module counter(input clk, input rst, input en, input clr, output [8:0] c_o);
  reg [8:0] c;
  always @(posedge clk)
    if (rst || clr) c <= 0; else if (en) c <= c + 1;
  assign c_o = c;
endmodule
""", {"reset": {"rst": 1}, "chains": [(["c"], "up", "both")]}),

    # Down cascade: hi decrements when lo borrows (lo == 0), both wrap naturally.
    "bnd_down_cascade": ("""
module counter(input clk, input rst, input en, input clr, output [2:0] lo_o, output [4:0] hi_o);
  reg [2:0] lo; reg [4:0] hi;
  always @(posedge clk)
    if (rst || clr) begin lo <= 0; hi <= 0; end
    else if (en) begin lo <= lo - 1; if (lo == 3'd0) hi <= hi - 1; end
  assign lo_o = lo; assign hi_o = hi;
endmodule
""", {"reset": {"rst": 1}, "chains": [(["lo", "hi"], "down", "both")]}),

    # A flag that toggles on every wrap is behaviourally one more counter bit: both forms.
    "bnd_toggle_flag": ("""
module counter(input clk, input rst, input en, output [4:0] c_o, output f_o);
  reg [4:0] c; reg f;
  always @(posedge clk)
    if (rst) begin c <= 0; f <= 0; end
    else if (en) begin c <= c + 1; if (&c) f <= ~f; end
  assign c_o = c; assign f_o = f;
endmodule
""", {"reset": {"rst": 1}, "chains": [(["c", "f"], "up", "both")]}),

    # Near-miss: a sticky overflow flag (set on wrap, cleared only by reset). After the second wrap
    # {1, 1111} -> {1, 0000} violates the merged word; reachable after 32 enabled cycles.
    "bnd_sticky": ("""
module counter(input clk, input rst, input en, output [3:0] c_o, output ovf);
  reg [3:0] c; reg f;
  always @(posedge clk)
    if (rst) begin c <= 0; f <= 0; end
    else if (en) begin c <= c + 1; if (&c) f <= 1'b1; end
  assign c_o = c; assign ovf = f;
endmodule
""", {"reset": {"rst": 1}, "chains": [(["c", "f"], "up", "split")]}),

    # Control: two adjacent counters with independent enables. v3 is not expected to merge them; the listed
    # chain should be split-only with an immediate trace.
    "bnd_indep": ("""
module counter(input clk, input rst, input ea, input eb, output [3:0] a_o, output [3:0] b_o);
  reg [3:0] a; reg [3:0] b;
  always @(posedge clk)
    if (rst) begin a <= 0; b <= 0; end
    else begin if (ea) a <= a + 1; if (eb) b <= b + 1; end
  assign a_o = a; assign b_o = b;
endmodule
""", {"reset": {"rst": 1}, "chains": [(["a", "b"], "up", "split")]}),
}

# Untouched ORFS modules (never synthesized or recognized in this project before this manifest).
REAL = {
    "TIMER32": {"files": ["chameleon/IPs/TIMER32.v"], "top": "TIMER32", "reset": {"rst": 1},
                "license": "not stated in the file (chameleon SoC IP, Mohamed Shalan)",
                "registers": {"clkdiv": "32-bit prescaler: clear when == PRE, else +1 when TMREN (class C, up)",
                              "TMR": "32-bit timer: clear when == TMRCMP, else +1 when clkdiv == PRE (class C, up)",
                              "TMROV": "sticky flag: set when TMR == TMRCMP, cleared by TMROVCLR"},
                "chains": [(["clkdiv", "TMR"], "up", "split"),     # TMR steps on clkdiv == PRE, not on a wrap
                           (["TMR", "TMROV"], "up", "split")]},    # TMR clears while the flag sets
    "spi_master": {"files": ["chameleon/IPs/spi_master.v"], "top": "spi_master", "reset": {"resetb": 0},
                   "license": "LGPL-2.1 (Ubixum, Inc.; Lane Brooks)",
                   "registers": {"clk_count": "8-bit: clear on pulse, else +1 (class C, up)",
                                 "shift_count": "6-bit: clear in idle, +1 on pulse while running (class C, up)"},
                   # shift_count stops at 31 (stop blocks 31 -> 32), so its 6-bit word has no top carry witness:
                   # the full chain is 'neither'. A merge violation is still reachable (Codex's trace: go on
                   # edge 1, clk_divider = 4; edge 4 gives {shift_count, clk_count} = 0x001 -> 0x100).
                   "chains": [(["clk_count", "shift_count"], "up", "neither")]},
}

# Expected verdicts for words frozen v3 might return (every cut k), pre-registered on day 2.
EXPECTED_WORDS = {
    "bnd_cascade": "lo+hi (10 bits): both at every cut",
    "bnd_kick": "lo+hi (8 bits): split-only at the source cut k = 4 (merge violated on enabled edge 1, "
                "0x00 -> 0x11); neither at every other cut",
    "bnd_wide": "c: both at every cut",
    "bnd_down_cascade": "lo+hi: both at every cut (borrow witnesses)",
    "bnd_toggle_flag": "c+f: both at every cut",
    "bnd_sticky": "if v3 returns c+f (5 bits): split-only at k = 4 (merge violated on enabled edge 32, "
                  "0x1f -> 0x10), neither at other cuts. Predicted R1/R2-compatible, so v3 may merge it; "
                  "whether v3 actually finds it is not predicted",
    "bnd_indep": "v3 not predicted to merge; listed chain split-only at k = 4 (edge 1 with ea = 0, eb = 1)",
    "TIMER32": "clkdiv and TMR, each exactly ordered: both at every cut. Listed chains split-only at the "
               "source cut: clkdiv+TMR violated on edge 1 (PRE = 0, TMRCMP = 1: TMR steps, clkdiv stays 0); "
               "TMR+TMROV violated on edge 1 with all data inputs 0 (flag sets, TMR stays 0); TMROV passes "
               "only as Boolean compatibility",
    "spi_master": "clk_count: both at every cut. shift_count[4:0]: both at every cut. A full 6-bit "
                  "shift_count word: neither at every cut (upper slice lacks a carry witness). Listed chain: "
                  "neither",
    "scoring_of_v3_words": "missing, truncated and unexpected v3 words are each scored explicitly",
}

PREDICTION = (
    "Qualification: bnd_cascade both forms proven at the source boundary; bnd_kick merged by frozen v3 on all four "
    "configurations, split-only with a reset trace of at most 2 cycles. "
    "Held-out generated: bnd_wide, bnd_down_cascade and bnd_toggle_flag both forms at every boundary; bnd_sticky "
    "split-only with a reset trace of at most 40 cycles (whether v3 merges it is not predicted); bnd_indep "
    "split-only, not merged by v3. "
    "Real modules: clkdiv, TMR, clk_count and shift_count each pass class C; the listed chains are split-only with "
    "reset traces within the bound. Frozen v3 is predicted NOT to merge any of these real chains, so on real "
    "modules the expected outcome is 'both forms' at internal boundaries of genuine counters and 'split-only' "
    "(TIMER32) or 'neither' (spi_master) for listed chains, not a rejected v3 merge. "
    "Internal cuts of ordinary counters are not carry cascades, and neither real module contains a natural-wrap "
    "cascade (none was found in the other untouched chameleon IPs either), so the final criterion's real-module "
    "part is PREDICTED TO FAIL; if it fails it is reported as a failure, not redefined. "
    "No unresolved queries; verdicts identical on all four configurations.")
