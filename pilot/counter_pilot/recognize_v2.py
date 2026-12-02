#!/usr/bin/env python3
"""Counter recognizer for the feasibility pilot (rules in RULES.md).

Input: a normalized Yosys JSON netlist only. Source RTL is never read.
Port names are copied into the emitted RTL but never used for decisions.
Recognition is a hypothesis; correctness is decided afterwards by a formal
proof against the exact netlist, run by a separate script.
"""
import argparse
import json
import random
import re
from pathlib import Path

RULES_VERSION = "counter-v2"
EXHAUSTIVE_LIMIT = 20          # variables; above this, random vectors
RANDOM_VECTORS = 4096
RANDOM_SEED = 1

GATES = {
    "$_AND_": lambda i, m: i["A"] & i["B"],
    "$_OR_": lambda i, m: i["A"] | i["B"],
    "$_XOR_": lambda i, m: i["A"] ^ i["B"],
    "$_XNOR_": lambda i, m: ~(i["A"] ^ i["B"]) & m,
    "$_NAND_": lambda i, m: ~(i["A"] & i["B"]) & m,
    "$_NOR_": lambda i, m: ~(i["A"] | i["B"]) & m,
    "$_ANDNOT_": lambda i, m: i["A"] & ~i["B"] & m,
    "$_ORNOT_": lambda i, m: (i["A"] | ~i["B"]) & m,
    "$_NOT_": lambda i, m: ~i["A"] & m,
    "$_BUF_": lambda i, m: i["A"],
    "$_MUX_": lambda i, m: (i["B"] & i["S"]) | (i["A"] & ~i["S"] & m),
    "$and": lambda i, m: i["A"] & i["B"],
    "$or": lambda i, m: i["A"] | i["B"],
    "$xor": lambda i, m: i["A"] ^ i["B"],
    "$not": lambda i, m: ~i["A"] & m,
    "$mux": lambda i, m: (i["B"] & i["S"]) | (i["A"] & ~i["S"] & m),
}
VERILOG = {
    "$_AND_": "{A} & {B}", "$_OR_": "{A} | {B}", "$_XOR_": "{A} ^ {B}", "$_XNOR_": "~({A} ^ {B})",
    "$_NAND_": "~({A} & {B})", "$_NOR_": "~({A} | {B})", "$_ANDNOT_": "{A} & ~{B}",
    "$_ORNOT_": "{A} | ~{B}", "$_NOT_": "~{A}", "$_BUF_": "{A}", "$_MUX_": "{S} ? {B} : {A}",
    "$and": "{A} & {B}", "$or": "{A} | {B}", "$xor": "{A} ^ {B}", "$not": "~{A}", "$mux": "{S} ? {B} : {A}",
}


class Unsupported(Exception):
    pass


class Netlist:
    def __init__(self, module):
        self.ports = module["ports"]
        self.inputs, self.outputs = [], []
        for name, port in self.ports.items():
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) or name.startswith("lift_"):
                raise Unsupported(f"port name {name!r}")
            if port["direction"] not in ("input", "output"):
                raise Unsupported("inout port")
            if port.get("offset", 0) or port.get("upto", 0) or port.get("signed", 0):
                raise Unsupported("port offset, ascending range or signedness")
            for i, bit in enumerate(port["bits"]):
                if port["direction"] == "input":
                    if not isinstance(bit, int):
                        raise Unsupported("constant input bit")
                    self.inputs.append((name, i, bit))
                else:
                    self.outputs.append((name, i, bit))
        self.gates, self.ffs = {}, []
        for cell in module["cells"].values():
            kind, conn = cell["type"], cell["connections"]
            if kind == "$scopeinfo":
                continue
            if kind in ("$dff", "$_DFF_P_"):
                clk = conn.get("CLK", conn.get("C"))
                pol = int(cell["parameters"].get("CLK_POLARITY", "1"), 2) if kind == "$dff" else 1
                if len(clk) != 1 or len(conn["D"]) != len(conn["Q"]) or not pol:
                    raise Unsupported("flip-flop shape or negative-edge clock")
                self.ffs.extend((clk[0], q, d) for q, d in zip(conn["Q"], conn["D"]))
            elif kind in GATES:
                if any(len(b) != 1 for b in conn.values()):
                    raise Unsupported("multi-bit gate")
                y = conn["Y"][0]
                if y in self.gates or not isinstance(y, int):
                    raise Unsupported("multiple drivers")
                self.gates[y] = (kind, {p: b[0] for p, b in conn.items() if p != "Y"})
            else:
                raise Unsupported(f"cell type {kind}")
        if len({q for _, q, _ in self.ffs}) != len(self.ffs):
            raise Unsupported("multiple drivers on flip-flop output")

    def evaluate(self, values, targets, mask):
        """Bit-parallel evaluation: each value is an int whose bits are test vectors."""
        memo = dict(values)

        def ev(bit, depth=0):
            if isinstance(bit, str):
                if bit == "0":
                    return 0
                if bit == "1":
                    return mask
                raise Unsupported("undefined constant")
            if bit in memo:
                return memo[bit]
            if bit not in self.gates or depth > 10000:
                raise Unsupported("undriven net or combinational loop")
            kind, ins = self.gates[bit]
            memo[bit] = GATES[kind]({p: ev(b, depth + 1) for p, b in ins.items()}, mask)
            return memo[bit]
        return [ev(b) for b in targets]


def vectors(n):
    """Variable patterns: exhaustive when n <= EXHAUSTIVE_LIMIT, else seeded random."""
    if n <= EXHAUSTIVE_LIMIT:
        size = 1 << n
        pats = []
        for k in range(n):
            block = ((1 << (1 << k)) - 1) << (1 << k)
            length = 1 << (k + 1)
            while length < size:
                block |= block << length
                length <<= 1
            pats.append(block)
        return pats, (1 << size) - 1, "exhaustive"
    rng = random.Random(RANDOM_SEED)
    return [rng.getrandbits(RANDOM_VECTORS) for _ in range(n)], (1 << RANDOM_VECTORS) - 1, "random"


def increment(q, mask):
    """Bit-parallel q + 1 for an LSB-first list of bit vectors."""
    carry, out = mask, []
    for b in q:
        out.append(b ^ carry)
        carry &= b
    return out


def recognize(net):
    report = {"rules": RULES_VERSION}
    if not net.ffs:
        raise Unsupported("no flip-flops")
    clocks = {c for c, _, _ in net.ffs}
    input_bits = {b: (n, i) for n, i, b in net.inputs}
    if len(clocks) != 1 or next(iter(clocks)) not in input_bits:
        raise Unsupported("not exactly one clock driven by a primary input")      # R1
    clock = next(iter(clocks))
    data = [b for _, _, b in net.inputs if b != clock]                                # R2
    qs = [q for _, q, _ in net.ffs]
    ds = [d for _, _, d in net.ffs]
    variables = data + qs
    pats, mask, mode = vectors(len(variables))                                       # R3
    report["vector_mode"] = mode
    base = dict(zip(variables, pats))
    nxt = net.evaluate(base, ds, mask)
    # Structural fan-in is a conservative candidate ordering, not functional support.
    leaves = set(variables)
    memo = {}
    active = set()
    def support_of(bit):
        if isinstance(bit, str):
            return set()
        if bit in leaves:
            return {bit}
        if bit in memo:
            return memo[bit]
        if bit in active or bit not in net.gates:
            raise Unsupported("cycle or undriven signal in structural support")
        active.add(bit)
        result = set().union(*(support_of(b) for b in net.gates[bit][1].values()))
        active.remove(bit)
        memo[bit] = result
        return result
    support = [support_of(d) for d in ds]
    report["ordering_basis"] = "structural fan-in; may contain functionally cancelled dependencies"
    w = len(qs)
    state_support = [s & set(qs) for s in support]
    order = sorted(range(w), key=lambda i: len(state_support[i]))                     # R5
    for rank, i in enumerate(order):
        expected = {qs[j] for j in order[:rank + 1]}
        if state_support[i] != expected:
            report["reason"] = "state dependencies do not form an LSB-first carry chain"
            return None, report
    q_lsb = [base[qs[i]] for i in order]
    d_lsb = [nxt[i] for i in order]
    inc = increment(q_lsb, mask)
    matches = []
    for r in data:                                                                   # R6
        for e in data:
            if r == e:
                continue
            exp = [(~base[r] & mask) & ((base[e] & inc[k]) | (~base[e] & q_lsb[k] & mask)) for k in range(w)]
            if exp == d_lsb:
                matches.append((r, e))
    used = set().union(*support) & set(data)
    if len(matches) != 1:
        report["reason"] = f"{len(matches)} reset/enable role assignments match the increment template"
        return None, report
    r, e = matches[0]
    if used - {r, e}:
        report["reason"] = "next state depends on inputs outside the template roles"
        return None, report
    position = {qs[i]: k for k, i in enumerate(order)}
    for _, _, bit in net.outputs:                                                    # R7
        if bit not in position:
            report["reason"] = "an output bit is not directly a register bit"
            return None, report
    report.update(recognized="counter", width=w, reset=input_bits[r], enable=input_bits[e],
                  clock=input_bits[clock])
    return {"order": [qs[i] for i in order], "reset": r, "enable": e, "clock": clock,
            "position": position}, report


def declarations(net):
    lines = [f"module counter({', '.join(net.ports)});"]
    for name, port in net.ports.items():
        lines.append(f"  {port['direction']} wire [{len(port['bits']) - 1}:0] {name};")
    return lines


def name_of(net):
    return {b: f"{n}[{i}]" for n, i, b in net.inputs}


def emit_counter(net, found):
    names = name_of(net)
    w = len(found["order"])
    lines = declarations(net)
    lines.append(f"  reg [{w - 1}:0] lift_count;")
    lines.append(f"  always @(posedge {names[found['clock']]})")
    lines.append(f"    if ({names[found['reset']]}) lift_count <= {w}'d0;")
    lines.append(f"    else if ({names[found['enable']]}) lift_count <= lift_count + {w}'d1;")
    for name, port in net.ports.items():
        if port["direction"] == "output":
            bits = ", ".join(f"lift_count[{found['position'][b]}]" if b in found["position"] else
                             f"1'b{b}" if b in ("0", "1") else "1'bx" for b in reversed(port["bits"]))
            lines.append(f"  assign {name} = {{{bits}}};")
    return "\n".join(lines + ["endmodule", ""])


def emit_gates(net):
    """Fallback: register bits packed by clock, logic copied gate by gate (proves, recovers nothing)."""
    names = name_of(net)
    for k, (_, q, _) in enumerate(net.ffs):
        names[q] = f"lift_state[{k}]"
    for y in net.gates:
        names[y] = f"lift_w{y}"

    def s(bit):
        if isinstance(bit, str):
            if bit not in "01":
                raise Unsupported("undefined constant")
            return "1'b" + bit
        if bit not in names:
            raise Unsupported("undriven net")
        return names[bit]
    lines = declarations(net)
    lines.append(f"  reg [{len(net.ffs) - 1}:0] lift_state;")
    lines += [f"  wire {names[y]};" for y in net.gates]
    for y, (kind, ins) in net.gates.items():
        lines.append(f"  assign {names[y]} = " + VERILOG[kind].format(**{p: s(b) for p, b in ins.items()}) + ";")
    clock = net.ffs[0][0]
    values = ", ".join(s(d) for _, _, d in reversed(net.ffs))
    lines.append(f"  always @(posedge {s(clock)}) lift_state <= {{{values}}};")
    for name, port in net.ports.items():
        if port["direction"] == "output":
            lines.append(f"  assign {name} = {{{', '.join(s(b) for b in reversed(port['bits']))}}};")
    return "\n".join(lines + ["endmodule", ""])


def forced_counter(net):
    """Control only: emit the counter template for the best-matching roles even when rejected."""
    clock = net.ffs[0][0]
    data = [b for _, _, b in net.inputs if b != clock]
    qs = [q for _, q, _ in net.ffs]
    pats, mask, _ = vectors(len(data) + len(qs))
    base = dict(zip(data + qs, pats))
    ds = [d for _, _, d in net.ffs]
    nxt = net.evaluate(base, ds, mask)
    size = {}
    for i, q in enumerate(qs):                      # same LSB-first ordering heuristic as R5
        size[q] = 0
        for v in qs:
            flipped = dict(base)
            flipped[v] = ~base[v] & mask
            size[q] += net.evaluate(flipped, [ds[i]], mask)[0] != nxt[i]
    perm = sorted(range(len(qs)), key=lambda i: size[qs[i]])
    qs = [qs[i] for i in perm]
    nxt = [nxt[i] for i in perm]
    best = None
    for r in data:
        for e in data:
            if r != e:
                q_lsb = [base[q] for q in qs]
                inc = increment(q_lsb, mask)
                exp = [(~base[r] & mask) & ((base[e] & inc[k]) | (~base[e] & q_lsb[k] & mask)) for k in range(len(qs))]
                score = sum(bin(a ^ b).count("1") for a, b in zip(exp, nxt))
                if best is None or score < best[0]:
                    best = (score, r, e)
    return emit_counter(net, {"order": qs, "reset": best[1], "enable": best[2], "clock": clock,
                              "position": {q: k for k, q in enumerate(qs)}})


def lift(json_path, out_path, force=False):
    module = json.loads(Path(json_path).read_text())["modules"]["counter"]
    try:
        net = Netlist(module)
        if force:
            Path(out_path).write_text(forced_counter(net))
            return {"rules": RULES_VERSION, "recognized": "forced-counter-control"}
        found, report = recognize(net)
        Path(out_path).write_text(emit_counter(net, found) if found else emit_gates(net))
        if not found:
            report["recognized"] = None
        return report
    except Unsupported as exc:
        return {"rules": RULES_VERSION, "recognized": None, "unsupported": str(exc)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("netlist_json", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    print(json.dumps(lift(a.netlist_json, a.output, a.force), indent=2))
