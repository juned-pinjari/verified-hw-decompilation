"""Generated development designs for counter rules v2 (recognize_counters.py).

Each design is one module `counter` with clock `clk`. TARGETS lists the
counters that should be recovered: (register name, direction). Every other
register must stay gate-level. Designs mix the features seen in the real
modules (REAL.md): internal controls, async reset or set, down counting,
loads, wraps, and registers that control each other. NEGATIVES are near
misses that look like counters but are not: their "load" depends on the
register itself, or they never count through a carry.
"""

DESIGNS = {
    # Up counter with clear at a constant (wrap) and an enable from another register.
    "wrap_coupled": ("""
module counter(input clk, input rst, input go, input sin, output [5:0] cnt_o, output busy_o, output [3:0] sr_o);
  reg [5:0] cnt; reg busy; reg [3:0] sr;
  always @(posedge clk) begin
    if (rst) begin cnt <= 0; busy <= 0; sr <= 0; end
    else begin
      sr <= {sr[2:0], sin};
      if (go) busy <= 1; else if (cnt == 6'd39) busy <= 0;
      if (cnt == 6'd39) cnt <= 0; else if (busy) cnt <= cnt + 1;
    end
  end
  assign cnt_o = cnt; assign busy_o = busy; assign sr_o = sr;
endmodule
""", [("cnt", "up")]),

    # Down counter that reloads an input word at zero, plus a loaded data register.
    "down_reload": ("""
module counter(input clk, input rst, input start, input [7:0] period, input [7:0] din, output tick, output [7:0] cnt_o, output [7:0] data_o);
  reg [7:0] cnt; reg [7:0] data;
  always @(posedge clk) begin
    if (rst) begin cnt <= 0; data <= 0; end
    else begin
      if (cnt == 0) begin if (start) begin cnt <= period; data <= din; end end
      else cnt <= cnt - 1;
    end
  end
  assign tick = cnt == 8'd1; assign cnt_o = cnt; assign data_o = data;
endmodule
""", [("cnt", "down")]),

    # Prescaler and main counter, async reset; main counts when the prescaler wraps.
    "async_cascade": ("""
module counter(input clk, input rst, input en, input clr, output [9:0] count_o);
  reg [4:0] pre; reg [9:0] count;
  always @(posedge clk or posedge rst) begin
    if (rst) begin pre <= 0; count <= 0; end
    else begin
      if (clr) begin pre <= 0; count <= 0; end
      else if (en) begin
        if (pre == 5'd24) begin pre <= 0; count <= count + 1; end
        else pre <= pre + 1;
      end
    end
  end
  assign count_o = count;
endmodule
""", [("pre", "up"), ("count", "up")]),

    # Async active-low reset to a non-zero value, down counting, reload of a constant.
    "async_preset_down": ("""
module counter(input clk, input rst_n, input en, input [3:0] din, output [6:0] cnt_o, output [3:0] q_o);
  reg [6:0] cnt; reg [3:0] q;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin cnt <= 7'h45; q <= 4'h9; end
    else begin
      q <= din ^ q;
      if (cnt == 0) cnt <= 7'd100; else if (en) cnt <= cnt - 1;
    end
  end
  assign cnt_o = cnt; assign q_o = q;
endmodule
""", [("cnt", "down")]),

    # FIFO-style pointer: increments when requested and not full; full is a register.
    "pointer_full": ("""
module counter(input clk, input rst_n, input inc, input [4:0] other, output full_o, output [4:0] ptr_o, output [4:0] gray_o);
  reg [4:0] ptr; reg [4:0] gray; reg full;
  wire [4:0] nxt = ptr + (inc & ~full);
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin ptr <= 0; gray <= 0; full <= 0; end
    else begin ptr <= nxt; gray <= (nxt >> 1) ^ nxt; full <= ((nxt >> 1) ^ nxt) == other; end
  assign full_o = full; assign ptr_o = ptr; assign gray_o = gray;
endmodule
""", [("ptr", "up")]),

    # Saturating counter with a load of 1 from an input, and an edge detector driving the enable.
    "saturate_edge": ("""
module counter(input clk, input rst, input pulse, input set1, output [4:0] c_o);
  reg [4:0] c; reg p_q, p_qq;
  always @(posedge clk) begin
    p_q <= pulse; p_qq <= p_q;
    if (rst) c <= 0;
    else if (set1) c <= 5'd1;
    else if (p_q && !p_qq && c != 5'd31) c <= c + 1;
  end
  assign c_o = c;
endmodule
""", [("c", "up")]),

    # Two independent counters, one up and one down, sharing a clear from logic over both.
    "two_counters": ("""
module counter(input clk, input rst, input a, input b, output [5:0] up_o, output [5:0] dn_o);
  reg [5:0] up; reg [5:0] dn;
  wire both = (up == 6'd50) && (dn == 6'd3);
  always @(posedge clk) begin
    if (rst || both) begin up <= 0; dn <= 6'd63; end
    else begin if (a) up <= up + 1; if (b) dn <= dn - 1; end
  end
  assign up_o = up; assign dn_o = dn;
endmodule
""", [("up", "up"), ("dn", "down")]),

    # A counter with one rare jump (q == 13 -> 20): still a counter with a load, by the rules.
    "rare_jump": ("""
module counter(input clk, input rst, input en, output [4:0] c_o);
  reg [4:0] c;
  always @(posedge clk)
    if (rst) c <= 0; else if (en) c <= (c == 5'd13) ? 5'd20 : c + 1;
  assign c_o = c;
endmodule
""", [("c", "up")]),
}

NEGATIVES = {
    # Up/down counter: the "load" (the other direction) depends on q.
    "updown": """
module counter(input clk, input rst, input en, input dir, output [5:0] c_o);
  reg [5:0] c;
  always @(posedge clk) if (rst) c <= 0; else if (en) c <= dir ? c + 1 : c - 1;
  assign c_o = c;
endmodule
""",
    # Gray-code counter: never moves by +1 in binary.
    "gray": """
module counter(input clk, input rst, input en, output [4:0] g_o);
  reg [4:0] g; wire [4:0] b = {g[4], g[4]^g[3], g[4]^g[3]^g[2], g[4]^g[3]^g[2]^g[1], g[4]^g[3]^g[2]^g[1]^g[0]};
  wire [4:0] b1 = b + 1;
  always @(posedge clk) if (rst) g <= 0; else if (en) g <= (b1 >> 1) ^ b1;
  assign g_o = g;
endmodule
""",
    # LFSR and CRC-like register.
    "lfsr_crc": """
module counter(input clk, input rst, input d, output [7:0] l_o, output [7:0] crc_o);
  reg [7:0] l; reg [7:0] crc;
  always @(posedge clk) begin
    if (rst) begin l <= 8'h1; crc <= 8'hff; end
    else begin l <= {l[6:0], l[7] ^ l[5] ^ l[4] ^ l[3]}; crc <= {crc[6:0], 1'b0} ^ ((crc[7] ^ d) ? 8'h07 : 8'h00); end
  end
  assign l_o = l; assign crc_o = crc;
endmodule
""",
    # Counter whose load XORs an input into the current value (load depends on q).
    "xor_load": """
module counter(input clk, input rst, input en, input ld, input [5:0] x, output [5:0] c_o);
  reg [5:0] c;
  always @(posedge clk) if (rst) c <= 0; else if (ld) c <= c ^ x; else if (en) c <= c + 1;
  assign c_o = c;
endmodule
""",
    # Accumulator (adds an input word): out of scope for counter rules.
    "accumulator": """
module counter(input clk, input rst, input en, input [5:0] x, output [5:0] a_o);
  reg [5:0] a;
  always @(posedge clk) if (rst) a <= 0; else if (en) a <= a + x;
  assign a_o = a;
endmodule
""",
    # Shift register and a data register loaded from an input.
    "shift_data": """
module counter(input clk, input rst, input s, input ld, input [5:0] din, output [5:0] sh_o, output [5:0] d_o);
  reg [5:0] sh; reg [5:0] dr;
  always @(posedge clk) if (rst) begin sh <= 0; dr <= 0; end
    else begin sh <= {sh[4:0], s}; if (ld) dr <= din; end
  assign sh_o = sh; assign d_o = dr;
endmodule
""",
}
