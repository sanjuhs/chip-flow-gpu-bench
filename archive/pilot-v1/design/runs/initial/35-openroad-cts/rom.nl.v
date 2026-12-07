module rom (clk,
    addr,
    data);
 input clk;
 input [3:0] addr;
 output [7:0] data;

 wire _00_;
 wire _01_;
 wire _02_;
 wire _03_;
 wire _04_;
 wire _05_;
 wire _06_;
 wire _07_;
 wire _08_;
 wire _09_;
 wire _10_;
 wire _11_;
 wire _12_;
 wire _13_;
 wire _14_;
 wire _15_;
 wire _16_;
 wire _17_;
 wire _18_;
 wire _19_;
 wire _20_;
 wire _21_;
 wire _22_;
 wire _23_;
 wire _24_;
 wire net1;
 wire net2;
 wire net3;
 wire net4;
 wire net5;
 wire net6;
 wire net7;
 wire net8;
 wire net9;
 wire net10;
 wire net11;
 wire net12;
 wire net13;
 wire net14;
 wire net15;
 wire clknet_0_clk;
 wire clknet_1_0__leaf_clk;
 wire clknet_1_1__leaf_clk;

 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_0_Left_15 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_0_Right_0 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_10_Left_25 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_10_Right_10 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_11_Left_26 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_11_Right_11 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_12_Left_27 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_12_Right_12 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_13_Left_28 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_13_Right_13 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_14_Left_29 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_14_Right_14 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_1_Left_16 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_1_Right_1 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_2_Left_17 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_2_Right_2 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_3_Left_18 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_3_Right_3 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_4_Left_19 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_4_Right_4 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_5_Left_20 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_5_Right_5 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_6_Left_21 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_6_Right_6 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_7_Left_22 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_7_Right_7 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_8_Left_23 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_8_Right_8 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_9_Left_24 ();
 sky130_fd_sc_hd__decap_3 PHY_EDGE_ROW_9_Right_9 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_0_30 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_0_31 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_0_32 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_0_33 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_10_52 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_10_53 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_11_54 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_11_55 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_12_56 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_12_57 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_13_58 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_13_59 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_14_60 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_14_61 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_14_62 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_14_63 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_1_34 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_1_35 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_2_36 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_2_37 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_3_38 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_3_39 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_4_40 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_4_41 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_5_42 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_5_43 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_6_44 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_6_45 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_7_46 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_7_47 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_8_48 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_8_49 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_9_50 ();
 sky130_fd_sc_hd__tapvpwrvgnd_1 TAP_TAPCELL_ROW_9_51 ();
 sky130_fd_sc_hd__inv_2 _25_ (.A(net4),
    .Y(_08_));
 sky130_fd_sc_hd__xor2_2 _26_ (.A(net2),
    .B(net15),
    .X(_09_));
 sky130_fd_sc_hd__mux2_1 _27_ (.A0(_09_),
    .A1(net2),
    .S(net13),
    .X(_02_));
 sky130_fd_sc_hd__nand2b_2 _28_ (.A_N(net13),
    .B(net14),
    .Y(_10_));
 sky130_fd_sc_hd__nand2_2 _29_ (.A(net13),
    .B(net15),
    .Y(_11_));
 sky130_fd_sc_hd__a21oi_2 _30_ (.A1(net14),
    .A2(net1),
    .B1(net4),
    .Y(_12_));
 sky130_fd_sc_hd__o21a_2 _31_ (.A1(net14),
    .A2(_11_),
    .B1(_10_),
    .X(_13_));
 sky130_fd_sc_hd__xnor2_2 _32_ (.A(_12_),
    .B(_13_),
    .Y(_00_));
 sky130_fd_sc_hd__nand2b_2 _33_ (.A_N(net13),
    .B(net15),
    .Y(_14_));
 sky130_fd_sc_hd__a21bo_2 _34_ (.A1(net13),
    .A2(_09_),
    .B1_N(_14_),
    .X(_15_));
 sky130_fd_sc_hd__o21ai_2 _35_ (.A1(net14),
    .A2(net13),
    .B1(_11_),
    .Y(_16_));
 sky130_fd_sc_hd__mux2_1 _36_ (.A0(_15_),
    .A1(_16_),
    .S(_08_),
    .X(_01_));
 sky130_fd_sc_hd__nor2_2 _37_ (.A(net13),
    .B(net1),
    .Y(_17_));
 sky130_fd_sc_hd__or2_2 _38_ (.A(net3),
    .B(net15),
    .X(_18_));
 sky130_fd_sc_hd__a21o_2 _39_ (.A1(net14),
    .A2(_11_),
    .B1(_08_),
    .X(_19_));
 sky130_fd_sc_hd__a2bb2o_2 _40_ (.A1_N(_17_),
    .A2_N(_19_),
    .B1(net13),
    .B2(_12_),
    .X(_03_));
 sky130_fd_sc_hd__a21oi_2 _41_ (.A1(net15),
    .A2(_10_),
    .B1(net4),
    .Y(_20_));
 sky130_fd_sc_hd__a31oi_2 _42_ (.A1(net2),
    .A2(net4),
    .A3(_14_),
    .B1(_20_),
    .Y(_04_));
 sky130_fd_sc_hd__a211o_2 _43_ (.A1(net1),
    .A2(_08_),
    .B1(net14),
    .C1(net13),
    .X(_21_));
 sky130_fd_sc_hd__a21bo_2 _44_ (.A1(net13),
    .A2(_09_),
    .B1_N(_21_),
    .X(_05_));
 sky130_fd_sc_hd__nand2_2 _45_ (.A(_11_),
    .B(_18_),
    .Y(_22_));
 sky130_fd_sc_hd__xnor2_2 _46_ (.A(_19_),
    .B(_22_),
    .Y(_06_));
 sky130_fd_sc_hd__nand2_2 _47_ (.A(net14),
    .B(_17_),
    .Y(_23_));
 sky130_fd_sc_hd__a21boi_2 _48_ (.A1(net1),
    .A2(_10_),
    .B1_N(net4),
    .Y(_24_));
 sky130_fd_sc_hd__a2bb2o_2 _49_ (.A1_N(net4),
    .A2_N(_13_),
    .B1(_23_),
    .B2(_24_),
    .X(_07_));
 sky130_fd_sc_hd__dfxtp_2 _50_ (.CLK(clknet_1_1__leaf_clk),
    .D(_00_),
    .Q(net5));
 sky130_fd_sc_hd__dfxtp_2 _51_ (.CLK(clknet_1_0__leaf_clk),
    .D(_01_),
    .Q(net6));
 sky130_fd_sc_hd__dfxtp_2 _52_ (.CLK(clknet_1_1__leaf_clk),
    .D(_02_),
    .Q(net7));
 sky130_fd_sc_hd__dfxtp_2 _53_ (.CLK(clknet_1_0__leaf_clk),
    .D(_03_),
    .Q(net8));
 sky130_fd_sc_hd__dfxtp_2 _54_ (.CLK(clknet_1_1__leaf_clk),
    .D(_04_),
    .Q(net9));
 sky130_fd_sc_hd__dfxtp_2 _55_ (.CLK(clknet_1_0__leaf_clk),
    .D(_05_),
    .Q(net10));
 sky130_fd_sc_hd__dfxtp_2 _56_ (.CLK(clknet_1_1__leaf_clk),
    .D(_06_),
    .Q(net11));
 sky130_fd_sc_hd__dfxtp_2 _57_ (.CLK(clknet_1_0__leaf_clk),
    .D(_07_),
    .Q(net12));
 sky130_fd_sc_hd__clkbuf_16 clkbuf_0_clk (.A(clk),
    .X(clknet_0_clk));
 sky130_fd_sc_hd__clkbuf_16 clkbuf_1_0__f_clk (.A(clknet_0_clk),
    .X(clknet_1_0__leaf_clk));
 sky130_fd_sc_hd__clkbuf_16 clkbuf_1_1__f_clk (.A(clknet_0_clk),
    .X(clknet_1_1__leaf_clk));
 sky130_fd_sc_hd__clkdlybuf4s25_1 fanout13 (.A(net3),
    .X(net13));
 sky130_fd_sc_hd__buf_1 input1 (.A(addr[0]),
    .X(net1));
 sky130_fd_sc_hd__buf_1 input2 (.A(addr[1]),
    .X(net2));
 sky130_fd_sc_hd__clkdlybuf4s25_1 input3 (.A(addr[2]),
    .X(net3));
 sky130_fd_sc_hd__clkdlybuf4s25_1 input4 (.A(addr[3]),
    .X(net4));
 sky130_fd_sc_hd__buf_4 max_cap14 (.A(net2),
    .X(net14));
 sky130_fd_sc_hd__buf_2 max_cap15 (.A(net1),
    .X(net15));
 sky130_fd_sc_hd__clkdlybuf4s25_1 output10 (.A(net10),
    .X(data[5]));
 sky130_fd_sc_hd__clkdlybuf4s25_1 output11 (.A(net11),
    .X(data[6]));
 sky130_fd_sc_hd__clkdlybuf4s25_1 output12 (.A(net12),
    .X(data[7]));
 sky130_fd_sc_hd__clkdlybuf4s25_1 output5 (.A(net5),
    .X(data[0]));
 sky130_fd_sc_hd__clkdlybuf4s25_1 output6 (.A(net6),
    .X(data[1]));
 sky130_fd_sc_hd__clkdlybuf4s25_1 output7 (.A(net7),
    .X(data[2]));
 sky130_fd_sc_hd__clkdlybuf4s25_1 output8 (.A(net8),
    .X(data[3]));
 sky130_fd_sc_hd__clkdlybuf4s25_1 output9 (.A(net9),
    .X(data[4]));
endmodule
