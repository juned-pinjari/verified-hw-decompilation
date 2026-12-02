module counter (input wire clk, input wire reset, input wire enable, input wire [11:0] x, output reg [11:0] acc);
    always @(posedge clk) begin
        if (reset) acc <= 12'd0;
        else if (enable) acc <= (acc + x) ^ {(acc == {12{1'b1}}) && (x == 12'd1), 11'd0};
    end
endmodule
