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
python3 scripts/minirom_batch.py /path/to/mini-rom-bench .work/my-batch.json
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
python3 scripts/orfs_flow.py "$TOOLS" "$OR" .work/my-aes-flow --design aes --pairs 1 --gds-only
for mode in cpu gpu; do
  run=".work/my-aes-flow/work/1-$mode"
  python3 scripts/gds_record.py "$run" ".work/my-aes-flow/gds-$mode.json"
  "$TOOLS/venv/bin/python" scripts/flat_deck.py "$TOOLS/orfs/flow" \
    "$run/results/nangate45/aes/base/6_final.gds" ".work/my-aes-flow/drc-$mode"
done
```

The CULS test generates a combinational ROM read function, writes a binary AIG with Yosys, then runs stock ABC's resyn2 sequence or CULS's resyn2 implementation. Those implementations use different rewriting heuristics. Each sample includes process startup, reading the graph, optimization, and writing an output. A separate ABC combinational equivalence proof checks each optimized graph against the same input. The stock CPU comparison on Ubuntu 22.04 used Berkeley ABC package 1.01+20211229git48498af+dfsg-2. The raw data includes proof time and output AND-node count. Neither quantity measures routed silicon area.

The larger placement fixture comes from OpenROAD's upstream Nangate45 AES regression. The harness runs an untimed CUPTI probe in both modes, then uses fresh OpenROAD processes for timed runs. It times global placement inside Tcl and independently measures wall time including input loading and legalization. Each run calls check_placement. The ROM physical-flow harness toggles ENABLE_GPU for every OpenROAD process in ORFS and runs Icarus verification and make all drc lvs in a new directory. Both arms keep the same Yosys, routing and verification tools. The larger Nangate45 AES flow begins with an Icarus AES-128 known-answer check and streams out a routed GDS. Both arms use the upstream 0.82 ns constraint. The reported time starts at creation of the Icarus log and ends at the final GDS write, using the same Linux filesystem clock. `gds_record.py` retains each timed implementation step and its peak CPU memory. KLayout 0.30.5 then runs the same pinned FreePDK45 Python deck on both GDS files in flat mode. The harness changes only the deck's execution mode and saves the original deck hash, checked GDS hash, wall time and every marker. These DRC times are separate from the GDS time. The initial CPU deep-mode deck run was stopped after 361 seconds in the FEOL checks. A Mac cross-check on the same GDS was stopped after 615 seconds in deep mode. The Mac flat-mode check completed in 34.26 seconds with four antenna markers. That ORFS platform has no configured LVS deck. Its RTL synthesis produces a different netlist from the pre-floorplanned AES placement regression. The two SKY130 flows use their own explicitly recorded timing and floorplan settings. Compare modes within a flow.

To rerun just the AES physical checks, download the two GDS files from the layouts directory and decompress them. This needs the pinned ORFS Python runner, its rule deck and the KLayout wheel. The checker runs on CPU. On an existing checkout with `setup_orfs.sh` completed, no OpenROAD compilation or GPU rental is needed for this step.

```sh
mkdir -p .work/aes-layouts
for mode in cpu gpu; do
  gzip -dc "results/a40-aes-gds/layouts/1-$mode.gds.gz" > ".work/aes-layouts/$mode.gds"
  "$TOOLS/venv/bin/python" scripts/flat_deck.py "$TOOLS/orfs/flow" \
    ".work/aes-layouts/$mode.gds" ".work/aes-layouts/check-$mode"
done
```

## Interpreting speedups

Speedup is the median CPU elapsed time divided by the median GPU-path elapsed time. Values above one favor the GPU. The ROM and isolated stage comparisons use three alternating pairs. The larger AES implementation uses one CPU/GPU pair to limit rental cost. Compare the raw range and paired differences before interpreting small changes. For a stage consuming fraction f of total CPU time, a stage speedup s implies a best-case whole-flow factor of 1/(1−f+f/s) if other work stays constant. A changed placement can change downstream routing time and quality, so the measured full-flow wall times are the primary comparison.

Run `python3 scripts/summary.py` from the public checkout to recompute the published medians and ranges. Run `python3 scripts/plot_stages.py` with Matplotlib installed to rebuild the timing figure.

### Launch and cleanup

[The pod request](runpod/request.json) uses one GPU, a 50 GB ephemeral disk and an SSH server in the NVIDIA development image. Register your SSH public key with RunPod first. Supply a RunPod API key only on your local machine. The REST v2 endpoint used for this experiment is `https://api.runpod.io/v2`. Get current stock and price before running the create command. The provider response gives the actual hourly price and the SSH endpoint after provisioning.

```sh
mkdir -p .work
curl -fsS -H "Authorization: Bearer $RUNPOD_API_KEY" \
  'https://api.runpod.io/v2/catalog/gpus?include=AVAILABILITY&product=POD' |
  jq '.gpus[] | select(.id == "NVIDIA A40") | {id,price,availability}'
curl -fsS -H "Authorization: Bearer $RUNPOD_API_KEY" -H 'Content-Type: application/json' \
  -d @runpod/request.json https://api.runpod.io/v2/pods > .work/pod.json
pod_id=$(jq -er .id .work/pod.json)
curl -fsS -H "Authorization: Bearer $RUNPOD_API_KEY" \
  "https://api.runpod.io/v2/pods/$pod_id" | jq '{status,cost,ssh}'
```

The create request starts billing. This pilot used an independent host-side one-hour termination timer for its exact pod ID, and deleted the pod as soon as the data were copied back. Set a deadline appropriate to the live quote and keep the host-side timer available if SSH fails. After collecting the results, delete only the pod created for the experiment and check its status.

```sh
curl -fsS -X DELETE -H "Authorization: Bearer $RUNPOD_API_KEY" \
  "https://api.runpod.io/v2/pods/$pod_id"
curl -sS -o /dev/null -w '%{http_code}\n' -H "Authorization: Bearer $RUNPOD_API_KEY" \
  "https://api.runpod.io/v2/pods/$pod_id"  # 404 after deletion
```

The API response file may contain connection details. Keep it in the ignored .work directory. Public cost records include only the resource type, rate, duration, cost basis and termination status.
