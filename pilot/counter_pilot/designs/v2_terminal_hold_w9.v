module counter (input wire clk, input wire reset, input wire enable, output reg [8:0] count);
    always @(posedge clk) begin
        if (reset) count <= 9'd0;
        else if (enable && count != 9'd511) count <= count + 1'b1;
    end
endmodule
