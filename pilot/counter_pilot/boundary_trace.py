#!/usr/bin/env python3
"""Day-4 parts of the boundary checker (BOUNDARY.md): reset-reachable traces, replay, and proofs of forms.

trace():  bounded search (Yosys `sat -seq`) for an input sequence that, starting from the declared reset
          protocol, reaches a transition of the word that violates the class-C step rule. The protocol: the
          reset port(s) at their active value and every other input 0 for the first step; afterwards all
          inputs free. Flip-flops the protocol does not reset start symbolic. The bound counts transitions
          after the reset edge. A step with one of the word's async resets active is never counted.
replay(): re-runs a found trace with this project's own bit-level evaluator (independent of Yosys SAT)
          and reports the first violating transition. It replays with the solver's initial values and with
          the unreset flip-flops set to all 0 and all 1, to disclose any dependence on them.
emit_c(): the lifted module for a form (one or two class-C words), written as
          if (count) q <= q +/- 1; else if (next == 0) q <= 0;  (otherwise hold)
          so the equivalence proof fails if the step rule does not hold.
"""
import re

import flows
import recognize_counters as v2
from boundary_check import PROCESS_TIMEOUT, QUERY_TIMEOUT, nsl_text


def seq_text(net, clock, word, s):
    """A sequential model of the netlist with a monitor output `bad` for the word."""
    data = [b for _, _, b in net.inputs if b != clock]
    qs = [q for _, q, _ in net.ffs]
    dof = {q: d for _, q, d in net.ffs}
    w, n = len(word), len(qs)
    arst_nets = sorted({net.arst[q][0] for q in word if q in net.arst}, key=str)
    # next state of every flip-flop, plus the word's async reset nets, from one nsl instance
    extra = [b for b in arst_nets]
    lines = nsl_text(net, data, qs, qs)                      # outputs n0..n{n-1} = next state of every flop
    lines = [ln.replace("module nsl(", "module nsl_all(") for ln in lines]
    if extra:                                                 # expose async reset nets
        port_line = lines[0]
        lines[0] = port_line[:-2] + ", " + ", ".join(f"a{i}" for i in range(len(extra))) + ");"
        lines.insert(-2, "\n".join(f"  output wire a{i};\n  assign a{i} = {sig_of(net, data, qs, b)};"
                                   for i, b in enumerate(extra)))
    in_ports = [(name, len(p["bits"])) for name, p in net.ports.items()
                if p["direction"] == "input"]
    top = [f"module seq({', '.join([nm for nm, _ in in_ports] + ['bad'])});"]
    top += [f"  input wire [{wd - 1}:0] {nm};" for nm, wd in in_ports]
    top += ["  output wire bad;", f"  reg [{n - 1}:0] st;", f"  wire [{n - 1}:0] nx;"]
    bit_name = {b: f"{nm}[{i}]" for nm, i, b in net.inputs}
    conns = [f".di{i}({bit_name[b]})" for i, b in enumerate(data)]
    conns += [f".s{j}(st[{j}])" for j in range(n)] + [f".n{j}(nx[{j}])" for j in range(n)]
    if extra:
        top.append(f"  wire [{len(extra) - 1}:0] ar;")
        conns += [f".a{i}(ar[{i}])" for i in range(len(extra))]
    top.append(f"  nsl_all u({', '.join(conns)});")
    clk_name = bit_name[clock]
    top.append(f"  always @(posedge {clk_name}) st <= nx;")
    idx = {q: j for j, q in enumerate(qs)}
    qw = "{" + ", ".join(f"st[{idx[b]}]" for b in reversed(word)) + "}"
    nw = "{" + ", ".join(f"nx[{idx[b]}]" for b in reversed(word)) + "}"
    step = f"qw + {w}'d1" if s == 1 else f"qw - {w}'d1"
    active = [f"(ar[{i}] == 1'b{net_pol(net, word, b)})" for i, b in enumerate(extra)]
    top += [f"  wire [{w - 1}:0] qw = {qw};", f"  wire [{w - 1}:0] nw = {nw};",
            f"  wire viol = !((nw == qw) || (nw == {step}) || (nw == {w}'d0));",
            f"  assign bad = viol{''.join(' && !' + a for a in active)};", "endmodule", ""]
    return "\n".join(lines + top), data, qs


def sig_of(net, data, qs, bit):
    if isinstance(bit, str):
        return "1'b" + bit
    if bit in data:
        return f"di{data.index(bit)}"
    if bit in qs:
        return f"s{qs.index(bit)}"
    return f"g{bit}"


def net_pol(net, word, arst_net):
    return next(net.arst[q][1] for q in word if q in net.arst and net.arst[q][0] == arst_net)


ROW = re.compile(r"^\s+(\d+)\s+\\?(\S+)\s+(\S+)\s+(\S+)\s+([01x]+)\s*$")


def parse_seq(out):
    """{time: {signal: binary string}} from sat -seq -show-inputs -show-regs output."""
    table = {}
    for line in out.splitlines():
        m = ROW.match(line)
        if m:
            table.setdefault(int(m.group(1)), {})[m.group(2)] = m.group(5)
    return table


def trace(net, clock, word, s, reset, bound, work, label):
    """Returns {'result': found/none/unknown, 'trace': {...}} ."""
    text, data, qs = seq_text(net, clock, word, s)
    path = work / f"{label}_seq.v"
    path.write_text(text)
    in_ports = [nm for nm, p in net.ports.items() if p["direction"] == "input" and nm != _port(net, clock)]
    sets = []
    for nm in in_ports:
        sets.append(f"-set-at 1 {nm} {reset[nm]}" if nm in reset else f"-set-at 1 {nm} 0")
    cmd = (f"read_verilog {flows.rel(path)}; hierarchy -top seq; flatten; proc; async2sync; opt_clean; "
           f"sat -seq {bound + 1} -prove-skip 1 -prove bad 0 {' '.join(sets)} -show-inputs -show-regs "
           f"-timeout {QUERY_TIMEOUT} seq")
    code, out, secs = flows.yosys(cmd, work / f"{label}_seq.log", timeout=PROCESS_TIMEOUT)
    if code == 0 and "model found: FAIL!" in out:
        table = parse_seq(out)
        steps = sorted(table)
        inputs = [{nm: table[t][nm] for nm in in_ports if nm in table[t]} for t in steps]
        init = table[steps[0]].get("st")
        return {"result": "found", "seconds": round(secs, 2), "inputs": inputs, "init": init, "cmd": cmd}
    if code == 0 and "SUCCESS!" in out:
        return {"result": "none within bound", "seconds": round(secs, 2), "cmd": cmd}
    return {"result": "unknown", "seconds": round(secs, 2), "timeout": "TIMEOUT" in out or code is None, "cmd": cmd}


def _port(net, bit):
    return next(nm for nm, i, b in net.inputs if b == bit)


def replay(net, clock, word, s, tr, reset):
    """Simulate the trace with net.evaluate. Returns per initial-value variant the first violation."""
    qs = [q for _, q, _ in net.ffs]
    dof = {q: d for _, q, d in net.ffs}
    data = [b for _, _, b in net.inputs if b != clock]
    port_bits = {}
    for nm, i, b in net.inputs:
        port_bits.setdefault(nm, {})[i] = b
    n = len(qs)
    init_bits = tr["init"]                                   # MSB first string over st
    solver_init = {qs[j]: int(init_bits[n - 1 - j]) if init_bits and init_bits[n - 1 - j] in "01" else 0
                   for j in range(n)}
    reset_flops = {q for q in qs if q in net.arst} | set()
    out = {}
    for variant in ("solver", "unreset=0", "unreset=1"):
        state = dict(solver_init)
        if variant != "solver":
            v = 0 if variant == "unreset=0" else 1
            state = {q: (solver_init[q] if q in reset_flops else v) for q in qs}
        first = None
        for t, step_inputs in enumerate(tr["inputs"]):
            values = {b: 0 for b in data}
            for nm, binary in step_inputs.items():
                width = len(binary)
                for i in range(width):
                    b = port_bits[nm].get(i)
                    if b is not None and b in values:
                        values[b] = int(binary[width - 1 - i]) if binary[width - 1 - i] in "01" else 0
            values.update(state)
            nxt = dict(zip(qs, net.evaluate(values, [dof[q] for q in qs], 1)))
            arst_on = False
            for q in qs:
                if q in net.arst:
                    a_net, pol, val = net.arst[q]
                    a = values[a_net] if a_net in values else net.evaluate(values, [a_net], 1)[0]
                    if (a & 1) == pol:
                        nxt[q] = val
                        if q in word:
                            arst_on = True
            qw = sum(state[b] << i for i, b in enumerate(word))
            nw = sum((nxt[b] & 1) << i for i, b in enumerate(word))
            w = len(word)
            ok = nw in (qw, (qw + s) % (1 << w), 0)
            if t >= 1 and not ok and not arst_on and first is None:
                first = {"edge_after_reset": t, "q": qw, "n": nw}
            state = {q: nxt[q] & 1 for q in qs}
        out[variant] = first
    return out


def emit_c(net, clock, words):
    """words: [(bits, s)] -> lifted Verilog with class-C counters."""
    found = []
    for bits, s in words:
        resets = {net.arst[q][:2] if q in net.arst else (None, None) for q in bits}
        if len(resets) != 1:
            raise ValueError("mixed async reset in a word")
        found.append({"order": list(bits), "step": s, "reset": next(iter(resets))})
    text = v2.emit(net, clock, found)
    for f in found:
        r, w = f["reg"], len(f["order"])
        step = f"{r} + {w}'d1" if f["step"] == 1 else f"{r} - {w}'d1"
        old = f"if ({r}_count) {r} <= {step}; else if ({r}_load) {r} <= {r}_next;"
        new = f"if ({r}_count) {r} <= {step}; else if ({r}_next == {w}'d0) {r} <= {w}'d0;"
        if old not in text:
            raise RuntimeError("emit format changed")
        text = text.replace(old, new)
    return text
