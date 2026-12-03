#!/usr/bin/env python3
"""Coverage survey: the frozen issue-#3 recognizer on real open-source modules.

  python3 pilot/counter_pilot/run_real.py
Outputs: results_real/ (only the summary JSON files are kept in Git). Sources,
netlists and logs stay local: the modules come from the OpenROAD-flow-scripts
design collection, under several licenses that this project has not reviewed.

Nothing is tuned here. The recognizer is the frozen one from issue #3
(hashes checked against FREEZE_MULTI.json). The hand labels and predictions
below were written after reading each module's source and before any run.

Per module and per library/mapping:
  - prepare: read the original files, rename the top module to `counter`, run
    `proc`, drop power-on initial values (ASIC flip-flops have none; the reset
    sets the state), and write one Verilog file. This file is the "source".
  - synthesize with library.py (same flow as issue #4), load with every
    sequential cell from its validated model (cell_models.py).
  - prove source vs netlist, run the recognizer, prove its output vs netlist.
Reset-based proof: used only when the source proves equal to itself under it,
i.e. the reset sets every register that reaches an output; otherwise it is
reported "not applicable". Undefined (x) branches left by `proc` are removed
with `opt_expr -mux_undef`, as synthesis does.
Async resets: proofs apply `async2sync` to both sides, so they treat the
asynchronous reset as taking effect at the clock edge. Recognition sees the
netlist as it is.
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cell_models  # noqa: E402
import checks  # noqa: E402
import flows  # noqa: E402
import library  # noqa: E402
import pdr_proof  # noqa: E402
import recognize_multi  # noqa: E402
import reset_proof  # noqa: E402
import run_multi  # noqa: E402

SRC = Path("/home/juned/Desktop/eSim-to-OpenROAD_Design_Flow_Plugin/orfs/OpenROAD-flow-scripts/flow/designs/src")
OUT = HERE / "results_real"
SOURCES, NET, LOGS, LIFT = OUT / "sources", OUT / "netlists", OUT / "logs", OUT / "lifted"

# Hand labels. Each target register lists what it needs beyond the issue-#3 templates
# (q <= r ? 0 : (e ? q + 1 : q) and q <= r ? 0 : (e ? q + x : q), with r, e, x primary inputs):
#   async_reset       reset is asynchronous
#   internal_control  clear/enable/load comes from logic over state, not a primary input bit
#   down              counts down
#   load              loads a value other than 0
#   wrap              wraps or jumps at a constant value
#   internal_operand  the accumulator adds a value held in another register
F = "features"
MODULES = {
    "uart_tx": {"files": ["uart/uart_tx.v"], "reset": {"rst": 1}, "license": "MIT (Alex Forencich)",
                "targets": [{"reg": "prescale_reg", "width": 19, "kind": "counter", F: ["down", "load", "internal_control"]},
                            {"reg": "bit_cnt", "width": 4, "kind": "counter", F: ["down", "load", "internal_control"]}]},
    "uart_rx": {"files": ["uart/uart_rx.v"], "reset": {"rst": 1}, "license": "MIT (Alex Forencich)",
                "targets": [{"reg": "prescale_reg", "width": 19, "kind": "counter", F: ["down", "load", "internal_control"]},
                            {"reg": "bit_cnt", "width": 4, "kind": "counter", F: ["down", "load", "internal_control"]}]},
    "spi": {"files": ["spi/spi.v"], "reset": {"rst": 1}, "license": "not stated",
            "targets": [{"reg": "bit_ct_q", "width": 3, "kind": "counter", F: ["internal_control"]}]},
    "rptr_empty": {"files": ["fifo/rptr_empty.v"], "reset": {"rrst_n": 0}, "license": "not stated (Cummings paper)",
                   "targets": [{"reg": "rbin", "width": 5, "kind": "counter", F: ["async_reset", "internal_control"]}]},
    "wptr_full": {"files": ["fifo/wptr_full.v"], "reset": {"wrst_n": 0}, "license": "not stated (Cummings paper)",
                  "targets": [{"reg": "wbin", "width": 5, "kind": "counter", F: ["async_reset", "internal_control"]}]},
    "eth_clockgen": {"files": ["ethmac/eth_clockgen.v"], "reset": {"Reset": 1}, "license": "LGPL (OpenCores ethmac)",
                     "targets": [{"reg": "Counter", "width": 8, "kind": "counter",
                                  F: ["async_reset", "down", "load", "internal_control"]}]},
    "eth_txcounters": {"files": ["ethmac/eth_txcounters.v"], "reset": {"Reset": 1}, "license": "LGPL (OpenCores ethmac)",
                       "targets": [{"reg": "NibCnt", "width": 16, "kind": "counter", F: ["async_reset", "internal_control"]},
                                   {"reg": "ByteCnt", "width": 16, "kind": "counter", F: ["async_reset", "internal_control"]},
                                   {"reg": "DlyCrcCnt", "width": 3, "kind": "counter", F: ["async_reset", "internal_control"]}]},
    "eth_rxcounters": {"files": ["ethmac/eth_rxcounters.v"], "reset": {"Reset": 1}, "license": "LGPL (OpenCores ethmac)",
                       "targets": [{"reg": "ByteCnt", "width": 16, "kind": "counter", F: ["async_reset", "internal_control"]},
                                   {"reg": "IFGCounter", "width": 5, "kind": "counter", F: ["async_reset", "internal_control"]},
                                   {"reg": "DlyCrcCnt", "width": 4, "kind": "counter",
                                    F: ["async_reset", "internal_control", "load", "wrap"]}]},
    "dct_mac": {"files": ["jpeg/dct_mac.v"], "reset": None, "license": "BSD-style (ASICs World Services)",
                "targets": [{"reg": "result", "width": 27, "kind": "accumulator",
                             F: ["internal_operand", "internal_control", "load"]}]},
    # Negatives: no counter or accumulator.
    "eth_random": {"files": ["ethmac/eth_random.v"], "reset": {"Reset": 1}, "license": "LGPL (OpenCores ethmac)", "targets": []},
    "eth_crc": {"files": ["ethmac/eth_crc.v"], "reset": {"Reset": 1}, "license": "LGPL (OpenCores ethmac)", "targets": []},
    "eth_shiftreg": {"files": ["ethmac/eth_shiftreg.v"], "reset": {"Reset": 1}, "license": "LGPL (OpenCores ethmac)", "targets": []},
}
PREDICTION = ("No target register is recovered (every one needs a feature outside the templates). The 8 modules "
              "with async reset are reported unsupported. Negatives recover nothing.")


_SEQ = {}


def sequential_cells(lib):
    """Names of Liberty cells that hold state (have an ff or latch group)."""
    if lib.name not in _SEQ:
        import re
        text = lib.liberty.read_text()
        starts = [m for m in re.finditer(r'\bcell\s*\(\s*"?([A-Za-z0-9_]+)"?\s*\)', text)]
        names = set()
        for a, b in zip(starts, starts[1:] + [None]):
            body = text[a.end():b.start() if b else len(text)]
            if re.search(r"\b(ff|latch|ff_bank|latch_bank)\s*\(", body):
                names.add(a.group(1))
        _SEQ[lib.name] = names
    return _SEQ[lib.name]


def check_frozen_recognizer():
    frozen = json.loads((HERE / "FREEZE_MULTI.json").read_text())
    for f in ("recognize_multi.py", "recognize_v3.py"):
        if flows.sha256(HERE / f) != frozen[f]:
            raise SystemExit(f"{f} differs from FREEZE_MULTI.json; the survey must use the frozen recognizer")
    return {f: frozen[f] for f in ("recognize_multi.py", "recognize_v3.py")}


def prepare(name, spec):
    """Original files -> one Verilog file whose top module is `counter`."""
    out = SOURCES / f"{name}.v"
    staged = []
    for f in spec["files"] + ["ethmac/timescale.v", "ethmac/ethmac_defines.v"]:
        src = SRC / f
        if src.is_file():
            dst = SOURCES / "orig" / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(src.read_bytes())
            staged.append(dst)
    files = " ".join(flows.rel(p) for p in staged[:len(spec["files"])])
    inc = flows.rel(SOURCES / "orig" / "ethmac")
    code, _, _ = flows.yosys(f"read_verilog -I{inc} {files}; hierarchy -check -top {name}; rename {name} counter; "
                             f"proc; opt_expr -mux_undef; setattr -unset init; opt_clean; write_verilog -noattr {flows.rel(out)}",
                             LOGS / f"{name}_prepare.log")
    if code != 0:
        raise RuntimeError(f"prepare failed for {name}")
    if re.search(r"'h?x|'b[01]*x", out.read_text()):
        raise RuntimeError(f"undefined constants left in {out}")
    return out


def reset_applicable(name, src, reset):
    """The reset-based proof assumes the reset sets all state that reaches an output.
    Test that assumption by proving the source against itself under the same protocol."""
    if not reset:
        return {"status": "not applicable", "reason": "module has no reset"}
    s = f"read_verilog {flows.rel(src)}; proc; async2sync; "
    self_check = reset_proof.check(s + "hierarchy -top counter; ", s, reset, f"{name}_reset_self")
    if self_check["status"] == "equivalent":
        return None
    return {"status": "not applicable",
            "reason": f"source vs itself is {self_check['status']}: the reset does not set all state that reaches an output"}


def proofs(gold, cand, n_out, label, reset, reset_na):
    c = f"read_verilog {flows.rel(cand)}; proc; async2sync; "
    out = {"matched_state": checks.prove_matched(gold, c, n_out, label, LOGS),
           "pdr_zero": pdr_proof.check(gold, c, label, LOGS)}
    out["reset_based"] = reset_na or reset_proof.check(gold, c, reset, label)
    return out


def run(name, spec, src, lib, config, reset_na):
    tag = f"{lib.name}_{name}_{config}"
    mapped, norm = NET / f"{tag}.v", NET / f"{tag}_model.json"
    library.synthesize(lib, src, config, mapped, LOGS / f"{tag}_synth.log")
    cells = library.cell_counts(lib, mapped, NET / f"{tag}_cells.json", LOGS / f"{tag}_cells.log")
    load = cell_models.read_mapped(lib, mapped) + "hierarchy -check -top counter; flatten; "
    code, _, _ = flows.yosys(load + f"proc; opt_clean; write_json {flows.rel(norm)}", LOGS / f"{tag}_norm.log")
    if code != 0:
        raise RuntimeError(f"normalization failed for {tag}")
    module = json.loads(norm.read_text())["modules"]["counter"]
    n_out = sum(len(p["bits"]) for p in module["ports"].values() if p["direction"] == "output")
    seq = {c: n for c, n in cells.items() if c in cell_models.EXPECTED[lib.name]}
    unknown = {c: n for c, n in cells.items() if c in sequential_cells(lib) and c not in seq}
    gold = load + "proc; async2sync; "
    row = {"library": lib.name, "module": name, "config": config, "sequential_cells": seq,
           "flip_flops": sum(seq.values()), "logic_cells": sum(cells.values()) - sum(seq.values()),
           "unmodeled_cells": unknown,
           "source_vs_netlist": proofs(gold, src, n_out, f"{tag}_pair", spec["reset"], reset_na)}
    lifted = LIFT / f"{tag}.v"
    t = time.monotonic()
    row["recognition"] = recognize_multi.lift(norm, lifted)
    row["recognition_seconds"] = round(time.monotonic() - t, 2)
    if lifted.is_file() and "unsupported" not in row["recognition"]:
        row["lifted_vs_netlist"] = proofs(gold, lifted, n_out, f"{tag}_lift", spec["reset"], reset_na)
    row["recovered"] = row["recognition"].get("recognized")
    return row


def verdict(p):
    s = {v["status"] for v in p.values()}
    return "equivalent" if "equivalent" in s and "inequivalent" not in s else (
        "inequivalent" if "inequivalent" in s else "inconclusive")


def main():
    frozen = check_frozen_recognizer()
    pins = [library.check_pins(lib) for lib in library.LIBRARIES]
    for d in (SOURCES, NET, LOGS, LIFT):
        d.mkdir(parents=True, exist_ok=True)
    reset_proof.OUT = LOGS
    git = subprocess.run(["git", "-C", str(SRC), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    rows, start = [], time.monotonic()
    for name, spec in MODULES.items():
        src = prepare(name, spec)
        reset_na = reset_applicable(name, src, spec["reset"])
        print(f"{name}: reset-based proof {'applies' if reset_na is None else reset_na['reason']}", flush=True)
        for lib in library.LIBRARIES:
            for config in flows.CONFIGS:
                r = run(name, spec, src, lib, config, reset_na)
                rows.append(r)
                rec = r["recognition"]
                print(f"{lib.name:9} {name:15} {config:7} ff={r['flip_flops']:3} logic={r['logic_cells']:5} "
                      f"pair={verdict(r['source_vs_netlist']):12} recovered={r['recovered']} "
                      f"unsupported={rec.get('unsupported', '-')} "
                      f"lift={verdict(r['lifted_vs_netlist']) if 'lifted_vs_netlist' in r else '-'}", flush=True)
    out = {"prediction": PREDICTION, "frozen_recognizer": frozen, "pins": pins, "cell_models": cell_models.hashes(),
           "orfs_commit": git, "abc_sha256": pdr_proof.ABC_SHA256,
           "minutes": round((time.monotonic() - start) / 60, 1),
           "labels": {k: {kk: v[kk] for kk in ("license", "reset", "targets")} for k, v in MODULES.items()},
           "rows": rows}
    (OUT / "survey.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    main()
