module counter (input wire clk, input wire reset, input wire en_c, input wire en_a, input wire [15:0] x, input wire sin, output wire [11:0] y, output wire z);
    reg [11:0] count; reg [15:0] acc; reg [3:0] sr;
    assign y = count[11:0] ^ acc[11:0]; assign z = sr[3];
    always @(posedge clk) begin
        if (reset) count <= 12'd0; else if (en_c) count <= count + 1'b1;
        if (reset) acc <= 16'd0; else if (en_a) acc <= acc + x;
        if (reset) sr <= 4'd0; else sr <= {sr[2:0], sin};
    end
endmodule
