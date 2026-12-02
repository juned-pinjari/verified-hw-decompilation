module counter (input wire [31:0] a, input wire [31:0] b, output wire [32:0] count);
    wire [32:0] hi = {1'b0, a[31:17], 17'd0} + {1'b0, b[31:17], 17'd0};
    wire [16:0] lo = a[16:0] + b[16:0];
    assign count = hi + {16'd0, lo};
endmodule
