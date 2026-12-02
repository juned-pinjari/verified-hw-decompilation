#!/usr/bin/env python3
"""Counter recognition feasibility pilot.

  python3 pilot/counter_pilot/gen_designs.py
  python3 pilot/counter_pilot/run_pilot.py --split development
  python3 pilot/counter_pilot/run_pilot.py --freeze        # record recognizer hash
  python3 pilot/counter_pilot/run_pilot.py --split evaluation

Evaluation refuses to run unless recognize.py matches the frozen hash.
"""
import argparse
import json
import sys
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import flows  # noqa: E402
import recognize  # noqa: E402

RES = HERE / "results"
NET, LOGS, LIFT = RES / "netlists", RES / "logs", RES / "lifted"
FREEZE = HERE / "FREEZE.json"
MODEL = ("matched-state: equivalence points on outputs; equiv_simple + equiv_induct with state related "
         "through the outputs it drives. Counterexample search: 8 steps, zero initial state, reset high at step 1.")


def prove(gold_cmds, gate_cmds, n_outputs, label):
    """Return equivalent / inequivalent (with trace) / inconclusive, with reasons."""
    base = gold_cmds + "rename counter gold; " + gate_cmds + "rename counter gate; proc; opt_clean; "
    # Validate both interfaces before equiv_make can discard unmatched ports.
    interface_path = LOGS / f"{label}_interfaces.json"
    code, _, _ = flows.yosys(base + f"write_json {flows.rel(interface_path)}",
                             LOGS / f"{label}_interface.log")
    if code != 0:
        return dict(model=MODEL, status="inconclusive", reason="interface extraction failed")
    modules = json.loads(interface_path.read_text())["modules"]
    def interface(module):
        return {name: (p["direction"], len(p["bits"]), p.get("offset", 0),
                       p.get("upto", 0), p.get("signed", 0))
                for name, p in module["ports"].items()}
    if interface(modules["gold"]) != interface(modules["gate"]):
        return dict(model=MODEL, status="inconclusive", reason="interface mismatch")
    expected = sum(len(p["bits"]) for p in modules["gold"]["ports"].values()
                   if p["direction"] == "output")
    if expected == 0 or expected != n_outputs:
        return dict(model=MODEL, status="inconclusive", reason="invalid output coverage count")
    build = base + f"equiv_make gold gate equiv; hierarchy -top equiv; select -assert-count {n_outputs} t:$equiv; "
    code, _, secs = flows.yosys(build + "equiv_simple; equiv_induct; equiv_status -assert", LOGS / f"{label}_proof.log")
    result = {"model": MODEL, "proof_seconds": round(secs, 2)}
    if code == 0:
        return dict(result, status="equivalent")
    if code is None:
        result["reason"] = "proof timed out"
    trace = RES / "traces" / f"{label}_{uuid.uuid4().hex[:8]}.json"
    trace.parent.mkdir(exist_ok=True)
    tcode, out, tsecs = flows.yosys(
        base + "miter -equiv -make_outputs -flatten gold gate miter; hierarchy -top miter; opt; "
        f"sat -seq 8 -set-init-zero -set-at 1 in_reset 1 -prove trigger 0 -show-inputs -show-outputs "
        f"-dump_json {flows.rel(trace)}", LOGS / f"{label}_trace.log")
    result["trace_seconds"] = round(tsecs, 2)
    if tcode == 0 and "model found: FAIL!" in out and trace.is_file():
        return dict(result, status="inequivalent", trace=flows.rel(trace))
    return dict(result, status="inconclusive", reason=result.get("reason", "no proof and no counterexample in 8 steps"))


def outputs_of(json_path):
    module = json.loads(Path(json_path).read_text())["modules"]["counter"]
    return sum(len(p["bits"]) for p in module["ports"].values() if p["direction"] == "output")


def run_case(design, config, pins):
    name = design["name"]
    tag = f"{name}_{config}"
    src = HERE / "designs" / f"{name}.v"
    mapped = NET / f"{tag}.v"
    row = {"design": name, "config": config, "split": design["split"], "expected": design["expected"]}
    t = time.monotonic()
    row["synthesis_seconds"] = round(flows.synthesize(src, config, mapped, LOGS / f"{tag}_synth.log"), 2)
    jsons = {m: NET / f"{tag}_{m}.json" for m in ("blackbox", "liberty", "model")}
    for mode, path in jsons.items():
        flows.normalize(mapped, path, LOGS / f"{tag}_{mode}.log", mode)
    before, after = flows.structure(jsons["blackbox"]), flows.structure(jsons["model"])
    row["structure_before"] = {k: v for k, v in before.items() if k != "signatures"}
    row["structure_after"] = {k: v for k, v in after.items() if k != "signatures"}
    row["state_bits_with_liberty_ff_import"] = flows.structure(jsons["liberty"])["state_bits"]
    n_out = outputs_of(jsons["model"])
    gold_netlist = flows.read_mapped(mapped, "model") + "flatten; "
    # The netlist is always loaded first (its loader runs hierarchy -top), so it is the "gold" side.
    row["source_vs_netlist"] = prove(gold_netlist, f"read_verilog {flows.rel(src)}; ", n_out, f"{tag}_pair")
    lifted = LIFT / f"{tag}.v"
    t0 = time.monotonic()
    row["recognition"] = recognize.lift(jsons["model"], lifted)
    row["recognition_seconds"] = round(time.monotonic() - t0, 3)
    if lifted.is_file() and "unsupported" not in row["recognition"]:
        row["lifted_vs_netlist"] = prove(gold_netlist, f"read_verilog {flows.rel(lifted)}; ", n_out, f"{tag}_lift")
    if design["expected"] == "negative":
        forced = LIFT / f"{tag}_forced.v"
        recognize.lift(jsons["model"], forced, force=True)
        row["forced_template_control"] = prove(gold_netlist, f"read_verilog {flows.rel(forced)}; ", n_out,
                                               f"{tag}_forced")
    row["total_seconds"] = round(time.monotonic() - t, 2)
    return row, before["signatures"], after["signatures"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=("development", "evaluation"))
    ap.add_argument("--freeze", action="store_true")
    args = ap.parse_args()
    pins = flows.check_pins()
    rec_hash = flows.sha256(HERE / "recognize.py")
    if args.freeze:
        FREEZE.write_text(json.dumps({"recognize_py_sha256": rec_hash, "rules": recognize.RULES_VERSION,
                                      "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, indent=2) + "\n")
        print(f"frozen {recognize.RULES_VERSION} at {rec_hash}")
        return
    if not args.split:
        ap.error("give --split or --freeze")
    if args.split == "evaluation":
        frozen = json.loads(FREEZE.read_text()) if FREEZE.is_file() else {}
        if frozen.get("recognize_py_sha256") != rec_hash:
            raise SystemExit("recognize.py differs from the frozen hash; evaluation refused")
    for d in (NET, LOGS, LIFT):
        d.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((HERE / "designs/manifest.json").read_text())
    rows, comparisons = [], []
    for design in manifest:
        if design["split"] != args.split:
            continue
        sigs = {}
        for config in flows.CONFIGS:
            row, before, after = run_case(design, config, pins)
            rows.append(row)
            sigs[config] = (before, after)
            print(json.dumps({k: row[k] for k in ("design", "config")} |
                             {"pair": row["source_vs_netlist"]["status"],
                              "recognized": row["recognition"].get("recognized"),
                              "why": row["recognition"].get("reason") or row["recognition"].get("unsupported"),
                              "lift": row.get("lifted_vs_netlist", {}).get("status"),
                              "forced": row.get("forced_template_control", {}).get("status")}))
        (a_before, a_after), (b_before, b_after) = sigs["default"], sigs["amap"]
        comparisons.append({"design": design["name"],
                            "jaccard_before_normalization": flows.jaccard(a_before, b_before),
                            "jaccard_after_normalization": flows.jaccard(a_after, b_after)})
    out = {"split": args.split, "pins": pins, "recognize_py_sha256": rec_hash, "rules": recognize.RULES_VERSION,
           "configs": flows.CONFIGS, "rows": rows, "cross_config_structure": comparisons}
    (RES / f"{args.split}.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(comparisons, indent=2))


if __name__ == "__main__":
    main()
