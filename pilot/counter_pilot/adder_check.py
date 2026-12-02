#!/usr/bin/env python3
"""Exact word-level adder check, scored next to extract_fa.

For each combinational netlist, ask: does some pair of input ports A, B and the
output port Y satisfy Y == A + B for every input? This is decided with a SAT
miter, so it does not depend on how the adder's carry logic is built. A sampled
check (4,096 random input vectors) is run too, to show what sampling would miss.

Only the netlist is read: its port widths, directions and bit order. Port names
are copied into the emitted RTL but no decision uses them.

  python3 pilot/counter_pilot/adder_check.py --development   # 4-bit designs only
  python3 pilot/counter_pilot/adder_check.py --freeze        # record code hashes
  python3 pilot/counter_pilot/adder_check.py                 # 8, 16, 32 bits; refuses if code changed
Outputs: results_adder/ (only the summary JSON files are kept in Git).
"""
import argparse
import itertools
import json
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import flows  # noqa: E402
import recognize_v3  # noqa: E402  (only its gate-level evaluator is used)
import structural_baseline as sb  # noqa: E402

OUT = HERE / "results_adder"
NET, LOGS, LIFT = OUT / "netlists", OUT / "logs", OUT / "lifted"
FREEZE = HERE / "FREEZE_ADDER.json"
FROZEN_FILES = ("adder_check.py", "flows.py", "structural_baseline.py", "recognize_v3.py", "models/DFF_X1.v")
SAMPLES, SEED = 4096, 7

KINDS = {
    "add": ("positive", "assign count = a + b;"),
    "sub": ("negative", "assign count = a - b;"),
    # Carry out of bit k is dropped: wrong on many inputs.
    "carry_drop": ("negative", "wire [{w}:0] hi = {{1'b0, a[{m}:{k1}], {k1}'d0}} + {{1'b0, b[{m}:{k1}], {k1}'d0}};\n"
                               "    wire [{k}:0] lo = a[{k}:0] + b[{k}:0];\n"
                               "    assign count = hi + {{{wk}'d0, lo}};"),
    # Wrong for exactly one input pair: all-ones + 1 gives 0 instead of 2^w.
    "rare": ("negative", "assign count = (a == {{{w}{{1'b1}}}} && b == {w}'d1) ? {w1}'d0 : a + b;"),
}
TEMPLATE = """module counter (input wire [{m}:0] a, input wire [{m}:0] b, output wire [{w}:0] count);
    {body}
endmodule
"""


def write_design(kind, w):
    k = w // 2
    body = KINDS[kind][1].format(m=w - 1, w=w, w1=w + 1, k=k, k1=k + 1, wk=w - k)
    name = f"ad_{kind}_w{w}"
    (HERE / "designs" / f"{name}.v").write_text(TEMPLATE.format(m=w - 1, w=w, body=body))
    return name


def candidates(module):
    """Unordered pairs of equal-width input ports, with the single output port."""
    ins = [(n, p) for n, p in module["ports"].items() if p["direction"] == "input"]
    outs = [(n, p) for n, p in module["ports"].items() if p["direction"] == "output"]
    if len(outs) != 1:
        return None, []
    return outs[0], [(x, y) for x, y in itertools.combinations(ins, 2) if len(x[1]["bits"]) == len(y[1]["bits"])]


def sampled(module, pair, out):
    """True if Y == A + B on SAMPLES seeded random input vectors (bit-parallel)."""
    net = recognize_v3.Netlist(module)
    rng = random.Random(SEED)
    mask = (1 << SAMPLES) - 1
    (_, pa), (_, pb) = pair
    values = {b: rng.getrandbits(SAMPLES) for p in (pa, pb) for b in p["bits"]}
    ys = net.evaluate(values, out[1]["bits"], mask)
    av = [values[b] for b in pa["bits"]]
    bv = [values[b] for b in pb["bits"]]
    for j in range(SAMPLES):
        a = sum(((av[i] >> j) & 1) << i for i in range(len(av)))
        b = sum(((bv[i] >> j) & 1) << i for i in range(len(bv)))
        y = sum(((ys[i] >> j) & 1) << i for i in range(len(ys)))
        if y != (a + b) & ((1 << len(ys)) - 1):
            return False
    return True


def emit(module, pair, out):
    lines = [f"module counter({', '.join(module['ports'])});"]
    for n, p in module["ports"].items():
        lines.append(f"  {p['direction']} wire [{len(p['bits']) - 1}:0] {n};")
    (a, _), (b, _) = pair
    lines += [f"  assign {out[0]} = {a} + {b};", "endmodule", ""]
    return "\n".join(lines)


def exact(mapped, rtl, label):
    """SAT miter: netlist vs emitted `Y = A + B`, all inputs free."""
    code, out, secs = flows.yosys(
        flows.read_mapped(mapped, "model") + "flatten; proc; opt_clean; rename counter gold; "
        f"read_verilog {flows.rel(rtl)}; rename counter gate; proc; opt_clean; "
        "miter -equiv -flatten -make_outputs gold gate miter; hierarchy -top miter; sat -prove trigger 0 miter",
        LOGS / f"{label}_exact.log")
    if code == 0 and "no model found: SUCCESS!" in out:
        return "holds", secs
    return ("fails" if "model found: FAIL!" in out else "error"), secs


def evaluate(name, kind, w, config):
    tag = f"{name}_{config}"
    mapped, norm = NET / f"{tag}.v", NET / f"{tag}_model.json"
    flows.synthesize(HERE / "designs" / f"{name}.v", config, mapped, LOGS / f"{tag}_synth.log")
    flows.normalize(mapped, norm, LOGS / f"{tag}_norm.log", "model")
    module = json.loads(norm.read_text())["modules"]["counter"]
    out, pairs = candidates(module)
    row = {"design": name, "kind": kind, "width": w, "config": config, "expected": KINDS[kind][0]}
    t = time.monotonic()
    row["sampled_accepts"] = bool(out) and any(sampled(module, p, out) for p in pairs)
    results = []
    for i, pair in enumerate(pairs):
        rtl = LIFT / f"{tag}_{i}.v"
        rtl.write_text(emit(module, pair, out))
        verdict, _ = exact(mapped, rtl, f"{tag}_{i}")
        results.append({"a": pair[0][0], "b": pair[1][0], "exact": verdict})
    row["exact_checks"] = results
    if any(r["exact"] == "error" for r in results):
        row["exact_accepts"] = None
    else:
        row["exact_accepts"] = sum(r["exact"] == "holds" for r in results) == 1
    row["seconds"] = round(time.monotonic() - t, 2)
    js, proof, _ = sb.extract_and_prove(mapped, NET / f"{tag}_fa.json", w + 1, f"{tag}_fa", False)
    row["extract_fa"] = dict(sb.score(js) if js else {}, proof=proof, ripple_reference=w - 1)
    row["correct_decision"] = row["exact_accepts"] == (row["expected"] == "positive")
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--development", action="store_true")
    ap.add_argument("--freeze", action="store_true")
    args = ap.parse_args()
    pins = flows.check_pins()
    hashes = {f: flows.sha256(HERE / f) for f in FROZEN_FILES}
    if args.freeze:
        if FREEZE.exists():
            raise SystemExit("FREEZE_ADDER.json exists; do not overwrite it")
        FREEZE.write_text(json.dumps(dict(hashes, frozen_at=time.strftime("%Y-%m-%dT%H:%M:%S%z")), indent=2) + "\n")
        print("frozen")
        return
    if not args.development:
        frozen = json.loads(FREEZE.read_text()) if FREEZE.exists() else {}
        if {k: frozen.get(k) for k in FROZEN_FILES} != hashes:
            raise SystemExit("code differs from FREEZE_ADDER.json; evaluation refused")
    for d in (NET, LOGS, LIFT):
        d.mkdir(parents=True, exist_ok=True)
    sb.LOGS = LOGS
    widths = (4,) if args.development else (8, 16, 32)
    rows = []
    for w in widths:
        for kind in KINDS:
            name = write_design(kind, w)
            for config in flows.CONFIGS:
                r = evaluate(name, kind, w, config)
                rows.append(r)
                fa = r["extract_fa"]
                print(f"{name:22} {config:7} sampled={r['sampled_accepts']!s:5} exact={r['exact_accepts']!s:5} "
                      f"full_adders={fa.get('full')}/{fa['ripple_reference']} fa_proof={fa['proof']}", flush=True)
    out = OUT / ("development.json" if args.development else "evaluation.json")
    out.write_text(json.dumps({"pins": pins, "hashes": hashes, "samples": SAMPLES, "rows": rows}, indent=2) + "\n")
    print("correct decisions:", sum(r["correct_decision"] for r in rows), "of", len(rows))


if __name__ == "__main__":
    main()
