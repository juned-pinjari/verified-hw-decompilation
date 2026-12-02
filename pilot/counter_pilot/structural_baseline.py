#!/usr/bin/env python3
"""Structure-matching baseline: Yosys extract_fa on mapped netlists.

Question: does a structure-matching method recover the same adders when the
same design is mapped two ways? Every extracted netlist is proved equal to
its input netlist.

  python3 pilot/counter_pilot/structural_baseline.py
Outputs: results_structural/ (only summary.json is kept in Git).

Metric. After extract_fa, each $fa bit is counted as:
  full adder   - three live inputs, sum and carry outputs both used
  half adder   - two live inputs, sum and carry outputs both used
  partial      - anything else (a matched XOR or majority piece)
The reference is a ripple-carry adder: w-1 full adders for a w-bit adder,
w-1 half adders for a w-bit incrementer. Synthesis need not keep a ripple
structure, so the reference is a yardstick, not ground truth.
"""
import collections
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks  # noqa: E402
import flows  # noqa: E402

OUT = HERE / "results_structural"
NET, LOGS = OUT / "netlists", OUT / "logs"
# extract_fa documents -d/-b cone limits, but this Yosys build rejects them, so only defaults are used.

ADDER = """module counter (input wire [{m}:0] a, input wire [{m}:0] b, output wire [{w}:0] count);
    assign count = a + b;
endmodule
"""


def designs():
    rows = []
    for w in (4, 8, 16, 32):
        name = f"sb_add_w{w}"
        (HERE / "designs" / f"{name}.v").write_text(ADDER.format(m=w - 1, w=w))
        rows.append({"name": name, "kind": "adder", "width": w, "reference": {"full": w - 1, "half": 0}})
    for w in (8, 16, 32):
        rows.append({"name": f"up_w{w}", "kind": "counter", "width": w, "reference": {"full": 0, "half": w - 1}})
    return rows


def score(js):
    mods = json.loads(Path(js).read_text())["modules"]
    m = mods.get("gate", mods.get("counter"))
    users = collections.Counter()
    for c in m["cells"].values():
        for p, bits in c["connections"].items():
            is_output = (c["type"] == "$fa" and p in ("X", "Y")) or (c["type"] != "$fa" and p in ("Y", "Q"))
            if not is_output:
                for b in bits:
                    users[b] += 1
    for p in m["ports"].values():
        if p["direction"] == "output":
            for b in p["bits"]:
                users[b] += 1
    counts = collections.Counter()
    for c in m["cells"].values():
        if c["type"] != "$fa":
            continue
        con = c["connections"]
        for i in range(int(c["parameters"]["WIDTH"], 2)):
            live = sum(isinstance(con[p][i], int) for p in "ABC")
            used = users[con["Y"][i]] > 0 and users[con["X"][i]] > 0
            counts["full" if live == 3 and used else "half" if live == 2 and used else "partial"] += 1
    return {k: counts.get(k, 0) for k in ("full", "half", "partial")}


def extract_and_prove(mapped, js, n_outputs, label, sequential):
    """One Yosys session: copy the netlist, run extract_fa on the copy, score it, prove copy == original.

    A file round trip would turn $fa into an unknown user cell, so everything stays in one session.
    The copy's $fa cells are lowered back to gates with techmap only for the proof.
    """
    load = flows.read_mapped(mapped, "model") + "flatten; proc; opt_clean; copy counter gold; rename counter gate; "
    extract = f"extract_fa gate; opt_clean gate; write_json {flows.rel(js)}; "
    if sequential:
        prove = ("techmap gate; opt_clean; rename -hide w:* x:* %d; equiv_make gold gate equiv; hierarchy -top equiv; "
                 f"select -assert-count {n_outputs} t:$equiv; equiv_simple; equiv_induct; equiv_status -assert")
        code, out, secs = flows.yosys(load + extract + prove, LOGS / f"{label}.log")
        ok = code == 0
    else:
        prove = ("techmap gate; opt_clean; miter -equiv -flatten -make_outputs gold gate miter; hierarchy -top miter; "
                 "sat -prove trigger 0 miter")
        code, out, secs = flows.yosys(load + extract + prove, LOGS / f"{label}.log")
        ok = code == 0 and "no model found: SUCCESS!" in out
    if not js.is_file():
        return None, "error", secs
    proof = "equivalent" if ok else ("inequivalent" if "model found: FAIL!" in out else "inconclusive")
    return js, proof, secs


def main():
    pins = flows.check_pins()
    for d in (NET, LOGS):
        d.mkdir(parents=True, exist_ok=True)
    rows = []
    for d in designs():
        for config in flows.CONFIGS:
            tag = f"{d['name']}_{config}"
            if d["kind"] == "adder":
                mapped = NET / f"{tag}.v"
                flows.synthesize(HERE / "designs" / f"{d['name']}.v", config, mapped, LOGS / f"{tag}_synth.log")
            else:
                mapped = HERE / "results" / "netlists" / f"{tag}.v"       # existing v1 counter netlists
            outputs = d["width"] + 1 if d["kind"] == "adder" else d["width"]
            row = {"design": d["name"], "kind": d["kind"], "width": d["width"], "config": config,
                   "reference": d["reference"]}
            js, proof, secs = extract_and_prove(mapped, NET / f"{tag}_extracted.json", outputs, tag,
                                                d["kind"] == "counter")
            row.update(score(js) if js else {}, proof=proof, seconds=round(secs, 2))
            rows.append(row)
            print(d["name"], config, {k: row.get(k) for k in ("full", "half", "partial", "proof")}, flush=True)
    (OUT / "summary.json").write_text(json.dumps({"pins": pins, "rows": rows}, indent=2) + "\n")


if __name__ == "__main__":
    main()
