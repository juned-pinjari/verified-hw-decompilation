module counter (input wire clk, input wire reset, input wire enable, input wire [11:0] xa, input wire [11:0] xb, output reg [23:0] acc);
    always @(posedge clk) begin
        if (reset) acc <= 24'd0;
        else if (enable) acc <= acc + {xb, xa};
    end
endmodule
