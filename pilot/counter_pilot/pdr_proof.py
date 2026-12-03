"""Unbounded equivalence proof with ABC PDR, starting from the all-zero state.

Claim checked: if every flip-flop in both designs starts at 0, the outputs are
equal at every step for every input sequence. The reset input is free, so this
also covers every behavior after a reset. Unlike k-induction, PDR searches for
an invariant, so it can close proofs when outputs do not reveal each register.

Caveat: designs that differ only in behaviors starting from the all-zero state
(and not reachable from reset) would be reported as inequivalent. That is
conservative.

Steps: miter (single mismatch output) -> zero-initialize all flip-flops
(`zinit -all`) -> bit-blast to an AIG -> `yosys-abc ... pdr`.
"""
import hashlib
import shutil
import subprocess
import time
from pathlib import Path

import flows

ABC_SHA256 = "b9d1fcc0b5e35cd0ac2925da3196796eb4b568b5d2d59fd12e1fb49ce7e4ec70"
MODEL = ("pdr-zero: all flip-flops start at 0 in both designs; outputs equal at every step for every input "
         "sequence (ABC pdr, unbounded). Reset input is free.")


def abc_binary():
    yosys = shutil.which("yosys")
    abc = Path(yosys).parent / "yosys-abc" if yosys else None
    if abc is None or not abc.is_file() or hashlib.sha256(abc.read_bytes()).hexdigest() != ABC_SHA256:
        raise SystemExit("yosys-abc missing or its hash changed; inspect and update the pin")
    return abc


def check(gold_cmds, gate_cmds, label, out_dir, timeout=300):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    aig = out_dir / f"{label}_miter.aig"
    code, _, _ = flows.yosys(gold_cmds + "rename counter gold; " + gate_cmds + "rename counter gate; proc; opt_clean; "
                             "miter -equiv -flatten gold gate miter; hierarchy -top miter; flatten; opt_clean; "
                             "zinit -all; dffunmap; techmap; aigmap; opt_clean; "
                             f"write_aiger -zinit {flows.rel(aig)}", out_dir / f"{label}_aig.log")
    result = {"model": MODEL}
    if code != 0 or not aig.is_file():
        return dict(result, status="inconclusive", reason="miter or AIG export failed (check interfaces)")
    start = time.monotonic()
    try:
        r = subprocess.run([str(abc_binary()), "-c", f"read_aiger {aig}; strash; pdr -T {timeout}"],
                           capture_output=True, text=True, timeout=timeout + 30)
    except subprocess.TimeoutExpired:
        return dict(result, status="inconclusive", reason="pdr timeout")
    (out_dir / f"{label}_pdr.log").write_text(r.stdout + r.stderr)
    result["seconds"] = round(time.monotonic() - start, 2)
    if "Property proved" in r.stdout:
        return dict(result, status="equivalent")
    if "was asserted in frame" in r.stdout:
        frame = r.stdout.split("was asserted in frame")[1].split(".")[0].strip()
        return dict(result, status="inequivalent", frame=int(frame) if frame.isdigit() else frame)
    return dict(result, status="inconclusive", reason="pdr gave no verdict")
