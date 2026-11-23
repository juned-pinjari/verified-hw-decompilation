#!/usr/bin/env python3
"""Create a deliberately incorrect copy of the synthesized counter."""
from pathlib import Path

source = Path("pilot/results/counter_netlist.v").read_text()
original = "assign _03_[1] = count[0] ^ count[1];"
mutated = "assign _03_[1] = count[0] | count[1];"
if source.count(original) != 1:
    raise SystemExit("Expected exactly one matching gate; negative control not created.")
Path("pilot/results/counter_netlist_incorrect.v").write_text(source.replace(original, mutated))
