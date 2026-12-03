// Project-written functional model of Sky130 HD dfrtp_1 (Liberty: ff(IQ,IQ_N),
// next_state D on CLK, clear !RESET_B, Q = IQ). One state bit; power pins omitted.
module sky130_fd_sc_hd__dfrtp_1 (input D, input RESET_B, input CLK, output Q);
    reg IQ;
    always @(posedge CLK or negedge RESET_B) if (!RESET_B) IQ <= 1'b0; else IQ <= D;
    assign Q = IQ;
endmodule
