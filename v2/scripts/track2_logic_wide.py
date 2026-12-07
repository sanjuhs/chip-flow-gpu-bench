#!/usr/bin/env python3
"""Generate genuine disjoint-input wide AIGs (1M and 5M AND nodes, depth 274) from EPFL multiplier.aig
and benchmark modern Berkeley ABC (-O3) vs CULS (CUDA sm_90) cleanly with per-op breakdown.
"""
import argparse
import hashlib
import json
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
        raise RuntimeError(f"Failed ({p.returncode}): {' '.join(args)}\n{p.stdout[-3000:]}")
    return dt, p.stdout


def aig_stats(path: Path):
    hdr = path.open("rb").readline().decode("ascii").split()
    return {"maxvar": int(hdr[1]), "inputs": int(hdr[2]), "latches": int(hdr[3]), "outputs": int(hdr[4]), "and_nodes": int(hdr[5])}


def parse_culs_ops(log: str):
    bal = sum(float(m) for m in re.findall(r"balance: alg time [\d.]+, full time ([\d.]+)", log))
    rew = sum(float(m) for m in re.findall(r"rewrite: alg time [\d.]+, full time ([\d.]+)", log))
    return {"balance_total_s": round(bal, 4), "rewrite_total_s": round(rew, 4)}


def decode_aiger_binary(path: Path):
    """Parse binary AIGER (L=0) into (I, outputs, ands) where ands is list of (lhs_var, rhs0, rhs1)."""
    data = path.read_bytes()
    nl = data.index(b"\n")
    hdr = data[:nl].decode("ascii").split()
    assert hdr[0] == "aig"
    M, I, L, O, A = map(int, hdr[1:6])
    assert L == 0, "Expected combinational AIG (L=0)"
    pos = nl + 1
    outputs = []
    for _ in range(O):
        nl2 = data.index(b"\n", pos)
        outputs.append(int(data[pos:nl2]))
        pos = nl2 + 1

    def read_uvarint():
        nonlocal pos
        x = 0
        shift = 0
        while True:
            b = data[pos]
            pos += 1
            x |= (b & 0x7F) << shift
            if not (b & 0x80):
                return x
            shift += 7

    ands = []
    for idx in range(A):
        lhs = 2 * (I + 1 + idx)
        d0 = read_uvarint()
        d1 = read_uvarint()
        rhs0 = lhs - d0
        rhs1 = rhs0 - d1
        ands.append((lhs, rhs0, rhs1))
    return I, outputs, ands


def write_tiled_aiger_binary(src: Path, copies: int, dst: Path):
    """Tile `copies` disjoint instances of `src` with distinct primary inputs (no strash collapse)."""
    I, outputs, ands = decode_aiger_binary(src)
    A = len(ands)
    total_I = I * copies
    total_O = len(outputs) * copies
    total_A = A * copies
    total_M = total_I + total_A

    def map_lit(lit: int, c: int) -> int:
        if lit <= 1:
            return lit
        v = lit >> 1
        inv = lit & 1
        if v <= I:
            new_v = c * I + v
        else:
            and_idx = v - (I + 1)
            new_v = total_I + c * A + and_idx + 1
        return (new_v << 1) | inv

    def encode_uvarint(x: int, buf: bytearray):
        while x >= 0x80:
            buf.append((x & 0x7F) | 0x80)
            x >>= 7
        buf.append(x)

    out_buf = bytearray()
    out_buf.extend(f"aig {total_M} {total_I} 0 {total_O} {total_A}\n".encode("ascii"))
    for c in range(copies):
        for o in outputs:
            out_buf.extend(f"{map_lit(o, c)}\n".encode("ascii"))
    for c in range(copies):
        for lhs, r0, r1 in ands:
            nlhs = map_lit(lhs, c)
            nr0 = map_lit(r0, c)
            nr1 = map_lit(r1, c)
            if nr0 < nr1:
                nr0, nr1 = nr1, nr0
            encode_uvarint(nlhs - nr0, out_buf)
            encode_uvarint(nr0 - nr1, out_buf)
    dst.write_bytes(bytes(out_buf))


def bench_one(name: str, aig_path: Path, abc: str, gpuls: str, pairs: int, out_dir: Path):
    case_dir = out_dir / name
    case_dir.mkdir(parents=True, exist_ok=True)
    in_stats = aig_stats(aig_path)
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
                rec = {"pair": pair, "mode": mode, "wall_s": sec, "output_and_nodes": out_stats["and_nodes"]}
                if mode == "gpu":
                    rec["culs_ops"] = parse_culs_ops(log)
                samples.append(rec)
                print(f"[track2-wide] {name} pair={pair} {mode}: {sec:.3f}s ({in_stats['and_nodes']} -> {out_stats['and_nodes']} nodes)", flush=True)

    cpu_t = sorted(s["wall_s"] for s in samples if s["mode"] == "cpu")[len(samples) // 4]
    gpu_t = sorted(s["wall_s"] for s in samples if s["mode"] == "gpu")[len(samples) // 4]
    summary = {
        "name": name, "input_stats": in_stats,
        "cpu_median_s": cpu_t, "gpu_median_s": gpu_t,
        "speedup": cpu_t / gpu_t, "samples": samples,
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
    mult = args.tools / "epfl/arithmetic/multiplier.aig"
    aigs = args.out / "_inputs_wide"
    aigs.mkdir(parents=True, exist_ok=True)

    m1m = aigs / "mult_40x_1.08m.aig"
    m5m = aigs / "mult_185x_5.01m.aig"
    if not m1m.exists():
        write_tiled_aiger_binary(mult, 40, m1m)
    if not m5m.exists():
        write_tiled_aiger_binary(mult, 185, m5m)

    res = [
        bench_one("wide-mult-1.08m", m1m, abc, gpuls, args.pairs, args.out),
        bench_one("wide-mult-5.01m", m5m, abc, gpuls, args.pairs, args.out),
    ]
    (args.out / "summary_wide.json").write_text(json.dumps(res, indent=2) + "\n")


if __name__ == "__main__":
    main()
