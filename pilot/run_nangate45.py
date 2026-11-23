#!/usr/bin/env python3
"""Run the local mapped counter pilot after checking tool and library hashes."""
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB = Path("/home/juned/Desktop/eSim-to-OpenROAD_Design_Flow_Plugin/orfs/OpenROAD-flow-scripts/flow/platforms/nangate45/lib/NangateOpenCellLibrary_typical.lib")
EXPECTED = {
    "yosys": "8341f34b6ed67dcda6fc702241eb9f4a81d93f35efff76603a4ba9f29895f90f",
    "liberty": "8d540a4d4cf6d09d27c87ad067857a9c0c2eeb023ab7a56e058cd3113db4e9b1",
}
binary = shutil.which("yosys")
for label, path in (("yosys", Path(binary) if binary else None), ("liberty", LIB)):
    if path is None or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != EXPECTED[label]:
        raise SystemExit(f"{label} missing or hash changed; inspect and explicitly update the pin")
(ROOT / "pilot/results").mkdir(parents=True, exist_ok=True)
for script, log in (("pilot/map_nangate45.ys", "pilot/results/mapping_nangate45.log"),
                    ("pilot/import_nangate45.ys", "pilot/results/liberty_import.log")):
    subprocess.run([binary, "-Q", "-T", "-q", "-l", log, "-s", script], cwd=ROOT, check=True)
subprocess.run([sys.executable, "pilot/check_counter.py", "pilot/results/counter_nangate45_flat.v", "--label", "nangate45"], cwd=ROOT, check=True)
