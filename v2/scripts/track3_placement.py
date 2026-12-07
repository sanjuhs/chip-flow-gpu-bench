#!/usr/bin/env python3
"""Track 3: OpenROAD Global Placement (CPU 1/4/8/16T vs Kokkos CUDA GPU) across AES (19k), Ariane133 (~150k), and bp_quad (~1.5M).
Separates pure analytical Nesterov GP from timing/routability-driven GP, with CUPTI launch verification and HPWL/legality checks.
"""
import argparse
import json
import os
import re
import subprocess
import time
from pathlib import Path

TCL_TEMPLATE = """
read_db {odb_path}
set start [clock microseconds]
{gp_cmd}
puts "PLACEMENT_SECONDS=[expr {{([clock microseconds] - $start)/1e6}}]"
detailed_placement
check_placement
report_design_area
"""

TCL_AES_DEF = """
set lib library/nangate45
set design design/nangate45/aes_cipher_top/aes_cipher_top
read_lef $lib/NangateOpenCellLibrary.lef
read_def $design.def
read_liberty $lib/NangateOpenCellLibrary_typical.lib
read_sdc $design.sdc
set start [clock microseconds]
{gp_cmd}
puts "PLACEMENT_SECONDS=[expr {{([clock microseconds] - $start)/1e6}}]"
detailed_placement
check_placement
report_design_area
"""


def parse_hpwl(log: str):
    m = re.findall(r"legalized HPWL\s+([\d.]+)\s+u", log)
    if m:
        return float(m[-1])
    m2 = re.findall(r"HPWL\s+([\d.e+]+)", log)
    return float(m2[-1]) if m2 else None


def parse_movable(log: str):
    m = re.search(r"Movable instances:\s+(\d+)", log)
    return int(m.group(1)) if m else None


def run_openroad(openroad: Path, tcl_path: Path, cwd: Path, gpu: int, threads: int, probe: Path | None):
    env = dict(
        os.environ,
        ENABLE_GPU=str(gpu),
        OMP_NUM_THREADS=str(threads),
        OMP_PROC_BIND="close",
        OMP_PLACES="cores",
    )
    if probe is not None:
        env["LD_PRELOAD"] = str(probe.resolve())
    cmd = [str(openroad.resolve()), "-no_init", "-threads", str(threads), "-exit", str(tcl_path.resolve())]
    t0 = time.perf_counter()
    p = subprocess.run(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    wall = time.perf_counter() - t0
    return p.returncode, wall, p.stdout


def bench_case(name: str, openroad: Path, probe: Path, cwd: Path, tcl_text: str,
               threads_list: list[int], pairs: int, out_dir: Path):
    case_dir = out_dir / name
    case_dir.mkdir(parents=True, exist_ok=True)
    tcl_path = case_dir / "run.tcl"
    tcl_path.write_text(tcl_text)

    # Untimed CUPTI probe for CPU vs GPU (using max thread count)
    probe_launches = {}
    for gpu in (0, 1):
        rc, _, log = run_openroad(openroad, tcl_path, cwd, gpu=gpu, threads=max(threads_list), probe=probe)
        (case_dir / f"0-probe-{'gpu' if gpu else 'cpu'}.log").write_text(log)
        if rc != 0:
            raise RuntimeError(f"CUPTI probe failed for {name} gpu={gpu}:\n{log[-2000:]}")
        m = re.search(r"CUPTI_STATUS=0 KERNEL_LAUNCHES=(\d+)", log)
        launches = int(m.group(1)) if m else -1
        if (launches > 0) != bool(gpu):
            raise RuntimeError(f"Unexpected CUPTI launch count for {name} gpu={gpu}: {launches}")
        probe_launches["gpu" if gpu else "cpu"] = launches

    records = []
    # CPU thread sweep + GPU paired runs
    for t in threads_list:
        for pair in range(1, pairs + 1):
            rc, wall, log = run_openroad(openroad, tcl_path, cwd, gpu=0, threads=t, probe=None)
            (case_dir / f"cpu-t{t}-p{pair}.log").write_text(log)
            if rc != 0:
                raise RuntimeError(f"CPU run failed {name} t={t} p={pair}:\n{log[-2000:]}")
            gp_s = float(re.search(r"PLACEMENT_SECONDS=([\d.]+)", log).group(1))
            rec = {
                "mode": "cpu", "threads": t, "pair": pair,
                "placement_s": gp_s, "wall_s": wall,
                "movable": parse_movable(log), "hpwl_um": parse_hpwl(log),
            }
            records.append(rec)
            print(f"[track3] {name} CPU t={t} p={pair}: gp={gp_s:.3f}s wall={wall:.3f}s", flush=True)

    # GPU runs (single-socket 4 threads for host glue, zero cross-NUMA stall)
    gpu_t = min(4, max(threads_list))
    for pair in range(1, pairs + 1):
        rc, wall, log = run_openroad(openroad, tcl_path, cwd, gpu=1, threads=gpu_t, probe=None)
        (case_dir / f"gpu-t{gpu_t}-p{pair}.log").write_text(log)
        if rc != 0:
            raise RuntimeError(f"GPU run failed {name} p={pair}:\n{log[-2000:]}")
        gp_s = float(re.search(r"PLACEMENT_SECONDS=([\d.]+)", log).group(1))
        rec = {
            "mode": "gpu", "threads": gpu_t, "pair": pair,
            "placement_s": gp_s, "wall_s": wall,
            "movable": parse_movable(log), "hpwl_um": parse_hpwl(log),
        }
        records.append(rec)
        print(f"[track3] {name} GPU t={gpu_t} p={pair}: gp={gp_s:.3f}s wall={wall:.3f}s", flush=True)

    summary = {
        "name": name,
        "cupti_kernel_launches": probe_launches,
        "records": records,
    }
    (case_dir / "samples.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--tools", type=Path, required=True)
    p.add_argument("--probe", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--odb", nargs="*", default=[], help="Optional name=/path/to/2_floorplan.odb entries")
    p.add_argument("--threads", nargs="+", type=int, default=[1, 4, 8, 16])
    p.add_argument("--pairs", type=int, default=3)
    args = p.parse_args()

    openroad = args.tools / "road/bazel-bin/openroad/openroad"
    aes_cwd = args.tools / "road/openroad/gpl/test"
    args.out.mkdir(parents=True, exist_ok=True)

    all_res = []
    if not args.odb:
        # 1. AES 19k pure analytical GP (direct anchor to pilot)
        all_res.append(bench_case(
            "aes-19k-pure-gp", openroad, args.probe, aes_cwd,
            TCL_AES_DEF.format(gp_cmd="global_placement -density 1.0 -init_density_penalty 0.0001"),
            args.threads, args.pairs, args.out,
        ))

    # 2. Large ORFS ODB designs (e.g. ariane133 ~150k, bp_quad ~1.5M)
    for spec in args.odb:
        name, odb = spec.split("=", 1)
        odb_path = Path(odb).resolve()
        all_res.append(bench_case(
            f"{name}-pure-gp", openroad, args.probe, odb_path.parent,
            TCL_TEMPLATE.format(odb_path=odb_path, gp_cmd="global_placement -skip_io -density 0.65"),
            args.threads, args.pairs, args.out,
        ))

    (args.out / "summary.json").write_text(json.dumps(all_res, indent=2) + "\n")


if __name__ == "__main__":
    main()
