"""Measure reference-grading throughput at one and four CPU workers."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import sys
import time

from profile_minirom import PIN


def grade_staged(job):
    from mrb.grader import grade
    question, staged = job
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp)/"workspace"
        shutil.copytree(staged, ws)
        return grade(question, str(ws))["solved"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("checkout", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--pairs", type=int, default=3)
    a = p.parse_args()
    checkout = a.checkout.resolve()
    head = subprocess.check_output(["git", "-C", checkout, "rev-parse", "HEAD"], text=True).strip()
    if head != PIN or subprocess.check_output(["git", "-C", checkout, "status", "--porcelain"]):
        p.error("expected the clean pinned checkout")
    sys.path.insert(0, str(checkout))
    from mrb.reference import reference_solution
    records = []
    with tempfile.TemporaryDirectory() as tmp, a.out.open("x") as out:
        cases = []
        for i, f in enumerate(sorted(checkout.glob("questions/*/*/question.json"))):
            q = json.loads(f.read_text())
            ws = Path(tmp)/str(i)
            shutil.copytree(f.parent/"workspace", ws)
            for name, content in reference_solution(q).items():
                (ws/name).write_text(content)
            cases.append((q, str(ws)))
        if not cases:
            raise ValueError("no reference cases found")
        for pair in range(1, a.pairs + 1):
            for workers in ((1, 4) if pair % 2 else (4, 1)):
                start = time.perf_counter()
                with ProcessPoolExecutor(max_workers=workers) as pool:
                    solved = list(pool.map(grade_staged, cases))
                elapsed = time.perf_counter()-start
                records.append(dict(pair=pair, workers=workers, wall_s=elapsed,
                                    solved=sum(solved), cases=len(cases)))
                if not all(solved):
                    raise RuntimeError("at least one reference solution failed")
                print(workers, elapsed, flush=True)
        json.dump(dict(commit=PIN, samples=records), out, indent=2)
        out.write("\n")


if __name__ == "__main__":
    main()
