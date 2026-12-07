export DESIGN_NAME = rom
export PLATFORM = sky130hd
export BENCH_DESIGN_DIR := $(dir $(abspath $(DESIGN_CONFIG)))
export VERILOG_FILES = $(BENCH_DESIGN_DIR)/rom.v
export SDC_FILE = $(BENCH_DESIGN_DIR)/rom.sdc
export DIE_AREA = 0 0 65 65
export CORE_AREA = 5 5 60 60
export PLACE_DENSITY = 0.55
