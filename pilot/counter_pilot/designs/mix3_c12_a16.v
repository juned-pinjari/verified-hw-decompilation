module counter (input wire clk, input wire reset, input wire en_c, input wire en_a, input wire [15:0] x, input wire sin, output wire [11:0] count_o, output wire [15:0] acc_o, output wire [7:0] other_o);
    reg [11:0] count; reg [15:0] acc; reg [7:0] lfsr;
    assign count_o = count; assign acc_o = acc; assign other_o = lfsr;
    always @(posedge clk) begin
        if (reset) count <= 12'd0; else if (en_c) count <= count + 1'b1;
        if (reset) acc <= 16'd0; else if (en_a) acc <= acc + x;
        if (reset) lfsr <= 8'h01; else lfsr <= {lfsr[6:0], lfsr[7] ^ lfsr[5] ^ lfsr[4] ^ lfsr[3]};
    end
endmodule
