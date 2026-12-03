# DANA feasibility check (3 December 2026)

Question: can DANA (HAL's dataflow plugin) be run on our netlists, and does the planned "remove enable flip-flops" experiment change anything DANA can see? Inspection only: HAL was cloned (commit 29bd89c, `local-tools/hal/`, Git-ignored). Nothing was built or installed.

## 1. Building HAL

- No binary or pip package; build from source with CMake.
- The GUI needs Qt 6 (not installed here). The GUI is a plugin (`PL_GUI`) and can be switched off. The core needs Z3, Boost, OpenMP, Python dev headers (all installed), RapidJSON (header-only, not installed) and pybind11/spdlog/igraph/nlohmann_json (vendored by default).
- The dataflow plugin is off by default (`PL_DATAFLOW=OFF`) and has no extra dependencies.
- So a headless build without `sudo` looks possible: GUI-type plugins off, `PL_DATAFLOW=ON`, RapidJSON headers from a local copy. Not yet tried. `install_dependencies.sh` uses `sudo apt-get` and installs much more (Qt, Verilator, docs tools); it is not needed for this.

## 2. What DANA reads (from the source)

- DANA groups flip-flops by the nets on input pins whose **pin type** is clock, enable, reset or set (`pre_processing.cpp`, default control types in `configuration.cpp`).
- HAL's **Liberty parser assigns only `clock`, `state` and `neg_state` pin types** to flip-flop pins (`liberty_parser.cpp`, around line 835). Enable, clear and preset pins stay untyped, even though the parser reads the `clear` and `preset` functions.
- HAL's shipped HGL libraries are hand-annotated: `NangateOpenCellLibrary.hgl` marks reset and set pins (e.g. `DFFRS_X1`: RN = reset, SN = set). There is no shipped HGL for Sky130, GF180 or IHP.
- Pin-group types can be set after loading through the Python API (`GateType.set_pin_group_type`).

Consequence: **if our Liberty files are loaded directly, DANA sees only the clock.** Its enable/reset/set signal is then absent on every library, so the enable-cell experiment would show nothing. To give DANA the same information the original evaluation had, the pin types must be supplied, either by an HGL file or by setting them after loading. Deriving them from the Liberty `ff` group (`clear` → reset, `preset` → set, an enable pin from the `next_state` mux form) is the same analysis planned for generating our own flip-flop models, so the two can share one generator with one documented supported subset. This annotation step is itself a library-dependent input to DANA and must be reported.

## 3. Does removing enable flip-flops change the netlists?

Sky130 HD, `default` mapping, all 26 current sources (8 development designs, 6 negatives, 12 real modules), synthesized with and without `edfxtp`/`edfxbp` (script: `pilot/counter_pilot/results_counters/inspect/noen_check.py`, not kept in Git):

- Only **4 of 26** netlists change: `dct_mac` (51 enable flip-flops → plain flip-flops, +82 cells), `spi` (8), `uart_rx` (8), `uart_tx` (9). The other 22 are identical in cell counts.
- Reason: Sky130 HD has no enable flip-flop with asynchronous reset, so every async-reset design already uses plain `dfrtp`/`dfstp`; and synchronous-reset registers mostly do not map to `edfxtp` either.
- **The two other libraries inspected have no enable flip-flops:** `gf180mcu_fd_sc_mcu7t5v0` (tt_025C, 1.8/3.3/5.0 V Liberty files) and `sg13g2_stdcell` (typ_1p20V_25C), both as shipped in the local ORFS platforms folder. They contain only plain, reset/set, scan and clock-gating cells. Other libraries or versions in these PDK families (e.g. the 9-track GF180 library) were not checked. So with the libraries available here, the enable-cell factor exists only in Sky130 HD and cannot be replicated as proposed.
- Source-to-netlist equivalence of the restricted netlists was not yet proved; it must be before any use.

On async-reset cells: removing them would force synchronous replacements that change behavior, so such designs must be counted as unsupported for that setting, not as grouping failures.

## Assessment

The enable-cell experiment, as proposed, is weak: it affects few designs, applies to one PDK, and DANA cannot see enable pins at all unless pin types are added by hand or by a generator. A cleaner factor for DANA may be **pin-type information itself** (Liberty-only vs. annotated reset/set/enable) together with the cell-set restriction, but that is a statement about HAL's input, not about synthesis, and needs care in framing. Decision (3 December 2026): DANA is parked. It becomes worthwhile if register grouping turns out to be a major bottleneck and DANA can be compared fairly with correctly annotated inputs. The HAL checkout and this note are kept for later.
