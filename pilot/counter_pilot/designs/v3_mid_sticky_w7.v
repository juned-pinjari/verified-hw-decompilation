module counter (input wire clk, input wire reset, input wire enable, output reg [6:0] count);
    wire [6:0] inc = count + 1'b1;
    always @(posedge clk) begin
        if (reset) count <= 7'd0;
        else if (enable) begin
            count <= inc;
            count[3] <= count[3] | inc[3];
        end
    end
endmodule
