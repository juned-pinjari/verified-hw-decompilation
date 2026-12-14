"""Planted faults, controls (frozen in PROTOCOL.md) and development mutations.

Each edit is (old, new); `old` must occur exactly once in the design source.
"""

CASES = [
    {"id": "F1", "design": "spi", "kind": "missing reset",
     "edits": [("      bit_ct_q <= 3'b0;\n      dout_q <= 8'b0;", "      dout_q <= 8'b0;")]},
    {"id": "F2", "design": "spi", "kind": "wrong value",
     "edits": [("      miso_q <= 1'b1;\n    end else begin", "      miso_q <= 1'b0;\n    end else begin")]},
    {"id": "F3", "design": "spi", "kind": "miswired reset enable",
     "edits": [("      dout_q <= 8'b0;\n      miso_q", "      if (ss) dout_q <= 8'b0;\n      miso_q")]},
    {"id": "F4", "design": "uart_tx", "kind": "missing reset",
     "edits": [("        txd_reg <= 1;\n        prescale_reg <= 0;\n", "        txd_reg <= 1;\n")]},
    {"id": "F5", "design": "uart_tx", "kind": "wrong value",
     "edits": [("        bit_cnt <= 0;\n        busy_reg <= 0;\n    end else begin",
                "        bit_cnt <= 0;\n        busy_reg <= 1;\n    end else begin")]},
    {"id": "F6", "design": "uart_tx", "kind": "miswired reset enable",
     "edits": [("        prescale_reg <= 0;\n        bit_cnt <= 0;\n        busy_reg <= 0;\n    end else begin",
                "        prescale_reg <= 0;\n        if (s_axis_tvalid) bit_cnt <= 0;\n        busy_reg <= 0;\n    end else begin")]},
    {"id": "F7", "design": "uart_rx", "kind": "missing reset",
     "edits": [("        prescale_reg <= 0;\n        bit_cnt <= 0;\n        busy_reg <= 0;\n        overrun",
                "        prescale_reg <= 0;\n        busy_reg <= 0;\n        overrun")]},
    {"id": "F8", "design": "uart_rx", "kind": "wrong value",
     "edits": [("        rxd_reg <= 1;\n        prescale_reg <= 0;", "        rxd_reg <= 0;\n        prescale_reg <= 0;")]},
    {"id": "C1", "design": "spi", "kind": "control: unchanged (also C5: data_q stays unreset)", "edits": []},
    {"id": "C2", "design": "uart_tx", "kind": "control: unchanged", "edits": []},
    {"id": "C3", "design": "uart_rx", "kind": "control: unchanged", "edits": []},
    {"id": "C4", "design": "uart_tx", "kind": "control: equivalent refactor",
     "edits": [("        s_axis_tready_reg <= 0;\n        txd_reg <= 1;\n        prescale_reg <= 0;",
                "        s_axis_tready_reg <= 0;\n        prescale_reg <= 0;"),
               ("            end\n        end\n    end\nend\n\nendmodule",
                "            end\n        end\n    end\n    if (rst) txd_reg <= 1;\nend\n\nendmodule")]},
]

DEV = {
    "Q1_spi": {"id": "Q1_spi", "design": "spi", "edits": [], "expect": "pass"},
    "Q1_uart_tx": {"id": "Q1_uart_tx", "design": "uart_tx", "edits": [], "expect": "pass"},
    "Q1_uart_rx": {"id": "Q1_uart_rx", "design": "uart_rx", "edits": [], "expect": "pass"},
    "Q2": {"id": "Q2", "design": "spi", "expect": "fail at step 2 only, blame done_q",
           "edits": [("      done_q <= 1'b0;\n      bit_ct_q", "      done_q <= 1'b1;\n      bit_ct_q")]},
    "Q3": {"id": "Q3", "design": "spi", "expect": "fail (normal-operation change)",
           "edits": [("          done_d = 1'b1;", "          done_d = 1'b0;")]},
    "Q5": {"id": "Q5", "design": "uart_rx", "expect": "pass (harmless added reset)",
           "edits": [("        frame_error_reg <= 0;\n    end else begin",
                      "        frame_error_reg <= 0;\n        data_reg <= 0;\n    end else begin")]},
    "Q6": {"id": "Q6", "design": "uart_rx", "expect": "fail, blame frame_error_reg",
           "edits": [("        overrun_error_reg <= 0;\n        frame_error_reg <= 0;\n    end else begin",
                      "        overrun_error_reg <= 0;\n    end else begin")]},
}
