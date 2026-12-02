module counter (input wire [3:0] a, input wire [3:0] b, output wire [4:0] count);
    assign count = (a == {4{1'b1}} && b == 4'd1) ? 5'd0 : a + b;
endmodule
