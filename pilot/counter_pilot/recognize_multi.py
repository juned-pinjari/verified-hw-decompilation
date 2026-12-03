#!/usr/bin/env python3
"""Multi-register recognizer: find counters and accumulators inside a mixed netlist.

Input: a normalized Yosys JSON netlist only. Port boundaries and port bit order
are ignored for decisions; port names are only copied into the emitted RTL.

Rules (see MULTI.md):
  M1  one positive-edge clock driven by a primary input
  M2  registers: flip-flops are grouped into connected components of the
      state-dependency graph (an edge joins two flip-flops when one appears in
      the other's next-state logic)
  M3  a group is a candidate only if its bits form an LSB-first chain:
      bit k depends on group bits 0..k
  M4  input bits that reach the group must each reach a top range k..w-1.
      Shape "counter": exactly two bits reach every position, none start higher.
      Shape "accumulator": three bits reach every position, one starts at each k >= 1.
  M5  each role assignment for the shape is screened on test vectors, then must
      pass an exact SAT check of the group's next-state logic against the template,
      with every input and every flip-flop free. Exactly one assignment must hold.
      Templates:  counter      q <= r ? 0 : (e ? q + 1 : q)
                  accumulator  q <= r ? 0 : (e ? q + x : q)
  M6  groups that fail any rule stay as gate-level logic in the output.

The emitted module keeps every output and every unrecognized flip-flop as
gate-level logic that reads the recovered register names.
"""
import argparse
import json
from pathlib import Path

import flows
from recognize_v3 import Netlist, Unsupported, VERILOG, vectors

RULES_VERSION = "multi-v1"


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


def components(n, edges):
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a, b in edges:
        parent[find(a)] = find(b)
    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    return sorted(groups.values(), key=min)


def add_lsb(q, x, mask):
    carry, out = 0, []
    for a, b in zip(q, x):
        out.append(a ^ b ^ carry)
        carry = (a & b) | (a & carry) | (b & carry)
    return out


def template_vectors(kind, q, x, r, e, mask):
    w = len(q)
    s = add_lsb(q, x if kind == "accumulator" else [mask] + [0] * (w - 1), mask)
    return [(~r & mask) & ((e & s[k]) | (~e & q[k] & mask)) for k in range(w)]


def exact_check(net, data, qs, group_q, group_d, kind, x_bits, r, e, work, label):
    """'holds' if the group's next state equals the template for every input and flip-flop value."""
    w = len(group_q)
    names = {b: f"di{i}" for i, b in enumerate(data)}
    names.update({q: f"s{j}" for j, q in enumerate(qs)})
    names.update({y: f"g{y}" for y in net.gates})

    def s(bit):
        if isinstance(bit, str):
            if bit not in "01":
                raise Unsupported("undefined constant")
            return "1'b" + bit
        if bit not in names:
            raise Unsupported("logic reads a signal outside inputs and flip-flops")
        return names[bit]
    ports = [f"di{i}" for i in range(len(data))] + [f"s{j}" for j in range(len(qs))] + [f"n{k}" for k in range(w)]
    decl = ([f"  input wire di{i};" for i in range(len(data))] + [f"  input wire s{j};" for j in range(len(qs))]
            + [f"  output wire n{k};" for k in range(w)])
    nsl = [f"module nsl({', '.join(ports)});"] + decl + [f"  wire {names[y]};" for y in net.gates]
    nsl += [f"  assign {names[y]} = " + VERILOG[k].format(**{p: s(b) for p, b in ins.items()}) + ";"
            for y, (k, ins) in net.gates.items()]
    nsl += [f"  assign n{k} = {s(d)};" for k, d in enumerate(group_d)] + ["endmodule", ""]
    qv = "{" + ", ".join(names[q] for q in reversed(group_q)) + "}"
    rhs = "q + x" if kind == "accumulator" else f"q + {w}'d1"
    tpl = [f"module tpl({', '.join(ports)});"] + decl + [f"  wire [{w - 1}:0] q = {qv};"]
    if kind == "accumulator":
        tpl.append(f"  wire [{w - 1}:0] x = {{{', '.join(names[b] for b in reversed(x_bits))}}};")
    tpl += [f"  wire [{w - 1}:0] n = {names[r]} ? {w}'d0 : ({names[e]} ? {rhs} : q);"]
    tpl += [f"  assign n{k} = n[{k}];" for k in range(w)] + ["endmodule", ""]
    work.mkdir(parents=True, exist_ok=True)
    path = work / f"{label}.v"
    path.write_text("\n".join(nsl) + "\n".join(tpl))
    code, out, _ = flows.yosys(f"read_verilog {flows.rel(path)}; miter -equiv -flatten -make_outputs nsl tpl miter; "
                               "hierarchy -top miter; sat -prove trigger 0 miter", work / f"{label}.log")
    if code == 0 and "no model found: SUCCESS!" in out:
        return "holds"
    return "fails" if "model found: FAIL!" in out else f"error (exit {code})"


def classify(net, gi, order, support, data, qs, base, mask, work, label, input_bits):
    """Return (found dict or None, report) for one chain-ordered group."""
    w = len(order)
    group_q = [qs[i] for i in order]
    group_d = [net.ffs[i][2] for i in order]
    reach = {b: {k for k, i in enumerate(order) if b in support[i]} for b in data}
    starts = {}
    for b, ks in reach.items():
        if not ks:
            continue
        lo = min(ks)
        if ks != set(range(lo, w)):
            return None, {"reason": "an input bit does not reach a top range of the register"}
        starts.setdefault(lo, []).append(b)
    if set(starts) == {0} and len(starts[0]) == 2:
        kind = "counter"
        a, b = starts[0]
        candidates = [(None, a, b), (None, b, a)]
    elif len(starts.get(0, [])) == 3 and all(len(starts.get(k, [])) == 1 for k in range(1, w)) \
            and set(starts) == set(range(w)):
        kind = "accumulator"
        upper = [starts[k][0] for k in range(1, w)]
        candidates = []
        for x0 in starts[0]:
            r_e = [b for b in starts[0] if b != x0]
            candidates += [([x0] + upper, r_e[0], r_e[1]), ([x0] + upper, r_e[1], r_e[0])]
    else:
        return None, {"reason": "inputs reaching the register fit neither the counter nor the accumulator shape"}
    nxt = net.evaluate(base, group_d, mask)
    qv = [base[q] for q in group_q]
    exact = {}
    for x_bits, r, e in candidates:
        xv = [base[b] for b in x_bits] if x_bits else None
        if template_vectors(kind, qv, xv, base[r], base[e], mask) == nxt:
            key = (tuple(x_bits) if x_bits else (), r, e)
            exact[key] = exact_check(net, data, qs, group_q, group_d, kind, x_bits, r, e, work,
                                     f"{label}_g{gi}_{len(exact)}")
    report = {"shape": kind, "screened": len(exact), "exact": sorted(exact.values())}
    if any(v not in ("holds", "fails") for v in exact.values()):
        raise Unsupported("exact check did not complete")
    held = [k for k, v in exact.items() if v == "holds"]
    if len(held) != 1:
        report["reason"] = f"{len(held)} role assignments satisfy the {kind} template exactly"
        return None, report
    x_bits, r, e = held[0]
    report.update(recognized=kind, reset=input_bits[r], enable=input_bits[e],
                  operand=[input_bits[b] for b in x_bits] if x_bits else None)
    return {"kind": kind, "order": order, "x": list(x_bits), "reset": r, "enable": e}, report


def recognize(net, work, label):
    if not net.ffs:
        raise Unsupported("no flip-flops")
    clocks = {c for c, _, _ in net.ffs}
    input_bits = {b: (n, i) for n, i, b in net.inputs}
    if len(clocks) != 1 or next(iter(clocks)) not in input_bits:
        raise Unsupported("not exactly one clock driven by a primary input")                     # M1
    clock = next(iter(clocks))
    data = [b for _, _, b in net.inputs if b != clock]
    qs = [q for _, q, _ in net.ffs]
    qidx = {q: i for i, q in enumerate(qs)}
    leaves = set(data) | set(qs)
    memo, active = {}, set()
    support = [structural_support(net, d, leaves, memo, active) for _, _, d in net.ffs]
    edges = [(i, qidx[q]) for i, s in enumerate(support) for q in s if q in qidx]
    groups = components(len(qs), edges)                                                          # M2
    pats, mask, mode = vectors(len(data) + len(qs))
    base = dict(zip(data + qs, pats))
    found, reports = [], []
    for gi, comp in enumerate(groups):
        gset = {qs[i] for i in comp}
        ss = {i: support[i] & gset for i in comp}
        order = sorted(comp, key=lambda i: len(ss[i]))                                           # M3
        rep = {"group": gi, "width": len(comp), "vector_mode": mode}
        if any(ss[i] != {qs[j] for j in order[:k + 1]} for k, i in enumerate(order)):
            rep["reason"] = "bits do not form an LSB-first chain"
        else:
            f, r = classify(net, gi, order, support, data, qs, base, mask, work, label, input_bits)
            rep.update(r)
            if f:
                found.append(dict(f, group=gi, width=len(comp)))
        reports.append(rep)
    return clock, found, {"rules": RULES_VERSION, "groups": reports,
                          "recognized": sorted([f["kind"], f["width"]] for f in found)}


def emit(net, clock, found):
    names = {b: f"{n}[{i}]" for n, i, b in net.inputs}
    lines = [f"module counter({', '.join(net.ports)});"]
    for name, port in net.ports.items():
        lines.append(f"  {port['direction']} wire [{len(port['bits']) - 1}:0] {name};")
    claimed = set()
    for f in found:
        reg = f"lift_{'count' if f['kind'] == 'counter' else 'acc'}{f['group']}"
        f["reg"] = reg
        for k, i in enumerate(f["order"]):
            names[net.ffs[i][1]] = f"{reg}[{k}]"
            claimed.add(i)
    rest = [i for i in range(len(net.ffs)) if i not in claimed]
    for k, i in enumerate(rest):
        names[net.ffs[i][1]] = f"lift_state[{k}]"
    # Keep only gates needed by outputs and by unrecognized flip-flops.
    need = set()
    stack = [b for _, _, b in net.outputs] + [net.ffs[i][2] for i in rest]
    for f in found:
        stack += [f["reset"], f["enable"]] + f["x"]
    while stack:
        b = stack.pop()
        if isinstance(b, int) and b in net.gates and b not in need:
            need.add(b)
            stack += list(net.gates[b][1].values())
    for y in need:
        names[y] = f"lift_w{y}"

    def s(bit):
        if isinstance(bit, str):
            if bit not in "01":
                raise Unsupported("undefined constant")
            return "1'b" + bit
        if bit not in names:
            raise Unsupported("undriven net")
        return names[bit]
    for f in found:
        w = len(f["order"])
        lines.append(f"  reg [{w - 1}:0] {f['reg']};")
        if f["kind"] == "accumulator":
            lines.append(f"  wire [{w - 1}:0] {f['reg']}_x = {{{', '.join(s(b) for b in reversed(f['x']))}}};")
    if rest:
        lines.append(f"  reg [{len(rest) - 1}:0] lift_state;")
    lines += [f"  wire {names[y]};" for y in sorted(need)]
    for y in sorted(need):
        kind, ins = net.gates[y]
        lines.append(f"  assign {names[y]} = " + VERILOG[kind].format(**{p: s(b) for p, b in ins.items()}) + ";")
    for f in found:
        w = len(f["order"])
        step = f"{f['reg']}_x" if f["kind"] == "accumulator" else f"{w}'d1"
        lines += [f"  always @(posedge {s(clock)})",
                  f"    if ({s(f['reset'])}) {f['reg']} <= {w}'d0;",
                  f"    else if ({s(f['enable'])}) {f['reg']} <= {f['reg']} + {step};"]
    if rest:
        lines.append(f"  always @(posedge {s(clock)}) lift_state <= "
                     f"{{{', '.join(s(net.ffs[i][2]) for i in reversed(rest))}}};")
    for name, port in net.ports.items():
        if port["direction"] == "output":
            lines.append(f"  assign {name} = {{{', '.join(s(b) for b in reversed(port['bits']))}}};")
    return "\n".join(lines + ["endmodule", ""])


def lift(json_path, out_path):
    module = json.loads(Path(json_path).read_text())["modules"]["counter"]
    work = Path(out_path).resolve().parent / "exact_checks"
    try:
        net = Netlist(module)
        clock, found, report = recognize(net, work, Path(out_path).stem)
        Path(out_path).write_text(emit(net, clock, found))
        return report
    except Unsupported as exc:
        return {"rules": RULES_VERSION, "unsupported": str(exc), "recognized": None}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("netlist_json", type=Path)
    ap.add_argument("output", type=Path)
    a = ap.parse_args()
    print(json.dumps(lift(a.netlist_json, a.output), indent=2))
