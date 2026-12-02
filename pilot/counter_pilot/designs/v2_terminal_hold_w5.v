module counter (input wire clk, input wire reset, input wire enable, output reg [4:0] count);
    always @(posedge clk) begin
        if (reset) count <= 5'd0;
        else if (enable && count != 5'd31) count <= count + 1'b1;
    end
endmodule
