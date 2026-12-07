"""Archive selected tool logs/metrics from one measured sweep, using portable paths."""
import argparse
import io
import re
import tarfile
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("root", type=Path, help="directory containing only per-arm run folders")
p.add_argument("out", type=Path)
args = p.parse_args()
root = args.root.resolve()
if args.out.exists():
    p.error("archive exists")
with tarfile.open(args.out, "w:gz", compresslevel=9) as archive:
    for path in sorted(root.rglob("*")):
        if path.suffix not in {".log",".rpt",".cec"} and not path.name.endswith(".process_stats.json"):
            continue
        if not path.is_file() or path.is_symlink():
            continue
        data = path.read_text(errors="replace").replace(str(root), "<RUNS>")
        data = data.replace(str(Path.home()) + "/", "~/")
        data = re.sub(r"/(?:private/)?var/folders/[^\s'\"]+", "<temp>", data)
        raw = data.encode()
        member = tarfile.TarInfo(str(path.relative_to(root)))
        member.size = len(raw)
        archive.addfile(member, io.BytesIO(raw))
