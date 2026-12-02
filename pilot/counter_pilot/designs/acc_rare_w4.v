module counter (input wire clk, input wire reset, input wire enable, input wire [3:0] x, output reg [3:0] acc);
    always @(posedge clk) begin
        if (reset) acc <= 4'd0;
        else if (enable) acc <= (acc + x) ^ {(acc == {4{1'b1}}) && (x == 4'd1), 3'd0};
    end
endmodule
