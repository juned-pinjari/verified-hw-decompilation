#!/usr/bin/env python3
"""Counter-boundary experiment: one netlist row = classify + reset traces + replay + proofs of forms.

evaluate(): for each candidate word
  1. boundary_check.Checker.classify  (merge verdict, split verdict at every cut; arbitrary-state queries)
  2. if the merge fails the step rule: bounded reset-reachable trace search (boundary_trace.trace) and an
     independent replay (boundary_trace.replay)
  3. every admissible form (the merge, and the split at every admissible cut) is emitted as class-C RTL
     (boundary_trace.emit_c) and proven against the mapped netlist with the project's three proofs;
     a form counts as proven only with verdict 'equivalent'.

Driver (main): --qualify runs the manifest's QUALIFY designs (day 5); with no flag it runs the held-out
designs and real modules (days 6-10). It refuses to run unless the definition, the manifest, this checker
and counter-v3 all match their freezes. For every design and configuration: synthesize, prove the source
against the netlist, run frozen counter-v3 to get its words (group a), locate the manifest chains by
register name (group b; names are used only to build these bit lists), and evaluate both groups.
"""
import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import boundary_check as B  # noqa: E402
import boundary_manifest as M  # noqa: E402
import boundary_trace as T  # noqa: E402
import cell_models  # noqa: E402
import flows  # noqa: E402
import library  # noqa: E402
import recognize_counters as v2  # noqa: E402
import reset_proof  # noqa: E402
import run_counters_v3 as rc  # noqa: E402
import run_real  # noqa: E402
from run_counters import register_bits  # noqa: E402

OUT = HERE / "results_boundary"
FREEZE = HERE / "FREEZE_BOUNDARY_CHECKER.json"
FROZEN_FILES = ("boundary_check.py", "boundary_trace.py", "run_boundary.py", "BOUNDARY.md", "boundary_manifest.py",
                "recognize_counters.py", "recognize_counters_v3.py", "recognize_v3.py", "run_counters_v3.py",
                "run_counters.py", "run_real.py", "flows.py", "checks.py", "reset_proof.py", "pdr_proof.py",
                "cell_models.py", "library.py")


def evaluate(tag, lib, mapped, norm, words, reset, reset_na, bound, work):
    module = json.loads(Path(norm).read_text())["modules"]["counter"]
    net = v2.NetlistV2(module)
    ch = B.Checker(net, work, tag)
    n_out = sum(len(p["bits"]) for p in module["ports"].values() if p["direction"] == "output")
    gold = cell_models.read_mapped(lib, mapped) + "hierarchy -check -top counter; flatten; proc; async2sync; "
    proofs_done = {}

    def prove(form_words, name):
        key = tuple((tuple(b), s) for b, s in form_words)
        if key in proofs_done:
            return proofs_done[key]
        path = work / f"{tag}_{name}.v"
        path.write_text(T.emit_c(net, ch.clock, form_words))
        t = time.monotonic()
        p = run_real.proofs(gold, path, n_out, f"{tag}_{name}", reset, reset_na)
        res = {"verdict": run_real.verdict(p), "methods": {k: v["status"] for k, v in p.items()},
               "seconds": round(time.monotonic() - t, 1)}
        proofs_done[key] = res
        return res

    results = []
    for wi, (bits, s) in enumerate(words):
        t0 = time.monotonic()
        r = ch.classify(list(bits), s)
        r.update(bits=[ch.qs.index(b) for b in bits], direction="up" if s == 1 else "down")
        m = r["merge"]
        if m.get("step") == "fails":
            tr = T.trace(net, ch.clock, list(bits), s, reset, bound, work, f"{tag}_w{wi}")
            if tr["result"] == "found":                # complete and follows the reset protocol (checked in trace)
                tr["replay"] = T.replay(net, ch.clock, list(bits), s, tr, reset)
                # a trace counts only if the independent replay reproduces it from the solver's initial values
                tr["confirmed"] = tr["replay"].get("solver") is not None
                tr["initial_value_dependence"] = len({json.dumps(v, sort_keys=True)
                                                      for v in tr["replay"].values()}) > 1
                if not tr["confirmed"]:
                    tr["result"] = "found but not reproduced by replay"
            r["merge"]["reset_trace"] = tr
            refined = ("replayed reset trace" if tr.get("confirmed") else "arbitrary state only")
            for c in r["cuts"]:
                if c["evidence"] == "step violation":
                    c["evidence"] = f"step violation, {refined}"
        if m["admissible"] == "yes":
            m["proof"] = prove([(bits, s)], f"w{wi}_merge")
        for c in r["cuts"]:
            if c["lower"]["admissible"] == "yes" and c["upper"]["admissible"] == "yes":
                c["proof"] = prove([(bits[:c["k"]], s), (bits[c["k"]:], s)], f"w{wi}_k{c['k']}")
        r["seconds"] = round(time.monotonic() - t0, 1)
        results.append(r)
    return {"results": results, "queries": {"count": len(ch.log),
                                            "unknown": sum(e["result"] == "unknown" for e in ch.log),
                                            "seconds": round(sum(e["seconds"] for e in ch.log), 2),
                                            "log": ch.log}}


def bit_map(module, names):
    """Chain bits by register name from the raw netnames; None (bit map incomplete) if a register is missing,
    or any of its bits is a constant, not a flip-flop output, or repeated."""
    flops = {q for _, q, _ in v2.NetlistV2(module).ffs}
    bits = []
    for r in names:
        nn = module["netnames"].get(r)
        if nn is None:
            return None
        bits += nn["bits"]
    if not all(isinstance(b, int) and b in flops for b in bits) or len(bits) != len(set(bits)):
        return None
    return bits


def row(name, src, spec, lib, config, work):
    tag = f"{lib.name}_{name}_{config}"
    mapped, norm = work / f"{tag}.v", work / f"{tag}_model.json"
    library.synthesize(lib, src, config, mapped, work / f"{tag}_synth.log")
    load = cell_models.read_mapped(lib, mapped) + "hierarchy -check -top counter; flatten; "
    code, _, _ = flows.yosys(load + f"proc; opt_clean; write_json {flows.rel(norm)}", work / f"{tag}_norm.log")
    if code != 0:
        raise RuntimeError(f"normalization failed for {tag}")
    module = json.loads(norm.read_text())["modules"]["counter"]
    n_out = sum(len(p["bits"]) for p in module["ports"].values() if p["direction"] == "output")
    reset = spec["reset"]
    reset_na = run_real.reset_applicable(name, src, reset)
    source = run_real.verdict(run_real.proofs(load + "proc; async2sync; ", src, n_out, f"{tag}_pair", reset, reset_na))
    regs = register_bits(module)
    inv = {b: f"{r}[{i}]" for r, bs in regs.items() for i, b in enumerate(bs)}
    t = time.monotonic()
    rec = rc.v3.lift(norm, work / f"{tag}_v3.v")
    v3_seconds = round(time.monotonic() - t, 1)
    v3_words = [(g["q_bits"], g["step"]) for g in rec.get("registers", [])]
    chains, chain_words = [], []
    for names, direction, label in spec["chains"]:
        bits = bit_map(module, names)
        chains.append({"registers": names, "direction": direction, "label": label,
                       "bit_map": "complete" if bits else "incomplete"})
        if bits:
            chain_words.append((bits, 1 if direction == "up" else -1))
    ev_a = evaluate(tag + "_a", lib, mapped, norm, v3_words, reset, reset_na, M.SETTINGS["reachability_bound_cycles"], work)
    ev_b = evaluate(tag + "_b", lib, mapped, norm, chain_words, reset, reset_na, M.SETTINGS["reachability_bound_cycles"], work)
    for ev in (ev_a, ev_b):
        (work / f"{tag}_{'a' if ev is ev_a else 'b'}_queries.json").write_text(json.dumps(ev["queries"]["log"]) + "\n")
        ev["queries"] = {k: v for k, v in ev["queries"].items() if k != "log"}
    qs = [q for _, q, _ in v2.NetlistV2(module).ffs]
    for ev in (ev_a, ev_b):
        for r in ev["results"]:
            r["names"] = [inv.get(qs[i], "?") for i in r["bits"]]   # post-hoc only
    return {"design": name, "library": lib.name, "config": config, "source_proof": source,
            "v3": {"words": [[inv.get(b, "?") for b in bits] for bits, _ in v3_words],
                   "unsupported": rec.get("unsupported"), "seconds": v3_seconds},
            "chains": chains, "v3_words": ev_a, "manifest_chains": ev_b}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qualify", action="store_true", help="run the QUALIFY designs (day 5)")
    ap.add_argument("--freeze", action="store_true")
    args = ap.parse_args()
    hashes = {f: flows.sha256(HERE / f) for f in FROZEN_FILES}
    if args.freeze:
        if FREEZE.exists():
            raise SystemExit(f"{FREEZE.name} exists; do not overwrite it")
        FREEZE.write_text(json.dumps(dict(hashes, frozen_at=time.strftime("%Y-%m-%dT%H:%M:%S%z")), indent=2) + "\n")
        print("frozen")
        return
    frozen = json.loads(FREEZE.read_text()) if FREEZE.exists() else {}
    if {k: frozen.get(k) for k in FROZEN_FILES} != hashes:
        raise SystemExit("checker or manifest differs from FREEZE_BOUNDARY_CHECKER.json; refused")
    for f, key in (("FREEZE_BOUNDARY_DEF.json", "BOUNDARY.md"), ("FREEZE_BOUNDARY_MANIFEST.json", None)):
        fz = json.loads((HERE / f).read_text())
        want = fz.get(key) if key else fz["files"]["boundary_manifest.py"]
        if want != flows.sha256(HERE / (key or "boundary_manifest.py")):
            raise SystemExit(f"{f} does not match; refused")
    # inputs and tools pinned when the manifest was frozen: real sources, cell models, Liberty, Yosys, ABC
    mf = json.loads((HERE / "FREEZE_BOUNDARY_MANIFEST.json").read_text())
    for key, want in mf["files"].items():
        path = run_real.SRC / key[5:] if key.startswith("orfs:") else HERE / key
        if key.startswith(("orfs:", "models/")) and flows.sha256(path) != want:
            raise SystemExit(f"{key} differs from FREEZE_BOUNDARY_MANIFEST.json; refused")
    if [library.check_pins(lib) for lib in library.LIBRARIES] != mf["library_pins"]:
        raise SystemExit("Yosys, Liberty or flip-flop model differs from FREEZE_BOUNDARY_MANIFEST.json; refused")
    import pdr_proof
    if pdr_proof.ABC_SHA256 != mf["abc_sha256"] or flows.sha256(pdr_proof.abc_binary()) != mf["abc_sha256"]:
        raise SystemExit("ABC differs from FREEZE_BOUNDARY_MANIFEST.json; refused")
    v3f = json.loads(rc.FREEZE.read_text())
    if {k: v3f.get(k) for k in rc.FROZEN_FILES} != {f: flows.sha256(HERE / f) for f in rc.FROZEN_FILES}:
        raise SystemExit("counter-v3 differs from its freeze; refused")
    work = OUT / ("qualification" if args.qualify else "evaluation")
    work.mkdir(parents=True, exist_ok=True)
    run_real.SOURCES, run_real.LOGS, reset_proof.OUT = work, work, work
    designs = []
    if args.qualify:
        designs = [(n, t, sp) for n, (t, sp) in M.QUALIFY.items()]
    else:
        designs = [(n, t, sp) for n, (t, sp) in M.HELD_OUT_GENERATED.items()]
        designs += [(n, None, sp) for n, sp in M.REAL.items()]
    rows, start = [], time.monotonic()
    for name, text, spec in designs:
        if text is None:
            src = run_real.prepare(name, spec)
        else:
            src = work / f"{name}.v"
            src.write_text(text.lstrip())
        for lib in library.LIBRARIES:
            for config in flows.CONFIGS:
                r = row(name, src, spec, lib, config, work)
                rows.append(r)
                for grp in ("v3_words", "manifest_chains"):
                    for res in r[grp]["results"]:
                        m = res["merge"]
                        print(f"{lib.name:9} {name:16} {config:7} {grp[:2]} {'+'.join(sorted({n.split('[')[0] for n in res['names']}))}"
                              f" w={len(res['bits'])} merge={m['admissible']}/{m.get('failure')}"
                              f" trace={m.get('reset_trace', {}).get('result')}"
                              f" cuts={[(c['k'], c['verdict'] + (' [' + c['evidence'] + ']' if c.get('evidence') else '')) for c in res['cuts'] if c['verdict'] != 'neither']}"
                              f" src={r['source_proof']}", flush=True)
    (OUT / ("qualification.json" if args.qualify else "evaluation.json")).write_text(json.dumps(
        {"hashes": hashes, "settings": M.SETTINGS, "prediction": M.PREDICTION,
         "minutes": round((time.monotonic() - start) / 60, 1), "rows": rows}, indent=1) + "\n")


if __name__ == "__main__":
    main()
