"""Time the pinned, user-supplied MiniROM reference grader. Export timings only."""
import argparse
import collections
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

PIN = "2204a1ffbf03214a7e4b9cfe255806ba014f1d5a"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    checkout = args.checkout.resolve()
    head = subprocess.check_output(["git", "-C", checkout, "rev-parse", "HEAD"], text=True).strip()
    if head != PIN or subprocess.check_output(["git", "-C", checkout, "status", "--porcelain"]):
        parser.error("expected a clean checkout of the pinned MiniROM revision")
    sys.path.insert(0, str(checkout))
    from mrb import grader, romspec
    from mrb.reference import reference_solution
    original = romspec.run
    rows = []
    for question_path in sorted(checkout.glob("questions/*/*/question.json")):
        q = json.loads(question_path.read_text())
        seconds = collections.defaultdict(float)
        calls = collections.Counter()
        def observed(cmd, *args, **kwargs):
            start = time.perf_counter()
            try:
                return original(cmd, *args, **kwargs)
            finally:
                tool = Path(cmd[0]).name
                seconds[tool] += time.perf_counter() - start
                calls[tool] += 1
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)/"workspace"
            shutil.copytree(question_path.parent/"workspace", ws)
            for name, content in reference_solution(q).items():
                (ws/name).write_text(content)
            with patch.object(romspec, "run", observed), patch.object(grader, "run", observed):
                start = time.perf_counter()
                r = grader.grade(q, str(ws))
                elapsed = time.perf_counter() - start
        rows.append(dict(case=len(rows)+1, split=question_path.parts[-3], solved=r["solved"],
                         wall_s=elapsed, subprocess_s=dict(seconds), calls=dict(calls)))
    with args.out.open("x") as f:
        json.dump(dict(commit=PIN, cases=rows), f, indent=2)
        f.write("\n")
    print(f"{sum(r['solved'] for r in rows)}/{len(rows)} reference cases solved")


if __name__ == "__main__":
    main()
