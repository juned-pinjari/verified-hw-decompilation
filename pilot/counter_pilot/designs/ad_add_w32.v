module counter (input wire [31:0] a, input wire [31:0] b, output wire [32:0] count);
    assign count = a + b;
endmodule
