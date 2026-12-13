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
import random
import re
from graphlib import CycleError, TopologicalSorter

import flows
import recognize_counters as v2
from boundary_check import PROCESS_TIMEOUT, QUERY_TIMEOUT, nsl_text


def seq_text(net, clock, word, s):
    """A sequential model of the netlist with a monitor output `bad` for the word."""
    data = [b for _, _, b in net.inputs if b != clock]
    qs = [q for _, q, _ in net.ffs]
    w, n = len(word), len(qs)
    _async_reset_order(net, data, qs)  # Reject reset feedback before wiring the combinational path.
    arst_nets = list(dict.fromkeys(b for b, _, _ in net.arst.values()))
    arst_index = {b: i for i, b in enumerate(arst_nets)}
    lines = nsl_text(net, data, qs, qs)  # Outputs n0..n{n-1} are the D inputs.
    lines[0] = lines[0].replace("module nsl(", "module nsl_all(")
    if arst_nets:
        lines[0] = lines[0][:-2] + ", " + ", ".join(f"a{i}" for i in range(len(arst_nets))) + ");"
        lines.insert(-2, "\n".join(f"  output wire a{i};\n  assign a{i} = {sig_of(net, data, qs, b)};"
                                   for i, b in enumerate(arst_nets)))
    in_ports = [(name, len(p["bits"])) for name, p in net.ports.items()
                if p["direction"] == "input"]
    top = [f"module seq({', '.join([nm for nm, _ in in_ports] + ['bad'])});"]
    top += [f"  input wire [{wd - 1}:0] {nm};" for nm, wd in in_ports]
    top += ["  output wire bad;", f"  reg [{n - 1}:0] st;",
            f"  wire [{n - 1}:0] lift_q, lift_d, lift_next;"]
    bit_name = {b: f"{nm}[{i}]" for nm, i, b in net.inputs}
    conns = [f".di{i}({bit_name[b]})" for i, b in enumerate(data)]
    conns += [f".s{j}(lift_q[{j}])" for j in range(n)] + [f".n{j}(lift_d[{j}])" for j in range(n)]
    if arst_nets:
        top.append(f"  wire [{len(arst_nets) - 1}:0] ar;")
        conns += [f".a{i}(ar[{i}])" for i in range(len(arst_nets))]
    top.append(f"  nsl_all u({', '.join(conns)});")
    active = {q: f"(ar[{arst_index[b]}] == 1'b{pol})" for q, (b, pol, _) in net.arst.items()}
    # Reset overrides the Q seen by the logic and the value stored at the next edge.
    for j, q in enumerate(qs):
        current, nxt = f"st[{j}]", f"lift_d[{j}]"
        if q in active:
            reset_value = f"1'b{net.arst[q][2]}"
            current = f"{active[q]} ? {reset_value} : {current}"
            nxt = f"{active[q]} ? {reset_value} : {nxt}"
        top += [f"  assign lift_q[{j}] = {current};", f"  assign lift_next[{j}] = {nxt};"]
    clk_name = bit_name[clock]
    top.append(f"  always @(posedge {clk_name}) st <= lift_next;")
    idx = {q: j for j, q in enumerate(qs)}
    qw = "{" + ", ".join(f"lift_q[{idx[b]}]" for b in reversed(word)) + "}"
    nw = "{" + ", ".join(f"lift_next[{idx[b]}]" for b in reversed(word)) + "}"
    step = f"qw + {w}'d1" if s == 1 else f"qw - {w}'d1"
    word_resets = dict.fromkeys(active[q] for q in word if q in active)
    top += [f"  wire [{w - 1}:0] qw = {qw};", f"  wire [{w - 1}:0] nw = {nw};",
            f"  wire viol = !((nw == qw) || (nw == {step}) || (nw == {w}'d0));",
            f"  assign bad = viol{''.join(' && !' + a for a in word_resets)};", "endmodule", ""]
    return "\n".join(lines + top), data, qs


def sig_of(net, data, qs, bit):
    if isinstance(bit, str):
        return "1'b" + bit
    if bit in data:
        return f"di{data.index(bit)}"
    if bit in qs:
        return f"s{qs.index(bit)}"
    return f"g{bit}"


def _async_reset_order(net, data, qs):
    """Order async flops so reset cones see any upstream async Q already forced."""
    leaves = set(data) | set(qs)
    memo = {}
    dependencies = {q: v2.support(net, b, leaves, memo) & net.arst.keys()
                    for q, (b, _, _) in net.arst.items()}
    try:
        return tuple(TopologicalSorter(dependencies).static_order())
    except CycleError as exc:
        raise v2.Unsupported("combinational feedback through asynchronous reset") from exc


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
        init = table[steps[0]].get("st") if steps else None
        widths = {nm: len(p["bits"]) for nm, p in net.ports.items()}
        problems = []                                 # a trace is usable only if it is complete and follows the reset protocol
        if steps != list(range(1, bound + 2)):
            problems.append("missing time steps")
        if not init or len(init) != len(qs) or set(init) - set("01"):
            problems.append("initial state incomplete")
        for t, vec in enumerate(inputs):
            if set(vec) != set(in_ports) or any(len(v) != widths[nm] or set(v) - set("01") for nm, v in vec.items()):
                problems.append(f"inputs incomplete at step {t + 1}")
                break
        if inputs and not problems:
            want = {nm: (format(int(reset[nm]), f"0{widths[nm]}b") if nm in reset else "0" * widths[nm])
                    for nm in in_ports}
            if inputs[0] != want:
                problems.append("first step does not follow the reset protocol")
        return {"result": "found" if not problems else "found but trace incomplete", "problems": problems,
                "seconds": round(secs, 2), "inputs": inputs, "init": init, "cmd": cmd}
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
    reset_order = _async_reset_order(net, data, qs)
    out = {}
    rng = random.Random(7)
    variants = ["solver", "unreset=0", "unreset=1"] + [f"unreset=random{i}" for i in range(8)]
    for variant in variants:
        state = dict(solver_init)
        if variant in ("unreset=0", "unreset=1"):
            v = 0 if variant == "unreset=0" else 1
            state = {q: (solver_init[q] if q in net.arst else v) for q in qs}
        elif variant != "solver":                            # mixed initial values for unreset flip-flops
            state = {q: (solver_init[q] if q in net.arst else rng.getrandbits(1)) for q in qs}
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
            forced = {}
            for q in reset_order:
                a_net, pol, val = net.arst[q]
                if net.evaluate(values, [a_net], 1)[0] == pol:
                    values[q] = forced[q] = val
            nxt = dict(zip(qs, net.evaluate(values, [dof[q] for q in qs], 1)))
            nxt.update(forced)
            arst_on = any(q in forced for q in word)
            qw = sum(values[b] << i for i, b in enumerate(word))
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
