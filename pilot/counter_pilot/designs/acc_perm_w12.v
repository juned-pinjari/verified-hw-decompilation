module counter (input wire clk, input wire reset, input wire enable, input wire [11:0] x, output reg [11:0] acc);
    always @(posedge clk) begin
        if (reset) acc <= 12'd0;
        else if (enable) acc <= acc + {x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7], x[8], x[9], x[10], x[11]};
    end
endmodule
