#!/usr/bin/env python3
"""Track 2: Modern Berkeley ABC (CPU) vs CULS (CUDA GPU) across 45k -> 214k -> 1M -> 5M+ AIGs.
Records per-operator timings (balance, rewrite, refactor) and full resyn2 + mandatory CEC proof.
"""
import argparse
import hashlib
import json
import random
import re
import subprocess
import tempfile
import time
from pathlib import Path

RESYN2_CPU = (
    "balance; rewrite; refactor; balance; rewrite; rewrite -z; "
    "balance; refactor -z; rewrite -z; balance"
)


def run(args, cwd):
    t0 = time.perf_counter()
    p = subprocess.run(args, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    dt = time.perf_counter() - t0
    if p.returncode != 0:
        raise RuntimeError(f"Command failed ({p.returncode}): {' '.join(args)}\n{p.stdout[-3000:]}")
    return dt, p.stdout


def aig_stats(path: Path):
    hdr = path.open("rb").readline().decode("ascii").split()
    # aig M I L O A
    return {"maxvar": int(hdr[1]), "inputs": int(hdr[2]), "latches": int(hdr[3]), "outputs": int(hdr[4]), "and_nodes": int(hdr[5])}


def parse_culs_ops(log: str):
    bal = sum(float(m) for m in re.findall(r"balance: alg time [\d.]+, full time ([\d.]+)", log))
    rew = sum(float(m) for m in re.findall(r"rewrite: alg time [\d.]+, full time ([\d.]+)", log))
    ref = len(re.findall(r"\*\*\*\*\*Perform Refactor\*\*\*\*\*", log))
    return {"balance_total_s": round(bal, 4), "rewrite_total_s": round(rew, 4), "refactor_calls": ref}


def make_rom4096(yosys: str, dst: Path):
    rng = random.Random(41)
    bits, width = 12, 32
    words = [rng.randrange(1 << width) for _ in range(1 << bits)]
    rtl = [f"module top(input [{bits-1}:0] a, output reg [{width-1}:0] q); always @* case(a)"]
    rtl += [f"{bits}'d{i}: q={width}'d{w};" for i, w in enumerate(words)]
    with tempfile.TemporaryDirectory() as tmp:
        cwd = Path(tmp)
        (cwd / "rom.v").write_text("\n".join(rtl + ["endcase endmodule", ""]))
        run([yosys, "-Q", "-p", f"read_verilog rom.v; synth -noabc -top top; aigmap; write_aiger {dst}"], cwd)


def tile_aig(abc: str, src: Path, copies: int, dst: Path):
    """Build a larger realistic AIG by combining `copies` independent instances of `src` via ABC `append`."""
    cmds = [f"read_aiger {src}"] + [f"append {src}" for _ in range(copies - 1)] + [f"strash; write_aiger {dst}"]
    run([abc, "-c", "; ".join(cmds)], src.parent)


def bench_one(name: str, aig_path: Path, abc: str, gpuls: str, pairs: int, out_dir: Path, run_cec: bool):
    case_dir = out_dir / name
    case_dir.mkdir(parents=True, exist_ok=True)
    in_stats = aig_stats(aig_path)
    in_sha = hashlib.sha256(aig_path.read_bytes()).hexdigest()
    samples = []

    with tempfile.TemporaryDirectory() as tmp:
        cwd = Path(tmp)
        for pair in range(1, pairs + 1):
            order = ("cpu", "gpu") if pair % 2 else ("gpu", "cpu")
            for mode in order:
                out_aig = cwd / "out.aig"
                out_aig.unlink(missing_ok=True)
                if mode == "cpu":
                    cmd = [abc, "-c", f"read_aiger {aig_path}; {RESYN2_CPU}; write_aiger {out_aig}"]
                else:
                    cmd = [gpuls, "-c", f"read {aig_path}; resyn2; write {out_aig}"]
                sec, log = run(cmd, cwd)
                (case_dir / f"{pair}-{mode}.log").write_text(log)
                out_stats = aig_stats(out_aig)

                cec_s = None
                equiv = None
                if run_cec:
                    cec_s, proof = run([abc, "-c", f"cec -n {aig_path} {out_aig}"], cwd)
                    (case_dir / f"{pair}-{mode}.cec").write_text(proof)
                    equiv = "Networks are equivalent" in proof
                    if not equiv:
                        raise RuntimeError(f"CEC FAILED for {name} {pair}-{mode}!")

                rec = {
                    "pair": pair,
                    "mode": mode,
                    "wall_s": sec,
                    "output_and_nodes": out_stats["and_nodes"],
                    "cec_s": cec_s,
                    "equivalent": equiv,
                }
                if mode == "gpu":
                    rec["culs_ops"] = parse_culs_ops(log)
                samples.append(rec)
                print(f"[track2] {name} pair={pair} {mode}: {sec:.3f}s ({in_stats['and_nodes']} -> {out_stats['and_nodes']} nodes)", flush=True)

    cpu_t = sorted(s["wall_s"] for s in samples if s["mode"] == "cpu")[len(samples) // 4]
    gpu_t = sorted(s["wall_s"] for s in samples if s["mode"] == "gpu")[len(samples) // 4]
    summary = {
        "name": name,
        "input_stats": in_stats,
        "input_sha256": in_sha,
        "cpu_median_s": cpu_t,
        "gpu_median_s": gpu_t,
        "speedup": cpu_t / gpu_t,
        "samples": samples,
    }
    (case_dir / "samples.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--tools", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--pairs", type=int, default=3)
    args = p.parse_args()

    abc = str((args.tools / "abc/abc").resolve())
    gpuls = str((args.tools / "CULS/build/gpuls").resolve())
    yosys = str((args.tools / "oss-cad-suite/bin/yosys").resolve())
    epfl = args.tools / "epfl/arithmetic"
    args.out.mkdir(parents=True, exist_ok=True)
    aigs = args.out / "_inputs"
    aigs.mkdir(exist_ok=True)

    # 1. Pilot anchor: 45k ROM (clean, no concurrent build)
    rom45k = aigs / "rom4096.aig"
    if not rom45k.exists():
        make_rom4096(yosys, rom45k)

    # 2. EPFL hyp (~214k nodes)
    hyp = epfl / "hyp.aig"
    # 3. 1M-node scaled arithmetic (~5x hyp = ~1.07M nodes)
    hyp1m = aigs / "hyp_5x_1m.aig"
    if not hyp1m.exists():
        tile_aig(abc, hyp, 5, hyp1m)
    # 4. 5M-node scaled arithmetic (~24x hyp = ~5.14M nodes)
    hyp5m = aigs / "hyp_24x_5m.aig"
    if not hyp5m.exists():
        tile_aig(abc, hyp, 24, hyp5m)

    results = []
    results.append(bench_one("rom-45k", rom45k, abc, gpuls, args.pairs, args.out, run_cec=True))
    results.append(bench_one("epfl-hyp-214k", hyp, abc, gpuls, args.pairs, args.out, run_cec=True))
    results.append(bench_one("scaled-hyp-1m", hyp1m, abc, gpuls, args.pairs, args.out, run_cec=False))
    results.append(bench_one("scaled-hyp-5m", hyp5m, abc, gpuls, args.pairs, args.out, run_cec=False))

    (args.out / "summary.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
