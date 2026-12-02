"""Mapping, normalization and structure measurement for the counter pilot."""
import collections
import hashlib
import json
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
LIB = Path("/home/juned/Desktop/eSim-to-OpenROAD_Design_Flow_Plugin/orfs/OpenROAD-flow-scripts/"
           "flow/platforms/nangate45/lib/NangateOpenCellLibrary_typical.lib")
DFF_MODEL = HERE / "models/DFF_X1.v"
PINS = {
    "yosys": "8341f34b6ed67dcda6fc702241eb9f4a81d93f35efff76603a4ba9f29895f90f",
    "liberty": "8d540a4d4cf6d09d27c87ad067857a9c0c2eeb023ab7a56e058cd3113db4e9b1",
}
# Two ABC mapping configurations; everything else in the flow is identical.
CONFIGS = {
    "default": "",                                  # Yosys default ABC liberty script (&nf mapper)
    "amap": "-script +strash;dch,-f;amap",          # ABC area-flow mapper
}
SAFE = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_./-")


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_pins():
    binary = shutil.which("yosys")
    found = {"yosys": sha256(binary) if binary else None, "liberty": sha256(LIB) if LIB.is_file() else None}
    if found != PINS:
        raise SystemExit(f"tool or library hash changed: {found}")
    return {"yosys_sha256": found["yosys"], "liberty_sha256": found["liberty"],
            "dff_model_sha256": sha256(DFF_MODEL)}


def rel(path):
    text = Path(path).resolve().relative_to(ROOT).as_posix()
    if set(text) - SAFE:
        raise ValueError(f"unsupported path {text}")
    return text


def yosys(script, log, timeout=300):
    start = time.monotonic()
    try:
        r = subprocess.run(["yosys", "-Q", "-T", "-p", script], cwd=ROOT, text=True,
                           capture_output=True, timeout=timeout)
        Path(log).write_text(r.stdout + "\n" + r.stderr)
        return r.returncode, r.stdout, time.monotonic() - start
    except subprocess.TimeoutExpired:
        Path(log).write_text(f"timeout after {timeout} s\n")
        return None, "", time.monotonic() - start


def synthesize(source, config, out_netlist, log):
    script = (f"read_verilog {rel(source)}; hierarchy -check -top counter; synth -top counter -noabc; "
              f"dfflibmap -liberty {LIB}; abc {CONFIGS[config]} -liberty {LIB}; clean; "
              f"write_verilog -noattr {rel(out_netlist)}")
    code, _, secs = yosys(script, log)
    if code != 0:
        raise RuntimeError(f"synthesis failed, see {log}")
    return secs


def read_mapped(netlist, mode):
    """Yosys commands that load a mapped netlist with cell functional models.

    mode "model": DFF_X1 from the project model, other cells from Liberty functions.
    mode "liberty": every cell, including DFF_X1, from Liberty (for comparison only).
    mode "blackbox": cells as black boxes (structure before normalization).
    """
    if mode == "model":
        lib = f"read_verilog {rel(DFF_MODEL)}; read_liberty -nooverwrite -ignore_miss_func -ignore_buses {LIB}; "
    elif mode == "liberty":
        lib = f"read_liberty -ignore_miss_func -ignore_miss_dir -ignore_miss_data_latch -ignore_buses {LIB}; "
    else:
        lib = f"read_liberty -lib -ignore_buses {LIB}; "
    return lib + f"read_verilog {rel(netlist)}; hierarchy -check -top counter; "


def normalize(netlist, out_json, log, mode="model"):
    """Identical preprocessing for every configuration: flatten into generic gates, no optimization."""
    flat = "flatten; proc; opt_clean; " if mode != "blackbox" else ""
    code, _, secs = yosys(read_mapped(netlist, mode) + flat + f"write_json {rel(out_json)}", log)
    if code != 0:
        raise RuntimeError(f"normalization failed, see {log}")
    return secs


# ---------------------------------------------------------------- structure

COMMUTATIVE = {"$_AND_", "$_OR_", "$_XOR_", "$_XNOR_", "$_NAND_", "$_NOR_"}


def structure(json_path):
    """Cell histogram and structural signatures of a single module.

    Leaves are named by role, not by netlist-internal ids: input port bits by
    port name and index; flip-flop outputs by the output port bit they drive.
    """
    module = json.loads(Path(json_path).read_text())["modules"]["counter"]
    cells = {n: c for n, c in module["cells"].items() if c["type"] != "$scopeinfo"}
    hist = collections.Counter(c["type"] for c in cells.values())
    leaf = {}
    for name, port in module["ports"].items():
        for i, bit in enumerate(port["bits"]):
            if port["direction"] == "input":
                leaf[bit] = f"in:{name}[{i}]"
    out_of = {}
    for name, port in module["ports"].items():
        if port["direction"] == "output":
            for i, bit in enumerate(port["bits"]):
                out_of.setdefault(bit, f"{name}[{i}]")
    drivers, state = {}, []
    for name, c in cells.items():
        dirs = c.get("port_directions", {})
        is_ff = "DFF" in c["type"] or c["type"] == "$dff"
        for pin, bits in c["connections"].items():
            out = dirs.get(pin) == "output" or (not dirs and pin in ("Y", "Q"))
            if out:
                for k, bit in enumerate(bits):
                    if is_ff:
                        leaf[bit] = f"ff:{c['type']}:{pin}:{out_of.get(bit, '?')}"
                        state.append(bit)
                    else:
                        drivers[bit] = (c, pin, k)
    memo = {}

    def sig(bit, stack=()):
        if isinstance(bit, str):
            return "const:" + bit
        if bit in leaf:
            return leaf[bit]
        if bit in memo:
            return memo[bit]
        if bit in stack or bit not in drivers:
            return "?"
        c, pin, k = drivers[bit]
        dirs = c.get("port_directions", {})
        ins = [(p, tuple(sig(b, stack + (bit,)) for b in bits)) for p, bits in sorted(c["connections"].items())
               if (dirs.get(p) == "input") or (not dirs and p not in ("Y", "Q"))]
        if c["type"] in COMMUTATIVE:
            ins = sorted(v for _, v in ins)
        text = f"{c['type']}.{pin}({ins})"
        memo[bit] = hashlib.sha1(text.encode()).hexdigest()[:16]
        return memo[bit]

    sigs = set()
    for bit in drivers:
        sigs.add(sig(bit))
    depth_memo = {}

    def depth(bit):
        if isinstance(bit, str) or bit in leaf or bit not in drivers:
            return 0
        if bit in depth_memo:
            return depth_memo[bit]
        depth_memo[bit] = -1
        c, _, _ = drivers[bit]
        dirs = c.get("port_directions", {})
        ins = [b for p, bits in c["connections"].items()
               if dirs.get(p) == "input" or (not dirs and p not in ("Y", "Q")) for b in bits]
        depth_memo[bit] = 1 + max((depth(b) for b in ins), default=0)
        return depth_memo[bit]

    ff_inputs = []
    for c in cells.values():
        if "DFF" in c["type"] or c["type"] == "$dff":
            ff_inputs.extend(c["connections"].get("D", []))
    return {
        "cells": dict(sorted(hist.items())),
        "logic_cells": sum(v for k, v in hist.items() if "DFF" not in k and k != "$dff"),
        "state_bits": len(state),
        "max_depth_to_ff_input": max((depth(b) for b in ff_inputs), default=0),
        "signatures": sigs,
    }


def jaccard(a, b):
    return round(len(a & b) / len(a | b), 3) if a | b else 1.0
