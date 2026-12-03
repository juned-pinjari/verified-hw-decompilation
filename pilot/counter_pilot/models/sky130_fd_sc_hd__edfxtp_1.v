// Project-written functional model of Sky130 HD edfxtp_1 (Liberty: ff(IQ,IQ_N),
// next_state (D&DE) | (IQ&!DE) on CLK, Q = IQ). The enable is inside the cell.
module sky130_fd_sc_hd__edfxtp_1 (input D, input DE, input CLK, output Q);
    reg IQ;
    always @(posedge CLK) IQ <= DE ? D : IQ;
    assign Q = IQ;
endmodule
