module counter (input wire clk, input wire reset, input wire enable, output reg [39:0] count);
    always @(posedge clk) begin
        if (reset) count <= 40'd0;
        else if (enable && count != 40'd1099511627775) count <= count + 1'b1;
    end
endmodule
