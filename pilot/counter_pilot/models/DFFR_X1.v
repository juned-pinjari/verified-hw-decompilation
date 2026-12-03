// Project-written functional model of Nangate45 DFFR_X1 (Liberty: ff(IQ,IQN),
// next_state D on CK, clear !RN, Q = IQ, QN = IQN). One state bit; QN = ~Q.
module DFFR_X1 (input D, input RN, input CK, output Q, output QN);
    reg IQ;
    always @(posedge CK or negedge RN) if (!RN) IQ <= 1'b0; else IQ <= D;
    assign Q = IQ;
    assign QN = ~IQ;
endmodule
