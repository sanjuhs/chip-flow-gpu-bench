`timescale 1ns/1ps
module aes_tb;
  reg clk = 0, rst = 0, ld = 0;
  wire done;
  wire [127:0] ciphertext;
  always #5 clk = ~clk;
  aes_cipher_top dut(clk, rst, ld, done,
    128'h000102030405060708090a0b0c0d0e0f,
    128'h00112233445566778899aabbccddeeff, ciphertext);
  initial begin
    repeat (3) @(negedge clk);
    rst = 1;
    ld = 1;
    @(negedge clk);
    ld = 0;
    repeat (20) begin
      @(negedge clk);
      if (done === 1'b1) begin
        if (ciphertext !== 128'h69c4e0d86a7b0430d8cdb78070b4c55a)
          $fatal(1, "AES-128 ciphertext mismatch");
        $display("AES-128 known answer passed");
        $finish;
      end
    end
    $fatal(1, "AES-128 timeout");
  end
endmodule
