"""Clean RTL-to-GDS, DRC and LVS runs on one Linux host with CUDA placement on/off."""
import argparse
import json
import shlex
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from flow import ROOT, check_trace, timed

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("tools", type=Path, help="directory populated by setup_orfs.sh")
p.add_argument("openroad", type=Path, help="GPU-enabled executable, same one for both arms")
p.add_argument("out", type=Path)
p.add_argument("--design", choices=["rom", "aes"], default="rom")
p.add_argument("--gds-only", action="store_true", help="finish at GDS and report timing; run layout checks separately")
p.add_argument("--modes", choices=["cpu", "gpu"], nargs="+", default=["cpu", "gpu"])
p.add_argument("--pairs", type=int, default=3)
a = p.parse_args()
a.out.mkdir(parents=True)
tools = a.tools.resolve()
aes = a.design == "aes"
platform = "nangate45" if aes else "sky130hd"
config = tools/"orfs/flow/designs/nangate45/aes/config.mk" if aes else ROOT/"design/orfs.mk"
src = tools/"orfs/flow/designs/src/aes"
for pair in range(1, a.pairs+1):
    for mode in (a.modes if pair % 2 else reversed(a.modes)):
        gpu = int(mode == "gpu")
        label = f"{pair}-{'gpu' if gpu else 'cpu'}"
        work = a.out.resolve() / "work" / label
        work.mkdir(parents=True)
        wrapper = work / "openroad"
        wrapper.write_text(f'#!/bin/sh\nENABLE_GPU={gpu} exec {shlex.quote(str(a.openroad.resolve()))} "$@"\n')
        wrapper.chmod(0o755)
        targets = ["all"]
        if not a.gds_only:
            targets.append("drc")
            if not aes:
                targets.append("lvs")
        cmd = ["make", "-j1", "-C", str(tools/"orfs/flow"), *targets,
               "NUM_CORES=4", f"DESIGN_CONFIG={config}", f"WORK_HOME={work}",
               f"OPENROAD_EXE={wrapper}", f"YOSYS_EXE={tools}/oss-cad-suite/bin/yosys",
               f"PYTHON_EXE={tools}/venv/bin/python"]
        start = time.perf_counter()
        if aes:
            compile_args = ["iverilog", "-g2012", "-I", str(src), "-s", "aes_tb", "-o", "sim",
                            str(ROOT/"design/aes_tb.v"), *map(str, sorted(src.glob("*.v")))]
            timed(compile_args, work, "iverilog.log")
            timed(["vvp", "sim"], work, "vvp.log")
            trace = None
            if "AES-128 known answer passed" not in (work/"vvp.log").read_text():
                raise ValueError("AES functional check missing")
        else:
            timed(["iverilog", "-g2012", "-s", "tb", "-o", "sim", str(ROOT/"design/tb.v"),
                   str(ROOT/"design/rom.v")], work, "iverilog.log")
            timed(["vvp", "sim", "+cycles=4096"], work, "vvp.log")
            trace = check_trace(work/"cpu.vcd", 4096)
        verify = time.perf_counter()-start
        with (work/"flow.log").open("w") as stream:
            subprocess.run(cmd, stdout=stream, stderr=subprocess.STDOUT, check=True)
        wall = time.perf_counter()-start
        logs = work/"logs"/platform/a.design/"base"
        reports = work/"reports"/platform/a.design/"base"
        output = work/"results"/platform/a.design/"base"
        if not (output/"6_final.gds").stat().st_size:
            raise ValueError("missing final layout")
        metrics = json.loads((logs/"6_report.json").read_text())
        drc = None if a.gds_only else len(ET.parse(reports/"6_drc.lyrdb").findall(".//items/item"))
        lvs = None if aes or a.gds_only else "Congratulations! Netlists match." in (logs/"6_lvs.log").read_text()
        quality = (drc == 0 and (aes or lvs) and metrics["finish__timing__setup__ws"] >= 0
                   and metrics["finish__timing__hold__ws"] >= 0)
        record = dict(pair=pair, gpu=gpu, wall_s=wall, boundary="gds" if a.gds_only else "physical checks",
                      verification_s=verify, samples_sha256=trace,
                      drc_errors=drc, lvs_match=lvs, quality_passed=None if a.gds_only else quality, metrics=metrics)
        (a.out/(label+".json")).write_text(json.dumps(record, indent=2)+"\n")
        print(label, wall, quality, flush=True)
