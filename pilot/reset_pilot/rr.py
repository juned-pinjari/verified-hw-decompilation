#!/usr/bin/env python3
"""Reset-regression checker (pilot). See PROTOCOL.md.

Core idea: every flip-flop's power-up value becomes a free harness input
("init"), shared between the reference and the design under test for
corresponding bits (matched by RTL name). The harness then checks, with ABC
pdr (unbounded) and Yosys sat -tempinduct as a second engine, that after the
declared reset protocol the outputs agree at every later step.
"""
import json
import math
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "pilot/counter_pilot"))
import flows  # noqa: E402
import pdr_proof  # noqa: E402

WORK = HERE / "work"
LIB = flows.LIB
DFF_MODEL = flows.DFF_MODEL
TIMEOUT = 300
DESIGNS = {"spi": ("spi.v", "spi"), "uart_tx": ("uart_tx.v", "uart_tx"), "uart_rx": ("uart_rx.v", "uart_rx")}
RESET = "rst"


# ------------------------------------------------------------------ sources

def strip_init(text):
    """Remove Verilog initializers from reg declarations (ASIC flops ignore them)."""
    return re.sub(r"^(\s*reg\b[^=;]*?)\s*=\s*[^;]+;", r"\1;", text, flags=re.M)


def source(design):
    return (WORK / "src" / DESIGNS[design][0]).read_text()


def mutate(text, edits):
    for old, new in edits:
        if text.count(old) != 1:
            raise ValueError(f"edit target not unique/found: {old!r}")
        text = text.replace(old, new)
    return text


def yosys(script, log, timeout=TIMEOUT):
    code, out, secs = flows.yosys(script, log, timeout=timeout)
    if code != 0:
        raise RuntimeError(f"yosys failed, see {log}")
    return out


# ------------------------------------------------------------------ netlists

FLOP_PREP = "simplemap t:$dff; opt_clean; select -assert-none a:init; select -assert-none t:$dff t:$adff t:$sdff t:$dffe; "


def build(text, top, tag, config=None):
    """Write stripped RTL; return (rtl_or_netlist_path, flattened_json)."""
    d = WORK / "runs" / tag
    d.mkdir(parents=True, exist_ok=True)
    rtl = d / f"{top}.v"
    rtl.write_text(strip_init(text))
    if config is None:
        js = d / "rtl.json"
        yosys(f"read_verilog {flows.rel(rtl)}; hierarchy -check -top {top}; proc; flatten; opt_expr -mux_undef; opt_clean; "
              f"{FLOP_PREP}write_json {flows.rel(js)}", d / "rtl.log")
        return rtl, js
    net = d / f"{top}_{config}.v"
    yosys(f"read_verilog {flows.rel(rtl)}; hierarchy -check -top {top}; select -assert-none a:init; "
          f"synth -top {top} -noabc; dfflibmap -liberty {LIB}; abc {flows.CONFIGS[config]} -liberty {LIB}; "
          f"clean; write_verilog {flows.rel(net)}", d / f"synth_{config}.log")
    js = d / f"map_{config}.json"
    flat = d / f"flat_{config}.v"
    yosys(f"read_verilog {flows.rel(DFF_MODEL)}; read_liberty -nooverwrite -ignore_miss_func -ignore_buses {LIB}; "
          f"read_verilog {flows.rel(net)}; hierarchy -check -top {top}; flatten; proc; opt_clean; "
          f"write_verilog -noattr {flows.rel(flat)}; {FLOP_PREP}write_json {flows.rel(js)}", d / f"load_{config}.log")
    return net, js


def assert_no_x(js):
    _, mod = module_of(js)
    if any(b in ("x", "z") for c in mod["cells"].values() for bs in c["connections"].values() for b in bs):
        raise ValueError(f"x/z constants remain in {js}")


def module_of(js):
    mods = json.loads(Path(js).read_text())["modules"]
    (name, mod), = [(n, m) for n, m in mods.items() if not m.get("attributes", {}).get("blackbox")]
    return name, mod


def bit_names(mod, dotted=False):
    """bit id -> list of (name, index) for user-visible names."""
    names = {}
    for name, nn in mod["netnames"].items():
        if nn.get("hide_name") or name.startswith("$") or ("." in name) != dotted:
            continue
        off, upto = nn.get("offset", 0), nn.get("upto", 0)
        n = len(nn["bits"])
        for i, b in enumerate(nn["bits"]):
            if isinstance(b, int):
                idx = (off + n - 1 - i) if upto else (off + i)
                names.setdefault(b, []).append((name, idx, n))
    return names


def instrument(js, out_js, modname):
    """Replace each flop output Q by mux(sel, ov, q_reg); add ports ov, sel, st. Return flop metadata."""
    data = json.loads(Path(js).read_text())
    assert_no_x(js)
    _, mod = module_of(js)
    ports = set(mod["ports"])
    names = bit_names(mod)
    dotted = bit_names(mod, dotted=True)
    nxt = 1 + max([b for nn in mod["netnames"].values() for b in nn["bits"] if isinstance(b, int)] + [1])
    flops, new_cells = [], {}
    for cname, c in sorted(mod["cells"].items()):
        if c["type"] == "$scopeinfo":
            continue
        if "DFF" in c["type"] or c["type"].startswith("$_FF") or c["type"] in ("$dff", "$ff"):
            if c["type"] != "$_DFF_P_":
                raise ValueError(f"unsupported flop type {c['type']}")
            q = c["connections"]["Q"][0]
            k = len(flops)
            al = sorted(names.get(q, []))
            flops.append({"k": k, "cell": cname, "names": [(a, i) for a, i, _ in al],
                          "widths": {a: w for a, i, w in al},
                          "reg": next(((a, i, w) for a, i, w in al if a not in ports), None),
                          "iq": next((a for a, _, _ in dotted.get(q, []) if a.endswith(".IQ")), None),
                          "src": c.get("attributes", {}).get("src", "")})
            r, ovb, selb = nxt, nxt + 1, nxt + 2
            nxt += 3
            c["connections"]["Q"] = [r]
            new_cells[f"$rr_mux{k}"] = {"hide_name": 1, "type": "$_MUX_", "parameters": {}, "attributes": {},
                                        "port_directions": {"A": "input", "B": "input", "S": "input", "Y": "output"},
                                        "connections": {"A": [r], "B": [ovb], "S": [selb], "Y": [q]}}
            flops[-1]["bits"] = (q, ovb, selb)
    mod["cells"].update(new_cells)
    n = len(flops)
    if n:
        mod["ports"]["rr_ov"] = {"direction": "input", "bits": [f["bits"][1] for f in flops]}
        mod["ports"]["rr_sel"] = {"direction": "input", "bits": [f["bits"][2] for f in flops]}
        mod["ports"]["rr_st"] = {"direction": "output", "bits": [f["bits"][0] for f in flops]}
    old = module_of(js)[0]
    data["modules"] = {modname: mod}
    Path(out_js).write_text(json.dumps(data))
    for f in flops:
        f.pop("bits")
    return {"ports": {p: (v["direction"], len(v["bits"])) for p, v in mod["ports"].items()
                      if not p.startswith("rr_")}, "flops": flops, "orig": old}


def correspond(fr, fm):
    """Map each M flop to an R flop if all its names agree on exactly one R bit."""
    rbit = {}
    for f in fr["flops"]:
        for nm in f["names"]:
            rbit[tuple(nm)] = f["k"]
    match = {}
    for f in fm["flops"]:
        # Names that are not RTL flop names (combinational aliases) are ignored;
        # every flop name the mapped bit carries must point to the same RTL bit.
        hits = {rbit[tuple(nm)] for nm in f["names"] if tuple(nm) in rbit}
        if len(hits) == 1:
            match[f["k"]] = hits.pop()
    if len(set(match.values())) != len(match):
        raise ValueError("two mapped flops match one RTL bit")
    return match


# ------------------------------------------------------------------ harness

def harness_v(fr, fm, match, mode, patch_regs=()):
    """mode 'regress': reset protocol at step 1, outputs compared from step 2.
    mode 'prov': no protocol, outputs compared from step 1 (provenance)."""
    if fr["ports"] != fm["ports"]:
        raise ValueError(f"interface mismatch {fr['ports']} vs {fm['ports']}")
    ins = [(p, w) for p, (d, w) in sorted(fr["ports"].items()) if d == "input"]
    outs = [(p, w) for p, (d, w) in sorted(fr["ports"].items()) if d == "output"]
    nr, nm = len(fr["flops"]), len(fm["flops"])
    unm = [f["k"] for f in fm["flops"] if f["k"] not in match]
    L = ["module harness("]
    decl = [f"  input [{w-1}:0] {p}" for p, w in ins]
    decl += [f"  input [{nr-1}:0] initR", f"  input [{max(len(unm),1)-1}:0] initU", "  output bad"]
    L.append(",\n".join(decl) + ");")
    L += ["  reg first = 1'b1; reg proto = 1'b0; reg rstp = 1'b0;",
          f"  always @(posedge clk) begin first <= 1'b0; rstp <= {RESET}; if (first) proto <= {RESET}; end",
          f"  wire [{nr-1}:0] stR; wire [{nm-1}:0] stM, ovM, selM;"]
    for p, w in outs:
        L.append(f"  wire [{w-1}:0] r_{p}, m_{p};")
    conn = ", ".join(f".{p}({p})" for p, _ in ins)
    L.append(f"  REFC r({conn}, " + ", ".join(f".{p}(r_{p})" for p, _ in outs) +
             f", .rr_ov(initR), .rr_sel({{{nr}{{first}}}}), .rr_st(stR));")
    L.append(f"  MUTC m({conn}, " + ", ".join(f".{p}(m_{p})" for p, _ in outs) +
             ", .rr_ov(ovM), .rr_sel(selM), .rr_st(stM));")
    patch_bits = set()
    for f in fm["flops"]:
        k = f["k"]
        if k in match:
            j = match[k]
            reg = fr["flops"][j]["reg"]
            patched = reg is not None and reg[0] in patch_regs
            if patched:
                patch_bits.add(k)
            L.append(f"  assign ovM[{k}] = first ? initR[{j}] : stR[{j}];")
            L.append(f"  assign selM[{k}] = first" + (" | rstp;" if patched else ";"))
        else:
            L.append(f"  assign ovM[{k}] = initU[{unm.index(k)}];")
            L.append(f"  assign selM[{k}] = first;")
    diff = " | ".join(f"(r_{p} != m_{p})" for p, _ in outs)
    if mode == "regress":
        L.append(f"  assign bad = !first & proto & ({diff});")
    else:
        L.append(f"  assign bad = !first & ({diff});")
    L.append("endmodule")
    return "\n".join(L) + "\n", patch_bits


def prove(rjs, mjs, hv, tag, engine="pdr"):
    d = WORK / "runs" / tag
    d.mkdir(parents=True, exist_ok=True)
    hp = d / "harness.v"
    hp.write_text(hv)
    load = (f"read_json {flows.rel(rjs)}; read_json {flows.rel(mjs)}; read_verilog {flows.rel(hp)}; "
            "hierarchy -check -top harness; flatten; proc; opt_clean; "
            "setundef -undriven -anyseq; zinit -all; ")
    t0 = time.monotonic()
    if engine == "sat":
        code, out, _ = flows.yosys(load + "sat -tempinduct -set-init-zero -prove bad 0 -maxsteps 40 harness",
                                   d / "sat.log", timeout=TIMEOUT)
        secs = round(time.monotonic() - t0, 2)
        if code == 0 and "Induction step proven: SUCCESS!" in out:
            return {"status": "pass", "engine": "sat", "seconds": secs}
        if code == 0 and "model found for base case: FAIL!" in out:
            return {"status": "fail", "engine": "sat", "seconds": secs}
        return {"status": "inconclusive", "engine": "sat", "seconds": secs}
    aig, amap, cex = d / "h.aig", d / "h.map", d / "h.cex"
    yosys(load + f"dffunmap; techmap; aigmap; opt_clean; write_aiger -zinit -map {flows.rel(amap)} {flows.rel(aig)}",
          d / "aig.log")
    if cex.exists():
        cex.unlink()
    abc = str(pdr_proof.abc_binary())
    deadline = t0 + TIMEOUT          # one 300 s budget per check, shared by both phases

    def run_abc(cmd):
        left = int(deadline - time.monotonic())
        if left < 5:
            return None, "budget exhausted"
        try:
            r = subprocess.run([abc, "-c", f"read_aiger {aig}; strash; " + cmd.replace("@T", str(left))],
                               capture_output=True, text=True, timeout=left, cwd=d)
            return r.returncode, r.stdout + r.stderr
        except subprocess.TimeoutExpired:
            return None, "timeout"

    # Phase 1: register correspondence (scorr), then pdr, or iprove if no latches remain. Only a proof counts.
    c1, out1 = run_abc("scorr; print_stats; pdr -T @T")
    proved = c1 == 0 and "Property proved" in out1
    if not proved and c1 == 0 and re.search(r"lat =\s+0\s", out1):
        c2, ip = run_abc("scorr; iprove")
        out1 += ip
        proved = c2 == 0 and "UNSATISFIABLE" in ip and "SATISFIABLE " not in ip.replace("UNSATISFIABLE", "")
    log = out1
    if proved:
        (d / "pdr.log").write_text(log + "\nPROVED (phase 1)")
        return {"status": "pass", "engine": "pdr", "seconds": round(time.monotonic() - t0, 2)}
    # Phase 2: plain pdr on the original network decides failures and writes the counterexample.
    c3, out2 = run_abc(f"pdr -T @T; write_cex -n {cex}")
    (d / "pdr.log").write_text(log + "\n--- phase 2 ---\n" + out2)
    secs = round(time.monotonic() - t0, 2)
    if c3 == 0 and "Property proved" in out2:
        return {"status": "pass", "engine": "pdr", "seconds": secs}
    m = re.search(r"was asserted in frame (\d+)", out2)
    if c3 == 0 and m and cex.is_file():
        frames = parse_cex(cex, amap)
        if len(frames) != int(m[1]) + 1:
            raise ValueError(f"cex length {len(frames)} does not match failing frame {m[1]} in {d}")
        return {"status": "fail", "engine": "pdr", "seconds": secs, "cex": frames, "fail_frame": int(m[1])}
    return {"status": "inconclusive", "engine": "pdr", "seconds": secs}


def parse_cex(cex, amap):
    """Return list of frames: {harness input bit name: 0/1}."""
    inputs = {}
    for line in Path(amap).read_text().splitlines():
        p = line.split()
        if p[0] == "input":
            inputs[int(p[1])] = (p[3], int(p[2]))
    frames = {}
    for l in Path(cex).read_text().splitlines():
        m = re.match(r"pi(\d+)@(\d+)=([01x]?)$", l.strip())
        if m:
            i, f, v = int(m[1]), int(m[2]), m[3]
            frames.setdefault(f, {})[inputs[i]] = 1 if v == "1" else 0
    if (not frames or sorted(frames) != list(range(len(frames)))
            or any(len(frames[f]) != len(inputs) for f in frames)):
        raise ValueError(f"cannot parse cex {cex}")
    frames = [frames[f] for f in sorted(frames)]
    return frames


# ------------------------------------------------------------------ pipeline

def clocked_blocks(text):
    blocks = []
    for m in re.finditer(r"always\s*@\s*\(\s*posedge\s+clk\s*\)\s*begin\b", text):
        depth, i = 1, m.end()
        for tok in re.finditer(r"\b(begin|end)\b", text[i:]):
            depth += 1 if tok[1] == "begin" else -1
            if depth == 0:
                blocks.append((m.start(), i + tok.start()))
                break
    return blocks


def clocked_regs(text):
    """Names assigned with <= inside posedge-clk blocks (including concatenation targets)."""
    regs = set()
    for s, e in clocked_blocks(text):
        for lhs, _ in re.findall(r"(\{[^}]*\}|[A-Za-z_][A-Za-z0-9_]*)\s*(\[[^\]]*\])?\s*<=", text[s:e]):
            regs.update(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", lhs))
    return regs


def set_regs(info, text):
    """Pick, for each RTL flop, the alias that is a clocked register in the source."""
    cl = clocked_regs(strip_init(text))
    for f in info["flops"]:
        cands = [(a, i) for a, i in f["names"] if a in cl]
        names = {a for a, _ in cands}
        if len(names) != 1:
            raise ValueError(f"flop {f['names']} has {len(names)} clocked-register names")
        a, i = cands[0]
        f["reg"] = (a, i, f["widths"][a])

def prepare(ref_text, mut_text, top, config, tag):
    """Build reference RTL, mutant RTL and mutant netlist; instrument all three."""
    d = WORK / "runs" / tag
    _, rjs = build(ref_text, top, f"{tag}/ref")
    mrtl, mrjs = build(mut_text, top, f"{tag}/mut")
    net, mjs = build(mut_text, top, f"{tag}/mut", config)
    fr = instrument(rjs, d / "ref_i.json", "REFC")
    fmr = instrument(mrjs, d / "mutrtl_i.json", "REFC")
    fm = instrument(mjs, d / "mut_i.json", "MUTC")
    set_regs(fr, ref_text)
    set_regs(fmr, mut_text)
    return {"d": d, "fr": fr, "fmr": fmr, "fm": fm, "ref_rtl": d / "ref" / f"{top}.v", "mut_rtl": mrtl,
            "net": net, "flat": d / "mut" / f"flat_{config}.v"}


def check(P, tag, patch=(), engine="pdr"):
    match = correspond(P["fr"], P["fm"])
    hv, _ = harness_v(P["fr"], P["fm"], match, "regress", patch)
    return prove(P["d"] / "ref_i.json", P["d"] / "mut_i.json", hv, tag, engine)


def provenance(P, tag):
    match = correspond(P["fmr"], P["fm"])
    hv, _ = harness_v(P["fmr"], P["fm"], match, "prov")
    res = prove(P["d"] / "mutrtl_i.json", P["d"] / "mut_i.json", hv, tag)
    res["matched"] = len(match)
    res["flops"] = len(P["fm"]["flops"])
    return res


def registers(P):
    match = correspond(P["fr"], P["fm"])
    regs = sorted({P["fr"]["flops"][j]["reg"][0] for j in match.values() if P["fr"]["flops"][j]["reg"]})
    return regs


def localize(P, tag):
    regs = registers(P)
    full = check(P, f"{tag}/loc_all", regs)
    if full["status"] != "pass":
        return {"status": "no patch set passes", "all": full["status"]}
    keep = list(regs)
    for r in regs:
        trial = [x for x in keep if x != r]
        if check(P, f"{tag}/loc_minus_{r}", trial)["status"] == "pass":
            keep = trial
    irr = all(check(P, f"{tag}/loc_irr_{r}", [x for x in keep if x != r])["status"] == "fail" for r in keep)
    return {"status": "ok", "blamed": keep, "irredundant": irr}


# ------------------------------------------------------------------ replay (Icarus)

def _vbit(name, idx, width):
    esc = name if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) else f"\\{name} "
    return esc if width == 1 else f"{esc}[{idx}]"


def replay(P, frames, tag, top, ref_rtl=None, mut_flat=None, extend=0, expect_frame=None, expect_outputs=None):
    """Simulate reference RTL and mapped flat netlist in Icarus from the
    counterexample's initial state and inputs; return per-frame outputs."""
    d = WORK / "runs" / tag
    d.mkdir(parents=True, exist_ok=True)
    ref_rtl = ref_rtl or P["ref_rtl"]
    mut_flat = mut_flat or P["flat"]
    fr, fm = P["fr"], P["fm"]
    match = correspond(fr, fm)
    unm = [f["k"] for f in fm["flops"] if f["k"] not in match]
    rv = re.sub(rf"\bmodule\s+{top}\b", f"module ref_{top}", Path(ref_rtl).read_text())
    mv = re.sub(rf"\bmodule\s+{top}\b", f"module mut_{top}", Path(mut_flat).read_text())
    (d / "ref.v").write_text(rv)
    (d / "mut.v").write_text(mv)
    ins = [(p, w) for p, (dd, w) in sorted(fr["ports"].items()) if dd == "input"]
    outs = [(p, w) for p, (dd, w) in sorted(fr["ports"].items()) if dd == "output"]
    val = lambda f, name, i: f[(name, i)]
    if extend:
        tail = dict(frames[-1])
        tail[(RESET, 0)] = 0
        frames = list(frames) + [tail] * extend
    T = ["`timescale 1ns/1ns", "module tb;"]
    T += [f"  reg [{w-1}:0] {p};" for p, w in ins]
    for p, w in outs:
        T.append(f"  wire [{w-1}:0] r_{p}, m_{p};")
    conn = ", ".join(f".{p}({p})" for p, _ in ins)
    T.append(f"  ref_{top} R({conn}, " + ", ".join(f".{p}(r_{p})" for p, _ in outs) + ");")
    T.append(f"  mut_{top} M({conn}, " + ", ".join(f".{p}(m_{p})" for p, _ in outs) + ");")
    T.append("  initial begin")
    T.append("    clk = 0; #1;")
    f0 = frames[0]
    for f in fr["flops"]:
        name, idx, w = f["reg"]
        T.append(f"    R.{_vbit(name, idx, w)} = 1'b{val(f0, 'initR', f['k'])};")
    for f in fm["flops"]:
        if not f["iq"]:
            raise ValueError("mapped flop without IQ register")
        v = val(f0, "initR", match[f["k"]]) if f["k"] in match else val(f0, "initU", unm.index(f["k"]))
        T.append(f"    M.\\{f['iq']} = 1'b{v};")
    for t_, fv in enumerate(frames):
        for p, w in ins:
            if p == "clk":
                continue
            bits = "".join(str(fv[(p, i)]) for i in reversed(range(w)))
            T.append(f"    {p} = {w}'b{bits};")
        T.append("    #1;")
        T.append(f'    $display("F {t_} ' + " ".join(f"{p}=%b/%b" for p, _ in outs) + '", ' +
                 ", ".join(f"r_{p}, m_{p}" for p, _ in outs) + ");")
        T.append("    clk = 1; #1; clk = 0; #1;")
    T += ["    $finish;", "  end", "endmodule"]
    (d / "tb.v").write_text("\n".join(T) + "\n")
    c = subprocess.run(["iverilog", "-g2012", "-o", str(d / "sim"), str(d / "tb.v"), str(d / "ref.v"), str(d / "mut.v")],
                       capture_output=True, text=True)
    if c.returncode:
        raise RuntimeError("iverilog failed: " + c.stderr[:2000])
    try:
        s = subprocess.run(["vvp", "-n", str(d / "sim")], capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return {"confirmed": False, "inconclusive": "replay timeout", "diff_frames": None}
    (d / "sim.log").write_text(s.stdout + s.stderr)
    rows = []
    for line in s.stdout.splitlines():
        if line.startswith("F "):
            parts = line.split()[2:]
            diff = [p.split("=")[0] for p in parts if p.split("=")[1].split("/")[0] != p.split("=")[1].split("/")[1]]
            xs = [p.split("=")[0] for p in parts if set(p.split("=")[1]) & set("xzXZ")]
            rows.append({"diff": diff, "x": xs})
    if len(rows) != len(frames):
        raise RuntimeError(f"replay produced {len(rows)} frames, expected {len(frames)}")
    last = len(frames) - 1 - extend
    first = next((i for i, r in enumerate(rows) if r["diff"] and i >= 1), None)
    # Same rule for every tool: reset at step 1, no X anywhere, and a concrete divergence at the frame the
    # tool reported as failing (or, if it reported none, at some step after reset).
    at = expect_frame if expect_frame is not None else first
    ok = (frames[0][(RESET, 0)] == 1 and at is not None and 1 <= at <= last and bool(rows[at]["diff"])
          and not any(r["x"] for r in rows)
          and (expect_outputs is None or bool(set(expect_outputs) & set(rows[at]["diff"]))))
    return {"confirmed": ok, "first_divergence": first, "last_frame": last, "checked_frame": at,
            "outputs": rows[at]["diff"] if at is not None else [],
            "diff_frames": [i for i, r in enumerate(rows) if r["diff"]]}


# ------------------------------------------------------------------ repair

def post_reset_value(rtl_path, top, reg, width, tag):
    """Constant value of `reg` right after one reset step in the given RTL, or None."""
    d = WORK / "runs" / tag
    d.mkdir(parents=True, exist_ok=True)
    load = (f"read_verilog {flows.rel(rtl_path)}; hierarchy -check -top {top}; proc; flatten; "
            "opt_expr -mux_undef; opt_clean; ")
    out = yosys(load + f"sat -seq 2 -set-at 1 {RESET} 1 -show {reg} {top}", d / f"val_{reg}.log")
    m = re.search(rf"^\s+2\s+\\{re.escape(reg)}\s+\S+\s+\S+\s+([01x]+)\s*$", out, re.M)
    if not m or "x" in m[1]:
        return None
    val = m[1].rjust(width, "0")
    out = yosys(load + f"sat -seq 2 -set-at 1 {RESET} 1 -prove-skip 1 -prove {reg} {width}'b{val} {top}",
                d / f"prove_{reg}.log")
    return val if "no model found: SUCCESS!" in out else None


def insert_reset(text, reg, width, val):
    """Append `if (rst) reg <= val;` as the last statement of reg's clocked always block."""
    blocks = clocked_blocks(text)
    hits = [(s, e) for s, e in blocks if re.search(rf"\b{re.escape(reg)}\b[^;]*<=", text[s:e])]
    if len(hits) != 1:
        raise ValueError(f"cannot place repair for {reg}: {len(hits)} blocks")
    s, e = hits[0]
    return text[:e] + f"    if ({RESET}) {reg} <= {width}'b{val};\n" + text[e:]


def repair(ref_text, mut_text, top, regs, tag):
    """Generic repair of the given registers; returns repaired text or reason."""
    _, rjs = build(ref_text, top, f"{tag}/refval")
    ref_rtl = WORK / "runs" / tag / "refval" / f"{top}.v"
    _, mod = module_of(rjs)
    text = mut_text
    for r in regs:
        width = len(mod["netnames"][r]["bits"])
        v = post_reset_value(ref_rtl, top, r, width, tag)
        if v is None:
            return None, f"reference value of {r} after reset is not a constant"
        text = insert_reset(text, r, width, v)
    return text, "ok"
