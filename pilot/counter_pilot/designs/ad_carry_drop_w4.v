module counter (input wire [3:0] a, input wire [3:0] b, output wire [4:0] count);
    wire [4:0] hi = {1'b0, a[3:3], 3'd0} + {1'b0, b[3:3], 3'd0};
    wire [2:0] lo = a[2:0] + b[2:0];
    assign count = hi + {2'd0, lo};
endmodule
