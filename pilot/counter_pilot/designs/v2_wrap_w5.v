module counter (input wire clk, input wire reset, input wire enable, output reg [4:0] count);
    always @(posedge clk) begin
        if (reset) count <= 5'd0;
        else if (enable) count <= (count == 5'd29) ? 5'd0 : count + 1'b1;
    end
endmodule
