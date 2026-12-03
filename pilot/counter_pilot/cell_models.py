"""Project-written models for every sequential cell seen in mapped netlists.

Each model replaces Yosys's Liberty import for that cell (which adds a second,
independent state bit for IQN / IQ_N). validate_cell_models.py checks each one
against its Liberty definition. `EXPECTED` is what each Liberty cell must say.
"""
from pathlib import Path

import flows
import library

MODELS_DIR = Path(__file__).resolve().parent / "models"

EXPECTED = {
    "nangate45": {
        "DFF_X1": {"pins": ["CK", "D", "Q", "QN"], "ff": {"next_state": "D", "clocked_on": "CK"}},
        "DFFR_X1": {"pins": ["CK", "D", "Q", "QN", "RN"], "ff": {"next_state": "D", "clocked_on": "CK", "clear": "!RN"}},
        "DFFS_X1": {"pins": ["CK", "D", "Q", "QN", "SN"], "ff": {"next_state": "D", "clocked_on": "CK", "preset": "!SN"}},
    },
    "sky130hd": {
        "sky130_fd_sc_hd__dfxtp_1": {"pins": ["CLK", "D", "Q"], "ff": {"next_state": "D", "clocked_on": "CLK"}},
        "sky130_fd_sc_hd__dfrtp_1": {"pins": ["CLK", "D", "Q", "RESET_B"],
                                     "ff": {"next_state": "D", "clocked_on": "CLK", "clear": "!RESET_B"}},
        "sky130_fd_sc_hd__dfstp_2": {"pins": ["CLK", "D", "Q", "SET_B"],
                                     "ff": {"next_state": "D", "clocked_on": "CLK", "preset": "!SET_B"}},
        "sky130_fd_sc_hd__edfxtp_1": {"pins": ["CLK", "D", "DE", "Q"],
                                      "ff": {"next_state": "(D&DE) | (IQ&!DE)", "clocked_on": "CLK"},
                                      # With DE low the cell keeps its unknown start value, so the
                                      # check starts after the first clock with DE high.
                                      "load": "DE"},
    },
}
LIBS = {lib.name: lib for lib in library.LIBRARIES}


def model_path(cell):
    return MODELS_DIR / f"{cell}.v"


def read_mapped(lib, netlist):
    """Load a mapped netlist: every sequential cell from its project model, other cells from Liberty."""
    models = "".join(f"read_verilog {flows.rel(model_path(c))}; " for c in EXPECTED[lib.name])
    return (models + f"read_liberty -nooverwrite -ignore_miss_func -ignore_buses {lib.liberty}; "
            f"read_verilog {flows.rel(netlist)}; ")


def hashes():
    return {c: flows.sha256(model_path(c)) for cells in EXPECTED.values() for c in cells}
