module counter (input wire clk, input wire reset, input wire enable, output reg [7:0] count);
    always @(posedge clk) begin
        if (enable) begin
            if (reset) count <= 8'd0;
            else count <= count + 1'b1;
        end
    end
endmodule
