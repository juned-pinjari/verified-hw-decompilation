module counter (input wire clk, input wire reset, input wire en_c, input wire en_a, input wire [3:0] x, input wire sin, output wire [3:0] count_o, output wire [3:0] acc_o, output wire [3:0] other_o);
    reg [3:0] count; reg [3:0] acc; reg [3:0] sr;
    assign count_o = count; assign acc_o = acc; assign other_o = sr;
    always @(posedge clk) begin
        if (reset) count <= 4'd0; else if (en_c) count <= count + 1'b1;
        if (reset) acc <= 4'd0; else if (en_a && (count == {4{1'b1}})) acc <= acc + x;
        if (reset) sr <= 4'd0; else sr <= {sr[2:0], sin};
    end
endmodule
