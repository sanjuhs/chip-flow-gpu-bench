"""Time global placement in one GPU-enabled OpenROAD build on matched AES inputs."""
import argparse
import json
import os
import re
import subprocess
import time
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("openroad", type=Path)
p.add_argument("source", type=Path)
p.add_argument("probe", type=Path, help="compiled launch_count.so")
p.add_argument("out", type=Path)
p.add_argument("--pairs", type=int, default=3)
a = p.parse_args()
a.out.mkdir(parents=True)
cmd = [str(a.openroad.resolve()), "-no_init", "-threads", "4", "-exit",
       str(Path(__file__).with_name("placement.tcl").resolve())]
cwd = a.source / "openroad/gpl/test"
records = []
for i in range(a.pairs+1):
    for gpu in ((0,1) if i%2 else (1,0)):
        env = dict(os.environ, ENABLE_GPU=str(gpu))
        if i == 0:
            env["LD_PRELOAD"] = str(a.probe.resolve())
        before = time.perf_counter()
        r = subprocess.run(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True)
        wall = time.perf_counter()-before
        (a.out/f"{i}-{'gpu' if gpu else 'cpu'}.log").write_text(r.stdout)
        r.check_returncode()
        if i == 0:
            probe = re.search(r"CUPTI_STATUS=0 KERNEL_LAUNCHES=(\d+)",r.stdout)
            if not probe or (int(probe[1]) > 0) != bool(gpu):
                raise RuntimeError("CUDA launch probe failed")
        else:
            seconds = float(re.search(r"PLACEMENT_SECONDS=([\d.]+)",r.stdout)[1])
            records.append(dict(pair=i,mode="gpu" if gpu else "cpu", placement_s=seconds,
                                wall_s=wall, legal=True))
            (a.out/"samples.json").write_text(json.dumps(records,indent=2)+"\n")
