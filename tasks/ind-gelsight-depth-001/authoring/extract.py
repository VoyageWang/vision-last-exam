"""Extract only whitelisted regular files to a new, separate raw-data folder."""

import argparse
import hashlib
import re
import runpy
import tarfile
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("archive", type=Path)
parser.add_argument("destination", type=Path)
args = parser.parse_args()
source = runpy.run_path(str(Path(__file__).with_name("build.py")))
frames = set(source["CAL"]) | {row[0] for row in source["PROBE"]}
fixed = {
    "annotations/metadata.json",
    "annotations/annotations.csv",
    "annotations/probe_data.csv",
}
digest = hashlib.md5(usedforsecurity=False)
with args.archive.open("rb") as stream:
    for block in iter(lambda: stream.read(1024**2), b""):
        digest.update(block)
if digest.hexdigest() != "c12783efef7d57b2b8df25a4cde6e1bc":
    raise ValueError("archive does not match Zenodo record")
args.destination.mkdir()
with tarfile.open(args.archive, "r|gz") as archive:
    for item in archive:
        if not item.isfile() or not item.name.startswith("digit_calibration_data/"):
            continue
        name = item.name.split("/", 1)[1]
        match = re.fullmatch(r"probe_images/(\d+)_X[0-9.]+Y[0-9.]+Z[0-9.]+\.png", name)
        if name in fixed:
            fixed.remove(name)
        elif match and int(match[1]) in frames:
            frames.remove(int(match[1]))
        else:
            continue
        if not 0 < item.size < 3 * 1024**2:
            raise ValueError("unexpected member size")
        with (args.destination / Path(name).name).open("xb") as out:
            out.write(archive.extractfile(item).read())
        if not frames and not fixed:
            break
if frames or fixed:
    raise ValueError("missing raw files")
print("Verified Zenodo MD5; extracted requested frames and annotations.")
