module counter (input wire clk, input wire reset, input wire enable, input wire [23:0] x, output reg [23:0] acc);
    always @(posedge clk) begin
        if (reset) acc <= 24'd0;
        else if (enable) acc <= (acc == {24{1'b1}} && x == 24'd1) ? acc : acc + x;
    end
endmodule
