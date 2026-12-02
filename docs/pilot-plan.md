# Pilot plan: netlist-to-RTL recovery under mapping shifts

**Priority update, 24 November 2026:** The project now starts with an algorithmic lifter and per-output equivalence checking, rather than waiting for an LLM baseline. The user authorized read-only execution of the existing Yosys binary. A small source-to-generic-netlist proof pilot is recorded in [pilot/README.md](../pilot/README.md). The 2×2 matrix below remains a later target, not an available result. Use “robustness evaluation” unless a method has a genuine training/tuning split.

**Status:** design proposal only; no synthesis, recovery, or equivalence runs have been performed for this plan.

## Purpose

Find out whether an existing netlist-to-RTL generator can recover equivalent, useful RTL from ASIC netlists after a controlled mapping change. This is a feasibility experiment, not yet a method proposal or novelty claim.

## Pilot question

For a few open RTL designs, how do functional equivalence and word-level structure recovery change between two Yosys/ABC mapping configurations and two open standard-cell libraries?

The first pass measures mapping/optimization shift within a Yosys-based flow. It cannot establish cross-synthesis-tool generalization.

## Candidate design set

No design is locked yet. Select candidates after reviewing each source license and confirming that the source can be synthesized to both target libraries. Potential classes are arithmetic/datapath, control/sequential, and a small smoke design. Do not rely on any checkout or tool path outside this project.

The PDK/cell-library terms and rights to distribute generated netlists must also be checked separately from RTL source licenses.

## Minimal configuration matrix

For every selected source design, generate the same mapped netlist under:

| Factor | Pilot values | What the comparison tests |
|---|---|---|
| Cell library | Nangate45, Sky130HD | Technology-mapping shift |
| ABC strategy | Area-oriented, delay-oriented (exact options to be recorded) | Mapping/optimization shift |

This is a 2×2 matrix per design. Keep Yosys version, frontend, RTL, top module, clock/reset treatment, and other synthesis options fixed. Record exact scripts, library versions, constraints, and tool hashes. Do not mix physical-design changes into the first pilot.

## Baseline and checks

1. Inspect the public Gate-Breaker repository and read its paper; inspect the official GenEDA Task 3 repository. It includes the nine-design benchmark, testbenches, evaluation script, and model code. Confirm model/checkpoint/API requirements and whether either published evaluation can be reproduced fairly before generating new results.
2. Give the baseline only the mapped netlist and any explicitly permitted cell-library models; keep source RTL and source-derived labels hidden.
3. Check each baseline output for parse/elaboration success, then run formal equivalence against the exact mapped netlist. Track pass, fail, timeout, and unsupported-cell outcomes separately.
4. Compare recovered structure to annotations derived from the hidden RTL: register widths/counts and presence/widths of selected arithmetic, mux, and control structures. Do not score source-text similarity as correctness.
5. Keep all mapping variants of a design in the same design split. A variant must never leak into training/tuning if another variant of its source is in evaluation.

Formal equivalence means a tool proves the candidate RTL and gate netlist implement the same behavior under an explicit reset and initial-state model. The proof setup and assumptions must be recorded; compile success and simulation alone do not count as proof.

## Go/no-go

Proceed to a larger study only if:

- at least two candidate designs synthesize successfully in every matrix cell;
- the exact netlist-to-RTL baseline is runnable, or its unavailability is recorded and a justified replacement is selected;
- formal equivalence can be run reproducibly with explicit state/reset assumptions; and
- structure labels can be extracted consistently without exposing source RTL to the generator.

If the direct baseline is inaccessible, or if mapping changes barely affect recovery, revise the question before proposing a new method. If related work already reports the same complete-RTL, held-out-mapping, formally checked experiment, stop claiming that gap and choose a narrower question.

## Immediate prerequisites

Do not install or build the full ORFS stack for the first pilot. Placement, clock-tree synthesis, routing, and GDS generation are outside this experiment. The existing Yosys binary is authorized for read-only use; keep all inputs, configs, generated netlists, proofs, and logs under this project. If a required tool is missing, check storage/download requirements and obtain any required user approval before installation.

The first flow needs a Verilog frontend, ABC technology mapping, functional cell models for the chosen libraries, and a formal equivalence checker. Store any downloaded cell libraries and models inside the project if needed. Avoid cloning a complete PDK/ORFS tree unless the small pilot shows it is necessary.

- [ ] Inspect the Gate-Breaker public repository and obtain/read the primary paper; determine its correctness criterion, data, and evaluation artifacts. IEEE Xplore served only a robot-verification page in this pass; DOI metadata and secondary abstracts are insufficient.
- [x] Inspect GenEDA paper and official repository index. Task 3 data/testbenches/evaluator and model code are public; code has not been cloned or run, and full reproducibility remains to be verified.
- [ ] Select and pin a minimal synthesis/formal toolchain; record existing system tools or install only missing tools under this project.
- [ ] Choose a formal-equivalence setup and document reset/initial-state semantics.
- [ ] Obtain only the required library and functional cell-model files inside this project; check terms before redistribution.
- [ ] Only then run the 2×2 synthesis matrix and save logs/configs as an immutable pilot dataset.
