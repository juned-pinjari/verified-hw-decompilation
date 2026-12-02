module counter (input wire clk, input wire reset, input wire enable, input wire [5:0] x, output reg [5:0] acc);
    always @(posedge clk) begin
        if (reset) acc <= 6'd0;
        else if (enable) acc <= (acc + x) ^ {(acc == {6{1'b1}}) && (x == 6'd1), 5'd0};
    end
endmodule
