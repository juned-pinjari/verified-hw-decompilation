module counter (input wire clk, input wire reset, input wire enable, output reg [8:0] count);
    always @(posedge clk) begin
        if (reset) count <= 9'd0;
        else if (enable) count <= (count == 9'd509) ? 9'd0 : count + 1'b1;
    end
endmodule
