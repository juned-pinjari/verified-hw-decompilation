# Next work items

## Current priority: verified lifting

- [x] 29 Nov 2026 novelty check: read LOCA, RTLREX and NeurIPS 2025 functional subgraph matching; inspected Gate-Breaker's synthesis script (one Yosys flow, toy `cmos_cells.lib`). LOCA already does formally verified sequential netlist-to-RTL, so formal equivalence is not our distinction. Remaining gap: a controlled library × strategy robustness benchmark with per-cell formal outcomes. See [research audit](docs/research-audit.md).
- [ ] Decide whether to reposition the project as that benchmark, with LOCA, Gate-Breaker-style prompting and our lifter as methods under test. LOCA has no public code (designs promised on acceptance); decide between reimplementing it and using an accessible method first. Support both proof setups (reset-based and declared state correspondence) and label which one each result uses.
- [x] 29 Nov 2026 counter recognition feasibility pilot (frozen rules `counter-v1`, two Nangate45 ABC mappings, 24 evaluation rows). Up-counters of width 3–16 were recognized and proven under both mappings, and all negatives were rejected; at 32 bits recognition failed in both mappings because random-vector dependency detection misses carries. Liberty's `QN` import adds spurious state, and normalization raised but did not erase cross-mapping structural overlap. See [pilot/counter_pilot](pilot/counter_pilot/README.md).
- [x] 29 Nov 2026 verification strengthening (no change to the frozen recognizer):
  - Codex added full interface validation to the runner, with a regression test.
  - `validate_dff_model.py` qualifies the `DFF_X1` model against the Liberty definition and Yosys's import of it.
  - `reset_proof.py` checks every pilot pair from any initial state after a declared reset sequence.
  
  All 24 v1 verdicts held. The Liberty import doesn't change proof verdicts, but with it the frozen recognizer recognized 0 of 14 up-counters, against 12 of 14 with the model. See [pilot/counter_pilot](pilot/counter_pilot/README.md).
- [x] Addressed the 32-bit recognition limit as rule version v2 (Codex, 29 Nov 2026; structural fan-in ordering, fresh widths 5, 9, 24, 40). v1 results kept. See [V2.md](pilot/counter_pilot/V2.md).
- [x] 30 Nov 2026 review of Codex's v2 ([V2_REVIEW.md](pilot/counter_pilot/V2_REVIEW.md)): hashes, timing and every reported number confirmed. Two qualifications. The 16 forced controls fail from a wrong bit order, not the rare state. A correctly ordered near-miss is caught only as *inconclusive* beyond 5 bits (proven inequivalent at w5 with 40-step search; w9 timed out at 530 steps). Never use `sat -tempinduct-baseonly` with `-set-init-zero` plus `-set-at`: it gave a false base-case success.
- [x] 2 Dec 2026 near-miss controls ([CONTROLS.md](pilot/counter_pilot/CONTROLS.md)), checker-side only:
  - **Controls corrected:** the forced controls were replaced by correctly ordered near-miss controls.
  - **New negatives:** sticky-bit near-misses that pass R5.
  - **Verdicts reported separately:** proof, simulation witness, inconclusive.
  
  v2's random-vector R6 falsely recognized all 8 near-misses at widths 24 and 40. None was accepted: 6 were disproven by simulation witness, 2 (`msb_sticky` w40) are undecided. Proofs alone disproved a near-miss only at 5 bits.
- [x] 2 Dec 2026 checker fix and recognizer v3 ([V3.md](pilot/counter_pilot/V3.md)):
  - **Checker:** ports-only equivalence points in `checks.py`; regression 64/64.
  - **Recognizer:** v3 adds an exact SAT template check after the vector screen.
  - **Development:** 70/70 correct, including the 8 near-misses v2 wrongly recognized.
  - **Fresh evaluation:** widths 7, 13, 28 and 48 under both mappings, 32/32 correct. The exact check alone rejected all 12 large-width negatives, and `msb_early` at 13 bits was rejected by different rules under the two mappings.
- [x] 2 Dec 2026 structure-matching baseline ([STRUCTURAL.md](pilot/counter_pilot/STRUCTURAL.md)).
  - `extract_counter` was unusable (it handles only counters with no reset or an async reset).
  - With `extract_fa`, all 14 extractions were proven correct, and the full adders recovered dropped under the area-flow mapping (8-bit: 7 → 5; 16-bit: 12 → 9). This is the first mapping-dependent recovery difference.
  - The cause is mixed: each flow builds a different carry structure, so "missed" and "no longer there" can't yet be separated.
- [x] 2 Dec 2026 exact word-level adder check ([ADDER.md](pilot/counter_pilot/ADDER.md)).
  - **Exact SAT check:** recognized `a + b` in every adder under both mappings while the `extract_fa` counts varied, and correctly rejected all wrong adders (24/24).
  - **Sampled check:** wrongly accepted all 6 adders that are wrong on one input only.
  - **Structure counts don't reveal the function:** a subtractor matches as many full adders as the adder, and a broken adder can match more.
- [x] 2 Dec 2026 operand discovery ([ACCUMULATOR.md](pilot/counter_pilot/ACCUMULATOR.md)). The accumulator recognizer found the operand bits and their order, plus reset and enable, from the netlist alone, ignoring port boundaries. 42/42 correct decisions; identical under both mappings; the exact check alone rejected the rare-state negatives at 12 and 24 bits.
- [x] 3 Dec 2026 mixed designs, issue #3 ([MULTI.md](pilot/counter_pilot/MULTI.md)):
  - **Recognizer:** splits flip-flops into registers, picks counter, accumulator or neither for each, and keeps the rest as gates.
  - **New proof:** PDR, for designs whose outputs hide the registers.
  - **Frozen score 30/36.** All 6 misses were a wrong expected value: synthesis removed unobservable accumulator bits, and the recognizer matched the netlist. The coupled stress case fails as predicted.
- [x] 3 Dec 2026 second library, issue #4 ([LIBRARIES.md](pilot/counter_pilot/LIBRARIES.md)):
  - **Sky130 HD** added with a validated flip-flop model and the platform's forbidden-cell list.
  - **Expected results checked against each netlist** (flip-flop count, flip-flop type, no forbidden cells).
  - **72/72 correct** on 2 libraries x 2 mappings at fresh sizes; same decision on all four for every design.
- [x] 3 Dec 2026 real-design coverage survey ([REAL.md](pilot/counter_pilot/REAL.md)):
  - **0 of 15** real counters/accumulators recovered by the frozen recognizer, as predicted.
  - **Blockers, in order:** grouping merges every synchronous module into one group (all 15 targets have internal controls); 8 of 12 modules use async reset; then down-counting, loads, wraps.
  - Seven validated flip-flop models (async reset/set, Sky130 enable cell). No netlist shown to differ from its source.
- [x] 3 Dec 2026 counter rules v2 ([COUNTERS.md](pilot/counter_pilot/COUNTERS.md)): grouping by carry chain, internal controls, async reset, down/load.
  - **Development 56/56; frozen real-module evaluation 40/56 counters recovered exactly, 8 false positives, 46/48 lifted modules proven, 0 inequivalent.** Prediction (14/14, no false positives) failed.
  - **Post-hoc diagnosis:** 12 of 16 misses are grouping (random screen misses a rare count condition; one chain over-extended by a coincidental load); 4 are outside the definition (`DlyCrcCnt` load priority). No observed difference in recovery decisions across the 4 tested configurations (proof outcomes and runtime differed). 38/56 accepted (exact + proven lifted module); eth_rxcounters development-exposed.
- [x] 4 Dec 2026 counter rules v3, development ([COUNTERS_V3.md](pilot/counter_pilot/COUNTERS_V3.md)): solver-backed candidate screen, nearest-candidate tie-break, leftover rounds; definition unchanged (qualified). Regression on the v2 real modules 48/56 exact (v2: 40), 44 accepted; 93,530 queries, 0 unknown. Remaining errors are word boundaries (an extra bit changing at a wrap; a counter cascade), not candidate generation.
- [x] 11 Dec 2026 v3 frozen and evaluated once on fresh cases: 48/68 fresh targets exact and accepted, 40/40 lifted proofs equivalent, 0 solver unknowns. Every fresh miss is a word-boundary problem (cascades merged; an adjacent bit making the reset rule reject a chain), none from rare conditions.
- [ ] 13-26 Dec 2026 plan agreed with Codex: a proof-backed counter-boundary checker (one counter vs two on the same bits), held-out cases, day-5 kill criterion. See [direction decision](docs/direction-2026-12/DECISION.md). Supersedes:
- [ ] Next: a defined word-boundary experiment (trim on reset mismatch; criterion for wrap-time extra bits; how to report cascades). Word-boundary criterion as a separate, defined experiment. GF180/IHP only for a specific cell-structure hypothesis. DANA parked ([feasibility](docs/dana-feasibility-2026-12.md)).
- [ ] Other options:
  - (c) An LLM-based method under the same checks (needs an API key and has a cost).
- [ ] Decide what the counter pilot means for the robustness question. Recognition here tests next-state functions exhaustively, so gate structure cannot matter at small widths by construction; the informative limits were scale and preprocessing. Options: rules v2 with netlist-cone dependencies (needs fresh held-out widths), a structure-sensitive recognizer for contrast, adding a reset-based proof model, or harder negatives.
- [ ] Pilot as a decision point: one accessible method, a few designs, two mapping configurations, identical preprocessing and proof assumptions; measure correctness, recovery quality, runtime and failure causes, and report cell-name versus logic-structure differences after normalization. Expand only if the pilot shows something informative.
- [ ] Before citing the hardware RE SoK's "4%" figure, read its artifact-evaluation section. The abstract says 7 of 30 released artifacts reproduced key results, i.e. 7 of 187 papers; the criteria are unchecked.
- [ ] Obtain the Gate-Breaker full paper (IEEE paywall) to confirm its split, model settings and reported metrics.
- [x] Add counter-specific interface/state checks and three-way outcomes; find concrete bounded traces for five mutations and reject an extra output. See [pilot](pilot/README.md) and `pilot/results/qualification_summary.json`.
- [x] Map the counter to Nangate45 cells and prove its imported/flattened behavior under the matched-state model. Pin Yosys and Liberty hashes; resolve conflicting library license notices before sharing derived files. The ABC executable and dependencies are not fully pinned.
- [x] Use the existing Yosys binary read-only and record its version/hash. Run a small sequential source-to-generic-netlist equivalence pilot. See [pilot](pilot/README.md).
- [ ] Implement a small algorithmic lifter for a documented set of Yosys gates and flip-flops, with register grouping and then mux/adder recognition. Unsupported constructs must fail explicitly.
- [ ] Check each candidate against its exact input netlist; report proven, failed, unsupported and timeout outcomes separately, with state mapping and reset/initial-state assumptions.
- [ ] Extend to a documented mapping matrix when cell models and libraries are available. Call this a robustness evaluation unless a method is actually trained or tuned with a held-out split.
- [ ] Compare with accessible algorithmic and direct RTL baselines; review novelty in parallel rather than making that review a prerequisite for the first prototype.

## Earlier audit record

- [x] Inspect Memo's paper and artifact for synthesis-flow provenance and correctness evidence. Result: decompilation evaluation is Yosys-oriented; multiple synthesis tools are compared as memory-inference baselines, not as Memo decompilation inputs. Its memory rewrite rules are Lean-proved; this is distinct from an end-to-end proof of every extracted result.
- [x] Inspected Gate-Breaker's synthesis script (29 Nov 2026; one Yosys flow, `cmos_cells.lib`). Full paper still to obtain. Its fork says dataset files include netlists, prompts, reference RTL, and testbenches, and describes original-testbench pass rate plus AST/CFG similarity. Synthesis provenance, split hygiene, formal equivalence, and exact reproducibility still need inspection. Do not treat secondary benchmark counts as verified.
- [x] Begin review of ASIC reverse-engineering methods: RELIC-FUN explicitly tests optimized netlists for functional control/data identification; DANA focuses on register/dataflow recovery; DAGNN-RE and RELIC-GNN are learned functional/state-register recognition methods. Full DAGNN-RE protocol and several adjacent papers remain to inspect.
- [x] Preliminary feasibility audit of ORFS, TimingPredict, EDA-Schema-V2, DeepCircuitX, and ForgeEDA. ORFS is the cleanest open-flow generation path; existing datasets have source/license/reproducibility caveats. Details in [research audit](docs/research-audit.md).
- [x] Narrow provisional pilot away from a memory-only target: start with arithmetic/mux/register constructs; keep complete-RTL ASIC recovery and formal checks as the candidate distinction. This is conditional pending Gate-Breaker and direct-baseline audit.
- [x] Inspect GenEDA primary preprint. It directly generates RTL from ASIC netlists for a nine-design arithmetic task; correctness uses supplied testbenches/simulation and similarity scoring rather than formal equivalence. Treat this as a direct baseline and evaluate whether the generalization/formal-proof extension is distinct. Details in [research audit](docs/research-audit.md).
- [x] Corrected GenEDA artifact audit: its official repository is separate from NetTAG and contains Task 3 benchmark data, testbenches, evaluation code, and model code. We have not cloned or run it; check API/checkpoint requirements before attempting reproduction. Details in [baseline comparison](docs/baseline-comparison.md).
- [x] Write a bounded pilot proposal for a 2×2 Nangate45/Sky130HD and area/delay-oriented ABC matrix, with design-held-out splits, structural metrics, and formal-equivalence outcomes. Candidate designs remain open until the project-local ORFS/source/license audit; no synthesis runs have been performed. See [pilot plan](docs/pilot-plan.md).
- [x] Inspect public TimingPredict and EDA-Schema dataset documentation. TimingPredict lists gate-level/physical files but not source RTL or a clear data license; EDA-Schema documents 7,800+ flow instances but its README does not confirm paired RTL, and the repo license is CC BY-NC-SA 4.0. Neither is adopted as the pilot backbone.
- [x] Assess the trending REA (`morluto/rea`) repository. Its official target list is software/app binaries and runtime behavior; it has no stated support for Verilog or standard-cell netlists. Do not use it as a hardware-decompilation baseline or dependency. Its evidence/limitations-oriented workflow may inform our experiment logs; details in [REA assessment](docs/rea-assessment.md).
- [x] Audit available synthesis/formal tools. The user subsequently authorized read-only execution of the existing Yosys binary from another checkout; all generated files stay in this project.
- [ ] Choose a minimal project-local synthesis/formal setup. Skip full ORFS, physical design, and full PDK downloads for the initial pilot.
- [x] Read-only tool inventory completed: Icarus 12.0 and Verilator 5.020 are system-installed; no eligible Yosys/ABC/EQY/formal-solver setup was found. See [environment audit](docs/environment-audit.md). No software was installed or downloaded.
- [x] Checked official YosysHQ suite metadata: Linux x64 bundle is about 749 MB compressed. Project-local download/extraction was declined; do not retry unless the user requests it.
- [x] Start a small generic-gate synthesis/equivalence pilot using the authorized existing binary.
- [ ] Run the novelty gate: obtain Gate-Breaker primary paper; inspect GenEDA Task 3 evaluator/model inputs and determine whether a fair direct baseline is reproducible.
- [ ] Continue novelty review alongside the prototype. Initial flow shifts should be called mapping/optimization shifts unless an independent frontend is verified.
