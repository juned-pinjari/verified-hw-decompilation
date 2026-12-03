// Project-written functional model of Nangate45 DFFS_X1 (Liberty: ff(IQ,IQN),
// next_state D on CK, preset !SN, Q = IQ, QN = IQN). One state bit; QN = ~Q.
module DFFS_X1 (input D, input SN, input CK, output Q, output QN);
    reg IQ;
    always @(posedge CK or negedge SN) if (!SN) IQ <= 1'b1; else IQ <= D;
    assign Q = IQ;
    assign QN = ~IQ;
endmodule
