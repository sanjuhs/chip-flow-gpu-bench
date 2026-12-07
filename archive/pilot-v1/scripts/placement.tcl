# Inputs and placement options from the pinned OpenROAD aes_test_01 regression.
set lib library/nangate45
set design design/nangate45/aes_cipher_top/aes_cipher_top
read_lef $lib/NangateOpenCellLibrary.lef
read_def $design.def
read_liberty $lib/NangateOpenCellLibrary_typical.lib
read_sdc $design.sdc
set start [clock microseconds]
global_placement -density 1.0 -init_density_penalty 0.0001
puts "PLACEMENT_SECONDS=[expr {([clock microseconds] - $start)/1e6}]"
# Legalize and require a legal placement before accepting the measurement.
detailed_placement
check_placement
report_design_area
report_worst_slack -max
report_worst_slack -min
estimate_parasitics -placement
