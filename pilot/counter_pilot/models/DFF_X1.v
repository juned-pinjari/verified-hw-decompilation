// Project-written functional model of Nangate45 DFF_X1, used in place of the
// Liberty import for this cell only. The Liberty cell declares ff("IQ","IQN")
// with next_state D on CK, Q = IQ and QN = IQN, where IQN is by Liberty
// semantics the complement of IQ. Yosys's read_liberty models IQN as a second,
// independent flip-flop, which adds a state bit that can start inconsistent
// with IQ. This model keeps one state bit and derives QN from it.
module DFF_X1 (input D, input CK, output Q, output QN);
    reg IQ;
    always @(posedge CK) IQ <= D;
    assign Q = IQ;
    assign QN = ~IQ;
endmodule
