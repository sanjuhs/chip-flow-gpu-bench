"""Run the pinned Nangate45 deck in flat mode and retain every marker."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("orfs_flow", type=Path)
    parser.add_argument("gds", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True)
    deck = args.orfs_flow / "platforms/nangate45/drc/FreePDK45_drc.py"
    source = deck.read_text()
    if source.count('MODE = "deep"') != 1:
        raise ValueError("expected the pinned deep-mode deck")

    report = (args.out / "markers.lyrdb").resolve()
    with tempfile.TemporaryDirectory() as tmp:
        flat = Path(tmp) / "flat.py"
        flat.write_text(source.replace('MODE = "deep"', 'MODE = "flat"'))
        command = [sys.executable, str(args.orfs_flow / "util/klayout_drc.py"), "--deck", str(flat),
                   "--in-gds", str(args.gds.resolve()), "--report-file", str(report)]
        with (args.out / "drc.log").open("w") as log:
            start = time.perf_counter()
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
            elapsed = time.perf_counter() - start

    items = ET.parse(report).findall(".//items/item")
    counts = Counter(item.findtext("category") for item in items)
    data = dict(mode="flat", wall_s=elapsed, gds_sha256=hashlib.sha256(args.gds.read_bytes()).hexdigest(),
                deck_sha256=hashlib.sha256(source.encode()).hexdigest(), markers=len(items), rules=counts)
    (args.out / "result.json").write_text(json.dumps(data, indent=2) + "\n")
    print(data)


if __name__ == "__main__":
    main()
