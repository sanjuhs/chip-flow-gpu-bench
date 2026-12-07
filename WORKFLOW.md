# Reproducing the experiments

## Mac verification to SKY130 GDS

Use an Apple Silicon Mac with Metal, Python 3.10 or newer and the LibreLane Nix environment. The measurements used LibreLane 3.0.11, OpenROAD dcf36133, Yosys 0.62, Icarus 13 development, Verilator 5.044 and KLayout 0.30.7. The PDK was sky130A at open_pdks 8afc8346a57fe1ab7934ba5a6056ea8b43078e71 with sky130_fd_sc_hd. Commands below assume the benchmark is your current directory.

```sh
mkdir -p .work/tools
git clone --branch 3.0.11 --depth 1 https://github.com/librelane/librelane .work/tools/librelane
cd .work/tools
gh release download v0.3.0 -R gpu-eda/Jacquard -p 'jacquard-0.3.0-macos-arm64-metal.tar.gz*'
shasum -a 256 -c jacquard-0.3.0-macos-arm64-metal.tar.gz.sha256
tar xzf jacquard-0.3.0-macos-arm64-metal.tar.gz
curl -fLO https://raw.githubusercontent.com/gpu-eda/Jacquard/a604cc4596ed79fc8741194ebfa2f9ef7be72bec/aigpdk/aigpdk_nomem.lib
echo 'ad7252d3e2884c3a94453d27771762cb4bbf24e27516d25bc494cbfb2a252a10  aigpdk_nomem.lib' | shasum -a 256 -c -
cd ../..
nix-shell .work/tools/librelane/shell.nix
export PATH="$PWD/.work/tools:$PATH" PDK_ROOT="$HOME/.ciel"
ciel enable --pdk sky130 8afc8346a57fe1ab7934ba5a6056ea8b43078e71
python3 scripts/flow.py --lib .work/tools/aigpdk_nomem.lib --out .work/my-full-run
python3 scripts/flow.py --lib .work/tools/aigpdk_nomem.lib --sim-only --cycles 65536 --out .work/my-long-sim
python3 scripts/flow.py --lib .work/tools/aigpdk_nomem.lib --sim-only --modes verilator --out .work/my-verilator
```

The CPU arm compiles RTL and the testbench with Icarus, runs vvp, and checks every requested output byte. The Metal arm creates a static input VCD for the same addresses, maps RTL to an AIG cell library with Yosys/ABC, runs Jacquard and checks every byte. A final guard cycle flushes both traces. The optional Verilator arm includes C++ compilation. Every invocation starts in an empty job directory. Installed tools, PDK download and fixture copying are outside the timed window. OS and compiler caches may be warm.

Each full arm then sends the identical RTL to a fresh LibreLane Classic run. The recorded wall time includes verification, physical synthesis, floorplan and power grid, global and detailed placement, clock tree, routing, extraction, timing analysis, GDS generation, Magic/KLayout DRC and Netgen LVS. Timing, geometry and connectivity checks gate every sample. The Python harness also records the individual LibreLane step timers. Some steps overlap or have wrapper overhead, so use the outer wall time for the total.

To profile the original benchmark, run the following in the environment whose Yosys and Icarus versions you intend to evaluate. Access to the private checkout is required. The standalone ROM experiments above have no such dependency.

```sh
python3 scripts/profile_minirom.py /path/to/mini-rom-bench .work/my-minirom.json
```

## RunPod synthesis and physical implementation

Rent one CUDA-capable GPU with ephemeral storage. This experiment used one A40, 50 GB of container disk and the Ubuntu CUDA 12.4.1 development image. Recheck the offered price at launch. The recorded pod exposed 9 vCPUs, a 7.65-core cgroup quota, and 50 GB RAM. Use four OpenROAD threads for both arms. Keep the checkout and measurement files on the host or copy them out before termination. Setup and tool compilation consume rental time.

Run these commands inside a fresh pod with this repository checked out. They install the same tool revisions and the two small build compatibility fixes used here. The OpenROAD build uses its upstream read-only Bazel cache. For a synthesis-only experiment, only the CULS section of the build script is needed.

```sh
export TOOLS=/tmp/chipbench-tools
bash scripts/build_cuda_tools.sh "$TOOLS"
bash scripts/setup_orfs.sh "$TOOLS"
python3 scripts/logic.py --gpuls "$TOOLS/CULS/build/gpuls" --out .work/my-logic
gcc -shared -fPIC -O2 -I/usr/local/cuda/include scripts/launch_count.c \
  -L/usr/local/cuda/lib64 -Wl,-rpath,/usr/local/cuda/lib64 -lcupti -o "$TOOLS/launch_count.so"
export OR="$TOOLS/road/bazel-bin/openroad/openroad"
python3 scripts/placement.py "$OR" "$TOOLS/road" "$TOOLS/launch_count.so" .work/my-aes
python3 scripts/orfs_flow.py "$TOOLS" "$OR" .work/my-sky130
python3 scripts/orfs_flow.py "$TOOLS" "$OR" .work/my-aes-flow --design aes --pairs 1
```

The CULS test generates a combinational ROM read function, writes a binary AIG with Yosys, then runs stock ABC's resyn2 sequence or CULS's resyn2 implementation. Those implementations use different rewriting heuristics. Each sample includes process startup, reading the graph, optimization, and writing an output. A separate ABC combinational equivalence proof checks each optimized graph against the same input. The raw data includes proof time and output AND-node count. Neither quantity measures routed silicon area.

The larger placement fixture comes from OpenROAD's upstream Nangate45 AES regression. The harness runs an untimed CUPTI probe in both modes, then uses fresh OpenROAD processes for timed runs. It times global placement inside Tcl and independently measures wall time including input loading and legalization. Each run calls check_placement. The ROM physical-flow harness toggles ENABLE_GPU for every OpenROAD process in ORFS and runs Icarus verification and make all drc lvs in a new directory. Both arms keep the same Yosys, routing and verification tools. The two SKY130 flows use their own explicitly recorded timing and floorplan settings. Compare modes within a flow.

## Interpreting speedups

Speedup is the median CPU elapsed time divided by the median GPU-path elapsed time. Values above one favor the GPU. Three alternating pairs provide a pilot estimate. Compare the raw range and paired differences before interpreting small changes. For a stage consuming fraction f of total CPU time, a stage speedup s implies a best-case whole-flow factor of 1/(1−f+f/s) if other work stays constant. A changed placement can change downstream routing time and quality, so the measured full-flow wall times are the primary comparison.

Run `python3 scripts/summary.py` from the public checkout to recompute the published medians and ranges.
