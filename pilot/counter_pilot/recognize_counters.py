#!/usr/bin/env python3
"""Counter rules v2 (recognize_counters.py): find counters in a netlist, with any control logic and async reset.

Input: a normalized Yosys JSON netlist only. Names are not used for decisions;
port names are only copied into the emitted RTL.

A counter here is a register q (w >= 3 bits, LSB first) whose next state n
satisfies, with s = +1 (up) or -1 (down):
  in every situation, n == q + s (count), n == q (hold), or
  n is a "load" whose value does not depend on q:
      R1  for all q, q', x:  load(q, x) and load(q', x)  ->  n(q, x) == n(q', x)
  and it really counts, through a carry into its top bit:
      R2  there is an x with count(q_hi, x) and count(q_nb, x), where q_hi is the
          value whose step carries into the top bit and q_nb its neighbour:
          up:   q_hi = 01...1, q_nb = 01...10
          down: q_hi = 10...0, q_nb = 10...01
          (a plain data register can "count" from at most one value per x)
x is every primary input and every flip-flop outside the register, so the
count/hold/load conditions may depend on anything, including other registers
and q itself (for example "clear when q == 9"). Clear, load and wrap are all
loads. Shift registers, LFSRs, CRCs and gray-code registers fail R1; plain
data registers fail R2.

Rules:
  V1  one positive-edge clock driven by a primary input. Flip-flops may have an
      asynchronous reset or set ($adff); all bits of a counter must share the
      same async net and polarity, or all have none.
  V2  candidate chains: for every ordered pair of flip-flops (j, k) and step s,
      R1 and R2 are screened on seeded random vectors (R2 as: some vector counts
      in two copies with different q). Passing pairs are edges and seed chains.
      A chain grows by any flip-flop whose next state reads the current top bit
      and itself, while the whole chain still passes the screen; for R2 the
      screen may force the lower bits to the carry pattern (all ones up, all
      zeros down), since a high bit otherwise counts too rarely to be sampled. When more than one candidate passes, only those whose extended chain
      passes R1 and R2 exactly are kept; the chain stops unless exactly one remains.
  V3  chains of at least 3 bits are taken longest first, without overlap (a chain
      that reaches an already-taken bit is cut just below it).
      Each must pass R1 and R2 exactly (Yosys SAT, every input and flip-flop
      free). If it fails, its top bit is dropped and it is checked again, down
      to 3 bits.
  V4  everything else stays gate-level logic in the output.

The emitted module writes each counter as
  if (async reset) q <= RESET; else if (count) q <= q +/- 1; else if (load) q <= value;
where count, load and value are gate-level logic copied from the netlist.
"""
import argparse
import json
import random
from pathlib import Path

import flows
from recognize_v3 import Netlist, Unsupported, VERILOG

RULES_VERSION = "counter-v2"
VECTORS = 4096
SEED = 2
MIN_WIDTH = 3


class NetlistV2(Netlist):
    """Netlist that also accepts $adff (async reset/set) flip-flops."""

    def __init__(self, module):
        cells, self.arst = {}, {}
        for name, cell in module["cells"].items():
            if cell["type"] == "$adff":
                p, c = cell["parameters"], cell["connections"]
                if len(c["Q"]) != 1 or len(c["ARST"]) != 1:
                    raise Unsupported("multi-bit async flip-flop")
                self.arst[c["Q"][0]] = (c["ARST"][0], int(p["ARST_POLARITY"], 2), int(p["ARST_VALUE"], 2))
                cells[name] = {"type": "$dff", "parameters": {"CLK_POLARITY": p["CLK_POLARITY"]},
                               "connections": {"CLK": c["CLK"], "D": c["D"], "Q": c["Q"]}}
            else:
                cells[name] = cell
        super().__init__(dict(module, cells=cells))


def support(net, bit, leaves, memo):
    """Leaves (inputs and flip-flop outputs) in the logic cone of a net (iterative)."""
    if isinstance(bit, str):
        return frozenset()
    stack, active = [(bit, False)], set()
    while stack:                                   # post-order: children before parents
        b, done = stack.pop()
        if b in memo:
            continue
        if b in leaves:
            memo[b] = frozenset([b])
            continue
        if b not in net.gates:
            raise Unsupported("undriven net")
        kids = [x for x in net.gates[b][1].values() if not isinstance(x, str)]
        if done:
            memo[b] = frozenset().union(*(memo[x] for x in kids))
            active.discard(b)
            continue
        if b in active:
            raise Unsupported("combinational loop")
        active.add(b)
        stack.append((b, True))
        stack.extend((x, False) for x in kids if x not in memo)
    return memo[bit]


def add_const(q, s, mask):
    """q + 1 (s = 1) or q - 1 (s = -1), bit-parallel, LSB first."""
    out, carry = [], mask
    for a in q:
        if s == 1:
            out.append(a ^ carry)
            carry = a & carry
        else:
            out.append((a ^ carry) & mask)
            carry = ~a & carry & mask
    return out


def modes(q, n, s, mask):
    step = add_const(q, s, mask)
    count, hold = mask, mask
    for a, b, c in zip(q, n, step):
        count &= ~(b ^ c) & mask
        hold &= ~(b ^ a) & mask
    return count, hold & ~count & mask, ~count & ~hold & mask


class Screen:
    def __init__(self, net, data, qs):
        rng = random.Random(SEED)
        self.mask = (1 << VECTORS) - 1
        self.net, self.qs = net, qs
        self.base = {b: rng.getrandbits(VECTORS) for b in data + qs}
        self.alt = {q: rng.getrandbits(VECTORS) for q in qs}
        self.n0 = dict(zip(qs, net.evaluate(self.base, [d for _, _, d in net.ffs], self.mask)))
        self.dof = {q: d for _, q, d in net.ffs}

    def passes(self, chain, s):
        """R1 screen on unbiased vectors; R2 screen on unbiased vectors, or else with the
        lower bits forced to the carry pattern so that the top bit can count."""
        r1, r2 = self._check(chain, s, False)
        if not r1:
            return False
        if r2:
            return True
        r1, r2 = self._check(chain, s, True)
        return r1 and r2

    def _check(self, chain, s, carry):
        m = self.mask
        if carry:
            fixed = {q: (m if s == 1 else 0) for q in chain[:-1]}
            first = {**self.base, **fixed}
            n1 = self.net.evaluate(first, [self.dof[q] for q in chain], m)
            values = {**first, chain[-1]: self.alt[chain[-1]]}
        else:
            first = self.base
            n1 = [self.n0[q] for q in chain]
            values = {**self.base, **{q: self.alt[q] for q in chain}}
        q1 = [first[q] for q in chain]
        q2 = [values[q] for q in chain]
        n2 = self.net.evaluate(values, [self.dof[q] for q in chain], m)
        c1, _, l1 = modes(q1, n1, s, m)
        c2, _, l2 = modes(q2, n2, s, m)
        diff_n = 0
        for a, b in zip(n1, n2):
            diff_n |= a ^ b
        diff_q = 0
        for a, b in zip(q1, q2):
            diff_q |= a ^ b
        return not (l1 & l2 & diff_n), bool(c1 & c2 & diff_q)


def exact(net, data, qs, chain, s, work, label):
    """Exact R1 and R2 for one chain with Yosys SAT. Returns (r1, r2), each 'holds', 'fails' or 'error'."""
    w = len(chain)
    dof = {q: d for _, q, d in net.ffs}
    names = {b: f"di{i}" for i, b in enumerate(data)}
    names.update({q: f"s{j}" for j, q in enumerate(qs)})
    names.update({y: f"g{y}" for y in net.gates})

    def sig(bit):
        if isinstance(bit, str):
            if bit not in "01":
                raise Unsupported("undefined constant")
            return "1'b" + bit
        return names[bit]
    ports = [f"di{i}" for i in range(len(data))] + [f"s{j}" for j in range(len(qs))] + [f"n{k}" for k in range(w)]
    decl = ([f"  input wire di{i};" for i in range(len(data))] + [f"  input wire s{j};" for j in range(len(qs))]
            + [f"  output wire n{k};" for k in range(w)])
    nsl = [f"module nsl({', '.join(ports)});"] + decl + [f"  wire {names[y]};" for y in net.gates]
    nsl += [f"  assign {names[y]} = " + VERILOG[k].format(**{p: sig(b) for p, b in ins.items()}) + ";"
            for y, (k, ins) in net.gates.items()]
    nsl += [f"  assign n{k} = {sig(dof[q])};" for k, q in enumerate(chain)] + ["endmodule", ""]
    cidx = {q: k for k, q in enumerate(chain)}

    def inst(tag, qword):
        conns = [f".di{i}(di{i})" for i in range(len(data))]
        conns += [f".s{j}({qword}[{cidx[q]}])" if q in cidx else f".s{j}(s{j})" for j, q in enumerate(qs)]
        conns += [f".n{k}({tag}_n[{k}])" for k in range(w)]
        step = f"{qword} + {w}'d1" if s == 1 else f"{qword} - {w}'d1"
        return [f"  wire [{w - 1}:0] {tag}_n;", f"  nsl {tag}({', '.join(conns)});",
                f"  wire {tag}_count = {tag}_n == {step};",
                f"  wire {tag}_load = !{tag}_count && {tag}_n != {qword};"]
    hi = f"{{1'b0, {{{w - 1}{{1'b1}}}}}}" if s == 1 else f"{{1'b1, {w - 1}'d0}}"
    lo = f"{hi} - {w}'d1" if s == 1 else f"{hi} + {w}'d1"
    head = [f"  input wire di{i};" for i in range(len(data))] + [f"  input wire s{j};" for j in range(len(qs))]
    r1 = (["module r1(" + ", ".join([f"di{i}" for i in range(len(data))] + [f"s{j}" for j in range(len(qs))]
                                    + ["qa", "qb", "ok"]) + ");"] + head
          + [f"  input wire [{w - 1}:0] qa, qb;", "  output wire ok;"]
          + inst("a", "qa") + inst("b", "qb") + ["  assign ok = !(a_load && b_load) || a_n == b_n;", "endmodule", ""])
    r2 = (["module r2(" + ", ".join([f"di{i}" for i in range(len(data))] + [f"s{j}" for j in range(len(qs))]
                                    + ["wit"]) + ");"] + head + ["  output wire wit;",
                                                                  f"  wire [{w - 1}:0] qlo = {lo};",
                                                                  f"  wire [{w - 1}:0] qhi = {hi};"]
          + inst("a", "qlo") + inst("b", "qhi") + ["  assign wit = a_count && b_count;", "endmodule", ""])
    work.mkdir(parents=True, exist_ok=True)
    path = work / f"{label}.v"
    path.write_text("\n".join(nsl + r1 + r2))
    result = []
    for top, cmd, good, bad in (("r1", "sat -prove ok 1", "SUCCESS!", "FAIL!"),
                                ("r2", "sat -prove wit 0", "FAIL!", "SUCCESS!")):
        code, out, _ = flows.yosys(f"read_verilog {flows.rel(path)}; hierarchy -top {top}; flatten; {cmd} {top}",
                                   work / f"{label}_{top}.log")
        if code == 0 and f"model found: {good}" in out:
            result.append("holds")
        elif code == 0 and f"model found: {bad}" in out:
            result.append("fails")
        else:
            result.append(f"error (exit {code})")
    return tuple(result)


def recognize(net, work, label):
    if not net.ffs:
        raise Unsupported("no flip-flops")
    clocks = {c for c, _, _ in net.ffs}
    input_bits = {b for _, _, b in net.inputs}
    if len(clocks) != 1 or next(iter(clocks)) not in input_bits:
        raise Unsupported("not exactly one clock driven by a primary input")                       # V1
    clock = next(iter(clocks))
    data = [b for _, _, b in net.inputs if b != clock]
    qs = [q for _, q, _ in net.ffs]
    dof = {q: d for _, q, d in net.ffs}
    leaves = set(data) | set(qs)
    memo = {}
    sup = {q: support(net, dof[q], leaves, memo) for q in qs}
    screen = Screen(net, data, qs)
    edges = {}                                                                                      # V2
    for s in (1, -1):
        for j in qs:
            if j not in sup[j]:
                continue
            for k in qs:
                if k != j and j in sup[k] and k in sup[k] and screen.passes([j, k], s):
                    edges.setdefault((j, s), []).append(k)
    chains, stopped, tie_checks = [], {}, {}

    def exact_ok(chain, s):
        key = (tuple(chain), s)
        if key not in tie_checks:
            r = exact(net, data, qs, chain, s, work, f"{label}_tie{len(tie_checks)}")
            if any(v.startswith("error") for v in r):
                raise Unsupported("exact check did not complete")
            tie_checks[key] = r == ("holds", "holds")
        return tie_checks[key]
    inner = set()                    # (flip-flop, s) already inside a chain above its first bit
    for (j, s), succ in edges.items():
        if (j, s) in inner:
            continue
        for k in succ:
            chain = [j, k]
            while True:
                nxt = [c for c in qs if c not in chain and chain[-1] in sup[c] and c in sup[c]
                       and screen.passes(chain + [c], s)]
                if len(nxt) > 1:                                                                 # V2 tie-break
                    nxt = [c for c in nxt if exact_ok(chain + [c], s)]
                if len(nxt) != 1:
                    if len(nxt) > 1:
                        stopped[(tuple(chain), s)] = len(nxt)
                    break
                chain.append(nxt[0])
            inner |= {(q, s) for q in chain[1:]}
            if len(chain) >= MIN_WIDTH:
                chains.append((chain, s))
    chains.sort(key=lambda c: (-len(c[0]), qs.index(c[0][0]), -c[1]))
    used, found, reports = set(), [], []
    for chain, s in chains:                                                                         # V3
        if used & set(chain):
            cut = next(i for i, q in enumerate(chain) if q in used)
            if cut < MIN_WIDTH:
                continue
            chain = chain[:cut]
        rep = {"width": len(chain), "direction": "up" if s == 1 else "down", "flops": [qs.index(q) for q in chain]}
        resets = {net.arst.get(q, (None, None, None))[:2] for q in chain}
        if len(resets) != 1:
            rep["reason"] = "bits do not share one async reset net and polarity"
            reports.append(rep)
            continue
        for w in range(len(chain), MIN_WIDTH - 1, -1):
            r1, r2 = exact(net, data, qs, chain[:w], s, work, f"{label}_c{len(found)}_{qs.index(chain[0])}_{w}")
            if "error" in r1 + r2:
                raise Unsupported("exact check did not complete")
            if r1 == "holds" and r2 == "holds":
                break
        else:
            rep.update(reason="exact check failed at every width", exact=[r1, r2])
            reports.append(rep)
            continue
        chain = chain[:w]
        used |= set(chain)
        rep.update(width=w, flops=[qs.index(q) for q in chain], recognized="counter")
        found.append({"order": chain, "step": s, "reset": next(iter(resets))})
        reports.append(rep)
    return clock, found, {"rules": RULES_VERSION, "flip_flops": len(qs), "edges": sum(map(len, edges.values())), "tie_checks": len(tie_checks),
                          "candidates": reports, "ambiguous_extensions": len(stopped),
                          "recognized": sorted(["counter", len(f["order"]), "up" if f["step"] == 1 else "down"]
                                               for f in found)}


def emit(net, clock, found):
    names = {b: f"{n}[{i}]" for n, i, b in net.inputs}
    lines = [f"module counter({', '.join(net.ports)});"]
    for name, port in net.ports.items():
        lines.append(f"  {port['direction']} wire [{len(port['bits']) - 1}:0] {name};")
    dof = {q: d for _, q, d in net.ffs}
    claimed = set()
    for gi, f in enumerate(found):
        f["reg"] = f"lift_count{gi}"
        for k, q in enumerate(f["order"]):
            names[q] = f"{f['reg']}[{k}]"
            claimed.add(q)
    rest_sync = [q for _, q, _ in net.ffs if q not in claimed and q not in net.arst]
    rest_async = [q for _, q, _ in net.ffs if q not in claimed and q in net.arst]
    for k, q in enumerate(rest_sync):
        names[q] = f"lift_state[{k}]"
    for k, q in enumerate(rest_async):
        names[q] = f"lift_areg{k}"
    need, stack = set(), [b for _, _, b in net.outputs] + [dof[q] for q in rest_sync + rest_async]
    stack += [net.arst[q][0] for q in rest_async]
    for f in found:
        stack += [dof[q] for q in f["order"]]
        if f["reset"][0] is not None:
            stack.append(f["reset"][0])
    while stack:
        b = stack.pop()
        if isinstance(b, int) and b in net.gates and b not in need:
            need.add(b)
            stack += list(net.gates[b][1].values())
    for y in need:
        names[y] = f"lift_w{y}"

    def sig(bit):
        if isinstance(bit, str):
            if bit not in "01":
                raise Unsupported("undefined constant")
            return "1'b" + bit
        if bit not in names:
            raise Unsupported("undriven net")
        return names[bit]

    def edge(arst):
        net_bit, pol = arst
        return f" or {'posedge' if pol else 'negedge'} {sig(net_bit)}", (sig(net_bit) if pol else f"!{sig(net_bit)}")
    for f in found:
        lines.append(f"  reg [{len(f['order']) - 1}:0] {f['reg']};")
    if rest_sync:
        lines.append(f"  reg [{len(rest_sync) - 1}:0] lift_state;")
    lines += [f"  reg lift_areg{k};" for k in range(len(rest_async))]
    lines += [f"  wire {names[y]};" for y in sorted(need)]
    for y in sorted(need):
        kind, ins = net.gates[y]
        lines.append(f"  assign {names[y]} = " + VERILOG[kind].format(**{p: sig(b) for p, b in ins.items()}) + ";")
    for f in found:
        r, w = f["reg"], len(f["order"])
        step = f"{r} + {w}'d1" if f["step"] == 1 else f"{r} - {w}'d1"
        lines += [f"  wire [{w - 1}:0] {r}_next = {{{', '.join(sig(dof[q]) for q in reversed(f['order']))}}};",
                  f"  wire {r}_count = {r}_next == {step};",
                  f"  wire {r}_load = !{r}_count && {r}_next != {r};"]
        body = (f"if ({r}_count) {r} <= {step}; else if ({r}_load) {r} <= {r}_next;")
        if f["reset"][0] is None:
            lines.append(f"  always @(posedge {sig(clock)}) {body}")
        else:
            sens, active = edge(f["reset"])
            value = "".join(str(net.arst[q][2]) for q in reversed(f["order"]))
            lines.append(f"  always @(posedge {sig(clock)}{sens}) if ({active}) {r} <= {w}'b{value}; else {body}")
    if rest_sync:
        lines.append(f"  always @(posedge {sig(clock)}) lift_state <= "
                     f"{{{', '.join(sig(dof[q]) for q in reversed(rest_sync))}}};")
    for k, q in enumerate(rest_async):
        net_bit, pol, val = net.arst[q]
        sens, active = edge((net_bit, pol))
        lines.append(f"  always @(posedge {sig(clock)}{sens}) if ({active}) lift_areg{k} <= 1'b{val}; "
                     f"else lift_areg{k} <= {sig(dof[q])};")
    for name, port in net.ports.items():
        if port["direction"] == "output":
            lines.append(f"  assign {name} = {{{', '.join(sig(b) for b in reversed(port['bits']))}}};")
    return "\n".join(lines + ["endmodule", ""])


def lift(json_path, out_path):
    module = json.loads(Path(json_path).read_text())["modules"]["counter"]
    work = Path(out_path).resolve().parent / "exact_checks"
    try:
        net = NetlistV2(module)
        clock, found, report = recognize(net, work, Path(out_path).stem)
        Path(out_path).write_text(emit(net, clock, found))
        report["registers"] = [{"flops": [net.ffs.index(next(t for t in net.ffs if t[1] == q)) for q in f["order"]],
                                "q_bits": f["order"], "step": f["step"]} for f in found]
        return report
    except Unsupported as exc:
        return {"rules": RULES_VERSION, "unsupported": str(exc), "recognized": None}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("netlist_json", type=Path)
    ap.add_argument("output", type=Path)
    a = ap.parse_args()
    print(json.dumps(lift(a.netlist_json, a.output), indent=2))
