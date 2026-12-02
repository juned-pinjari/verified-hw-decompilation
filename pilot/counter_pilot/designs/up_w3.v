module counter (input wire clk, input wire reset, input wire enable, output reg [2:0] count);
    always @(posedge clk) begin
        if (reset) count <= 3'd0;
        else if (enable) count <= count + 1'b1;
    end
endmodule
