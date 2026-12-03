#!/usr/bin/env python3
"""Find counters and accumulators inside mixed designs (issue #3).

  python3 pilot/counter_pilot/run_multi.py --development   # small sizes
  python3 pilot/counter_pilot/run_multi.py --freeze        # record code hashes; refuses to overwrite
  python3 pilot/counter_pilot/run_multi.py                 # fresh sizes; refuses if code changed
Outputs: results_multi/ (only the summary JSON files are kept in Git).

Scoring per design: the recovered registers, as a list of (kind, width), must
equal the expected list, and the emitted module must be proven equal to the
netlist: at least one of three proofs says equivalent and none says inequivalent.
Proofs: matched-state (ports only), reset-based (k-induction), and PDR from the
all-zero state. The first two can be inconclusive when outputs hide registers.
"""
import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks  # noqa: E402
import pdr_proof  # noqa: E402
import flows  # noqa: E402
import recognize_multi  # noqa: E402
import reset_proof  # noqa: E402

OUT = HERE / "results_multi"
NET, LOGS, LIFT = OUT / "netlists", OUT / "logs", OUT / "lifted"
FREEZE = HERE / "FREEZE_MULTI.json"
FROZEN_FILES = ("recognize_multi.py", "run_multi.py", "recognize_v3.py", "checks.py", "flows.py",
                "reset_proof.py", "pdr_proof.py", "models/DFF_X1.v")


def design(kind, wc, wa):
    """Return (Verilog text, expected sorted list of [kind, width] or None for stress rows)."""
    k = min(wc, wa)
    ports = (f"input wire clk, input wire reset, input wire en_c, input wire en_a, input wire [{wa - 1}:0] x, "
             "input wire sin")
    count_step = "count - 1'b1" if kind == "mix_neg" else "count + 1'b1"
    acc_step = {"mix_neg": "acc - x",
                "mix_rare": f"(acc + x) ^ {{(acc == {{{wa}{{1'b1}}}}) && (x == {wa}'d1), {wa - 1}'d0}}"
                }.get(kind, "acc + x")
    acc_en = {"mix_shared": "en_c", "coupled": f"en_a && (count == {{{wc}{{1'b1}}}})"}.get(kind, "en_a")
    other = ("lfsr <= {lfsr[6:0], lfsr[7] ^ lfsr[5] ^ lfsr[4] ^ lfsr[3]};" if kind == "mix3"
             else "sr <= {sr[2:0], sin};")
    other_reg, other_rst = (("reg [7:0] lfsr;", "lfsr <= 8'h01;") if kind == "mix3"
                            else ("reg [3:0] sr;", "sr <= 4'd0;"))
    if kind == "mix2":
        outs = f"output wire [{k - 1}:0] y, output wire z"
        regs = f"reg [{wc - 1}:0] count; reg [{wa - 1}:0] acc; "
        assigns = f"assign y = count[{k - 1}:0] ^ acc[{k - 1}:0]; assign z = sr[3];"
    else:
        name = "lfsr" if kind == "mix3" else "sr"
        width = 8 if kind == "mix3" else 4
        outs = f"output wire [{wc - 1}:0] count_o, output wire [{wa - 1}:0] acc_o, output wire [{width - 1}:0] other_o"
        regs = f"reg [{wc - 1}:0] count; reg [{wa - 1}:0] acc; "
        assigns = f"assign count_o = count; assign acc_o = acc; assign other_o = {name};"
    text = f"""module counter ({ports}, {outs});
    {regs}{other_reg}
    {assigns}
    always @(posedge clk) begin
        if (reset) count <= {wc}'d0; else if (en_c) count <= {count_step};
        if (reset) acc <= {wa}'d0; else if ({acc_en}) acc <= {acc_step};
        if (reset) {other_rst} else {other}
    end
endmodule
"""
    expected = {"mix_neg": [], "mix_rare": [["counter", wc]], "coupled": None}.get(
        kind, sorted([["counter", wc], ["accumulator", wa]]))
    return text, expected


KINDS = ("mix1", "mix2", "mix3", "mix_shared", "mix_neg", "mix_rare", "coupled")


def both(gold, cand, n_out, label):
    c = f"read_verilog {flows.rel(cand)}; "
    return {"matched_state": checks.prove_matched(gold, c, n_out, label, LOGS),
            "reset_based": reset_proof.check(gold, c, {"reset": 1}, label),
            "pdr_zero": pdr_proof.check(gold, c, label, LOGS)}


def proven(proofs):
    s = {p["status"] for p in proofs.values()}
    return "equivalent" if "equivalent" in s and "inequivalent" not in s else (
        "inequivalent" if "inequivalent" in s else "inconclusive")


def run(name, kind, expected, config):
    tag = f"{name}_{config}"
    src, mapped, norm = HERE / "designs" / f"{name}.v", NET / f"{tag}.v", NET / f"{tag}_model.json"
    flows.synthesize(src, config, mapped, LOGS / f"{tag}_synth.log")
    flows.normalize(mapped, norm, LOGS / f"{tag}_norm.log", "model")
    module = json.loads(norm.read_text())["modules"]["counter"]
    n_out = sum(len(p["bits"]) for p in module["ports"].values() if p["direction"] == "output")
    gold = flows.read_mapped(mapped, "model") + "flatten; "
    row = {"design": name, "kind": kind, "config": config, "expected": expected,
           "source_vs_netlist": both(gold, src, n_out, f"{tag}_pair")}
    lifted = LIFT / f"{tag}.v"
    t = time.monotonic()
    row["recognition"] = recognize_multi.lift(norm, lifted)
    row["recognition_seconds"] = round(time.monotonic() - t, 2)
    if lifted.is_file() and "unsupported" not in row["recognition"]:
        row["lifted_vs_netlist"] = both(gold, lifted, n_out, f"{tag}_lift")
    proof = proven(row["lifted_vs_netlist"]) if "lifted_vs_netlist" in row else None
    row["recovered"] = row["recognition"].get("recognized")
    row["correct"] = None if expected is None else (row["recovered"] == expected and proof == "equivalent")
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
            raise SystemExit("FREEZE_MULTI.json exists; do not overwrite it")
        FREEZE.write_text(json.dumps(dict(hashes, frozen_at=time.strftime("%Y-%m-%dT%H:%M:%S%z")), indent=2) + "\n")
        print("frozen")
        return
    if not args.development:
        frozen = json.loads(FREEZE.read_text()) if FREEZE.exists() else {}
        if {k: frozen.get(k) for k in FROZEN_FILES} != hashes:
            raise SystemExit("code differs from FREEZE_MULTI.json; evaluation refused")
    for d in (NET, LOGS, LIFT):
        d.mkdir(parents=True, exist_ok=True)
    reset_proof.OUT = LOGS
    sizes = [(4, 4)] if args.development else [(6, 8), (12, 16), (20, 24)]
    rows = []
    for wc, wa in sizes:
        for kind in KINDS:
            name = f"{kind}_c{wc}_a{wa}"
            text, expected = design(kind, wc, wa)
            (HERE / "designs" / f"{name}.v").write_text(text)
            for config in flows.CONFIGS:
                r = run(name, kind, expected, config)
                rows.append(r)
                lp = r.get("lifted_vs_netlist", {})
                print(f"{name:22} {config:7} pair={proven(r['source_vs_netlist']):12} "
                      f"recovered={r['recovered']} expected={expected} "
                      f"proofs(matched/reset/pdr)={'/'.join(lp.get(k, {}).get('status', '-')[:5] for k in ('matched_state', 'reset_based', 'pdr_zero'))} "
                      f"correct={r['correct']}", flush=True)
    qualification = None
    if args.development:
        # PDR must reject a wrong design whose registers are hidden (mix2 with acc - x).
        wc, wa = sizes[0]
        wrong = OUT / "qual_mix2_wrong.v"
        wrong.write_text(design("mix2", wc, wa)[0].replace("acc + x", "acc - x"))
        gold = flows.read_mapped(NET / f"mix2_c{wc}_a{wa}_default.v", "model") + "flatten; "
        qualification = {"pdr_rejects_hidden_wrong": pdr_proof.check(gold, f"read_verilog {flows.rel(wrong)}; ",
                                                                     "qual_mix2_wrong", LOGS)}
        print("qualification:", qualification["pdr_rejects_hidden_wrong"]["status"])
    scored = [r for r in rows if r["correct"] is not None]
    out = OUT / ("development.json" if args.development else "evaluation.json")
    out.write_text(json.dumps({"pins": pins, "hashes": hashes, "abc_sha256": pdr_proof.ABC_SHA256,
                               "qualification": qualification, "rows": rows}, indent=2) + "\n")
    print("correct:", sum(r["correct"] for r in scored), "of", len(scored), "| stress rows:", len(rows) - len(scored))


if __name__ == "__main__":
    main()
