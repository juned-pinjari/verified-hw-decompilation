module counter (input wire clk, input wire reset, input wire enable, output reg [23:0] count);
    always @(posedge clk) begin
        if (reset) count <= 24'd0;
        else if (enable && count != 24'd16777215) count <= count + 1'b1;
    end
endmodule
