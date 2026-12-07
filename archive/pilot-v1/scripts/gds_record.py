"""Measure the verification-to-GDS interval for a completed Linux ORFS AES run."""
import argparse
import datetime
import hashlib
import json
import re
import subprocess
from pathlib import Path


def birth_time(path):
    # GNU stat exposes the log creation time on the RunPod overlay filesystem.
    timestamp = subprocess.check_output(["stat", "-c", "%w", str(path)], text=True).strip()
    match = re.fullmatch(r"(.+\.\d{6})\d* ([+-]\d{4})", timestamp)
    if not match:
        raise ValueError(f"Linux file creation time is unavailable for {path}")
    return datetime.datetime.strptime(" ".join(match.groups()), "%Y-%m-%d %H:%M:%S.%f %z").timestamp()


def read_stages(logs):
    durations = {}
    for path in sorted(logs.glob("*.log")):
        # Physical checks start after stream-out. A canceled check can also print a timer.
        if path.stem in {"6_drc", "6_lvs"}:
            continue
        timer = re.search(r"Elapsed time: (?:(\d+):)?(\d+):([\d.]+).*?Peak memory: (\d+)KB",
                          path.read_text())
        if timer:
            hours, minutes, seconds, kib = timer.groups()
            elapsed = 3600 * int(hours or 0) + 60 * int(minutes) + float(seconds)
            durations[path.stem] = {"s": elapsed, "peak_kib": int(kib)}
    return durations


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm_dir", type=Path, help="one work/1-cpu or work/1-gpu directory")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    run = args.arm_dir
    stage = Path("nangate45/aes/base")
    gds = run / "results" / stage / "6_final.gds"
    logs = run / "logs" / stage
    start = birth_time(run / "iverilog.log")
    end = gds.stat().st_mtime_ns / 1e9
    if not gds.stat().st_size or end <= start or "known answer passed" not in (run / "vvp.log").read_text():
        raise ValueError("missing successful functional check or GDS endpoint")
    pair, mode = run.name.split("-")
    record = dict(mode=mode, pair=int(pair), wall_s=end-start, started_unix=start, gds_written_unix=end,
                  gds_sha256=hashlib.sha256(gds.read_bytes()).hexdigest(), known_answer_passed=True,
                  stage=read_stages(logs), finish=json.loads((logs / "6_report.json").read_text()),
                  route=json.loads((logs / "5_2_route.json").read_text()))
    with args.out.open("x") as out:
        json.dump(record, out, indent=2)
        out.write("\n")


if __name__ == "__main__":
    main()
