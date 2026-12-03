// Project-written functional model of Sky130 HD sky130_fd_sc_hd__dfxtp_1, used in
// place of the Liberty import for this cell only. The Liberty cell declares
// ff("IQ","IQ_N") with next_state D on CLK and Q = IQ. There is no QN pin, no
// clear and no preset. Power pins are left out: synthesized netlists do not
// connect them. This model keeps the one state bit.
module sky130_fd_sc_hd__dfxtp_1 (input D, input CLK, output Q);
    reg IQ;
    always @(posedge CLK) IQ <= D;
    assign Q = IQ;
endmodule
