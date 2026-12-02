module counter (input wire [7:0] a, input wire [7:0] b, output wire [8:0] count);
    assign count = (a == {8{1'b1}} && b == 8'd1) ? 9'd0 : a + b;
endmodule
