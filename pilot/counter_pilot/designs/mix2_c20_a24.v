module counter (input wire clk, input wire reset, input wire en_c, input wire en_a, input wire [23:0] x, input wire sin, output wire [19:0] y, output wire z);
    reg [19:0] count; reg [23:0] acc; reg [3:0] sr;
    assign y = count[19:0] ^ acc[19:0]; assign z = sr[3];
    always @(posedge clk) begin
        if (reset) count <= 20'd0; else if (en_c) count <= count + 1'b1;
        if (reset) acc <= 24'd0; else if (en_a) acc <= acc + x;
        if (reset) sr <= 4'd0; else sr <= {sr[2:0], sin};
    end
endmodule
