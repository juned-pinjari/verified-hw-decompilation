# Project-local environment audit

**Update, 24 November 2026:** The user has authorized read-only execution of the existing Yosys binary in the other checkout, with all project inputs and outputs kept here. `yosys -V` reports Yosys 0.68+ (git `a5af9d690`); SHA-256 `8341f34b6ed67dcda6fc702241eb9f4a81d93f35efff76603a4ba9f29895f90f`. A generic-gate synthesis and matched-state equivalence pilot succeeded; see [pilot](../pilot/README.md). This revises the earlier restriction and decision below. No software was installed.

**Checked:** 2 November 2026  
**Scope:** read-only checks from this project directory. No tools were run from another project checkout; no package installation or download was attempted.

## Available system tools

| Tool | Result | Use in this project |
|---|---|---|
| Icarus Verilog | `/usr/bin/iverilog`, version 12.0 | Simulation/Verilog checks; not a synthesis or formal-equivalence flow by itself. |
| Verilator | `/usr/bin/verilator`, version 5.020 | Linting and simulation/model generation; not a standard-cell mapping or equivalence checker by itself. |
| Python | `/usr/bin/python3`, version 3.12.3 | Scripts and dataset handling. |
| Make | `/usr/bin/make` | Build orchestration. |
| Yosys | No eligible system installation found on PATH. The PATH candidate resolved into a separate project checkout and was skipped without execution. | Needed for synthesis and ABC mapping. |
| OpenROAD | No eligible system installation found on PATH. The PATH candidate resolved into a separate project checkout and was skipped without execution. | Not needed for the first synthesis/formal pilot. |
| EQY / SymbiYosys | Not found on PATH. | Formal-equivalence frontends are absent. |
| Standalone ABC / common SMT solvers | Not found on PATH. | A Yosys binary bundle or another project-local synthesis/formal tool setup is needed. |

## Storage snapshot

The project directory currently uses about **80 KB**. The filesystem reports **32 GB available** at the time of this check. The official YosysHQ OSS CAD Suite Linux x64 release dated 2 November 2026 is **748,658,885 bytes (about 749 MB compressed)**. This is a bundled tool distribution, not a minimal Yosys-only package. The project-local download/extraction request was declined; no archive was downloaded and no tool was installed.

## Decision

At the time of this audit, the other checkout's binary had not been authorized. The update above supersedes this earlier conclusion. A full suite download was declined and should not be retried without the user's request.
