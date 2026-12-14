#!/usr/bin/env python3
"""Baselines B1 (Icarus four-state X simulation) and B2 (Yosys xprop + bounded sat).

Both compare the faulty mapped netlist with the reference RTL, starting all
flip-flops at X, under the same reset protocol (PROTOCOL.md).
"""
import json
import random
import re
import subprocess
from pathlib import Path

import rr

CYCLES, SEEDS, P_RST = 1000, 5, 0.05
B2_STEPS = 25


# ------------------------------------------------------------------ concretization (same for B1 and B2)

def concretizations(P):
    """Fixed set of concrete corresponding start states: all-0, all-1, and 8 seeded random states."""
    match = rr.correspond(P["fr"], P["fm"])
    nr = len(P["fr"]["flops"])
    nu = max(len([f for f in P["fm"]["flops"] if f["k"] not in match]), 1)
    out = [("fill0", [0] * nr, [0] * nu), ("fill1", [1] * nr, [1] * nu)]
    rng = random.Random(7)
    for i in range(8):
        out.append((f"rand{i}", [rng.getrandbits(1) for _ in range(nr)], [rng.getrandbits(1) for _ in range(nu)]))
    return out


def concrete_evidence(P, top, tag, input_frames, fail_frame, outputs):
    """Replay a baseline's input trace from each fixed concrete start; confirmed if any start shows the
    divergence at the baseline's reported failing frame."""
    ins = [(p, w) for p, (dd, w) in sorted(P["fr"]["ports"].items()) if dd == "input"]
    tried = []
    for label, ir, iu in concretizations(P):
        frames = []
        for fv in input_frames[:fail_frame + 1]:
            f = {}
            for p, w in ins:
                v = 0 if p == "clk" else fv[p]
                for i in range(w):
                    f[(p, i)] = (v >> i) & 1
            f.update({("initR", j): b for j, b in enumerate(ir)})
            f.update({("initU", u): b for u, b in enumerate(iu)})
            frames.append(f)
        res = rr.replay(P, frames, f"{tag}/{label}", top, expect_frame=fail_frame, expect_outputs=outputs)
        tried.append(label)
        if res["confirmed"]:
            return dict(res, start=label)
    return {"confirmed": False, "tried": tried}


# ------------------------------------------------------------------ B1

def b1(P, top, tag):
    d = rr.WORK / "runs" / tag
    d.mkdir(parents=True, exist_ok=True)
    fr, fm = P["fr"], P["fm"]
    match = rr.correspond(fr, fm)
    rv = re.sub(rf"\bmodule\s+{top}\b", f"module ref_{top}", Path(P["ref_rtl"]).read_text())
    mv = re.sub(rf"\bmodule\s+{top}\b", f"module mut_{top}", Path(P["flat"]).read_text())
    (d / "ref.v").write_text(rv)
    (d / "mut.v").write_text(mv)
    ins = [(p, w) for p, (dd, w) in sorted(fr["ports"].items()) if dd == "input" and p != "clk"]
    outs = [(p, w) for p, (dd, w) in sorted(fr["ports"].items()) if dd == "output"]
    probes = []   # (reg, idx, ref expr, mut expr)
    for k, j in sorted(match.items()):
        name, idx, w = fr["flops"][j]["reg"]
        probes.append((name, idx, f"R.{rr._vbit(name, idx, w)}", f"M.\\{fm['flops'][k]['iq']} "))
    runs = []
    for seed in range(SEEDS):
        rng = random.Random(1000 + seed)
        T = ["`timescale 1ns/1ns", "module tb;", "  reg clk;"]
        T += [f"  reg [{w-1}:0] {p};" for p, w in ins]
        T += [f"  wire [{w-1}:0] r_{p}, m_{p};" for p, w in outs]
        conn = ", ".join(f".{p}({p})" for p in ["clk"] + [p for p, _ in ins])
        T.append(f"  ref_{top} R({conn}, " + ", ".join(f".{p}(r_{p})" for p, _ in outs) + ");")
        T.append(f"  mut_{top} M({conn}, " + ", ".join(f".{p}(m_{p})" for p, _ in outs) + ");")
        T += ["  initial begin", "    clk = 0; #1;"]
        frames = []
        for t in range(CYCLES + 1):
            fv = {p: rng.getrandbits(w) for p, w in ins}
            fv[rr.RESET] = 1 if t == 0 else int(rng.random() < P_RST)
            frames.append(fv)
            for p, w in ins:
                T.append(f"    {p} = {w}'d{fv[p]};")
            T.append("    #1;")
            T.append(f'    $display("F {t} ' + " ".join(f"{p}=%b/%b" for p, _ in outs) + '", ' +
                     ", ".join(f"r_{p}, m_{p}" for p, _ in outs) + ");")
            if t == 1:
                for name, idx, re_, me_ in probes:
                    T.append(f'    $display("S {name} {idx} %b %b", {re_}, {me_});')
            T.append("    clk = 1; #1; clk = 0; #1;")
        T += ["    $finish;", "  end", "endmodule"]
        tb = d / f"tb{seed}.v"
        tb.write_text("\n".join(T) + "\n")
        c = subprocess.run(["iverilog", "-g2012", "-o", str(d / f"sim{seed}"), str(tb), str(d / "ref.v"),
                            str(d / "mut.v")], capture_output=True, text=True)
        if c.returncode:
            raise RuntimeError("iverilog failed: " + c.stderr[:2000])
        s = subprocess.run(["vvp", "-n", str(d / f"sim{seed}")], capture_output=True, text=True, timeout=300)
        (d / f"sim{seed}.log").write_text(s.stdout)
        first, blamed, first_out = None, set(), []
        for line in s.stdout.splitlines():
            p = line.split()
            if p[0] == "F" and int(p[1]) >= 1 and first is None:
                for item in p[2:]:
                    rvv, mvv = item.split("=")[1].split("/")
                    if any(a not in "xz" and a != b for a, b in zip(rvv, mvv)):
                        first = int(p[1])
                        first_out.append(item.split("=")[0])
            if p[0] == "S":
                a, b = p[3], p[4]
                if a not in "xz" and a != b:
                    blamed.add(p[1])
        runs.append({"seed": seed, "first_divergence": first, "outputs": first_out, "blamed": sorted(blamed),
                     "frames": frames})
    detected = any(r["first_divergence"] is not None for r in runs)
    blamed = sorted(set().union(*[r["blamed"] for r in runs]))
    return {"detected": detected, "blamed": blamed,
            "runs": [{k: v for k, v in r.items() if k != "frames"} for r in runs],
            "stimuli": [r for r in runs if r["first_divergence"] is not None]}


def b1_evidence(P, top, tag, stimuli):
    """Every detecting seed, every fixed concrete start; divergence required at B1's failing frame."""
    for run in stimuli:
        res = concrete_evidence(P, top, f"{tag}/seed{run['seed']}", run["frames"], run["first_divergence"],
                                run["outputs"])
        if res["confirmed"]:
            return dict(res, seed=run["seed"])
    return {"confirmed": False, "seeds_tried": [r["seed"] for r in stimuli]}


# ------------------------------------------------------------------ B2

def _xinit_json(js, out, modname):
    """Copy a flattened netlist, marking every flop's initial value as X."""
    data = json.loads(Path(js).read_text())
    _, mod = rr.module_of(js)
    for k, (cname, c) in enumerate(sorted(mod["cells"].items())):
        if c["type"] == "$_DFF_P_":
            mod["netnames"][f"rrq_{k}"] = {"hide_name": 0, "bits": c["connections"]["Q"],
                                           "attributes": {"init": "x"}}
    data["modules"] = {modname: mod}
    Path(out).write_text(json.dumps(data))


def b2(P, top, tag, config):
    d = rr.WORK / "runs" / tag
    d.mkdir(parents=True, exist_ok=True)
    fr, fm = P["fr"], P["fm"]
    match = rr.correspond(fr, fm)
    rw = {fr["flops"][j]["reg"][0]: fr["flops"][j]["reg"][2] for j in match.values()}
    regs = sorted(rw)
    _xinit_json(P["d"] / "ref" / "rtl.json", d / "ref_x.json", "REFX")
    _xinit_json(P["d"] / "mut" / f"map_{config}.json", d / "mut_x.json", "MUTX")
    ins = [(p, w) for p, (dd, w) in sorted(fr["ports"].items()) if dd == "input"]
    outs = [(p, w) for p, (dd, w) in sorted(fr["ports"].items()) if dd == "output"]
    probes = [(f"pr_{r}", rw[r]) for r in regs]
    H = ["module harness(" + ", ".join(f"input [{w-1}:0] {p}" for p, w in ins) + ", output bad, " +
         ", ".join(f"output [{rw[r]-1}:0] rx_{r}, output [{rw[r]-1}:0] mx_{r}, output [{rw[r]-1}:0] kd_{r}"
                   for r in regs) + ");",
         "  reg first = 1'b1; reg proto = 1'b0;",
         f"  always @(posedge clk) begin first <= 1'b0; if (first) proto <= {rr.RESET}; end"]
    for p, w in outs + probes:
        H.append(f"  wire [{w-1}:0] r_{p}_d, r_{p}_x, m_{p}_d, m_{p}_x;")
    conn = ", ".join(f".{p}({p})" for p, _ in ins)
    for inst, mod in (("r", "REFX"), ("m", "MUTX")):
        H.append(f"  {mod} {inst}({conn}, " + ", ".join(
            f".{p}_d({inst}_{p}_d), .{p}_x({inst}_{p}_x)" for p, _ in outs + probes) + ");")
    for p, _ in outs:
        H.append(f"  wire ob_{p} = !first & proto & (|(~r_{p}_x & (m_{p}_x | (m_{p}_d ^ r_{p}_d))));")
    H.append("  assign bad = " + " | ".join(f"ob_{p}" for p, _ in outs) + ";")
    for r in regs:
        H.append(f"  assign rx_{r} = r_pr_{r}_x;")
        H.append(f"  assign mx_{r} = m_pr_{r}_x;")
        H.append(f"  assign kd_{r} = ~r_pr_{r}_x & ~m_pr_{r}_x & (m_pr_{r}_d ^ r_pr_{r}_d);")
    H.append("endmodule")
    (d / "harness.v").write_text("\n".join(H) + "\n")
    cmds = [f"read_json {rr.flows.rel(d / 'ref_x.json')}", f"read_json {rr.flows.rel(d / 'mut_x.json')}"]
    for mod in ("REFX", "MUTX"):
        for r in regs:
            # probe wire pr_<reg> driven by the register's bits
            cmds.append(f"add -output pr_{r} {rw[r]} {mod}")
            cmds.append(f"connect -set pr_{r} {r} {mod}".replace(f" {mod}", "") if False else
                        f"cd {mod}; connect -set pr_{r} {r}; cd ..")
        # hide internal wire names so xprop's <port>_d/_x names cannot collide with them
        cmds.append(f"cd {mod}; rename -hide w:* i:* %d o:* %d; cd ..")
        cmds.append(f"xprop -split-outputs -assume-def-inputs -formal {mod}")
    cmds += [f"read_verilog {rr.flows.rel(d / 'harness.v')}", "hierarchy -check -top harness", "flatten",
             "proc", "opt_clean"]
    base = "; ".join(cmds) + "; "
    sets = f"-set-at 1 {rr.RESET} 1 -set-assumes"
    code, out, secs = rr.flows.yosys(base + f"sat -seq {B2_STEPS} {sets} -prove bad 0 -show-inputs -show bad," + ",".join(f"ob_{p}" for p, _ in outs) + " harness", d / "detect.log", timeout=rr.TIMEOUT)
    if code is None:
        detect = "inconclusive"
    elif "no model found: SUCCESS!" in out:
        detect = "pass"
    elif "model found: FAIL!" in out:
        detect = "fail"
    else:
        raise RuntimeError(f"B2 detection gave no verdict, see {d / 'detect.log'}")
    # Blame (PROTOCOL.md): right after the reset step, the register can be X in the faulty design while
    # the reference bit is never X, or both are known and can differ.
    blamed = []
    q = lambda name, prove: rr.flows.yosys(base + f"sat -seq 2 {sets} -prove-skip 1 -prove {prove} 0 harness",
                                           d / f"blame_{name}.log", timeout=rr.TIMEOUT)
    def verdict(res):
        if res[0] not in (0, None):
            raise RuntimeError(f"B2 blame query failed in {d}")
        return ("pass" if res[0] == 0 and "no model found: SUCCESS!" in res[1] else
                "fail" if res[0] == 0 and "model found: FAIL!" in res[1] else "unknown")
    for r in regs:
        hit = verdict(q(f"{r}_kd", f"kd_{r}")) == "fail"
        for i in range(rw[r]):
            if hit:
                break
            bit = f"rx_{r}[{i}]" if rw[r] > 1 else f"rx_{r}"
            mbit = f"mx_{r}[{i}]" if rw[r] > 1 else f"mx_{r}"
            if verdict(q(f"{r}_{i}_rx", bit)) == "pass" and verdict(q(f"{r}_{i}_mx", mbit)) == "fail":
                hit = True
        if hit:
            blamed.append(r)
    fail_frame, fail_outputs = None, []
    if detect == "fail":
        rows = b2_frames(d / "detect.log")
        bad_steps = [i for i, fv in enumerate(rows) if fv.get("bad") == "1"]
        fail_frame = bad_steps[0] if bad_steps else None
        fail_outputs = [p for p, _ in outs if fail_frame is not None and rows[fail_frame].get(f"ob_{p}") == "1"]
    return {"detected": detect == "fail", "status": detect, "blamed": blamed, "fail_frame": fail_frame,
            "fail_outputs": fail_outputs if detect == "fail" else []}


def b2_frames(log):
    """Input frames of B2's counterexample, parsed from the sat -show-inputs table."""
    rows = {}
    for line in Path(log).read_text().splitlines():
        m = re.match(r"^\s+(\d+)\s+\\(\S+)\s+\S+\s+\S+\s+([01x]+)\s*$", line)
        if m:
            rows.setdefault(int(m[1]), {})[m[2]] = m[3]
    return [rows[t] for t in sorted(rows)]


def b2_evidence(P, top, tag, res):
    if not res.get("detected") or res.get("fail_frame") is None:
        return {"confirmed": False}
    raw = b2_frames(Path(rr.WORK / "runs" / tag).parent / "b2" / "detect.log")
    ins = [(p, w) for p, (dd, w) in sorted(P["fr"]["ports"].items()) if dd == "input"]
    frames = []
    for fv in raw:
        f = {}
        for p, w in ins:
            bits = fv.get(p, "0" * w)
            if "x" in bits:
                raise ValueError("B2 trace has an undefined input")
            f[p] = int(bits, 2)
        frames.append(f)
    return concrete_evidence(P, top, tag, frames, res["fail_frame"], res["fail_outputs"])
