"""Compare complete verification-to-GDS runs, or run just the simulation experiment."""
import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROM = bytes.fromhex("63 17 c4 81 09 fa 2d 56 b0 7e 45 93 d8 3b a6 0c")
BAD_COUNTS = ("route__drc_errors", "magic__drc_error__count",
              "klayout__drc_error__count", "design__lvs_error__count",
              "design__xor_difference__count", "antenna__violating__nets")


def addr(n):
    return (7 * n + n // 16) % 16


def timed(args, cwd, log):
    start = time.perf_counter()
    with (cwd / log).open("w") as output:
        subprocess.run(args, cwd=cwd, stdout=output, stderr=subprocess.STDOUT, check=True)
    return time.perf_counter() - start


def write_inputs(path, cycles):
    with path.open("w") as f:
        f.write('$timescale 1ns $end\n$scope module rom $end\n$var wire 1 ! clk $end\n'
                '$var wire 4 " addr [3:0] $end\n$upscope $end\n$enddefinitions $end\n')
        for n in range(cycles + 1):  # Final guard cycle flushes the last requested output.
            f.write(f'#{10*n}\n0!\nb{addr(n):04b} "\n#{10*n+5}\n1!\n')
        f.write(f'#{10*(cycles+1)}\n0!\n')


def check_trace(path, cycles):
    """Read vector or split-bit output and check the settled byte after every requested edge."""
    codes, values, trace = {}, [None] * 8, bytearray()
    end_time = -1

    def sample_until(t):
        while len(trace) < cycles and len(trace)*10 + 5 <= t:
            i = len(trace)
            if None in values:
                raise ValueError(f"unknown output at cycle {i}")
            value = sum(bit << n for n, bit in enumerate(values))
            if value != ROM[addr(i)]:
                raise ValueError(f"cycle {i}: got {value:02x}, expected {ROM[addr(i)]:02x}")
            trace.append(value)

    with path.open() as f:
        for line in f:
            line = line.strip()
            if line.startswith("$var"):
                _, _, width, code, name, *_ = line.split()
                if name == "data" and width == "8":
                    codes[code] = list(reversed(range(8)))
                elif match := re.fullmatch(r"data\[([0-7])\]", name):
                    codes[code] = [int(match[1])]
            elif line.startswith("#") and line[1:].isdigit():
                end_time = int(line[1:])
                sample_until(end_time - 1)
            elif line and line[0] in "bB01xz":
                if line[0] in "bB":
                    bits, code = line[1:].split()
                else:
                    bits, code = line[0], line[1:]
                positions = codes.get(code, [])
                pad = bits[0] if bits[0] in "xz" else "0"
                for pos, bit in zip(positions, bits.rjust(len(positions), pad)):
                    values[pos] = int(bit) if bit in "01" else None
    sample_until(end_time)
    if len(trace) != cycles:
        raise ValueError(f"trace ended at {end_time} ns after {len(trace)}/{cycles} samples")
    return hashlib.sha256(trace).hexdigest()


def simulate(mode, cwd, cycles, blocks):
    times = {}
    if mode == "cpu":
        times["iverilog_s"] = timed(["iverilog", "-g2012", "-s", "tb", "-o", "sim",
                                      "tb.v", "rom.v"], cwd, "compile.log")
        times["vvp_s"] = timed(["vvp", "sim", f"+cycles={cycles}"], cwd, "simulate.log")
        trace = cwd / "cpu.vcd"
    elif mode == "verilator":
        times["verilator_build_s"] = timed(["verilator", "--binary", "--timing", "--trace",
                                            "-Wno-fatal", "--top-module", "tb", "tb.v", "rom.v"],
                                           cwd, "compile.log")
        times["verilated_sim_s"] = timed(["obj_dir/Vtb", f"+cycles={cycles}"], cwd, "simulate.log")
        trace = cwd / "cpu.vcd"
    else:
        write_start = time.perf_counter()
        write_inputs(cwd / "input.vcd", cycles)
        times["generate_vcd_s"] = time.perf_counter() - write_start
        synth = ("read_verilog rom.v; synth -flatten -top rom; dfflibmap -liberty aig.lib; "
                 "abc -liberty aig.lib; clean -purge; write_verilog -noattr -noexpr rom.gv")
        times["yosys_abc_gpu_prep_s"] = timed(["yosys", "-Q", "-p", synth], cwd, "compile.log")
        times["jacquard_s"] = timed(["jacquard", "sim", "rom.gv", "input.vcd", "gpu.vcd",
                                     str(blocks)], cwd, "simulate.log")
        trace = cwd / "gpu.vcd"
    check_start = time.perf_counter()
    digest = check_trace(trace, cycles)
    times["trace_check_s"] = time.perf_counter() - check_start
    return times, digest


def physical(cwd):
    config = cwd / "config.json"
    cmd = ["librelane", "-j", "4", "--condensed", "--manual-pdk", "--pdk-root",
           os.environ["PDK_ROOT"], "--run-tag", "bench", str(config)]
    elapsed = timed(cmd, cwd, "physical.log")
    run = cwd / "runs/bench"
    metrics = json.loads((run / "final/metrics.json").read_text())
    for key in BAD_COUNTS:
        if metrics[key] != 0:
            raise ValueError(f"{key}={metrics[key]}")
    for key in ("timing__setup__ws", "timing__hold__ws"):
        if metrics[key] < 0:
            raise ValueError(f"{key}={metrics[key]}")
    if not (run / "final/gds/rom.gds").stat().st_size:
        raise ValueError("empty GDS")
    stages = {}
    for file in sorted(run.glob("*/runtime.txt")):
        h, m, s = map(float, file.read_text().strip().split(":"))
        stages[file.parent.name] = 3600*h + 60*m + s
    return elapsed, stages, metrics


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cycles", type=int, default=4096)
    p.add_argument("--pairs", type=int, default=3)
    p.add_argument("--blocks", type=int, default=1)
    p.add_argument("--modes", nargs="+", choices=["cpu", "gpu", "verilator"], default=["cpu", "gpu"])
    p.add_argument("--sim-only", action="store_true")
    p.add_argument("--lib", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if min(args.pairs, args.cycles, args.blocks) <= 0:
        p.error("pairs, cycles and blocks must be positive")
    args.out.mkdir(parents=True)  # Refuse to overwrite a previous experiment.
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    root = ROOT / ".work" / uuid.uuid4().hex
    root.mkdir(parents=True)
    for i in range(args.pairs):
        for mode in (args.modes if i % 2 == 0 else reversed(args.modes)):
            label = f"{i+1}-{mode}"
            cwd = root / label
            shutil.copytree(ROOT / "design", cwd, ignore=shutil.ignore_patterns("runs"))
            shutil.copyfile(args.lib, cwd / "aig.lib")
            start = time.perf_counter()
            times, digest = simulate(mode, cwd, args.cycles, args.blocks)
            verification = time.perf_counter() - start
            record = dict(mode=mode, pair=i+1, cycles=args.cycles, samples_sha256=digest,
                          machine=platform.machine(), os=platform.platform(), stage_s=times,
                          verification_wall_s=verification)
            if not args.sim_only:
                duration, stages, metrics = physical(cwd)
                record.update(physical_s=duration, physical_steps_s=stages, metrics=metrics)
            record["wall_s"] = time.perf_counter() - start
            if mode == "gpu":
                log = (cwd / "simulate.log").read_text()
                device = re.findall(r"^.*(?:Using Metal device|CUDA device|Using CUDA).*", log, re.M|re.I)
                if not device:
                    raise ValueError("GPU execution missing from Jacquard log")
                record["backend_log"] = device
            (args.out / (label + ".json")).write_text(json.dumps(record, indent=2)+"\n")
            print(label, round(record["wall_s"], 3), flush=True)


if __name__ == "__main__":
    main()
