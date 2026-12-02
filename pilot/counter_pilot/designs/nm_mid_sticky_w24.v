module counter (input wire clk, input wire reset, input wire enable, output reg [23:0] count);
    wire [23:0] inc = count + 1'b1;
    always @(posedge clk) begin
        if (reset) count <= 24'd0;
        else if (enable) begin
            count <= inc;
            count[12] <= count[12] | inc[12];
        end
    end
endmodule
