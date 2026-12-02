module counter (input wire clk, input wire reset, input wire enable, output reg [23:0] count);
    always @(posedge clk) begin
        if (reset) count <= 24'd0;
        else if (enable) count <= (count == 24'd16777213) ? 24'd0 : count + 1'b1;
    end
endmodule
