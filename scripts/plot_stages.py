"""Plot matched ORFS wall times from the published data. Requires Matplotlib."""
import json
from pathlib import Path
import re
from statistics import median
import tarfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from summary import RESULTS, files


def rom_stage_times():
    samples = {mode: {} for mode in ("cpu", "gpu")}
    with tarfile.open(RESULTS / "a40-sky130/tool-logs.tar.gz") as archive:
        for member in archive:
            path = Path(member.name)
            if "logs" not in path.parts or path.suffix != ".log":
                continue
            mode = path.parts[0].split("-")[1]
            log = archive.extractfile(member).read()
            match = re.search(rb"Elapsed time: (?:(\d+):)?(\d+):([\d.]+)", log)
            if match:
                hours, minutes, seconds = match.groups()
                elapsed = 3600 * int(hours or 0) + 60 * int(minutes) + float(seconds)
                samples[mode].setdefault(path.stem, []).append(elapsed)
    return {mode: {key: median(values) for key, values in stages.items()}
            for mode, stages in samples.items()}


def panel(ax, title, modes, total_label):
    groups = [("total", total_label), ("3_3_place_gp", "Global placement"),
              ("5_2_route", "Detailed routing")]
    limit = max(x["total"] for x in modes.values()) * 1.22
    for i, (mode, label, color) in enumerate([
        ("cpu", "CPU placement", "#415168"), ("gpu", "CUDA placement", "#087970")
    ]):
        positions = [index + (i - 0.5) * 0.35 for index in range(len(groups))]
        values = [modes[mode][key] for key, _ in groups]
        bars = ax.barh(positions, values, 0.31, color=color, label=label)
        ax.bar_label(bars, labels=[f"{value:.1f}" for value in values], padding=4, fontsize=10)
    ax.set_yticks(range(len(groups)), [label for _, label in groups])
    ax.invert_yaxis()
    ax.set_xlim(0, limit)
    ax.set_xlabel("Elapsed seconds")
    ax.set_title(title, loc="left", weight="bold", pad=12, fontsize=12)
    ax.spines[["left", "right", "top"]].set_visible(False)
    ax.tick_params(axis="y", length=0, pad=8)


def main():
    rom = rom_stage_times()
    for mode, gpu in (("cpu", 0), ("gpu", 1)):
        rom[mode]["total"] = median(row["wall_s"] for row in files("a40-sky130") if row["gpu"] == gpu)
    aes = {}
    for row in files("a40-aes-gds"):
        aes[row["mode"]] = {key: stage["s"] for key, stage in row["stage"].items()}
        aes[row["mode"]]["total"] = row["wall_s"]
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 3.6))
    fig.subplots_adjust(left=0.16, right=0.99, top=0.83, bottom=0.25, wspace=0.57)
    panel(axes[0], "SKY130 ROM · median of three pairs", rom, "Through DRC and LVS")
    panel(axes[1], "Nangate45 AES · one pair", aes, "Through routed GDS")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=2, frameon=False)
    fig.savefig(RESULTS / "layout/flow-times.png", dpi=160, bbox_inches="tight", pad_inches=0.22)


if __name__ == "__main__":
    main()
