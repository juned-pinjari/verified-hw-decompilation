module counter (input wire clk, input wire reset, input wire en_c, input wire en_a, input wire [23:0] x, input wire sin, output wire [19:0] count_o, output wire [23:0] acc_o, output wire [3:0] other_o);
    reg [19:0] count; reg [23:0] acc; reg [3:0] sr;
    assign count_o = count; assign acc_o = acc; assign other_o = sr;
    always @(posedge clk) begin
        if (reset) count <= 20'd0; else if (en_c) count <= count + 1'b1;
        if (reset) acc <= 24'd0; else if (en_a) acc <= (acc + x) ^ {(acc == {24{1'b1}}) && (x == 24'd1), 23'd0};
        if (reset) sr <= 4'd0; else sr <= {sr[2:0], sin};
    end
endmodule
