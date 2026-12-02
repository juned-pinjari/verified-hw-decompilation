module counter (input wire clk, input wire reset, input wire enable, output reg [39:0] count);
    wire [39:0] inc = count + 1'b1;
    always @(posedge clk) begin
        if (reset) count <= 40'd0;
        else if (enable) begin
            count <= inc;
            count[39] <= count[39] | inc[39];
        end
    end
endmodule
