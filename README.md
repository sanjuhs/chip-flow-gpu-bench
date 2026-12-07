# GPU benchmarks for a chip design flow

Can a GPU shorten the time from a Verilog change to a verified layout? This benchmark records wall time and correctness for an independent, synchronous 16-word ROM, with larger workloads for logic optimization and placement. All results are measured on the named host. [Reproduction commands](WORKFLOW.md) · [Raw samples](results/)

## Measurements

Speedup is CPU time divided by GPU-path time. Each entry below is the median of three fresh runs per arm. The two columns of each row use the same host and input.

| Experiment | CPU | GPU path | Speedup |
|---|---:|---:|---:|
| Icarus vs Jacquard Metal, 4,096 checked ROM reads, Apple M4 Pro | 0.043 s | 0.623 s | 0.068× |
| Same verification, 65,536 checked ROM reads | 0.327 s | 7.426 s | 0.044× |
| Verification through clean SKY130 GDS, changing only the simulator, M4 Pro | 28.42 s | 28.57 s | 0.995× |
| ABC vs CULS CUDA resynthesis, 16 × 8 ROM, RunPod A40 | 0.066 s | 0.785 s | 0.084× |
| Same resynthesis, 1,024 × 32 ROM | 0.997 s | 1.289 s | 0.773× |
| Same resynthesis, 4,096 × 32 ROM | 4.113 s | 4.931 s | 0.834× |

The GPU simulator took about 14.6 times as long to verify the small case. Most of the complete run was physical implementation. CPU full-flow samples ranged from 28.38 to 29.80 seconds and Metal-path samples from 27.52 to 29.91 seconds. The experiment resolves no whole-flow improvement from changing the simulator. Each run generated a GDS, agreed with the independent expected value on every checked edge, met setup and hold, and finished with zero routing DRC, Magic DRC, KLayout DRC, layout XOR, antenna-net and LVS errors. [Full samples](results/m4pro-sky130/) · [Long simulation](results/m4pro-sim-65536/) · [Layout preview](results/layout/rom.png)

Yosys AIG mapping and waveform preparation are included in the GPU simulation time. Both branches include waveform output and validation. Verilator also passed the short trace. On this workload building a fresh Verilated executable took a median 4.55 seconds before simulation. Reusing a compiled design, running independent stimuli in parallel or changing testbench semantics is a different workload. [Verilator samples](results/m4pro-verilator/)

The CUDA logic optimizer produced a formally equivalent circuit in every trial. For the largest ROM, ABC reduced 45,476 input AND nodes to 42,740 and CULS to 42,078. The timing covers the optimization executable, input and output. Yosys front-end and equivalence-proof times are listed separately. CULS and ABC implement different resynthesis heuristics. There was concurrent OpenROAD build activity during portions of this exploratory sweep. [A40 timings, optimizer logs and equivalence checks](results/a40-logic/)

## What happens in MiniROM itself?

A serial replay of all 65 reference solutions at MiniROM commit 2204a1f solved **65/65** on the Homebrew toolchain. The grader took 13.15 seconds summed across cases, including 6.10 seconds in iverilog, 4.07 seconds in vvp, and 1.42 seconds in Yosys/ABC. Generating model answers, staging the fixtures and training are outside those timers. On the separate Nix EDA toolchain, two area-optimization reference cases missed the grader's solve condition (63/65). Tool versions affect grading as well as runtime. The published replay contains only timings, split names and pass/fail outcomes. [Homebrew replay](results/m4pro-minirom-homebrew.json) · [Nix replay](results/m4pro-minirom.json)

## Tool coverage

| Workflow stage | Tools and evidence |
|---|---|
| Functional verification | Icarus/vvp and Verilator on CPU, Jacquard on Apple Metal. Static, cycle-checked waveforms make the simulation cross-check reproducible. GEM and RTLflow offer CUDA simulation for other workloads. [GEM](https://github.com/NVlabs/GEM) · [RTLflow](https://github.com/dian-lun-lin/RTLflow) |
| Logic synthesis and optimization | Yosys/ABC performs synthesis. CULS accelerates selected AIG operations with CUDA. Each standalone optimization is checked with ABC CEC. [CULS](https://github.com/cuhk-eda/CULS) |
| Floorplan, placement, CTS and routing | LibreLane and ORFS drive OpenROAD. The native CUDA experiment toggles the Kokkos global placer in the same binary. Detailed placement, CTS and routing retain their normal implementations. DREAMPlace and Xplace are additional research placers. [OpenROAD GPU build](https://github.com/The-OpenROAD-Project/OpenROAD/blob/93e80ffb10e39dc3ab0a8aca889c84f5a0ba8e3b/docs/user/Bazel.md) · [DREAMPlace](https://github.com/limbo018/DREAMPlace) · [Xplace](https://github.com/cuhk-eda/Xplace) |
| Extraction, timing and physical checks | SKY130 supplies process and library data. The Mac flow runs OpenRCX, OpenSTA, Magic, KLayout and Netgen. The raw per-step records include extraction, STA, stream-out, DRC and LVS. OpenDRC targets selected layout rules. A full-deck GPU DRC/extraction comparison remains unmeasured. [OpenDRC paper](https://ieeexplore.ieee.org/abstract/document/10247734) |
| Model generation and training | vLLM and TRL can move rollout generation and training onto accelerators. Hosted API latency, model tokens per second and training steps are outside this RTL-to-layout comparison. [TRL and vLLM](https://huggingface.co/learn/cookbook/grpo_vllm_online_training) |

These runs cover open SKY130 implementation, an academic Nangate45 placement fixture and logic-level benchmarks. A process-specific N20 claim would require an authorized N20 PDK, target design, constraints and checks.
