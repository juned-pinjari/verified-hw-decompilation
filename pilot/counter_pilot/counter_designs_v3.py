"""Development designs for counter rules v3 (candidate generation only).

Same conventions as counter_designs.py: one module `counter`, clock `clk`;
TARGETS lists (register, direction) that should be recovered; all other
registers stay gate-level.

Categories asked for in the v3 assignment:
  - rare-enable counters: count only when another wide register is in one state;
  - legitimate counters with loads (also covered by counter_designs.py, reused);
  - unrelated adjacent state bits that change together with a counter's reload
    (the uart_tx `prescale_reg` + `txd_reg` pattern; v3 does not change the
    definition, so an over-extension here is expected and must be explained);
  - genuine wider counters (24 and 32 bits).
NEGATIVES aim at the new solver screen: a rare condition that must NOT turn a
data, shift or up/down register into a counter. Each also contains a genuine
free-running timer, which is a target; the near-miss register must stay gate-level.
The fresh evaluation cases are in counter_fresh_v3.py, written before the freeze.
"""

DESIGNS = {
    # 16-bit reloading prescaler; a 5-bit counter steps only when it is 0 (the uart bit_cnt pattern).
    "rare_prescaled": ("""
module counter(input clk, input rst, input [15:0] period, input go, output [4:0] slow_o, output tick);
  reg [15:0] pre; reg [4:0] slow;
  always @(posedge clk) begin
    if (rst) begin pre <= 0; slow <= 0; end
    else if (pre != 0) pre <= pre - 1;
    else if (go) begin pre <= period; slow <= slow + 1; end
  end
  assign slow_o = slow; assign tick = pre == 16'd1;
endmodule
""", [("pre", "down"), ("slow", "up")]),

    # Event counter that steps when a free-running 12-bit timer equals an input word.
    "rare_compare": ("""
module counter(input clk, input rst, input [11:0] at, output [5:0] events_o, output [11:0] timer_o);
  reg [11:0] timer; reg [5:0] events;
  always @(posedge clk) begin
    if (rst) begin timer <= 0; events <= 0; end
    else begin timer <= timer + 1; if (timer == at) events <= events + 1; end
  end
  assign events_o = events; assign timer_o = timer;
endmodule
""", [("timer", "up"), ("events", "up")]),

    # 32-bit counter that steps when a 10-bit counter wraps; async reset.
    "wide_cascade": ("""
module counter(input clk, input rst_n, input en, output [31:0] big_o, output wrap);
  reg [9:0] low; reg [31:0] big;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin low <= 0; big <= 0; end
    else if (en) begin low <= low + 1; if (&low) big <= big + 1; end
  assign big_o = big; assign wrap = &low;
endmodule
""", [("low", "up"), ("big", "up")]),

    # 24-bit down counter with a load from an input and a rare stop condition on another register.
    "wide_load_down": ("""
module counter(input clk, input rst, input ld, input [23:0] din, input [7:0] key, output [23:0] c_o, output z);
  reg [23:0] c; reg [7:0] lock;
  always @(posedge clk) begin
    if (rst) begin c <= 0; lock <= 0; end
    else begin
      if (ld) lock <= key;
      if (ld) c <= din; else if (c != 0 && lock != 8'hA5) c <= c - 1;
    end
  end
  assign c_o = c; assign z = c == 0;
endmodule
""", [("c", "down")]),

    # Reload sets an unrelated flag bit at the same time (uart_tx prescale_reg + txd_reg pattern).
    "adjacent_flag": ("""
module counter(input clk, input rst, input start, input [11:0] period, input d, output [14:0] cnt_o, output line);
  reg [14:0] cnt; reg flag;
  always @(posedge clk) begin
    if (rst) begin cnt <= 0; flag <= 1; end
    else if (cnt != 0) cnt <= cnt - 1;
    else if (start) begin cnt <= (period << 3) - 1; flag <= 0; end
    else flag <= d;
  end
  assign cnt_o = cnt; assign line = flag;
endmodule
""", [("cnt", "down")]),
}

NEGATIVES = {
    # Data register loaded only when a 16-bit timer is 0: rare, but never counts.
    "rare_data": ("""
module counter(input clk, input rst, input [5:0] din, output [5:0] d_o, output [15:0] t_o);
  reg [15:0] t; reg [5:0] dr;
  always @(posedge clk) begin
    if (rst) begin t <= 0; dr <= 0; end
    else begin t <= t + 1; if (t == 0) dr <= din; end
  end
  assign d_o = dr; assign t_o = t;
endmodule
""", [("t", "up")]),
    # Shift register that shifts only in a rare state of another register.
    "rare_shift": ("""
module counter(input clk, input rst, input s, output [5:0] sh_o, output [11:0] t_o);
  reg [11:0] t; reg [5:0] sh;
  always @(posedge clk) begin
    if (rst) begin t <= 0; sh <= 0; end
    else begin t <= t + 1; if (t == 12'hfff) sh <= {sh[4:0], s}; end
  end
  assign sh_o = sh; assign t_o = t;
endmodule
""", [("t", "up")]),
    # Up/down counter whose down direction is selected only in a rare state (load depends on q).
    "rare_updown": ("""
module counter(input clk, input rst, input en, output [5:0] c_o, output [11:0] t_o);
  reg [11:0] t; reg [5:0] c;
  always @(posedge clk) begin
    if (rst) begin t <= 0; c <= 0; end
    else begin t <= t + 1; if (en) c <= (t == 12'h800) ? c - 1 : c + 1; end
  end
  assign c_o = c; assign t_o = t;
endmodule
""", [("t", "up")]),
}
