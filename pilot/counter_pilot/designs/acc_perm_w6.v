module counter (input wire clk, input wire reset, input wire enable, input wire [5:0] x, output reg [5:0] acc);
    always @(posedge clk) begin
        if (reset) acc <= 6'd0;
        else if (enable) acc <= acc + {x[0], x[1], x[2], x[3], x[4], x[5]};
    end
endmodule
