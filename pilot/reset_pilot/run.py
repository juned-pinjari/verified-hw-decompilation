#!/usr/bin/env python3
"""Driver for the reset-regression pilot (PROTOCOL.md).

  run.py qualify   development tests; writes results/qualification.json with a pass/fail gate
  run.py freeze    records hashes of the frozen files (only after qualification passed)
  run.py run       frozen evaluation of F1-F8 and controls (refuses unless gate passed and hashes match)
  run.py score     applies the frozen scoring and kill rule to results/evaluation.json
"""
import hashlib
import json
import math
import random
import re
import sys
import time

import baselines as B
import rr
from faults import CASES, DEV

CONFIGS = ("default", "amap")
RES = rr.HERE / "results"
FROZEN = ["rr.py", "baselines.py", "run.py", "faults.py", "PROTOCOL.md"]
TOOLS = ("ours", "b1", "b2")


def regression(ref, text, top, cfg, tag):
    """Provenance-checked regression verdict for one build: pass / fail / inconclusive."""
    P = rr.prepare(ref, text, top, cfg, tag)
    if rr.provenance(P, f"{tag}/prov")["status"] != "pass":
        return "inconclusive"
    return rr.check(P, f"{tag}/reg")["status"]


def confirm_repair(ref, mut, top, cfg, regs, tag):
    """Repair of `regs` passes, and each member is needed: the repair without it fails the check."""
    if not regs:
        return {"confirmed": False, "reason": "nothing blamed"}
    txt, why = rr.repair(ref, mut, top, regs, f"{tag}/fix")
    if txt is None:
        return {"confirmed": False, "reason": why}
    ok = regression(ref, txt, top, cfg, f"{tag}/fixed")
    needed = {}
    for r in regs:
        rest = [x for x in regs if x != r]
        t2, _ = rr.repair(ref, mut, top, rest, f"{tag}/fix_wo_{r}") if rest else (mut, "ok")
        needed[r] = (regression(ref, t2, top, cfg, f"{tag}/fixed_wo_{r}") == "fail") if t2 is not None else False
    return {"confirmed": ok == "pass" and all(needed.values()), "repair_result": ok, "needed": needed}


def cosim_pair(P, top, tag, starts=20, cycles=1000):
    """Random co-simulation of reference RTL vs mapped design under the reset protocol (drop rule support)."""
    match = rr.correspond(P["fr"], P["fm"])
    unm = [f["k"] for f in P["fm"]["flops"] if f["k"] not in match]
    ins = [(p, w) for p, (d, w) in sorted(P["fr"]["ports"].items()) if d == "input"]
    rng = random.Random(99)
    bad = 0
    for s in range(starts):
        frames = []
        for t in range(cycles):
            f = {(p, i): (0 if p == "clk" else rng.getrandbits(1)) for p, w in ins for i in range(w)}
            f[(rr.RESET, 0)] = 1 if t == 0 else int(rng.random() < 0.05)
            frames.append(f)
        frames[0].update({("initR", j): rng.getrandbits(1) for j in range(len(P["fr"]["flops"]))})
        frames[0].update({("initU", u): rng.getrandbits(1) for u in range(max(len(unm), 1))})
        r = rr.replay(P, frames, f"{tag}/cosim{s}", top)
        bad += r["diff_frames"] is None or bool([i for i in r["diff_frames"] if i >= 1])   # timeout counts as mismatch
    return {"starts": starts, "cycles": cycles, "mismatching_starts": bad}


def one(case, cfg, base):
    design, edits = case["design"], case["edits"]
    top = rr.DESIGNS[design][1]
    ref = rr.source(design)
    mut = rr.mutate(ref, edits)
    tag = f"{base}/{case['id']}/{cfg}"
    t0 = time.monotonic()
    P = rr.prepare(ref, mut, top, cfg, tag)
    out = {"id": case["id"], "config": cfg, "provenance": rr.provenance(P, f"{tag}/prov")}
    if out["provenance"]["status"] != "pass":
        out["ours"] = {"status": "inconclusive (provenance)", "detected": False}
    else:
        chk = rr.check(P, f"{tag}/reg")
        ours = {"status": chk["status"], "seconds": chk["seconds"], "detected": chk["status"] == "fail"}
        if chk["status"] == "fail":
            ours["fail_frame"] = chk["fail_frame"]
            ours["evidence"] = rr.replay(P, chk["cex"], f"{tag}/replay", top, expect_frame=chk["fail_frame"])
            ours["evidence_extended"] = rr.replay(P, chk["cex"], f"{tag}/replay_ext", top, extend=10,
                                                  expect_frame=chk["fail_frame"])
            loc = rr.localize(P, f"{tag}/loc")
            ours["localize"] = loc
            ours["blamed"] = loc.get("blamed", [])
        elif chk["status"] == "pass":
            ours["cosim"] = cosim_pair(P, top, f"{tag}/cosim")
            ours["blamed"] = []
        out["ours"] = ours
    b1 = B.b1(P, top, f"{tag}/b1")
    b1["evidence"] = B.b1_evidence(P, top, f"{tag}/b1ev", b1.pop("stimuli"))
    out["b1"] = b1
    b2 = B.b2(P, top, f"{tag}/b2", cfg)
    b2["evidence"] = B.b2_evidence(P, top, f"{tag}/b2ev", b2)
    out["b2"] = b2
    for tool in TOOLS:
        bl = out[tool].get("blamed", [])
        out[tool]["repair"] = (confirm_repair(ref, mut, top, cfg, bl, f"{tag}/{tool}_rep")
                               if bl and out[tool].get("detected") else {"confirmed": False})
    out["seconds"] = round(time.monotonic() - t0, 1)
    return out


# ------------------------------------------------------------------ qualification

def cosim_self(design, cfg, tag):
    ref = rr.source(design)
    top = rr.DESIGNS[design][1]
    P = rr.prepare(ref, ref, top, cfg, tag)
    res = cosim_pair(P, top, tag, starts=20, cycles=200)
    net = P["net"].read_text()
    qn = re.findall(r"\.QN\(([^)]+)\)", net)
    res["qn_nets_driving_logic"] = sum(1 for n in qn if len(re.findall(r"\(\s*" + re.escape(n.strip()) + r"\s*\)", net)) > 1)
    return dict(res, design=design, config=cfg)


def expectations(r):
    o, i = r["ours"], r["id"]
    ev = o.get("evidence", {})
    if i.startswith("Q1") or i == "Q5":
        return r["provenance"]["status"] == "pass" and o["status"] == "pass" and o["cosim"]["mismatching_starts"] == 0
    if i == "Q2":
        return (o["status"] == "fail" and o["fail_frame"] == 1 and ev.get("confirmed")
                and o["evidence_extended"]["diff_frames"] == [1] and o["blamed"] == ["done_q"]
                and o["localize"]["irredundant"] and o["repair"]["confirmed"])
    if i == "Q3":
        return o["status"] == "fail" and ev.get("confirmed")
    if i == "Q6":
        return (o["status"] == "fail" and ev.get("confirmed") and o["blamed"] == ["frame_error_reg"]
                and o["localize"]["irredundant"] and o["repair"]["confirmed"])
    raise KeyError(i)


def qualify():
    res = {"Q": [], "Q4": []}
    for name, case in DEV.items():
        for cfg in CONFIGS:
            r = one(case, cfg, "qual")
            r["expect"] = case["expect"]
            r["meets_expectation"] = bool(expectations(r))
            res["Q"].append(r)
            print(name, cfg, "OK" if r["meets_expectation"] else "FAILED", r["ours"].get("status"),
                  r["ours"].get("blamed"), "| B1", r["b1"]["detected"], r["b1"]["blamed"],
                  r["b1"]["evidence"].get("confirmed"), "| B2", r["b2"]["detected"], r["b2"]["blamed"],
                  r["b2"]["evidence"].get("confirmed"), flush=True)
    for d in rr.DESIGNS:
        for c in CONFIGS:
            q = cosim_self(d, c, f"qual/cosim_{d}_{c}")
            res["Q4"].append(q)
            print("Q4", q, flush=True)
    q4 = all(q["mismatching_starts"] == 0 for q in res["Q4"]) and any(q["qn_nets_driving_logic"] for q in res["Q4"])
    res["passed"] = all(r["meets_expectation"] for r in res["Q"]) and q4
    res["code_sha256"] = hashes()
    RES.mkdir(exist_ok=True)
    (RES / "qualification.json").write_text(json.dumps(res, indent=1, default=str))
    print("QUALIFICATION", "PASSED" if res["passed"] else "FAILED")


# ------------------------------------------------------------------ freeze, run, score

def hashes():
    return {f: hashlib.sha256((rr.HERE / f).read_bytes()).hexdigest() for f in FROZEN}


def freeze():
    q = json.loads((RES / "qualification.json").read_text())
    if not q.get("passed") or q["code_sha256"] != hashes():
        raise SystemExit("qualification did not pass with the current code; not freezing")
    (rr.HERE / "FREEZE.json").write_text(json.dumps({"files": hashes(), "frozen": time.strftime("%Y-%m-%d %H:%M")},
                                                    indent=1))
    print("frozen", hashes())


def run():
    fz = json.loads((rr.HERE / "FREEZE.json").read_text())
    if fz["files"] != hashes():
        raise SystemExit("frozen files changed since FREEZE.json; refusing to run")
    res = []
    for case in CASES:
        for cfg in CONFIGS:
            r = one(case, cfg, "frozen")
            res.append(r)
            print(case["id"], cfg, r["provenance"]["status"], r["ours"].get("status"), r["ours"].get("blamed"),
                  r["ours"]["repair"].get("confirmed"), "| B1", r["b1"]["detected"], r["b1"]["blamed"],
                  "| B2", r["b2"]["detected"], r["b2"]["blamed"], f"{r['seconds']}s", flush=True)
            RES.mkdir(exist_ok=True)
            (RES / "evaluation.json").write_text(json.dumps(res, indent=1, default=str))
    score()


def score():
    rows = json.loads((RES / "evaluation.json").read_text())
    by = {}
    for r in rows:
        by.setdefault(r["id"], {})[r["config"]] = r
    faults = [c["id"] for c in CASES if c["id"].startswith("F")]
    controls = [c["id"] for c in CASES if c["id"].startswith("C")]
    # Drop rule: only if our PDR proves equality in both mappings AND the second-engine substitute agrees.
    dropped = [f for f in faults if all(by[f][c]["ours"]["status"] == "pass" and
                                        by[f][c]["ours"].get("cosim", {}).get("mismatching_starts") == 0
                                        for c in CONFIGS)]
    observable = [f for f in faults if f not in dropped]
    need = math.ceil(0.75 * len(observable))
    table = {}
    for tool in TOOLS:
        per = {}
        for f in observable:
            parts = {c: {"detected": bool(by[f][c][tool].get("detected")),
                         "localized": bool(by[f][c][tool]["repair"].get("confirmed")),
                         "evidence": bool(by[f][c][tool].get("evidence", {}).get("confirmed"))} for c in CONFIGS}
            per[f] = {"configs": parts, "success": all(all(p.values()) for p in parts.values())}
        alarms = {c_: [c for c in CONFIGS if by[c_][c][tool].get("detected") or by[c_][c][tool].get("blamed")]
                  for c_ in controls}
        table[tool] = {"per_fault": per, "successes": sum(v["success"] for v in per.values()),
                       "detected": sum(all(p["detected"] for p in v["configs"].values()) for v in per.values()),
                       "localized": sum(all(p["localized"] for p in v["configs"].values()) for v in per.values()),
                       "evidence": sum(all(p["evidence"] for p in v["configs"].values()) for v in per.values()),
                       "false_alarm_controls": sorted(k for k, v in alarms.items() if v)}
    ours = table["ours"]
    stop1 = ours["successes"] < need
    stop2 = any(table[b]["successes"] >= ours["successes"] and
                len(table[b]["false_alarm_controls"]) <= len(ours["false_alarm_controls"]) for b in ("b1", "b2"))
    summary = {"observable_faults": observable, "dropped": dropped, "threshold": need, "tools": table,
               "kill_condition_1": stop1, "kill_condition_2": stop2, "decision": "STOP" if stop1 or stop2 else "GO",
               "note": "Jacquard (B3) not installed; comparison covers B1 and B2 only."}
    (RES / "score.json").write_text(json.dumps(summary, indent=1))
    for tool in TOOLS:
        t = table[tool]
        print(f"{tool}: success {t['successes']}/{len(observable)} (detect {t['detected']}, localize {t['localized']},"
              f" evidence {t['evidence']}); false alarms on {t['false_alarm_controls']}")
    print("threshold", need, "->", summary["decision"])


if __name__ == "__main__":
    {"qualify": qualify, "freeze": freeze, "run": run, "score": score}[sys.argv[1]]()
