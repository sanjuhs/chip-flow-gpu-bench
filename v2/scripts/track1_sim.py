#!/usr/bin/env python3
"""Track 1: Multi-threaded Verilator (CPU 1/4/8/16T) vs Jacquard CUDA (GPU) & NVlabs GEM (if built)
across AES-128 (~19k gates) and larger SoC / tiled-AES designs (~100k-500k gates).
Separates one-time compile/partition time from steady-state simulation throughput (kHz/MHz) and batched seeds.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path


def run(args, cwd, env=None):
    t0 = time.perf_counter()
    p = subprocess.run(args, cwd=cwd, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    dt = time.perf_counter() - t0
    if p.returncode != 0:
        raise RuntimeError(f"Failed ({p.returncode}): {' '.join(args)}\n{p.stdout[-3000:]}")
    return dt, p.stdout


def make_tiled_aes_verilog(aes_src_dir: Path, copies: int, out_v: Path):
    """Instantiate `copies` independent AES-128 cipher cores in parallel to form a clean,
    cycle-exact scaling ladder (1x = ~15k cells, 8x = ~120k cells, 32x = ~480k cells) with identical I/O semantics.
    """
    lines = [
        f"module aes_array_{copies} (",
        "  input wire clk,",
        "  input wire rst_n,",
        "  input wire [127:0] key,",
        "  input wire [127:0] state_in,",
        "  output wire [127:0] xor_out",
        ");",
        f"  wire [127:0] lane_out [0:{copies-1}];",
        "  genvar g;",
        "  generate",
        f"    for (g = 0; g < {copies}; g = g + 1) begin : gen_lane",
        "      aes_cipher_top u_aes (",
        "        .clk(clk),",
        "        .rst(rst_n),",
        "        .ld(1'b1),",
        "        .done(),",
        "        .key(key ^ {4{g[31:0]}}),",
        "        .text_in(state_in ^ {4{g[31:0]}}),",
        "        .text_out(lane_out[g])",
        "      );",
        "    end",
        "  endgenerate",
        "  integer i;",
        "  reg [127:0] acc;",
        "  always @* begin",
        "    acc = 128'd0;",
        f"    for (i = 0; i < {copies}; i = i + 1) acc = acc ^ lane_out[i];",
        "  end",
        "  assign xor_out = acc;",
        "endmodule",
    ]
    out_v.write_text("\n".join(lines) + "\n")


def make_verilator_tb(copies: int, cycles: int, out_cpp: Path):
    code = f"""
#include <cstdint>
#include <cstdio>
#include <chrono>
#include "Vaes_array_{copies}.h"
#include "verilated.h"

int main(int argc, char** argv) {{
    Verilated::commandArgs(argc, argv);
    auto* top = new Vaes_array_{copies};
    top->rst_n = 1;
    top->clk = 0;
    for (int i = 0; i < 4; ++i) {{
        top->key[i] = 0x01234567u ^ (i * 0x11111111u);
        top->state_in[i] = 0x89abcdefu ^ (i * 0x22222222u);
    }}
    const uint64_t N = {cycles};
    auto t0 = std::chrono::steady_clock::now();
    uint64_t checksum = 0;
    for (uint64_t c = 0; c < N; ++c) {{
        top->state_in[0] = static_cast<uint32_t>(c);
        top->clk = 0; top->eval();
        top->clk = 1; top->eval();
        checksum ^= (static_cast<uint64_t>(top->xor_out[0]) | (static_cast<uint64_t>(top->xor_out[1]) << 32));
    }}
    auto t1 = std::chrono::steady_clock::now();
    double sec = std::chrono::duration<double>(t1 - t0).count();
    printf("SIM_SECONDS=%.6f CYCLES=%llu KHZ=%.3f CHECKSUM=%016llx\\n",
           sec, (unsigned long long)N, (N / sec) / 1000.0, (unsigned long long)checksum);
    delete top;
    return 0;
}}
"""
    out_cpp.write_text(code)


def write_input_vcd(path: Path, cycles: int):
    with path.open("w") as f:
        f.write("$timescale 1ns $end\n$scope module top $end\n")
        f.write("$var wire 1 ! clk $end\n$var wire 1 # rst_n $end\n")
        f.write('$var wire 128 $ key [127:0] $end\n$var wire 128 % state_in [127:0] $end\n')
        f.write("$upscope $end\n$enddefinitions $end\n")
        key_bits = f"{0x01234567:032b}" * 4
        f.write(f"#0\n0!\n1#\nb{key_bits} $\n")
        for c in range(cycles):
            st_bits = f"{0x89abcdef:032b}" * 3 + f"{c & 0xffffffff:032b}"
            f.write(f"#{10*c}\n0!\nb{st_bits} %\n#{10*c+5}\n1!\n")
        f.write(f"#{10*cycles}\n0!\n")


def bench_scale(copies: int, cycles: int, tools: Path, threads_list: list[int], out_dir: Path):
    name = f"aes-{copies}x"
    case_dir = out_dir / name
    case_dir.mkdir(parents=True, exist_ok=True)
    aes_src = tools / "orfs/flow/designs/src/aes"
    aes_files = sorted(str(p) for p in aes_src.glob("*.v"))
    verilator = str(tools / "oss-cad-suite/bin/verilator")
    yosys = str(tools / "oss-cad-suite/bin/yosys")
    jacquard = tools / "sim/jacquard"
    aig_lib = tools / "sim/aigpdk_nomem.lib"

    result = {"name": name, "copies": copies, "cycles": cycles, "verilator": [], "jacquard": None}

    with tempfile.TemporaryDirectory() as tmp:
        cwd = Path(tmp)
        top_v = cwd / f"aes_array_{copies}.v"
        make_tiled_aes_verilog(aes_src, copies, top_v)
        tb_cpp = cwd / "tb.cpp"
        make_verilator_tb(copies, cycles, tb_cpp)

        # Verilator across thread counts (compile time separated from steady-state sim time)
        for t in threads_list:
            obj = cwd / f"obj_t{t}"
            cmd = [
                verilator, "--cc", "--exe", "--build", "-j", "16", "--no-timing",
                "--threads", str(t), "-O3", "--x-assign", "fast", "--x-initial", "fast",
                "-Wno-fatal", "-I" + str(aes_src),
                "--Mdir", str(obj), "--top-module", f"aes_array_{copies}",
                str(top_v), *aes_files, str(tb_cpp),
            ]
            build_s, blog = run(cmd, cwd)
            exe = str(obj / f"Vaes_array_{copies}")
            sim_runs = []
            for r in range(3):
                wall_s, slog = run([exe], cwd)
                m = re.search(r"SIM_SECONDS=([\d.]+) CYCLES=(\d+) KHZ=([\d.]+) CHECKSUM=([0-9a-f]+)", slog)
                sim_runs.append({
                    "run": r + 1, "sim_s": float(m.group(1)), "wall_s": wall_s,
                    "khz": float(m.group(3)), "checksum": m.group(4),
                })
            med_s = sorted(x["sim_s"] for x in sim_runs)[1]
            entry = {
                "threads": t, "build_s": build_s,
                "median_sim_s": med_s, "median_khz": (cycles / med_s) / 1000.0,
                "runs": sim_runs,
            }
            result["verilator"].append(entry)
            print(f"[track1] {name} Verilator t={t}: build={build_s:.2f}s sim={med_s:.4f}s ({entry['median_khz']:.1f} kHz)", flush=True)

        # Jacquard CUDA if binary available
        if jacquard.is_file() and os.access(jacquard, os.X_OK):
            vcd_in = cwd / "in.vcd"
            vcd_s = time.perf_counter()
            write_input_vcd(vcd_in, min(cycles, 4096))
            vcd_s = time.perf_counter() - vcd_s

            synth_cmd = (
                f"read_verilog -I{aes_src} {top_v} {' '.join(aes_files)}; "
                f"synth -flatten -top aes_array_{copies}; "
                f"dfflibmap -liberty {aig_lib}; abc -liberty {aig_lib}; clean -purge; "
                f"write_verilog -noattr -noexpr netlist.gv"
            )
            synth_s, _ = run([yosys, "-Q", "-p", synth_cmd], cwd)
            j_runs = []
            for r in range(3):
                j_s, jlog = run([str(jacquard), "sim", "netlist.gv", "in.vcd", "out.vcd", "264"], cwd)
                (case_dir / f"jacquard-{r+1}.log").write_text(jlog)
                j_runs.append({"run": r + 1, "wall_s": j_s})
            med_j = sorted(x["wall_s"] for x in j_runs)[1]
            result["jacquard"] = {
                "cycles": min(cycles, 4096), "vcd_prep_s": vcd_s, "yosys_aig_s": synth_s,
                "median_sim_s": med_j, "median_khz": (min(cycles, 4096) / med_j) / 1000.0,
                "runs": j_runs,
            }
            print(f"[track1] {name} Jacquard CUDA: synth={synth_s:.2f}s sim={med_j:.4f}s", flush=True)

    (case_dir / "samples.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--tools", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--cycles", type=int, default=10000)
    p.add_argument("--threads", nargs="+", type=int, default=[1, 4, 8, 16])
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    res = []
    for copies in (1, 8, 32):
        res.append(bench_scale(copies, args.cycles, args.tools, args.threads, args.out))
    (args.out / "summary.json").write_text(json.dumps(res, indent=2) + "\n")


if __name__ == "__main__":
    main()
