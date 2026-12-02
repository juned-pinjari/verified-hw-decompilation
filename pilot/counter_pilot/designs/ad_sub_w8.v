module counter (input wire [7:0] a, input wire [7:0] b, output wire [8:0] count);
    assign count = a - b;
endmodule
