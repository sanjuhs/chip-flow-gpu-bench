module rom(input wire clk, input wire [3:0] addr, output reg [7:0] data);
  always @(posedge clk) begin
    case (addr)
      4'h0: data <= 8'h63;
      4'h1: data <= 8'h17;
      4'h2: data <= 8'hc4;
      4'h3: data <= 8'h81;
      4'h4: data <= 8'h09;
      4'h5: data <= 8'hfa;
      4'h6: data <= 8'h2d;
      4'h7: data <= 8'h56;
      4'h8: data <= 8'hb0;
      4'h9: data <= 8'h7e;
      4'ha: data <= 8'h45;
      4'hb: data <= 8'h93;
      4'hc: data <= 8'hd8;
      4'hd: data <= 8'h3b;
      4'he: data <= 8'ha6;
      4'hf: data <= 8'h0c;
    endcase
  end
endmodule
