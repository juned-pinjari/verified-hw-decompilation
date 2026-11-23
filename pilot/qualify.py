#!/usr/bin/env python3
"""Run a small, reproducible qualification suite for the counter checker."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "pilot/results"
source = (OUT / "counter_netlist.v").read_text()

def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"expected exactly one occurrence: {old}")
    return text.replace(old, new)

def swap_count_bits(text):
    text = replace_once(text, "else if (enable) count[0] <= _02_[0];", "else if (enable) count[0] <= _03_[1];")
    return replace_once(text, "else if (enable) count[1] <= _03_[1];", "else if (enable) count[1] <= _02_[0];")

cases = {
    "correct": (source, "equivalent"),
    "xor_to_or": (replace_once(source, "count[0] ^ count[1]", "count[0] | count[1]"), "inequivalent"),
    "reset_flip": (replace_once(source, "if (reset) count[0] <= 1'h0;", "if (reset) count[0] <= 1'h1;"), "inequivalent"),
    "enable_inverted": (replace_once(source, "else if (enable) count[0]", "else if (!enable) count[0]"), "inequivalent"),
    "enable_removed": (replace_once(source, "else if (enable) count[0]", "else count[0]"), "inequivalent"),
    "count_bits_swapped": (swap_count_bits(source), "inequivalent"),
    "extra_output": (replace_once(source, "module counter(clk, reset, enable, count);", "module counter(clk, reset, enable, count, extra);\n  output extra;\n  assign extra = 1'b0;"), "inconclusive"),
}
results = {}
for name, (text, expected) in cases.items():
    candidate = OUT / f"qualification_{name}.v"
    candidate.write_text(text)
    run = subprocess.run([sys.executable, "pilot/check_counter.py", str(candidate), "--label", f"qualification_{name}"],
                         cwd=ROOT, text=True, capture_output=True)
    try:
        report = json.loads(run.stdout)
    except json.JSONDecodeError:
        raise SystemExit(f"checker failed for {name}: {run.stderr}")
    results[name] = {"expected": expected, "actual": report["status"], "exit_code": run.returncode,
                     "reason": report["reason"], "trace": report.get("trace")}
    print(f"{name}: {report['status']} (expected {expected})")
(OUT / "qualification_summary.json").write_text(json.dumps(results, indent=2) + "\n")
raise SystemExit(any(item["actual"] != item["expected"] for item in results.values()))
