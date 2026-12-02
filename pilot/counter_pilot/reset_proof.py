#!/usr/bin/env python3
"""Reset-based equivalence check on the existing counter-pilot artifacts.

Claim checked (per pair): from ANY initial state of both designs, if the
declared reset protocol is applied at step 1, all outputs are equal at every
step from 2 onward, for all later input sequences (unbounded, by temporal
induction). This differs from the matched-state model in run_pilot.py, which
assumes corresponding starting states but covers every step.

The reset protocol is part of the design specification and is used only by
this checker; the recognizer never sees it. Nothing here regenerates designs,
netlists or lifted RTL, or touches the frozen recognizer or earlier results.
"""
import json
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import flows  # noqa: E402

RES = HERE / "results"
OUT = RES / "reset_proofs"
MAXSTEPS = 20
# Declared reset protocol per design family (values applied at step 1).
PROTOCOL = {"enprio": {"reset": 1, "enable": 1}}
DEFAULT_PROTOCOL = {"reset": 1}
MODEL = ("reset-based: any initial state in both designs; declared reset protocol at step 1; outputs equal at "
         f"every step >= 2 (sat -tempinduct, induction up to {MAXSTEPS} steps). Netlist cells: Liberty functions, "
         "DFF_X1 from models/DFF_X1.v unless noted.")


def interface(module):
    return {n: (p["direction"], len(p["bits"]), p.get("offset", 0), p.get("upto", 0), p.get("signed", 0))
            for n, p in module["ports"].items()}


def check(gold_cmds, gate_cmds, protocol, label, skip_reset_step=True):
    base = gold_cmds + "rename counter gold; " + gate_cmds + "rename counter gate; proc; opt_clean; "
    ports = OUT / f"{label}_interfaces.json"
    code, _, _ = flows.yosys(base + f"write_json {flows.rel(ports)}", OUT / f"{label}_interface.log")
    if code != 0:
        return {"status": "inconclusive", "reason": "interface extraction failed"}
    mods = json.loads(ports.read_text())["modules"]
    if interface(mods["gold"]) != interface(mods["gate"]):
        return {"status": "inconclusive", "reason": "interface mismatch"}
    sets = " ".join(f"-set-at 1 in_{name} {value}" for name, value in protocol.items())
    trace = OUT / f"{label}_trace_{uuid.uuid4().hex}.json"
    seq = 1 if skip_reset_step else 0
    code, out, secs = flows.yosys(
        base + "miter -equiv -flatten -make_outputs gold gate miter; hierarchy -top miter; proc; opt_clean; "
        f"sat -tempinduct -seq {seq} {sets} -prove trigger 0 -maxsteps {MAXSTEPS} -show-inputs -show-outputs "
        f"-dump_json {flows.rel(trace)} miter", OUT / f"{label}.log")
    result = {"protocol": protocol, "checked_from_step": seq + 1, "seconds": round(secs, 2)}
    if code == 0 and "Induction step proven: SUCCESS!" in out:
        return dict(result, status="equivalent")
    if code == 0 and "model found for base case: FAIL!" in out and trace.is_file():
        return dict(result, status="inequivalent", trace=flows.rel(trace))
    return dict(result, status="inconclusive", reason="induction did not close" if code == 0 else f"exit {code}")


def rows():
    for split in ("development", "evaluation"):
        data = json.loads((RES / f"{split}.json").read_text())
        for row in data["rows"]:
            yield split, row


def main():
    flows.check_pins()
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    # Qualification of the checker itself.
    up4 = flows.rel(HERE / "designs/up_w4.v")
    qual = {
        "same_source_vs_itself": check(f"read_verilog {up4}; hierarchy -top counter; ", f"read_verilog {up4}; ",
                                       DEFAULT_PROTOCOL, "qual_same"),
        "up_vs_down": check(f"read_verilog {up4}; hierarchy -top counter; ",
                            f"read_verilog {flows.rel(HERE / 'designs/down_w4.v')}; ", DEFAULT_PROTOCOL, "qual_updown"),
        # enprio only resets while enabled: with reset alone, states never synchronize, so this must not prove.
        "enprio_with_reset_only_protocol": check(
            flows.read_mapped(RES / "netlists/enprio_w4_default.v", "model") + "flatten; ",
            f"read_verilog {flows.rel(HERE / 'designs/enprio_w4.v')}; ", DEFAULT_PROTOCOL, "qual_enprio_wrong_protocol"),
    }
    for split, row in rows():
        name, config = row["design"], row["config"]
        tag = f"{name}_{config}"
        kind = name.split("_w")[0]
        protocol = PROTOCOL.get(kind, DEFAULT_PROTOCOL)
        mapped = RES / "netlists" / f"{tag}.v"
        gold = flows.read_mapped(mapped, "model") + "flatten; "
        gold_liberty = flows.read_mapped(mapped, "liberty") + "flatten; "
        src = f"read_verilog {flows.rel(HERE / 'designs' / f'{name}.v')}; "
        entry = {"split": split, "design": name, "config": config, "expected": row["expected"],
                 "recognized": row["recognition"].get("recognized"),
                 "source_vs_netlist": check(gold, src, protocol, f"{tag}_pair"),
                 "source_vs_netlist_liberty_dff": check(gold_liberty, src, protocol, f"{tag}_pair_liberty"),
                 "source_vs_netlist_including_reset_step": check(gold, src, protocol, f"{tag}_pair_step1",
                                                                 skip_reset_step=False)}
        lifted = RES / "lifted" / f"{tag}.v"
        if "lifted_vs_netlist" in row:
            entry["lifted_vs_netlist"] = check(gold, f"read_verilog {flows.rel(lifted)}; ", protocol, f"{tag}_lift")
        forced = RES / "lifted" / f"{tag}_forced.v"
        if "forced_template_control" in row:
            entry["forced_template_control"] = check(gold, f"read_verilog {flows.rel(forced)}; ", protocol,
                                                     f"{tag}_forced")
        results.append(entry)
        print(json.dumps({k: (v["status"] if isinstance(v, dict) else v) for k, v in entry.items()}))
    expected_qualification = {"same_source_vs_itself": "equivalent", "up_vs_down": "inequivalent",
                              "enprio_with_reset_only_protocol": "inequivalent"}
    passed = all(qual[name]["status"] == expected for name, expected in expected_qualification.items())
    out = {"model": MODEL, "pins": flows.check_pins(), "qualification": qual,
           "qualification_passed": passed, "rows": results}
    (RES / "reset_proofs.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({k: v["status"] for k, v in qual.items()}))
    if not passed:
        raise SystemExit("Reset checker qualification failed; do not accept this run's claims")


if __name__ == "__main__":
    main()
