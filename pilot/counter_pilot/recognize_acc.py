#!/usr/bin/env python3
"""Accumulator recognizer with operand discovery (rules in ACCUMULATOR.md).

Template: acc <= reset ? 0 : (enable ? acc + x : acc)

Input: a normalized Yosys JSON netlist only. Port boundaries and port bit order
are ignored: every non-clock input bit goes into one pool, and the recognizer
must work out which bits form the operand x, in which order, and which bits are
reset and enable. Port names are copied into the emitted RTL; no decision uses them.

Rules:
  A1  one positive-edge clock driven by a primary input
  A2  state order: flip-flop k's next state structurally depends on state bits 0..k
  A3  operand bits: each input bit must reach a suffix k..w-1 of next-state bits;
      exactly one input bit starts at k for every k = 1..w-1 (these are x[k]);
      exactly three input bits reach all bits (x[0], reset, enable)
  A4  roles: try the 6 assignments of x[0], reset, enable; screen each on test
      vectors (exhaustive up to 20 variables, else 4,096 random), then run an
      exact SAT check of the next-state logic against the template with every
      state bit and input free. Exactly one assignment must hold.
  A5  every output bit is a register bit
"""
import argparse
import json
import random
from pathlib import Path

import flows
from recognize_v3 import Netlist, Unsupported, VERILOG, emit_gates, vectors

RULES_VERSION = "accumulator-v1"


def structural_support(net, bit, leaves, memo, active):
    if isinstance(bit, str):
        return set()
    if bit in leaves:
        return {bit}
    if bit in memo:
        return memo[bit]
    if bit in active or bit not in net.gates:
        raise Unsupported("cycle or undriven signal")
    active.add(bit)
    out = set().union(*(structural_support(net, b, leaves, memo, active) for b in net.gates[bit][1].values()))
    active.discard(bit)
    memo[bit] = out
    return out


def add_lsb(q, x, mask):
    """Bit-parallel q + x (LSB-first lists, truncated to len(q))."""
    carry, out = 0, []
    for a, b in zip(q, x):
        out.append(a ^ b ^ carry)
        carry = (a & b) | (a & carry) | (b & carry)
    return out


def exact_check(net, data, q_lsb, d_lsb, x_bits, r, e, work, label):
    """'holds' if next-state == template for every state and input, else 'fails'."""
    w = len(q_lsb)
    names = {b: f"di{i}" for i, b in enumerate(data)}
    names.update({q: f"q{k}" for k, q in enumerate(q_lsb)})
    names.update({y: f"g{y}" for y in net.gates})

    def s(bit):
        if isinstance(bit, str):
            if bit not in "01":
                raise Unsupported("undefined constant")
            return "1'b" + bit
        if bit not in names:
            raise Unsupported("next-state logic reads a signal outside inputs and state")
        return names[bit]
    ports = [f"di{i}" for i in range(len(data))] + [f"q{k}" for k in range(w)] + [f"n{k}" for k in range(w)]
    decl = ([f"  input wire di{i};" for i in range(len(data))] + [f"  input wire q{k};" for k in range(w)]
            + [f"  output wire n{k};" for k in range(w)])
    nsl = [f"module nsl({', '.join(ports)});"] + decl + [f"  wire {names[y]};" for y in net.gates]
    nsl += [f"  assign {names[y]} = " + VERILOG[kind].format(**{p: s(b) for p, b in ins.items()}) + ";"
            for y, (kind, ins) in net.gates.items()]
    nsl += [f"  assign n{k} = {s(d)};" for k, d in enumerate(d_lsb)] + ["endmodule", ""]
    qv = "{" + ", ".join(f"q{k}" for k in reversed(range(w))) + "}"
    xv = "{" + ", ".join(names[b] for b in reversed(x_bits)) + "}"
    tpl = [f"module tpl({', '.join(ports)});"] + decl + [
        f"  wire [{w - 1}:0] q = {qv};", f"  wire [{w - 1}:0] x = {xv};",
        f"  wire [{w - 1}:0] n = {names[r]} ? {w}'d0 : ({names[e]} ? q + x : q);"]
    tpl += [f"  assign n{k} = n[{k}];" for k in range(w)] + ["endmodule", ""]
    work.mkdir(parents=True, exist_ok=True)
    path = work / f"{label}.v"
    path.write_text("\n".join(nsl) + "\n".join(tpl))
    code, out, _ = flows.yosys(f"read_verilog {flows.rel(path)}; miter -equiv -flatten -make_outputs nsl tpl miter; "
                               "hierarchy -top miter; sat -prove trigger 0 miter", work / f"{label}.log")
    if code == 0 and "no model found: SUCCESS!" in out:
        return "holds"
    return "fails" if "model found: FAIL!" in out else f"error (exit {code})"


def recognize(net, work, label):
    report = {"rules": RULES_VERSION}
    if not net.ffs:
        raise Unsupported("no flip-flops")
    clocks = {c for c, _, _ in net.ffs}
    input_bits = {b: (n, i) for n, i, b in net.inputs}
    if len(clocks) != 1 or next(iter(clocks)) not in input_bits:
        raise Unsupported("not exactly one clock driven by a primary input")             # A1
    clock = next(iter(clocks))
    data = [b for _, _, b in net.inputs if b != clock]
    qs = [q for _, q, _ in net.ffs]
    ds = [d for _, _, d in net.ffs]
    leaves = set(data) | set(qs)
    memo, active = {}, set()
    support = [structural_support(net, d, leaves, memo, active) for d in ds]
    w = len(qs)
    state_support = [s & set(qs) for s in support]
    order = sorted(range(w), key=lambda i: len(state_support[i]))                         # A2
    for rank, i in enumerate(order):
        if state_support[i] != {qs[j] for j in order[:rank + 1]}:
            report["reason"] = "state dependencies do not form an LSB-first carry chain"
            return None, report
    q_lsb, d_lsb = [qs[i] for i in order], [ds[i] for i in order]
    reach = {b: {k for k, i in enumerate(order) if b in support[i]} for b in data}       # A3
    starts = {}
    for b, ks in reach.items():
        if not ks:
            continue                                   # unused input bit
        lo = min(ks)
        if ks != set(range(lo, w)):
            report["reason"] = "an input bit does not reach a contiguous top range of state bits"
            return None, report
        starts.setdefault(lo, []).append(b)
    if any(len(starts.get(k, [])) != 1 for k in range(1, w)) or len(starts.get(0, [])) != 3:
        report["reason"] = "input bits do not split into one operand bit per position plus two controls"
        return None, report
    upper = [starts[k][0] for k in range(1, w)]
    variables = data + qs
    pats, mask, mode = vectors(len(variables))
    report["vector_mode"] = mode
    base = dict(zip(variables, pats))
    nxt = net.evaluate(base, d_lsb, mask)
    q_vec = [base[q] for q in q_lsb]
    screened, exact = [], {}
    for x0 in starts[0]:                                                                   # A4
        r_e = [b for b in starts[0] if b != x0]
        for r, e in (r_e, r_e[::-1]):
            x_bits = [x0] + upper
            s = add_lsb(q_vec, [base[b] for b in x_bits], mask)
            exp = [(~base[r] & mask) & ((base[e] & s[k]) | (~base[e] & q_vec[k] & mask)) for k in range(w)]
            if exp == nxt:
                screened.append((x0, r, e))
                exact[(x0, r, e)] = exact_check(net, data, q_lsb, d_lsb, x_bits, r, e, work,
                                                f"{label}_x{x0}_r{r}_e{e}")
    report["screened"] = len(screened)
    report["exact_checks"] = [{"x0": input_bits[k[0]], "reset": input_bits[k[1]], "enable": input_bits[k[2]],
                               "result": v} for k, v in exact.items()]
    if any(v not in ("holds", "fails") for v in exact.values()):
        raise Unsupported("exact check did not complete")
    held = [k for k, v in exact.items() if v == "holds"]
    if len(held) != 1:
        report["reason"] = f"{len(held)} role assignments satisfy the template exactly ({len(screened)} passed the screen)"
        return None, report
    x0, r, e = held[0]
    position = {q: k for k, q in enumerate(q_lsb)}
    for _, _, bit in net.outputs:                                                          # A5
        if bit not in position:
            report["reason"] = "an output bit is not a register bit"
            return None, report
    x_bits = [x0] + upper
    report.update(recognized="accumulator", width=w, reset=input_bits[r], enable=input_bits[e],
                  operand=[input_bits[b] for b in x_bits])
    return {"clock": clock, "reset": r, "enable": e, "x": x_bits, "position": position, "width": w}, report


def emit(net, found):
    names = {b: f"{n}[{i}]" for n, i, b in net.inputs}
    w = found["width"]
    lines = [f"module counter({', '.join(net.ports)});"]
    for name, port in net.ports.items():
        lines.append(f"  {port['direction']} wire [{len(port['bits']) - 1}:0] {name};")
    lines.append(f"  wire [{w - 1}:0] lift_x = {{{', '.join(names[b] for b in reversed(found['x']))}}};")
    lines.append(f"  reg [{w - 1}:0] lift_acc;")
    lines.append(f"  always @(posedge {names[found['clock']]})")
    lines.append(f"    if ({names[found['reset']]}) lift_acc <= {w}'d0;")
    lines.append(f"    else if ({names[found['enable']]}) lift_acc <= lift_acc + lift_x;")
    for name, port in net.ports.items():
        if port["direction"] == "output":
            bits = ", ".join(f"lift_acc[{found['position'][b]}]" for b in reversed(port["bits"]))
            lines.append(f"  assign {name} = {{{bits}}};")
    return "\n".join(lines + ["endmodule", ""])


def lift(json_path, out_path):
    module = json.loads(Path(json_path).read_text())["modules"]["counter"]
    work = Path(out_path).resolve().parent / "exact_checks"
    try:
        net = Netlist(module)
        found, report = recognize(net, work, Path(out_path).stem)
        Path(out_path).write_text(emit(net, found) if found else emit_gates(net))
        if not found:
            report["recognized"] = None
        return report
    except Unsupported as exc:
        return {"rules": RULES_VERSION, "recognized": None, "unsupported": str(exc)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("netlist_json", type=Path)
    ap.add_argument("output", type=Path)
    a = ap.parse_args()
    print(json.dumps(lift(a.netlist_json, a.output), indent=2))
