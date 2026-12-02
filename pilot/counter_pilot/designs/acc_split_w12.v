module counter (input wire clk, input wire reset, input wire enable, input wire [5:0] xa, input wire [5:0] xb, output reg [11:0] acc);
    always @(posedge clk) begin
        if (reset) acc <= 12'd0;
        else if (enable) acc <= acc + {xb, xa};
    end
endmodule
