"""Cell libraries for the two-library runs (issue #4).

flows.py stays unchanged so that earlier frozen runs still reproduce. This file
holds the same flow, with the library as a parameter:

  synthesize -> read_mapped / normalize, exactly as in flows.py, plus an
  optional list of cells the mapper must not use (from the library's
  OpenROAD-flow-scripts platform config).
"""
import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import flows

HERE = Path(__file__).resolve().parent
PLATFORMS = Path("/home/juned/Desktop/eSim-to-OpenROAD_Design_Flow_Plugin/orfs/OpenROAD-flow-scripts/flow/platforms")


@dataclass(frozen=True)
class Library:
    name: str
    liberty: Path
    liberty_sha256: str
    ff_cell: str            # the only sequential cell allowed in mapped netlists
    ff_model: Path          # project-written functional model of ff_cell
    dont_use: tuple = field(default=())


NANGATE45 = Library(
    "nangate45", flows.LIB, flows.PINS["liberty"], "DFF_X1", flows.DFF_MODEL)

SKY130HD = Library(
    "sky130hd", PLATFORMS / "sky130hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib",
    "ec0e1067a35c8bf20b11e58d1e8ac53326067e4dac84a125cc1b917a3518d0d9",
    "sky130_fd_sc_hd__dfxtp_1", HERE / "models/sky130_fd_sc_hd__dfxtp_1.v",
    # Same groups as DONT_USE_CELLS in the platform's config.mk.
    ("sky130_fd_sc_hd__probe_p_*", "sky130_fd_sc_hd__probec_p_*", "sky130_fd_sc_hd__lpflow_*",
     "sky130_fd_sc_hd__fill_*"))

LIBRARIES = (NANGATE45, SKY130HD)


def check_pins(lib):
    binary = shutil.which("yosys")
    found = {"yosys": flows.sha256(binary) if binary else None,
             "liberty": flows.sha256(lib.liberty) if lib.liberty.is_file() else None}
    if found != {"yosys": flows.PINS["yosys"], "liberty": lib.liberty_sha256}:
        raise SystemExit(f"tool or library hash changed for {lib.name}: {found}")
    return {"library": lib.name, "yosys_sha256": found["yosys"], "liberty_sha256": found["liberty"],
            "ff_model_sha256": flows.sha256(lib.ff_model)}


def synthesize(lib, source, config, out_netlist, log):
    avoid = "".join(f" -dont_use {c}" for c in lib.dont_use)
    script = (f"read_verilog {flows.rel(source)}; hierarchy -check -top counter; synth -top counter -noabc; "
              f"dfflibmap{avoid} -liberty {lib.liberty}; abc {flows.CONFIGS[config]}{avoid} -liberty {lib.liberty}; "
              f"clean; write_verilog -noattr {flows.rel(out_netlist)}")
    code, _, secs = flows.yosys(script, log)
    if code != 0:
        raise RuntimeError(f"synthesis failed, see {log}")
    return secs


def read_mapped(lib, netlist):
    """Load a mapped netlist: the flip-flop from the project model, other cells from Liberty functions."""
    return (f"read_verilog {flows.rel(lib.ff_model)}; "
            f"read_liberty -nooverwrite -ignore_miss_func -ignore_buses {lib.liberty}; "
            f"read_verilog {flows.rel(netlist)}; hierarchy -check -top counter; ")


def normalize(lib, netlist, out_json, log):
    code, _, secs = flows.yosys(read_mapped(lib, netlist) + f"flatten; proc; opt_clean; write_json {flows.rel(out_json)}",
                                log)
    if code != 0:
        raise RuntimeError(f"normalization failed, see {log}")
    return secs


def cell_counts(lib, netlist, out_json, log):
    """Instances per cell type in a mapped netlist, cells read as black boxes."""
    code, _, _ = flows.yosys(f"read_liberty -lib -ignore_buses {lib.liberty}; read_verilog {flows.rel(netlist)}; "
                             f"hierarchy -check -top counter; write_json {flows.rel(out_json)}", log)
    if code != 0:
        raise RuntimeError(f"cell count failed, see {log}")
    counts = {}
    for c in json.loads(Path(out_json).read_text())["modules"]["counter"]["cells"].values():
        counts[c["type"]] = counts.get(c["type"], 0) + 1
    return dict(sorted(counts.items()))
