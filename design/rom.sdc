current_design rom
create_clock -name clk -period 25 [get_ports clk]
set_input_delay -clock clk 2 [get_ports addr*]
set_output_delay -clock clk 2 [get_ports data*]
