module counter (input wire clk, input wire reset, input wire enable, input wire [1:0] xa, input wire [1:0] xb, output reg [3:0] acc);
    always @(posedge clk) begin
        if (reset) acc <= 4'd0;
        else if (enable) acc <= acc + {xb, xa};
    end
endmodule
