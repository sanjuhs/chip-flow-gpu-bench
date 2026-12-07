
read_db /workspace/results/track4-ariane/work-ariane133-cpu/results/nangate45/ariane133/base/2_floorplan.odb
set start [clock microseconds]
global_placement -skip_io -density 0.65
puts "PLACEMENT_SECONDS=[expr {([clock microseconds] - $start)/1e6}]"
detailed_placement
check_placement
report_design_area
