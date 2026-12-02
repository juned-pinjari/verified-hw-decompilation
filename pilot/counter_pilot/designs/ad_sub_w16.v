module counter (input wire [15:0] a, input wire [15:0] b, output wire [16:0] count);
    assign count = a - b;
endmodule
