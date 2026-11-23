#!/usr/bin/env python3
"""Classify one counter candidate under the documented, narrow proof model."""
import argparse
import hashlib
import json
import shutil
import subprocess
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "pilot/results"
EXPECTED_HASH = "8341f34b6ed67dcda6fc702241eb9f4a81d93f35efff76603a4ba9f29895f90f"


def run_yosys(script, log):
    try:
        result = subprocess.run(["yosys", "-Q", "-T", "-p", script], cwd=ROOT,
                                text=True, capture_output=True, timeout=60)
        log.write_text(result.stdout + "\n" + result.stderr)
        return result
    except subprocess.TimeoutExpired:
        log.write_text("Yosys timed out after 60 seconds.\n")
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("candidate", type=Path, help="Verilog candidate inside this project")
    parser.add_argument("--label", required=True, help="simple output label")
    args = parser.parse_args()
    if not args.label.replace("_", "").isalnum():
        parser.error("label must contain letters, digits, or underscores")
    candidate = args.candidate.resolve()
    if not candidate.is_relative_to(ROOT) or not candidate.is_file():
        parser.error("candidate must be a file inside this project")
    # Yosys scripts use a deliberately restricted relative path syntax.
    rel = candidate.relative_to(ROOT).as_posix()
    if any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_./-" for c in rel):
        parser.error("unsupported character in candidate path")
    executable = shutil.which("yosys")
    if not executable or hashlib.sha256(Path(executable).read_bytes()).hexdigest() != EXPECTED_HASH:
        raise SystemExit("Yosys missing or binary hash differs from the recorded pilot version")
    OUT.mkdir(parents=True, exist_ok=True)
    prefix = OUT / args.label
    report = {"candidate": rel, "status": "inconclusive", "reason": "checker error",
              "model": "counter only; matching output state; reset high at step 1; zero initial state for bounded trace",
              "trace_steps": 8, "yosys_sha256": EXPECTED_HASH}

    def finish(code):
        prefix.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report, indent=2))
        return code

    base = (f"read_verilog pilot/counter.v; rename counter gold; read_verilog {rel}; "
            "rename counter gate; proc; opt_clean; ")
    interfaces = f"pilot/results/{args.label}_interfaces.json"
    p = run_yosys(base + f"write_json {interfaces}", prefix.with_name(prefix.name + "_parse.log"))
    if p is None or p.returncode:
        report["reason"] = "parse failed or timed out"
        return finish(2)
    modules = json.loads((ROOT / interfaces).read_text())["modules"]
    def port_info(module):
        return {name: (port["direction"], len(port["bits"]), port.get("offset", 0),
                       port.get("upto", 0), port.get("signed", 0))
                for name, port in module["ports"].items()}
    gold, gate = modules["gold"], modules["gate"]
    if port_info(gold) != port_info(gate):
        report["reason"] = "interface mismatch: names, widths, directions, or indexing"
        return finish(2)
    # Only this proof model is supported: every state bit is exactly a count output bit.
    for module in (gold, gate):
        state = []
        for cell in module["cells"].values():
            kind = cell["type"]
            if kind == "$dff":
                state.extend(cell["connections"]["Q"])
            elif any(s in kind.lower() for s in ("dff", "latch", "mem", "ff")):
                report["reason"] = "unsupported state cell " + kind
                return finish(2)
        if sorted(state) != sorted(module["ports"]["count"]["bits"]):
            report["reason"] = "state does not map one-to-one to count outputs"
            return finish(2)
    n = sum(len(p["bits"]) for p in gold["ports"].values() if p["direction"] == "output")
    equiv_json = f"pilot/results/{args.label}_equiv.json"
    build = base + (f"equiv_make gold gate equiv; hierarchy -top equiv; "
                    f"select -assert-count {n} t:$equiv; write_json {equiv_json}")
    p = run_yosys(build, prefix.with_name(prefix.name + "_build.log"))
    if p is None or p.returncode:
        report["reason"] = "equivalence points missing, extra, or build failed"
        return finish(2)
    equiv = json.loads((ROOT / equiv_json).read_text())["modules"]["equiv"]
    points = [c["connections"]["Y"][0] for c in equiv["cells"].values() if c["type"] == "$equiv"]
    outputs = [b for p in equiv["ports"].values() if p["direction"] == "output" for b in p["bits"]]
    if sorted(points) != sorted(outputs):
        report["reason"] = "equivalence points do not exactly cover outputs"
        return finish(2)
    p = run_yosys(build + "; equiv_simple; equiv_induct; equiv_status -assert",
                  prefix.with_name(prefix.name + "_proof.log"))
    if p is not None and p.returncode == 0:
        report.update(status="equivalent", reason="all output equivalence points proved under matching state")
        return finish(0)
    # A timeout/error in the proof doesn't justify inequivalence. Only a SAT model does.
    trace = f"pilot/results/{args.label}_trace_{uuid.uuid4().hex}.json"
    trace_path = ROOT / trace
    trace_script = base + ("miter -equiv -make_outputs -flatten gold gate miter; hierarchy -top miter; opt; "
                           f"sat -seq 8 -set-init-zero -set-at 1 in_reset 1 -prove trigger 0 "
                           f"-show-inputs -show-outputs -dump_json {trace}")
    p = run_yosys(trace_script, prefix.with_name(prefix.name + "_trace.log"))
    if p is not None and p.returncode == 0 and "SAT proof finished - model found: FAIL!" in p.stdout and trace_path.is_file():
        report.update(status="inequivalent", reason="counterexample found", trace=trace)
        return finish(1)
    report["reason"] = "proof failed or timed out; no counterexample established within 8 steps"
    return finish(2)


if __name__ == "__main__":
    raise SystemExit(main())
