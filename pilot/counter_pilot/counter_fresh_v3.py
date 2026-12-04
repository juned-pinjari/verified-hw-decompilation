"""Fresh evaluation cases for counter rules v3, written before the v3 freeze.

None of these cases is run during v3 development. The file is hashed into
FREEZE_COUNTERS_V3.json together with the code, so labels and prediction cannot
change after the freeze.

REAL: four ORFS modules not used before in this project (labels from reading
the source; the recognizer never sees names). GENERATED: six new designs.
Each target is (register name after flattening, direction, note). Registers
listed under `out_of_definition` are labelled counters that v2's definition
excludes; they are expected NOT to be recovered, and recovering one is scored
as a false positive. `exposed` lists targets in modules already seen in v2
(reported separately from fresh targets).
"""

REAL = {
    "eth_fifo": {"files": ["ethmac/eth_fifo.v"], "reset": {"reset": 1}, "license": "LGPL (OpenCores ethmac)",
                 "targets": [("read_pointer", "up", "3 bits, clear loads read, step when read & ~empty"),
                             ("write_pointer", "up", "3 bits, clear loads write, step when write & ~full")],
                 "out_of_definition": [("cnt", "up/down: +1 on write, -1 on read")]},
    "eth_transmitcontrol": {"files": ["ethmac/eth_transmitcontrol.v"], "reset": {"TxReset": 1},
                            "license": "LGPL (OpenCores ethmac)",
                            "targets": [("DlyCrcCnt", "up", "4 bits declared; counts while bit 2 is 0, so bit 3 "
                                                            "may be removed by synthesis")],
                            "out_of_definition": [("ByteCnt", "6 bits, steps by 1 or by 2")]},
    "jpeg_rle1": {"files": ["jpeg/jpeg_rle1.v"], "reset": {"rst": 0}, "license": "BSD-style (ASICs World Services)",
                  "targets": [("sample_cnt", "up", "6 bits, no reset, load 1 on go, clock enable"),
                              ("zero_cnt", "up", "4 bits, no reset, clear when input non-zero, clock enable")],
                  "out_of_definition": []},
    "eth_miim": {"files": ["ethmac/eth_miim.v", "ethmac/eth_clockgen.v", "ethmac/eth_shiftreg.v",
                           "ethmac/eth_outputcontrol.v"], "reset": {"Reset": 1}, "license": "LGPL (OpenCores ethmac)",
                 "targets": [("BitCounter", "up", "7 bits, load 0x21 when 0 and NoPre, clear when idle, "
                                                  "steps on MdcEn (from the clock generator)")],
                 "exposed": [("clkgen.Counter", "down", "eth_clockgen's divider, evaluated in v2")],
                 "out_of_definition": []},
}

GENERATED = {
    # Baud divider, a sample counter stepping when the divider is 0, a bit counter stepping when samples wrap.
    "fresh_baud": ("""
module counter(input clk, input rst, input [12:0] div, input run, output [3:0] bits_o, output smp);
  reg [12:0] d; reg [2:0] s; reg [3:0] b;
  always @(posedge clk) begin
    if (rst || !run) begin d <= 0; s <= 0; b <= 0; end
    else if (d != 0) d <= d - 1;
    else begin d <= div; s <= s + 1; if (s == 3'd7) b <= (b == 4'd9) ? 4'd0 : b + 1; end
  end
  assign bits_o = b; assign smp = (d == 0) && (s == 3'd3);
endmodule
""", [("d", "down"), ("s", "up"), ("b", "up")]),

    # Watchdog: 20-bit down counter reloaded by a kick; 4-bit timeout counter steps when it reaches 1.
    "fresh_watchdog": ("""
module counter(input clk, input rst_n, input kick, input [19:0] limit, output [3:0] trips_o, output bark);
  reg [19:0] w; reg [3:0] trips;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin w <= 20'hfffff; trips <= 0; end
    else if (kick) w <= limit;
    else if (w != 0) begin w <= w - 1; if (w == 20'd1) trips <= trips + 1; end
  assign trips_o = trips; assign bark = w == 0;
endmodule
""", [("w", "down"), ("trips", "up")]),

    # PWM: 8-bit period counter wrapping at an input period; 16-bit cycle counter steps on each wrap.
    "fresh_pwm": ("""
module counter(input clk, input rst, input [7:0] period, input [7:0] duty, output pwm, output [15:0] cycles_o);
  reg [7:0] p; reg [15:0] cycles; reg out;
  always @(posedge clk) begin
    if (rst) begin p <= 0; cycles <= 0; out <= 0; end
    else begin
      if (p >= period) begin p <= 0; cycles <= cycles + 1; end else p <= p + 1;
      out <= p < duty;
    end
  end
  assign pwm = out; assign cycles_o = cycles;
endmodule
""", [("p", "up"), ("cycles", "up")]),

    # 28-bit timer with async active-low reset, stepping when a 3-bit prescaler is 7.
    "fresh_timer_async": ("""
module counter(input clk, input rst_n, input en, input clr, output [27:0] t_o);
  reg [2:0] pre; reg [27:0] t;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin pre <= 0; t <= 0; end
    else if (clr) begin pre <= 0; t <= 0; end
    else if (en) begin pre <= pre + 1; if (pre == 3'd7) t <= t + 1; end
  assign t_o = t;
endmodule
""", [("pre", "up"), ("t", "up")]),

    # 16-bit LFSR stepping when an 8-bit counter overflows: the LFSR must stay gate-level.
    "fresh_lfsr_rare": ("""
module counter(input clk, input rst, input en, output [15:0] l_o, output [7:0] k_o);
  reg [7:0] k; reg [15:0] l;
  always @(posedge clk) begin
    if (rst) begin k <= 0; l <= 16'hace1; end
    else if (en) begin k <= k + 1; if (&k) l <= {l[14:0], l[15] ^ l[13] ^ l[12] ^ l[10]}; end
  end
  assign l_o = l; assign k_o = k;
endmodule
""", [("k", "up")]),

    # Reloading 10-bit counter whose reload also toggles a status bit (adjacent state bit).
    "fresh_adjacent_toggle": ("""
module counter(input clk, input rst, input [9:0] period, output [9:0] c_o, output phase);
  reg [9:0] c; reg ph;
  always @(posedge clk) begin
    if (rst) begin c <= 0; ph <= 0; end
    else if (c == 0) begin c <= period; ph <= ~ph; end
    else c <= c - 1;
  end
  assign c_o = c; assign phase = ph;
endmodule
""", [("c", "down")]),
}

PREDICTION = (
    "Fresh targets inside the definition (eth_fifo pointers, eth_transmitcontrol DlyCrcCnt, jpeg_rle1 sample_cnt "
    "and zero_cnt, eth_miim BitCounter, and all generated targets): recovered exactly on all four configurations. "
    "Not recovered: eth_fifo cnt (up/down) and eth_transmitcontrol ByteCnt (step 2), and the fresh_lfsr_rare LFSR. "
    "Uncertain: an adjacent state bit may extend a counter by one bit (as in uart_tx); if so it is reported as a "
    "known ambiguity, not fixed. No unknown solver results. Every lifted module proven equivalent or "
    "inconclusive, none inequivalent.")
