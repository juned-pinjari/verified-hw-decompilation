#!/usr/bin/env python3
"""Counter rules v3 (recognize_counters_v3.py): v2's counter definition, new candidate generation.

What is unchanged from v2 (recognize_counters.py, frozen):
  - the counter definition: R1 and R2 exactly as in v2 (same query text, checked by
    qualify_v3.py against v2's exact() output);
  - rule V1 (one clock, shared async reset), V3 (longest chains first, no overlap,
    exact check from full width down to 3 bits) and the emitted RTL (v2's emit()).
  One addition to V3 (V3b): bits that were inside a built chain but end in no
  accepted counter (the chain was cut back or rejected by the exact check) may
  start chains of their own in a further round, which never reuses accepted
  bits. In v2 such bits could never start a chain, so a counter whose bits had
  first been swallowed by a longer, later-rejected chain was lost.

What changes: V2, how candidate chains are found.
  v2 accepted a pair (j, k) or an extension only if random vectors (4096, seeded)
  showed an R2 witness. A register that counts only in a rare state (for example
  "count when a 19-bit prescaler is 0") never shows one, so it was never found.
  v3 keeps the random vectors only as a shortcut and asks a solver when they are
  silent:
    R1 refuted by a sampled vector     -> reject (a concrete counterexample)
    R2 witness found by a sampled vector -> accept (a concrete witness)
    otherwise                           -> exact R2 query, bounded by a time limit:
        SAT (witness exists)    -> accept
        UNSAT (no witness)      -> reject
        unknown (timeout/error) -> neither; recorded as unresolved and reported
  Because the solver, unlike sampling, also finds carries that pass through
  free bits in between, a bit far above the chain can pass too. So among the
  passing candidates v3 keeps those whose logic cone contains no other passing
  candidate (V2c, a structural tie-break: a counter's next bit does not read the
  bits above it); if that leaves none, all are kept and the exact tie-break
  decides, as in v2.
  Every solver query is logged with its purpose, bits, direction, result and time.
  An unresolved query never becomes a silent rejection: the report lists it, and a
  module with unresolved candidate queries is flagged "candidate search incomplete".
  Exact checks used to break ties and to accept chains also run with a time limit
  and the same three outcomes; a chain is accepted only on "holds, holds".
"""
import argparse
import json
import time
from pathlib import Path

import flows
import recognize_counters as v2
from recognize_v3 import Unsupported, VERILOG

RULES_VERSION = "counter-v3"
MIN_WIDTH = v2.MIN_WIDTH
QUERY_TIMEOUT = 20          # seconds per SAT instance (yosys sat -timeout)
PROCESS_TIMEOUT = 120       # seconds per yosys process


def query_text(net, data, qs, chain, s):
    """The R1/R2 query modules for one chain; identical text to v2.exact() (see qualify_v3.py)."""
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
    return "\n".join(nsl + r1 + r2)


class Solver:
    """Runs R1/R2 queries with a time limit and logs every one."""

    def __init__(self, net, data, qs, work, label):
        self.net, self.data, self.qs, self.work, self.label = net, data, qs, work, label
        self.log, self.cache = [], {}
        work.mkdir(parents=True, exist_ok=True)

    def check(self, chain, s, which, purpose):
        """which: 'r1' or 'r2'. Returns 'holds', 'fails' or 'unknown'."""
        key = (tuple(chain), s, which)
        if key in self.cache:
            return self.cache[key]
        n = len(self.log)
        path = self.work / f"{self.label}_q{n}.v"
        path.write_text(query_text(self.net, self.data, self.qs, chain, s))
        cmd, good, bad = (("sat -prove ok 1", "SUCCESS!", "FAIL!") if which == "r1"
                          else ("sat -prove wit 0", "FAIL!", "SUCCESS!"))
        code, out, secs = flows.yosys(f"read_verilog {flows.rel(path)}; hierarchy -top {which}; flatten; "
                                      f"{cmd} -timeout {QUERY_TIMEOUT} {which}",
                                      self.work / f"{self.label}_q{n}.log", timeout=PROCESS_TIMEOUT)
        if code == 0 and f"model found: {good}" in out:
            result = "holds"
        elif code == 0 and f"model found: {bad}" in out:
            result = "fails"
        else:
            result = "unknown"
            if "TIMEOUT" in out or code is None:
                purpose += " (timeout)"
        self.log.append({"purpose": purpose, "check": which, "flops": [self.qs.index(q) for q in chain],
                         "direction": "up" if s == 1 else "down", "result": result, "seconds": round(secs, 2)})
        path.unlink()                                   # keep logs only; queries are regenerated on demand
        self.cache[key] = result
        return result

    def exact(self, chain, s, purpose):
        r1 = self.check(chain, s, "r1", purpose)
        r2 = self.check(chain, s, "r2", purpose) if r1 != "fails" else "skipped"
        return r1, r2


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
    sup = {q: v2.support(net, dof[q], leaves, memo) for q in qs}
    screen = v2.Screen(net, data, qs)
    solver = Solver(net, data, qs, work, label)
    unresolved = []

    def candidate(chain, s, purpose):
        """True if the chain passes R1 on samples and R2 by sample or by solver."""
        r1, r2 = screen._check(chain, s, False)
        if not r1:
            return False                                # sampled R1 counterexample
        if r2:
            return True                                 # sampled R2 witness
        r1c, r2c = screen._check(chain, s, True)
        if not r1c:
            return False
        if r2c:
            return True
        result = solver.check(chain, s, "r2", purpose)  # samples silent: ask the solver
        if result == "unknown":
            unresolved.append({"purpose": purpose, "flops": [qs.index(q) for q in chain],
                               "direction": "up" if s == 1 else "down"})
        return result == "holds"

    def nearest(cands):
        """V2c: keep candidates whose logic cone contains no other candidate (a counter's next bit
        does not read the bits above it); if that leaves none, keep all."""
        near = [c for c in cands if not any(o != c and o in sup[c] for o in cands)]
        return near or cands

    edges = {}                                                                                      # V2
    for s in (1, -1):
        for j in qs:
            if j not in sup[j]:
                continue
            succ = [k for k in qs if k != j and j in sup[k] and k in sup[k] and candidate([j, k], s, "pair screen")]
            if succ:
                edges[(j, s)] = nearest(succ)
    chains, stopped, tie = [], {}, {}

    def exact_ok(chain, s):
        key = (tuple(chain), s)
        if key not in tie:
            r = solver.exact(chain, s, "extension tie-break")
            if "unknown" in r:
                unresolved.append({"purpose": "extension tie-break", "flops": [qs.index(q) for q in chain],
                                   "direction": "up" if s == 1 else "down"})
            tie[key] = r == ("holds", "holds")
        return tie[key]
    used, found, reports, rounds = set(), [], [], []
    allowed = None                   # round 1: every start; later rounds: only bits left over (see V3b)
    while True:
        inner, chains = set(), []
        for (j, s), succ in edges.items():
            if (j, s) in inner or j in used or (allowed is not None and j not in allowed):
                continue
            for k in succ:
                if k in used:
                    continue
                chain = [j, k]
                while True:
                    nxt = nearest([c for c in qs if c not in chain and c not in used and chain[-1] in sup[c]
                                   and c in sup[c] and candidate(chain + [c], s, "extension screen")])
                    if len(nxt) > 1:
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
        accepted = 0
        for chain, s in chains:                                                                     # V3
            if used & set(chain):
                cut = next(i for i, q in enumerate(chain) if q in used)
                if cut < MIN_WIDTH:
                    continue
                chain = chain[:cut]
            rep = {"round": len(rounds) + 1, "width": len(chain), "direction": "up" if s == 1 else "down",
                   "flops": [qs.index(q) for q in chain]}
            resets = {net.arst.get(q, (None, None, None))[:2] for q in chain}
            if len(resets) != 1:
                rep["reason"] = "bits do not share one async reset net and polarity"
                reports.append(rep)
                continue
            tried = []
            for w in range(len(chain), MIN_WIDTH - 1, -1):
                r = solver.exact(chain[:w], s, "accept chain")
                tried.append([w, *r])
                if r == ("holds", "holds"):
                    break
                if "unknown" in r:
                    unresolved.append({"purpose": "accept chain", "flops": [qs.index(q) for q in chain[:w]],
                                       "direction": rep["direction"]})
            else:
                rep.update(reason="exact check did not hold at any width", exact=tried)
                reports.append(rep)
                continue
            chain = chain[:w]
            used |= set(chain)
            accepted += 1
            rep.update(width=w, flops=[qs.index(q) for q in chain], recognized="counter", exact=tried)
            found.append({"order": chain, "step": s, "reset": next(iter(resets))})
            reports.append(rep)
        # V3b: bits that were inside a built chain but ended in no accepted counter (a chain cut back
        # by the exact check, or rejected) may start chains of their own in another round.
        leftover = {q for chain, _ in chains for q in chain} - used
        rounds.append({"chains": len(chains), "accepted": accepted, "leftover_bits": len(leftover)})
        if not accepted or not leftover or leftover == allowed:
            break
        allowed = leftover
    q = solver.log
    return clock, found, {
        "rules": RULES_VERSION, "flip_flops": len(qs), "edges": sum(map(len, edges.values())),
        "candidates": reports, "rounds": rounds, "ambiguous_extensions": len(stopped),
        "ambiguous": [{"chain": [qs.index(x) for x in c], "direction": "up" if s == 1 else "down", "options": n}
                      for (c, s), n in stopped.items()],
        "candidate_search_complete": not unresolved, "unresolved": unresolved,
        "queries": {"count": len(q), "seconds": round(sum(x["seconds"] for x in q), 1),
                    "by_purpose": {p: {r: sum(1 for x in q if x["purpose"].split(" (")[0] == p and x["result"] == r)
                                       for r in ("holds", "fails", "unknown")}
                                   for p in sorted({x["purpose"].split(" (")[0] for x in q})},
                    "log": q},
        "recognized": sorted(["counter", len(f["order"]), "up" if f["step"] == 1 else "down"] for f in found)}


def lift(json_path, out_path):
    module = json.loads(Path(json_path).read_text())["modules"]["counter"]
    work = Path(out_path).resolve().parent / "v3_queries"
    t = time.monotonic()
    try:
        net = v2.NetlistV2(module)
        clock, found, report = recognize(net, work, Path(out_path).stem)
        Path(out_path).write_text(v2.emit(net, clock, found))
        report["registers"] = [{"flops": [net.ffs.index(next(t for t in net.ffs if t[1] == q)) for q in f["order"]],
                                "q_bits": f["order"], "step": f["step"]} for f in found]
        report["seconds"] = round(time.monotonic() - t, 2)
        return report
    except Unsupported as exc:
        return {"rules": RULES_VERSION, "unsupported": str(exc), "recognized": None}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("netlist_json", type=Path)
    ap.add_argument("output", type=Path)
    a = ap.parse_args()
    print(json.dumps(lift(a.netlist_json, a.output), indent=2))
