#!/usr/bin/env python3
"""Counter-boundary checker (BOUNDARY.md, class C): one counter or two on the same flip-flops?

Input: a normalized Yosys JSON netlist and a candidate word (flip-flop output bits, LSB first) with a
direction. Names are never used. For the whole word (merge) and for every cut k (split into L = word[:k]
and U = word[k:]) it decides, with Yosys SAT:

  step rule      for every q and x: n(q, x) in {q, q + s, 0}   (prove; failure gives a counterexample)
  carry witness  some x with n(01..1, x) = 10..0 (up) or n(10..0, x) = 01..1 (down)

x is every primary input and every flip-flop outside the word, unconstrained (arbitrary state). The
step rule reads each flip-flop's D input, i.e. the next state with any asynchronous reset inactive.
Every query is logged with its result and time; a timeout or missing result is 'unknown' and makes the
verdict 'unresolved', never a rejection.

Reset-reachable traces and proofs of the lifted forms are separate steps (day 4).
"""
import argparse
import json
import re
import time
from pathlib import Path

import flows
import recognize_counters as v2
from recognize_v3 import Unsupported, VERILOG

RULES_VERSION = "boundary-c2"
QUERY_TIMEOUT = 60          # seconds per SAT instance (manifest setting)
PROCESS_TIMEOUT = 180       # seconds per yosys process (manifest setting)


def nsl_text(net, data, qs, word, extra=()):
    """Next-state logic of `word` as a module over every input (di*) and flip-flop output (s*).
    `extra` nets are exposed as outputs x0, x1, ... (used for async reset nets)."""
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
    w = len(word)
    ports = ([f"di{i}" for i in range(len(data))] + [f"s{j}" for j in range(len(qs))] + [f"n{k}" for k in range(w)]
             + [f"x{i}" for i in range(len(extra))])
    lines = [f"module nsl({', '.join(ports)});"]
    lines += [f"  input wire di{i};" for i in range(len(data))] + [f"  input wire s{j};" for j in range(len(qs))]
    lines += [f"  output wire n{k};" for k in range(w)] + [f"  wire {names[y]};" for y in net.gates]
    lines += [f"  assign {names[y]} = " + VERILOG[k].format(**{p: sig(b) for p, b in ins.items()}) + ";"
              for y, (k, ins) in net.gates.items()]
    lines += [f"  output wire x{i};" for i in range(len(extra))]
    lines += [f"  assign x{i} = {sig(b)};" for i, b in enumerate(extra)]
    lines += [f"  assign n{k} = {sig(dof[q])};" for k, q in enumerate(word)] + ["endmodule", ""]
    return lines


def query_text(net, data, qs, word, s, which):
    """which = 'step': module step(..., q, ok), prove ok = 1.  which = 'wit': module wit(..., wit), find wit = 1."""
    w = len(word)
    cidx = {q: k for k, q in enumerate(word)}
    arst = net.arst.get(word[0])            # the structural check guarantees one shared async reset, or none
    extra = [arst[0]] if arst else []
    head_ports = [f"di{i}" for i in range(len(data))] + [f"s{j}" for j in range(len(qs)) if qs[j] not in cidx]
    head = ([f"  input wire di{i};" for i in range(len(data))]
            + [f"  input wire s{j};" for j in range(len(qs)) if qs[j] not in cidx])
    conns = [f".di{i}(di{i})" for i in range(len(data))]
    conns += [f".s{j}(q[{cidx[q]}])" if q in cidx else f".s{j}(s{j})" for j, q in enumerate(qs)]
    conns += [f".n{k}(n[{k}])" for k in range(w)]
    if arst:
        conns.append(".x0(ar)")
    reset_on = f"(ar == 1'b{arst[1]})" if arst else "1'b0"
    step = f"q + {w}'d1" if s == 1 else f"q - {w}'d1"
    if which == "step":
        body = ([f"module step({', '.join(head_ports + ['q', 'ok'])});"] + head
                + [f"  input wire [{w - 1}:0] q;", "  output wire ok;", f"  wire [{w - 1}:0] n;", "  wire ar;",
                   f"  nsl u({', '.join(conns)});",
                   f"  assign ok = {reset_on} || (n == q) || (n == {step}) || (n == {w}'d0);", "endmodule", ""])
    else:
        pat = (f"{{1'b0, {{{w - 1}{{1'b1}}}}}}" if w > 1 else "1'b0") if s == 1 else \
              (f"{{1'b1, {w - 1}'d0}}" if w > 1 else "1'b1")
        body = ([f"module wit({', '.join(head_ports + ['wit'])});"] + head
                + ["  output wire wit;", f"  wire [{w - 1}:0] q = {pat};", f"  wire [{w - 1}:0] n;", "  wire ar;",
                   f"  nsl u({', '.join(conns)});", f"  assign wit = !{reset_on} && (n == {step});", "endmodule", ""])
    return "\n".join(nsl_text(net, data, qs, word, extra) + body)


SHOW = re.compile(r"^\s+\\?(\S+)\s+(\d+|-+)\s+(\S+)\s+([01x]+)\s*$")


def parse_model(out):
    """Signal values from `sat -show-inputs` output: {name: binary string (MSB first)}."""
    vals, started = {}, False
    for line in out.splitlines():
        if "Signal Name" in line:
            started = True
            continue
        if started:
            m = SHOW.match(line)
            if m:
                vals[m.group(1)] = m.group(4)
            elif line.strip() and not line.strip().startswith("-"):
                started = False
    return vals


class Checker:
    def __init__(self, net, work, label):
        if not net.ffs:
            raise Unsupported("no flip-flops")
        clocks = {c for c, _, _ in net.ffs}
        input_bits = {b for _, _, b in net.inputs}
        if len(clocks) != 1 or next(iter(clocks)) not in input_bits:
            raise Unsupported("not exactly one clock driven by a primary input")
        self.clock = next(iter(clocks))
        self.net, self.work, self.label = net, work, label
        self.data = [b for _, _, b in net.inputs if b != self.clock]
        self.qs = [q for _, q, _ in net.ffs]
        self.dof = {q: d for _, q, d in net.ffs}
        self.log, self.cache = [], {}
        work.mkdir(parents=True, exist_ok=True)

    def query(self, word, s, which):
        """Returns (result, model). step: holds/fails/unknown; wit: holds (witness found)/fails/unknown."""
        key = (tuple(word), s, which)
        if key in self.cache:
            return self.cache[key]
        n = len(self.log)
        path = self.work / f"{self.label}_b{n}.v"
        path.write_text(query_text(self.net, self.data, self.qs, word, s, which))
        cmd, good, bad = (("sat -prove ok 1 -show-inputs", "SUCCESS!", "FAIL!") if which == "step"
                          else ("sat -prove wit 0 -show-inputs", "FAIL!", "SUCCESS!"))
        code, out, secs = flows.yosys(f"read_verilog {flows.rel(path)}; hierarchy -top {which}; flatten; "
                                      f"{cmd} -timeout {QUERY_TIMEOUT} {which}",
                                      self.work / f"{self.label}_b{n}.log", timeout=PROCESS_TIMEOUT)
        model = None
        if code == 0 and f"model found: {good}" in out:
            result = "holds"
        elif code == 0 and f"model found: {bad}" in out:
            result = "fails"
        else:
            result = "unknown"
        if (which == "step" and result == "fails") or (which == "wit" and result == "holds"):
            model = self.decode(parse_model(out), word, s, which)
            if not model.get("validated"):            # evidence that does not re-check is not evidence
                result = "unknown"
        self.log.append({"check": which, "flops": [self.qs.index(q) for q in word],
                         "direction": "up" if s == 1 else "down", "result": result, "seconds": round(secs, 2),
                         "timeout": result == "unknown" and ("TIMEOUT" in out or code is None),
                         "unvalidated_model": bool(model) and not model.get("validated")})
        path.unlink()
        self.cache[key] = (result, model)
        return result, model

    def decode(self, vals, word, s, which):
        """Model -> {'q', 'inputs', 'state', 'n', 'validated'}. Re-evaluates the netlist on the decoded values
        (missing assignments set to 0) and marks the model validated only if it really shows a step-rule
        violation (step) or a carry (wit) with the word's async reset inactive."""
        names = {f"di{i}": b for i, b in enumerate(self.data)}
        port_of = {b: f"{p}[{i}]" for p, i, b in self.net.inputs}
        inputs, state = {}, {}
        for k, v in vals.items():
            if k in names and v in "01":
                inputs[port_of[names[k]]] = int(v)
            elif k.startswith("s") and k[1:].isdigit() and v in "01":
                state[int(k[1:])] = int(v)
        w = len(word)
        if which == "step":
            q = int(vals["q"], 2) if "q" in vals and set(vals["q"]) <= set("01") else None
        else:
            q = ((1 << (w - 1)) - 1) if s == 1 else (1 << (w - 1))
        model = {"inputs": inputs, "state": state, "validated": False}
        if q is None:
            return model
        model["q"] = q
        values = {b: 0 for b in self.data + self.qs}
        values.update({self.data[int(k[2:])]: int(v) for k, v in vals.items()
                       if k.startswith("di") and k[2:].isdigit() and v in "01"})
        values.update({self.qs[i]: v for i, v in state.items()})
        values.update({b: (q >> i) & 1 for i, b in enumerate(word)})
        nxt = self.net.evaluate(values, [self.dof[b] for b in word], 1)
        n = sum((v & 1) << i for i, v in enumerate(nxt))
        model["n"] = n
        arst = self.net.arst.get(word[0])
        reset_on = bool(arst) and (self.net.evaluate(values, [arst[0]], 1)[0] & 1) == arst[1]
        stepped = (q + s) % (1 << w)
        model["validated"] = (not reset_on) and ((n not in (q, stepped, 0)) if which == "step" else n == stepped)
        return model

    def structural(self, word):
        arst = {self.net.arst.get(q, (None, None, None))[:2] for q in word}
        return None if len(arst) == 1 else "bits do not share one async reset net and polarity"

    def counter(self, word, s):
        """Class-C membership of one word: {'step', 'witness', 'admissible', 'counterexample', 'boolean'}."""
        st = self.structural(word)
        if st:
            return {"structural": st, "admissible": "no"}
        step, cex = self.query(word, s, "step")
        wit, wmodel = self.query(word, s, "wit") if step != "fails" else ("skipped", None)
        # strict timeout rule (manifest): any unknown query makes the word's membership unknown
        if step == "unknown" or wit == "unknown":
            adm = "unknown"
        elif step == "holds" and wit == "holds":
            adm = "yes"
        else:
            adm = "no"
        out = {"step": step, "witness": wit, "admissible": adm, "boolean": len(word) == 1}
        if cex:
            out["counterexample"] = cex
        if wmodel:
            out["witness_model"] = wmodel
        return out

    def classify(self, word, s):
        """Merge verdict once, split verdict for every cut."""
        merge = self.counter(word, s)
        cuts = []
        for k in range(1, len(word)):
            lo, up = self.counter(word[:k], s), self.counter(word[k:], s)
            adm = {merge["admissible"], lo["admissible"], up["admissible"]}
            split_adm = ("yes" if lo["admissible"] == up["admissible"] == "yes" else
                         "no" if "no" in (lo["admissible"], up["admissible"]) else "unknown")
            if "unknown" in adm:                  # strict: any unknown part leaves the cut unresolved
                verdict = "unresolved"
            elif merge["admissible"] == "yes" and split_adm == "yes":
                verdict = "merge-and-split"
            elif split_adm == "yes":
                verdict = "split-only"
            elif merge["admissible"] == "yes":
                verdict = "merge-only"
            else:
                verdict = "neither"
            unknown_parts = [part for part, r in (("merge", merge), ("lower", lo), ("upper", up))
                             if r["admissible"] == "unknown"]
            cuts.append({"k": k, "verdict": verdict, "lower": lo, "upper": up, "unknown_parts": unknown_parts})
        merge["failure"] = ("structural" if "structural" in merge else "step violation" if merge.get("step") == "fails"
                            else "no carry witness" if merge.get("witness") == "fails" else None)
        for c in cuts:
            # evidence for the verdict; 'split-only' always says why the merge fails (run_boundary refines a
            # step violation into 'replayed reset trace' or 'arbitrary state only')
            c["evidence"] = merge["failure"] if c["verdict"] in ("split-only", "neither") else (
                "a slice has no carry witness" if c["verdict"] == "merge-only" else None)
        return {"merge": merge, "cuts": cuts}


def check_file(json_path, words, work, label):
    """words: [(bits, s)] -> list of classify() results, plus the query log."""
    module = json.loads(Path(json_path).read_text())["modules"]["counter"]
    net = v2.NetlistV2(module)
    ch = Checker(net, work, label)
    t = time.monotonic()
    results = [dict(ch.classify(list(bits), s), bits=list(bits), direction="up" if s == 1 else "down")
               for bits, s in words]
    return {"rules": RULES_VERSION, "results": results, "seconds": round(time.monotonic() - t, 2),
            "queries": {"count": len(ch.log), "unknown": sum(e["result"] == "unknown" for e in ch.log),
                        "seconds": round(sum(e["seconds"] for e in ch.log), 2), "log": ch.log}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("netlist_json", type=Path)
    ap.add_argument("--word", required=True, help="comma-separated flip-flop output bit ids, LSB first")
    ap.add_argument("--down", action="store_true")
    a = ap.parse_args()
    bits = [int(b) for b in a.word.split(",")]
    r = check_file(a.netlist_json, [(bits, -1 if a.down else 1)], Path("results_boundary/cli"), "cli")
    print(json.dumps({k: v for k, v in r.items() if k != "queries"}, indent=1))
