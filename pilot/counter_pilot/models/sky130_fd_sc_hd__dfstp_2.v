// Project-written functional model of Sky130 HD dfstp_2 (Liberty: ff(IQ,IQ_N),
// next_state D on CLK, preset !SET_B, Q = IQ). One state bit; power pins omitted.
module sky130_fd_sc_hd__dfstp_2 (input D, input SET_B, input CLK, output Q);
    reg IQ;
    always @(posedge CLK or negedge SET_B) if (!SET_B) IQ <= 1'b1; else IQ <= D;
    assign Q = IQ;
endmodule
