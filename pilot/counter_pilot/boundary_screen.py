"""Source-level eligibility screen for the second real-module round (rule: docs/direction-2026-12/GATE.md).

For every module of a corpus bundle, elaborated alone at default parameters
(read_verilog; hierarchy -check -top M; flatten; proc -norom), find pairs (L, U):
  L  a register of >= 2 bits assigned L+1 or L-1 (an $add/$sub of all L bits and constant 1 whose
     low |L| bits reach L's D through multiplexers);
  U  another register whose next-state logic uses a terminal predicate of L (L == / != constant,
     a reduction of L, or the carry/borrow bit of a widened L+-1);
  plus a SAT witness: changing only the predicate, with all inputs and all other flip-flops fixed,
  changes U's next value.
Never looks at mapped netlists or v3 output.

Usage: python3 boundary_screen.py <out_dir> <bundle_dir> [<bundle_dir> ...]
       python3 boundary_screen.py <out_dir> --files a.v b.v ...   (development)
"""
import hashlib
import json
import sys
from pathlib import Path

import flows

FLOPS = {"$dff", "$adff", "$sdff", "$dffe", "$adffe", "$sdffe", "$sdffce", "$aldff", "$aldffe", "$dffsr",
         "$dffsre"}
BAD = ("$mem", "$memrd", "$memwr", "$meminit", "$mem_v2", "$memrd_v2", "$memwr_v2", "$meminit_v2",
       "$dlatch", "$adlatch", "$dlatchsr", "$sr", "$fsm")
PRED_EQ = {"$eq", "$ne", "$eqx", "$nex"}
PRED_RED = {"$reduce_and", "$reduce_or", "$reduce_bool", "$logic_not"}


def yosys_json(files, top, out_json, log):
    incs = " ".join(sorted({f"-I {flows.rel(Path(f).parent)}" for f in files}))
    script = (f"read_verilog -defer {incs} {' '.join(flows.rel(f) for f in files)}; "
              f"hierarchy -check -top {top}; flatten; proc -norom; opt_clean; write_json {flows.rel(out_json)}")
    code, out, _ = flows.yosys(script, log)
    return code == 0 and out_json.is_file()


def module_names(files, work):
    out = work / "modules.json"
    incs = " ".join(sorted({f"-I {flows.rel(Path(f).parent)}" for f in files}))
    code, _, _ = flows.yosys(f"read_verilog -defer {incs} {' '.join(flows.rel(f) for f in files)}; "
                             f"write_json {flows.rel(out)}", work / "modules.log")
    if code != 0:
        return None
    return sorted(m.removeprefix("$abstract\\") for m in json.loads(out.read_text())["modules"])


def is_const(bits, value=None):
    if not all(isinstance(b, str) for b in bits):
        return False
    if value is None:
        return all(b in "01" for b in bits)
    return all(b in "01" for b in bits) and int("".join(reversed(bits)) or "0", 2) == value


def operand_is(bits, reg):
    """bits == reg's bits, optionally zero-padded at the top."""
    return bits[:len(reg)] == reg and all(b == "0" for b in bits[len(reg):])


def name_of(module, bits):
    names = [n for n, w in module["netnames"].items() if w["bits"] == bits]
    return sorted(names, key=lambda n: ("$" in n, n.count("."), len(n), n))[0] if names else None


def analyse(module):
    cells = module["cells"]
    types = {c["type"] for c in cells.values()}
    if any(t.startswith(BAD) or t in BAD for t in types):
        return {"skip": "memory, latch or FSM cell after proc"}
    if any(not t.startswith("$") for t in types):
        return {"skip": "black box or unelaborated instance"}
    flops = [c for c in cells.values() if c["type"] in FLOPS]
    if not flops:
        return {"skip": "no flip-flops"}
    if any(c["type"] in ("$dffsr", "$dffsre", "$aldff", "$aldffe") for c in flops):
        return {"skip": "set/reset or async-load flip-flops"}
    clocks = {(tuple(c["connections"]["CLK"]), c["parameters"].get("CLK_POLARITY", "1")[-1]) for c in flops}
    in_bits = {b for p in module["ports"].values() if p["direction"] == "input" for b in p["bits"]}
    if len(clocks) != 1 or len(next(iter(clocks))[0]) != 1 or next(iter(clocks))[0][0] not in in_bits:
        return {"skip": "not exactly one primary-input clock on one edge"}
    driver = {}
    for name, c in cells.items():
        for port, bits in c["connections"].items():
            if c.get("port_directions", {}).get(port) == "output":
                for b in bits:
                    if isinstance(b, int):
                        driver[b] = name
    regs = [{"q": c["connections"]["Q"], "d": c["connections"]["D"]} for c in flops]
    for r in regs:
        r["name"] = name_of(module, r["q"]) or f"q{r['q'][0]}"

    def mux_reach(bits):
        """Bits reachable backwards from `bits` through multiplexer data inputs only."""
        seen, todo = set(), [b for b in bits if isinstance(b, int)]
        while todo:
            b = todo.pop()
            if b in seen:
                continue
            seen.add(b)
            c = cells.get(driver.get(b))
            if c and c["type"] in ("$mux", "$pmux"):
                todo += [x for p in ("A", "B") for x in c["connections"][p] if isinstance(x, int)]
        return seen

    def cone(bits):
        """Combinational fan-in cone (all cells except flip-flops)."""
        seen, todo = set(), [b for b in bits if isinstance(b, int)]
        while todo:
            b = todo.pop()
            if b in seen:
                continue
            seen.add(b)
            c = cells.get(driver.get(b))
            if c and c["type"] not in FLOPS:
                for p, bb in c["connections"].items():
                    if c["port_directions"].get(p) == "input":
                        todo += [x for x in bb if isinstance(x, int)]
        return seen

    pairs = []
    counters = []
    for r in regs:
        w = len(r["q"])
        if w < 2:
            continue
        reach = mux_reach(r["d"])
        for name, c in cells.items():
            if c["type"] not in ("$add", "$sub"):
                continue
            a, b, y = c["connections"]["A"], c["connections"]["B"], c["connections"]["Y"]
            ok = ((operand_is(a, r["q"]) and is_const(b, 1)) or
                  (c["type"] == "$add" and operand_is(b, r["q"]) and is_const(a, 1)))
            if ok and len(y) >= w and all(x in reach for x in y[:w]):
                counters.append((r, c["type"], name))
                break
    counter_regs = {id(r) for r, _, _ in counters}
    for r, op, addname in counters:
        preds = []
        for name, c in cells.items():
            con = c["connections"]
            if c["type"] in PRED_EQ and ((operand_is(con["A"], r["q"]) and is_const(con["B"])) or
                                          (operand_is(con["B"], r["q"]) and is_const(con["A"]))):
                preds.append((name, con["Y"][0]))
            elif c["type"] in PRED_RED and operand_is(con["A"], r["q"]):
                preds.append((name, con["Y"][0]))
        y = cells[addname]["connections"]["Y"]
        if len(y) > len(r["q"]) and isinstance(y[len(r["q"])], int):
            preds.append((f"{addname} carry", y[len(r["q"])]))
        for u in regs:
            if u is r or set(u["q"]) & set(r["q"]):
                continue
            ucone = cone(u["d"])
            for pname, pbit in preds:
                if pbit in ucone:
                    pairs.append({"L": r["name"], "L_width": len(r["q"]), "direction": "up" if op == "$add" else "down",
                                  "U": u["name"], "U_width": len(u["q"]), "predicate": pname, "pred_bit": pbit,
                                  "u_d": u["d"], "cascade": id(u) in counter_regs})
    return {"flops": sum(len(r["q"]) for r in regs), "registers": len(regs), "counters": [r["name"] for r, _, _ in counters],
            "candidates": pairs}


def witness(module, top, pair, work, tag):
    """SAT: is there a state and input where flipping only the predicate changes U's next value?"""
    m = json.loads(json.dumps(module))
    cells = m["cells"]
    flops = [n for n, c in cells.items() if c["type"] in FLOPS]
    nxt = max([b for c in cells.values() for bb in c["connections"].values() for b in bb if isinstance(b, int)] +
              [b for p in m["ports"].values() for b in p["bits"] if isinstance(b, int)] + [1]) + 1
    st = [b for n in flops for b in cells[n]["connections"]["Q"]]
    for n in flops:
        del cells[n]
    p_old, p_new = pair["pred_bit"], nxt
    for c in cells.values():
        for port, bits in c["connections"].items():
            if c["port_directions"].get(port) == "input":
                c["connections"][port] = [p_new if b == p_old else b for b in bits]
    u_d = [p_new if b == p_old else b for b in pair["u_d"]]
    ins = {f"in{i}": p for i, p in enumerate([p for p in m["ports"].values() if p["direction"] == "input"])}
    m["ports"] = {name: {"direction": "input", "bits": p["bits"]} for name, p in ins.items()}
    m["ports"]["st"] = {"direction": "input", "bits": st}
    m["ports"]["pin"] = {"direction": "input", "bits": [p_new]}
    m["ports"]["u"] = {"direction": "output", "bits": u_d}
    m["netnames"] = {k: v for k, v in m["netnames"].items() if not any(b == p_old for b in v["bits"])}
    for k, p in m["ports"].items():
        m["netnames"][k] = {"bits": p["bits"], "hide_name": 0, "attributes": {}}
    jpath = work / f"{tag}_wit.json"
    jpath.write_text(json.dumps({"modules": {"cut": m}}))
    decl = [f"  input wire [{len(p['bits']) - 1}:0] {k};" for k, p in m["ports"].items() if k.startswith("in")]
    decl.append(f"  input wire [{len(st) - 1}:0] st;" if st else "")
    conn = ", ".join([f".{k}({k})" for k in m["ports"] if k.startswith("in")] + ([".st(st)"] if st else []))
    w = len(u_d)
    wrapper = "\n".join([f"module wit({', '.join([k for k in m['ports'] if k.startswith('in')] + (['st'] if st else []) + ['diff'])});"]
                        + decl + ["  output wire diff;", f"  wire [{w - 1}:0] u0, u1;",
                                  f"  cut a({conn}, .pin(1'b0), .u(u0));", f"  cut b({conn}, .pin(1'b1), .u(u1));",
                                  "  assign diff = u0 != u1;", "endmodule", ""])
    vpath = work / f"{tag}_wit.v"
    vpath.write_text(wrapper)
    code, out, _ = flows.yosys(f"read_json {flows.rel(jpath)}; read_verilog {flows.rel(vpath)}; hierarchy -top wit; "
                               f"flatten; opt_clean; sat -prove diff 0 -timeout 60 wit", work / f"{tag}_wit.log")
    if code == 0 and "model found: FAIL!" in out:
        return "found"
    if code == 0 and "SUCCESS!" in out:
        return "none"
    return "unknown"


def canon(module):
    """Hash of the elaborated module without source locations or generated names."""
    cells = sorted(json.dumps({"t": c["type"], "p": c["parameters"], "c": c["connections"]}, sort_keys=True)
                   for c in module["cells"].values())
    ports = sorted(json.dumps([k, p["direction"], len(p["bits"])]) for k, p in module["ports"].items())
    return hashlib.sha256(json.dumps([cells, ports]).encode()).hexdigest()


def screen(files, work, label):
    work.mkdir(parents=True, exist_ok=True)
    names = module_names(files, work)
    if names is None:
        return {"bundle": label, "error": "bundle does not parse"}
    report, seen = [], {}
    for top in names:
        tag = f"{label}_{top}".replace("/", "_")
        js = work / f"{tag}.json"
        if not yosys_json(files, top, js, work / f"{tag}.log"):
            report.append({"module": top, "skip": "parse or elaboration failed"})
            continue
        module = json.loads(js.read_text())["modules"][top]
        h = canon(module)
        if h in seen:
            report.append({"module": top, "skip": f"duplicate of {seen[h]}"})
            continue
        seen[h] = top
        res = analyse(module)
        res["module"] = top
        kept = []
        for i, p in enumerate(res.get("candidates", [])):
            # lowest common module: skip pairs whose registers both sit inside the same child instance
            pl, pu = p["L"].split(".")[0] if "." in p["L"] else None, p["U"].split(".")[0] if "." in p["U"] else None
            if pl is not None and pl == pu:
                continue
            p["witness"] = witness(module, top, p, work, f"{tag}_p{i}")
            p.pop("u_d"), p.pop("pred_bit")
            kept.append(p)
        res["candidates"] = kept
        res["pairs"] = [p for p in kept if p["witness"] == "found"]
        res["eligible"] = bool(res["pairs"])
        report.append(res)
    return {"bundle": label, "files": [flows.rel(f) for f in files], "modules": report}


def main():
    out = Path(sys.argv[1])
    if sys.argv[2] == "--files":
        bundles = [("dev", [Path(f).resolve() for f in sys.argv[3:]])]
    else:
        bundles = [(Path(d).name, sorted(Path(d).resolve().rglob("*.v"))) for d in sys.argv[2:]]
    result = [screen(files, out / label, label) for label, files in bundles]
    (out / "screen.json").write_text(json.dumps(result, indent=1) + "\n")
    for b in result:
        print(b["bundle"], b.get("error", ""))
        for m in b.get("modules", []):
            print(f"  {m['module']:30} " + (f"skip: {m['skip']}" if "skip" in m else
                  f"flops={m['flops']} counters={m['counters']} eligible={m['eligible']} "
                  f"pairs={[(p['L'], p['U'], p['predicate'].split('$')[1] if '$' in p['predicate'] else p['predicate'], p['cascade']) for p in m['pairs']]} "
                  f"rejected={sum(1 for p in m['candidates'] if p['witness'] != 'found')}"))


if __name__ == "__main__":
    main()
