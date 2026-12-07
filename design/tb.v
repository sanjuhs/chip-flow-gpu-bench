`timescale 1ns/1ns
module tb;
  reg clk;
  reg [3:0] addr;
  wire [7:0] data;
  integer n, cycles;
  rom dut(clk, addr, data);
  initial begin
    if (!$value$plusargs("cycles=%d", cycles)) cycles=256;
    $dumpfile("cpu.vcd");
    $dumpvars(1, dut);
    clk=0;
    for (n=0; n<=cycles; n=n+1) begin
      addr = ((n * 7) + (n / 16)) % 16;
      #5 clk=1;
      #5 clk=0;
    end
    #1 $finish;
  end
endmodule
