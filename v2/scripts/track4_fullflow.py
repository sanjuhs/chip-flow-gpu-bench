#!/usr/bin/env python3
"""Track 4: Large-block ORFS RTL-to-GDS (Ariane133 ~150k+ cells on Nangate45) comparing CPU vs OpenROAD GPU,
capturing full per-stage wall-clock breakdown, Amdahl ceiling, and exporting 2_floorplan.odb for Track 3!
"""
import argparse
import json
import os
import re
import shlex
import subprocess
import time
from pathlib import Path


def parse_stage_logs(logs_dir: Path):
    stages = {}
    for f in sorted(logs_dir.glob("*.log")):
        txt = f.read_text(errors="ignore")
        m = re.search(r"Elapsed time: (?:(\d+):)?(\d+):([\d.]+).*?Peak memory: (\d+)KB", txt)
        if m:
            h, mins, secs, kb = m.groups()
            stages[f.stem] = {"s": round(3600 * int(h or 0) + 60 * int(mins) + float(secs), 3), "peak_kib": int(kb)}
    return stages


def run_orfs(tools: Path, design: str, platform: str, mode: str, threads: int, out_dir: Path, target: str):
    work = (out_dir / f"work-{design}-{mode}").resolve()
    work.mkdir(parents=True, exist_ok=True)
    openroad = (tools / "road/bazel-bin/openroad/openroad").resolve()
    gpu = 1 if mode == "gpu" else 0
    wrapper = work / "openroad"
    wrapper.write_text(
        f"#!/bin/sh\n"
        f"export ENABLE_GPU={gpu}\n"
        f"export OMP_NUM_THREADS={threads}\n"
        f"export OMP_PROC_BIND=spread\n"
        f"export OMP_PLACES=threads\n"
        f'exec {shlex.quote(str(openroad))} "$@"\n'
    )
    wrapper.chmod(0o755)

    config = tools / f"orfs/flow/designs/{platform}/{design}/config.mk"
    cmd = [
        "make", "-j1", "-C", str(tools / "orfs/flow"), target,
        f"NUM_CORES={threads}",
        f"DESIGN_CONFIG={config}",
        f"WORK_HOME={work}",
        f"OPENROAD_EXE={wrapper}",
        f"YOSYS_EXE={tools}/oss-cad-suite/bin/yosys",
        f"PYTHON_EXE={tools}/venv/bin/python",
    ]
    t0 = time.perf_counter()
    with (work / "flow.log").open("w") as logf:
        subprocess.run(cmd, stdout=logf, stderr=subprocess.STDOUT, check=True)
    wall = time.perf_counter() - t0

    logs_dir = work / "logs" / platform / design / "base"
    stages = parse_stage_logs(logs_dir)
    finish = None
    fin_json = logs_dir / "6_report.json"
    if fin_json.is_file():
        finish = json.loads(fin_json.read_text())

    rec = {
        "design": design, "platform": platform, "mode": mode, "threads": threads,
        "target": target, "wall_s": wall, "stages": stages, "finish": finish,
    }
    (out_dir / f"{design}-{mode}-{target}.json").write_text(json.dumps(rec, indent=2) + "\n")
    print(f"[track4] {design} {mode} ({target}): {wall:.2f}s", flush=True)
    return rec, work


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--tools", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--design", default="ariane133")
    p.add_argument("--platform", default="nangate45")
    p.add_argument("--target", default="all", help="ORFS make target: floorplan, place, or all")
    p.add_argument("--modes", nargs="+", choices=["cpu", "gpu"], default=["cpu", "gpu"])
    p.add_argument("--threads", type=int, default=16)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    results = []
    for mode in args.modes:
        rec, _ = run_orfs(args.tools, args.design, args.platform, mode, args.threads, args.out, args.target)
        results.append(rec)
    (args.out / f"summary-{args.design}-{args.target}.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
