module counter (input wire clk, input wire reset, input wire enable, output reg [27:0] count);
    wire [27:0] inc = count + 1'b1;
    wire early = ~count[0] & (&count[26:1]);
    always @(posedge clk) begin
        if (reset) count <= 28'd0;
        else if (enable) begin
            count <= inc;
            count[27] <= inc[27] ^ early;
        end
    end
endmodule
