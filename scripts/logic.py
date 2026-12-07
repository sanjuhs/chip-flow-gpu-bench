"""Benchmark CPU ABC and CUDA CULS resynthesis from an identical combinational AIG."""
import argparse
import hashlib
import json
import random
import subprocess
import tempfile
import time
from pathlib import Path

CPU = ("balance; rewrite; refactor; balance; rewrite; rewrite -z; "
       "balance; refactor -z; rewrite -z; balance")
SMALL = bytes.fromhex("63 17 c4 81 09 fa 2d 56 b0 7e 45 93 d8 3b a6 0c")


def run(args, cwd):
    start = time.perf_counter()
    p = subprocess.run(args, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    seconds = time.perf_counter() - start
    if p.returncode:
        raise RuntimeError(p.stdout[-3000:])
    return seconds, p.stdout


def nodes(path):
    return int(path.open("rb").readline().split()[5])


def measure(bits, pairs, gpuls, out):
    label = f"rom-{1<<bits}"
    result = out / label
    result.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        cwd = Path(tmp)
        rng = random.Random(41)
        words = SMALL if bits == 4 else [rng.randrange(1 << 32) for _ in range(1 << bits)]
        width = 8 if bits == 4 else 32
        rtl = [f"module top(input [{bits-1}:0] a, output reg [{width-1}:0] q); always @* case(a)"]
        rtl += [f"{bits}'d{i}: q={width}'d{w};" for i, w in enumerate(words)]
        (cwd/"rom.v").write_text("\n".join(rtl+["endcase endmodule", ""]))
        prep, _ = run(["yosys", "-Q", "-p", "read_verilog rom.v; synth -noabc -top top; "
                       "aigmap; write_aiger in.aig"], cwd)
        design = cwd/"in.aig"
        shots = []
        for i in range(pairs):
            for mode in (("cpu","gpu") if i%2==0 else ("gpu","cpu")):
                path = cwd / "out.aig"
                path.unlink(missing_ok=True)
                tool = "berkeley-abc" if mode == "cpu" else gpuls
                script = CPU if mode == "cpu" else "resyn2"
                sec, log = run([tool, "-c", f"read in.aig; {script}; write out.aig"], cwd)
                (result/f"{i+1}-{mode}.log").write_text(log)
                if not path.is_file() or nodes(path) <= 0:
                    raise ValueError("no usable output AIG")
                cec_s, proof = run(["berkeley-abc", "-c", "cec -n in.aig out.aig"], cwd)
                (result/f"{i+1}-{mode}.cec").write_text(proof)
                if "Networks are equivalent" not in proof:
                    raise ValueError(proof)
                shots.append(dict(pair=i+1, mode=mode, wall_s=sec, cec_s=cec_s,
                                  output_and_nodes=nodes(path), equivalent=True))
        (result/"samples.json").write_text(json.dumps(dict(
            address_bits=bits, width=width, input_and_nodes=nodes(design),
            input_sha256=hashlib.sha256(design.read_bytes()).hexdigest(),
            yosys_prep_s=prep, samples=shots), indent=2)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gpuls", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--bits", nargs="+", type=int, default=[4, 10, 12])
    p.add_argument("--pairs", type=int, default=3)
    args = p.parse_args()
    args.out.mkdir(parents=True)
    for b in args.bits:
        measure(b, args.pairs, str(args.gpuls.resolve()), args.out)
