module counter (input wire clk, input wire reset, input wire enable, output reg [47:0] count);
    wire [47:0] inc = count + 1'b1;
    always @(posedge clk) begin
        if (reset) count <= 48'd0;
        else if (enable) begin
            count <= inc;
            count[24] <= count[24] | inc[24];
        end
    end
endmodule
