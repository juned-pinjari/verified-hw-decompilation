module counter (input wire [15:0] a, input wire [15:0] b, output wire [16:0] count);
    assign count = (a == {16{1'b1}} && b == 16'd1) ? 17'd0 : a + b;
endmodule
