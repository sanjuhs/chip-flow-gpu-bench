"""Print paired CPU/GPU medians and ranges from the recorded sample data."""
import json
from pathlib import Path
from statistics import median

RESULTS = Path(__file__).resolve().parents[1] / "results"


def show(name, rows, metric, arm="mode"):
    times = {}
    pairs = {}
    for gpu, label in ((False, "cpu"), (True, "gpu")):
        selected = [r for r in rows if r[arm] == (int(gpu) if arm=="gpu" else label)]
        indices = [r["pair"] for r in selected]
        if len(indices) != len(set(indices)):
            raise ValueError(f"duplicate pair numbers in {name}")
        times[label] = [r[metric] for r in selected]
        pairs[label] = set(indices)
    if pairs["cpu"] != pairs["gpu"] or not pairs["cpu"]:
        raise ValueError(f"incomplete pairs in {name}")
    cpu, gpu = times["cpu"], times["gpu"]
    def fmt(values):
        return f"{median(values):.3f} [{min(values):.3f}–{max(values):.3f}]"
    print(f"| {name} | {len(cpu)} | {fmt(cpu)} | {fmt(gpu)} | {median(cpu)/median(gpu):.3f}× |")


def files(folder):
    return [json.loads(f.read_text()) for f in sorted((RESULTS/folder).glob("[0-9]*-*.json"))]


if __name__ == "__main__":
    print("| Experiment | Pairs | CPU median [range], s | GPU median [range], s | Speedup |")
    print("|---|---:|---:|---:|---:|")
    for folder in ("m4pro-sky130", "m4pro-sim-65536"):
        a = files(folder)
        show(f"M4 Pro verification, {a[0]['cycles']:,} cycles", a, "verification_wall_s")
    show("M4 Pro verification through layout checks", files("m4pro-sky130"), "wall_s")
    for path in sorted((RESULTS/"a40-logic").glob("*/samples.json"),
                       key=lambda p:int(p.parent.name.split("-")[-1])):
        data = json.loads(path.read_text())
        show(f"A40 ABC/CULS, {data['input_and_nodes']:,} AND nodes", data["samples"], "wall_s")
    if (p := RESULTS/"a40-aes-place/samples.json").exists():
        rows = json.loads(p.read_text())
        show("A40 AES global placement", rows, "placement_s")
        show("A40 AES load, placement and legalization", rows, "wall_s")
    if rows := files("a40-sky130"):
        if not all(r["quality_passed"] for r in rows):
            raise ValueError("a40-sky130 has failed physical checks")
        show("A40 SKY130 ROM through timing, DRC and LVS", rows, "wall_s", arm="gpu")
    if rows := files("a40-aes-gds"):
        show("A40 Nangate45 AES verification to GDS (quality reported separately)", rows, "wall_s")
