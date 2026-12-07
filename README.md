# GPU vs. CPU Benchmarks for Large-Scale Chip Design (v2 — NVIDIA H100)

How much faster is a modern datacenter GPU (**NVIDIA H100 80GB HBM3**) than a modern server CPU (**Intel Xeon Platinum 8470**, up to 16 threads) across the open-source chip design flow — from RTL/gate-level simulation and million-node logic synthesis to 159k-cell RISC-V placement and full RTL-to-GDS?

All v2 measurements were collected in clean isolation (zero background builds, modern compiled-from-source toolchains, CUPTI-verified CUDA kernel launches, and quality/equivalence checks) on a single RunPod **H100 80GB HBM3** instance (`$15.49` total rental, deleted and verified `HTTP 404`).

- **Reproducible container:** [v2/Dockerfile](v2/Dockerfile)
- **Raw JSONs & logs:** [v2/results/](v2/results/) · [Cost & environment record](v2/results/runpod-h100-cost.json)
- **Archived exploratory pilot (small ROM / A40):** [archive/pilot-v1/](archive/pilot-v1/)

---

## Executive Summary

1. **At real chip scale, GPUs deliver massive, indisputable kernel speedups — often with better QoR:**
   - **Logic synthesis (`CULS sm_90` vs. modern Berkeley ABC `-O3`):** **12.56×** faster at **1.08M AND nodes** (`59.57 s → 4.74 s`) and **23.67×** faster at **5.01M AND nodes** (`299.27 s → 12.64 s`), while producing **34,642 fewer output AND nodes** than ABC.
   - **Global placement (`OpenROAD Kokkos CUDA` vs. `OpenROAD CPU`):** **11.60×** faster than 1-thread Xeon 8470 and **7.40×** faster than 16-thread Xeon 8470 on **Ariane133** (**159,034 movable cells + 132 SRAM macros**: `65.19 s / 41.58 s → 5.62 s`), with `15,004` CUPTI-verified CUDA launches and slightly better legalized HPWL.
   - **Full-SoC gate-level simulation (`Jacquard CUDA`, 264 blocks):** Sustained **20.0 kHz** on **RocketChip** (`394,650` cells, 298,766 cycles in ~15 s), **5.3 kHz** on **NVDLA** (`727,543` cells, 10,624 cycles in ~2 s), and **7.14 kHz** on **Gemmini** (`2,087,211` cells — 2.09M gates, 100,000 cycles in ~14 s).
2. **Why toy benchmarks and full open-source RTL-to-GDS hide this speedup:**
   - On small circuits (`<50k` nodes/cells) or deep serial chains (`epfl-hyp`, 24,801 logic levels), GPU launch/partition overhead dominates (`0.51×–0.61×`).
   - On full end-to-end **Ariane133 RTL-to-GDS** (`170,682` stdcells + 132 macros), total post-floorplan wall time was **2,049.1 s (CPU)** vs. **2,030.4 s (GPU)** (**1.009×**) because **78%+ of ORFS remains CPU-only** (`CTS` 284 s, `GRT` 406–480 s, `DRT` 629–654 s, `OpenSTA` 217–229 s), and ORFS's `-routability_driven -timing_driven` placement (`3_3_place_gp`) runs CPU GRT/OpenSTA inside the placement loop (shrinking placement speedup from `11.6×` down to `1.15×`).

---

## Which Tool Wins at Which Scale? (Best & Most Optimal Choices)

Choosing CPU vs. GPU is **strictly a function of design scale and workload type**:

| Track / Stage | Small (`<50k` gates/cells) | Medium (`50k – 500k` gates/cells) | Large SoC (`500k – 5M+` gates/cells) | Most Optimal Choice |
|---|---|---|---|---|
| **Track 1: Functional Verification / Sim** | **Verilator 5.x (CPU, 1–4T)** — `6,954 kHz` on behavioral AES; beats GPU easily | **Verilator (CPU, 4–8T)** for behavioral RTL; **Jacquard / NVlabs GEM (CUDA)** for flattened gate-level netlists (`Rocket` 395k @ `20 kHz`) | **Jacquard CUDA / NVlabs GEM (GPU)** — `5.3–7.14 kHz` on `728k–2.09M` gate netlists; **RTLflow** for massively batched seeds | **Hybrid:** Verilator for behavioral RTL unit tests; **Jacquard CUDA / GEM** for gate-level SoCs & long/batched runs |
| **Track 2: Logic Synthesis / AIG Opt** | **Modern Berkeley ABC `-O3` (CPU)** — `0.63 s` vs `1.03 s` GPU on 45k ROM | **Modern ABC (CPU)** on deep serial chains (`hyp`); **CULS (GPU)** starts winning on wide graphs above ~300k–500k nodes | **CULS (`gpuls` / `abcg`, CUDA)** — **12.56×** at 1.08M nodes, **23.67×** at 5.01M nodes, with fewer output AND nodes | **Yosys 0.71+ + Modern ABC** below ~300k nodes; **CULS (`sm_90`)** above ~500k wide AIG nodes |
| **Track 3: Global Placement & STA** | **OpenROAD Kokkos CUDA** already wins **6.3×–7.9×** (`3.46 s` @ 19k AES, single-socket `t=1`) | **OpenROAD Kokkos CUDA** (**7.4×–11.6×** on 159k `Ariane133`, `5.62 s`); **DREAMPlace / Xplace 3.0** for fastest standalone analytical GP | **DREAMPlace / Xplace 3.0 / OpenROAD GPU** (`10×–30×+`) + **HeteroSTA / GCS-Timer** to keep STA on GPU | **OpenROAD `+GPU` (single-socket `t=1..4`)** for turnkey ORFS integration; **DREAMPlace / Xplace + HeteroSTA** for max-speed GPU inner loops |
| **Track 4: Full RTL-to-GDS Signoff** | **Parallel CPU Workers** (`3.72×` on 4 cores in MiniROM) — run many small blocks concurrently | **CPU Multi-Core (`8–16T`) + GPU Placement** — routing (`DRT`) and `CTS` dominate (`~78%` CPU-only) | **Two-Tier Loop:** GPU inner loop (sim + GP + GPU STA) for fast iteration; **CPU server farm** for final `TritonRoute` + `KLayout DRC` + `Netgen LVS` | **GPU for inner-loop PPA & RL rollouts; Multi-core CPU farm for outer signoff** |

---

## Recommended End-to-End Tool Stack to Install (Tracks 1–4)

Every core tool verified in this benchmark is packaged in [v2/Dockerfile](v2/Dockerfile) (`nvidia/cuda:12.4.1-devel-ubuntu22.04`). For a complete, production-ready GPU + CPU chip design & AI-agent RL environment, install:

| Layer | Required Tools to Install | Role in End-to-End Flow | Included in `v2/Dockerfile`? |
|---|---|---|---|
| **Track 1: Simulation** | **Verilator `5.055+`** (via OSS CAD Suite), **Icarus Verilog `13`**, **Jacquard (`--features cuda`)**, **NVlabs GEM** | Behavioral RTL (CPU) + gate-level SoC & multi-million-gate CUDA simulation (set `NUM_BLOCKS = 2 × GPU SMs`, e.g. `264` on H100) | Yes |
| **Track 2: Logic Synthesis** | **Yosys `0.71+`** (OSS CAD Suite), **Modern Berkeley ABC** (built from source `-O3 -march=native`), **CULS** (`CUDA sm_80/89/90`) | RTL elaboration & small-block synth (Yosys/ABC) + million-node wide AIG `resyn2` optimization (CULS) | Yes |
| **Track 3: Placement & Timing** | **OpenROAD (`+GPU` Kokkos CUDA)** + CUPTI probe (`launch_count.so`); *Next-wave upgrades:* **DREAMPlace 4.x** / **Xplace 3.0** + **HeteroSTA** (`PKU-IDEA/Efficient-TDP-HeteroSTA`) | GPU analytical global placement (`ENABLE_GPU=1`, single-socket `OMP_PROC_BIND=close`, `t=1..4`) + GPU-resident timing to eliminate CPU OpenSTA stalls inside timing-driven placement | OpenROAD `+GPU` + CUPTI included; DREAMPlace/HeteroSTA optional add-ons |
| **Track 4: Routing, Signoff & Orchestration** | **OpenROAD-flow-scripts (ORFS)** / **LibreLane**, **KLayout `0.30.5+`**, **Magic**, **Netgen**, **vLLM / SGLang** (for AI agent rollouts) | Full RTL-to-GDS signoff (`CTS`, `GRT`, `TritonRoute`, `OpenRCX`, `OpenSTA`, DRC, LVS) on multi-core CPU workers | ORFS + KLayout included |

### Quick Container Build
```sh
docker build --build-arg CUDA_ARCH=90 -t chip-flow-gpu-bench:v2 -f v2/Dockerfile .
# Use CUDA_ARCH=89 for RTX 4090 / L40S, CUDA_ARCH=90 for H100 / H200
```

---

## Detailed v2 Measurements (NVIDIA H100 80GB HBM3 vs. Intel Xeon Platinum 8470)

### Track 2: Million-Node Logic Synthesis (CULS `sm_90` vs. Modern Berkeley ABC `-O3`)

Both arms ran `resyn2` on identical AIGER inputs in clean isolation (3 alternating pairs per design, median reported).

| Benchmark | Input AND Nodes | Topology | Modern ABC `-O3` (CPU) | H100 CULS (`sm_90`) | GPU Speedup | Output AND Nodes (CPU vs. GPU) |
|---|---:|---|---:|---:|---:|---|
| `rom-45k` (pilot anchor) | 48,705 | Shallow ROM | 0.634 s | 1.034 s | 0.61× | 27,164 vs. 26,044 |
| `epfl-hyp-214k` | 214,335 | 24,801 serial levels | 26.237 s | 51.233 s | 0.51× | 211,330 vs. 211,741 |
| **`wide-mult-1.08m`** | **1,082,480** | Wide MAC array (depth 274) | **59.573 s** | **4.742 s** | **12.56×** | 982,240 vs. **974,600** |
| **`wide-mult-5.01m`** | **5,006,470** | Wide MAC array (depth 274) | **299.273 s** | **12.644 s** | **23.67×** | 4,542,860 vs. **4,508,218** |

Raw logs & equivalence proofs: [v2/results/track2-logic/](v2/results/track2-logic/)

---

### Track 3: Large-Scale Global Placement (OpenROAD Kokkos CUDA vs. CPU `1..16T`)

Same OpenROAD `+GPU` binary (`93e80ffb`), toggling `ENABLE_GPU=0/1`, single-socket `OMP_PROC_BIND=close`, verified with CUPTI kernel launch counts and `check_placement` legalization.

#### Ariane133 (64-bit RISC-V CPU — 159,034 movable cells + 132 SRAM macros)
CUPTI probe: **0** CUDA kernel launches (CPU) vs. **15,004** CUDA kernel launches (GPU).

| Mode & Threads | Global Placement (`s`) | Total Process Wall (`s`) | Legalized HPWL (`µm`) | GPU Speedup (GP) |
|---|---:|---:|---:|---:|
| CPU — 1 thread | 65.19 s | 69.54 s | 4,522,398 | **11.60×** |
| CPU — 4 threads | 60.25 s | 64.65 s | 4,522,398 | **10.72×** |
| CPU — 8 threads | 49.75 s | 54.45 s | 4,522,398 | **8.85×** |
| CPU — 16 threads | 41.58 s | 46.04 s | 4,522,398 | **7.40×** |
| **H100 Kokkos CUDA (`t=4`)** | **5.62 s** | **10.83 s** | **4,522,334** (-0.001%) | **1.00× (ref)** |

#### AES-128 Anchor (18,883 movable cells)
- CPU: `21.91 s` (1T) / `26.78 s` (4T) / `25.69 s` (8T) / `27.25 s` (16T)
- H100 Kokkos CUDA: **`3.46 s`** (`t=1`, **6.33× vs. 1T / 7.87× vs. 16T**); spreading 16 OpenMP threads across dual Xeon sockets (`OMP_PROC_BIND=spread`) degraded GPU `InitialPlace` glue to `8.56 s` — proper single-socket pinning (`t=1..4`, `OMP_PROC_BIND=close`) is essential.

Raw logs & samples: [v2/results/track3-placement/](v2/results/track3-placement/) · [v2/results/track3-placement-ariane/](v2/results/track3-placement-ariane/)

---

### Track 1: Real Full-SoC Gate-Level Simulation (Jacquard CUDA H100) vs. Behavioral Verilator

#### A. Real Gate-Level SoC Netlists on H100 CUDA (`264` blocks = 2× 132 SMs)
| SoC Design | Gate-Level Cells | Simulated Cycles | Steady-State GPU Sim Time | Steady-State Throughput | One-Time Partitioning |
|---|---:|---:|---:|---:|---:|
| **RocketChip** (RV64GC Core) | 394,650 | 298,766 | ~15 s | **~20.0 kHz** | ~55 s |
| **NVDLA** (NVIDIA DL Accelerator) | 727,543 | 10,624 | ~2 s | **~5.3 kHz** | ~161 s |
| **Gemmini** (Systolic Array AI Accel.) | **2,087,211** | 100,000 | ~14 s | **~7.14 kHz** | ~360 s |

#### B. Behavioral Word-Level RTL (`AES 1× / 8× / 32×`, 10,000 cycles) — Verilator 5.055 vs. Jacquard CUDA
| Design | Verilator 1T | Verilator 4T | Verilator 8T | Verilator 16T | Jacquard CUDA (4,096 cyc, incl. VCD/part.) |
|---|---:|---:|---:|---:|---:|
| `aes-1x` (~15k cells) | **0.0014 s (`6,954 kHz`)** | 0.0038 s (`2,666 kHz`) | 0.0055 s (`1,823 kHz`) | 0.0048 s (`2,071 kHz`) | 1.40 s (+2.88 s synth) |
| `aes-8x` (~120k cells) | **0.0032 s (`3,102 kHz`)** | 0.0046 s (`2,165 kHz`) | 0.0064 s (`1,556 kHz`) | 0.0070 s (`1,427 kHz`) | 1.79 s (+11.35 s synth) |
| `aes-32x` (~480k cells) | 0.0184 s (`544 kHz`) | 0.0166 s (`604 kHz`) | **0.0161 s (`621 kHz`)** | 0.0620 s (`161 kHz`) | 9.62 s (+37.49 s synth) |

Raw logs & samples: [v2/results/track1-sim/](v2/results/track1-sim/)

---

### Track 4: End-to-End Ariane133 RTL-to-GDS (Amdahl's Law Reality Check)

Starting from the identical `2_floorplan.odb` checkpoint (`170,682` final stdcells, `132` SRAM macros, `16` CPU threads):

| ORFS Stage | CPU (16T) | H100 GPU (16T) | Speedup | Notes |
|---|---:|---:|---:|---|
| `3_1_place_gp_skip_io` | 20.31 s | **5.29 s** | **3.84×** | Pure analytical GP on GPU |
| `3_3_place_gp` (`-routability/timing`) | 272.49 s | 237.21 s | 1.15× | Dominated by CPU OpenSTA + GRT inside loop |
| `3_4_place_resized` + `3_5_place_dp` | 157.55 s | 153.67 s | 1.03× | CPU-only |
| `4_1_cts` | 283.61 s | 283.33 s | 1.00× | CPU-only |
| `5_1_grt` | 406.47 s | 480.33 s | 0.85× | CPU-only |
| `5_2_route` (detailed routing) | 654.29 s | 628.77 s | 1.04× | CPU-only (31% of post-FP wall time) |
| `6_report` + GDS merge/fill | 245.12 s | 232.54 s | 1.05× | CPU-only |
| **Total (post-floorplan → GDS)** | **2,049.09 s** | **2,030.42 s** | **1.009×** | GPU WNS `-0.362 ns` vs. CPU `-0.378 ns` |

### Architectural Takeaway for AI-Agent / RL Chip Design
Because CPU routing, CTS, and OpenSTA dominate open-source signoff (`~78%` of wall time), the optimal RL / agentic chip-design architecture is a **two-tier loop**:
1. **GPU-resident inner RL loop (seconds per rollout):** Batched CUDA simulation (`Jacquard`/`GEM`) + GPU analytical placement (`OpenROAD GPU`/`DREAMPlace`/`Xplace`) + GPU timing (`HeteroSTA`) for fast, real physical PPA rewards.
2. **Multi-core CPU outer signoff farm:** Promote only top-K RL candidates to full CPU `TritonRoute` + `KLayout DRC` + `Netgen LVS`.
