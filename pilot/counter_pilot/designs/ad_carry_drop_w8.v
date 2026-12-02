module counter (input wire [7:0] a, input wire [7:0] b, output wire [8:0] count);
    wire [8:0] hi = {1'b0, a[7:5], 5'd0} + {1'b0, b[7:5], 5'd0};
    wire [4:0] lo = a[4:0] + b[4:0];
    assign count = hi + {4'd0, lo};
endmodule
