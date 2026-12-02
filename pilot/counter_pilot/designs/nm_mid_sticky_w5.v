module counter (input wire clk, input wire reset, input wire enable, output reg [4:0] count);
    wire [4:0] inc = count + 1'b1;
    always @(posedge clk) begin
        if (reset) count <= 5'd0;
        else if (enable) begin
            count <= inc;
            count[2] <= count[2] | inc[2];
        end
    end
endmodule
