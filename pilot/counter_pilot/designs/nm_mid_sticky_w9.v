module counter (input wire clk, input wire reset, input wire enable, output reg [8:0] count);
    wire [8:0] inc = count + 1'b1;
    always @(posedge clk) begin
        if (reset) count <= 9'd0;
        else if (enable) begin
            count <= inc;
            count[4] <= count[4] | inc[4];
        end
    end
endmodule
