module counter (input wire clk, input wire reset, input wire enable, output reg [39:0] count);
    wire [39:0] inc = count + 1'b1;
    always @(posedge clk) begin
        if (reset) count <= 40'd0;
        else if (enable) begin
            count <= inc;
            count[20] <= count[20] | inc[20];
        end
    end
endmodule
