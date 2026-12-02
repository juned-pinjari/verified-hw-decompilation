"""Proof checks for v3 and later (v1/v2 keep using run_pilot.py and reset_proof.py unchanged).

prove_matched is run_pilot.prove with one fix: equivalence points are limited to
ports. Before equiv_make, every non-port wire name is hidden, so internal wires
that happen to share a name on both sides (for example `inc`, kept by synthesis
under some mappings) no longer create extra equivalence points.
"""
import json
import uuid
from pathlib import Path

import flows

MATCHED_MODEL = ("matched-state, ports only: equivalence points on output ports; equiv_simple + equiv_induct "
                 "with state related through the outputs it drives. Counterexample search: 8 steps, zero "
                 "initial state, reset high at step 1.")


def interface(module):
    return {n: (p["direction"], len(p["bits"]), p.get("offset", 0), p.get("upto", 0), p.get("signed", 0))
            for n, p in module["ports"].items()}


def prove_matched(gold_cmds, gate_cmds, n_outputs, label, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    base = gold_cmds + "rename counter gold; " + gate_cmds + "rename counter gate; proc; opt_clean; "
    ports = out_dir / f"{label}_interfaces.json"
    code, _, _ = flows.yosys(base + f"write_json {flows.rel(ports)}", out_dir / f"{label}_interface.log")
    if code != 0:
        return dict(model=MATCHED_MODEL, status="inconclusive", reason="interface extraction failed")
    mods = json.loads(ports.read_text())["modules"]
    if interface(mods["gold"]) != interface(mods["gate"]):
        return dict(model=MATCHED_MODEL, status="inconclusive", reason="interface mismatch")
    expected = sum(len(p["bits"]) for p in mods["gold"]["ports"].values() if p["direction"] == "output")
    if expected == 0 or expected != n_outputs:
        return dict(model=MATCHED_MODEL, status="inconclusive", reason="invalid output coverage count")
    build = (base + "rename -hide w:* x:* %d; equiv_make gold gate equiv; hierarchy -top equiv; "
             f"select -assert-count {n_outputs} t:$equiv; ")
    code, _, secs = flows.yosys(build + "equiv_simple; equiv_induct; equiv_status -assert", out_dir / f"{label}_proof.log")
    result = {"model": MATCHED_MODEL, "proof_seconds": round(secs, 2)}
    if code == 0:
        return dict(result, status="equivalent")
    if code is None:
        result["reason"] = "proof timed out"
    trace = out_dir / f"{label}_trace_{uuid.uuid4().hex[:8]}.json"
    tcode, out, tsecs = flows.yosys(
        base + "miter -equiv -make_outputs -flatten gold gate miter; hierarchy -top miter; opt; "
        f"sat -seq 8 -set-init-zero -set-at 1 in_reset 1 -prove trigger 0 -show-inputs -show-outputs "
        f"-dump_json {flows.rel(trace)}", out_dir / f"{label}_trace.log")
    result["trace_seconds"] = round(tsecs, 2)
    if tcode == 0 and "model found: FAIL!" in out and trace.is_file():
        return dict(result, status="inequivalent", trace=flows.rel(trace))
    return dict(result, status="inconclusive", reason=result.get("reason", "no proof and no counterexample in 8 steps"))
