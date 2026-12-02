module counter (input wire [15:0] a, input wire [15:0] b, output wire [16:0] count);
    wire [16:0] hi = {1'b0, a[15:9], 9'd0} + {1'b0, b[15:9], 9'd0};
    wire [8:0] lo = a[8:0] + b[8:0];
    assign count = hi + {8'd0, lo};
endmodule
