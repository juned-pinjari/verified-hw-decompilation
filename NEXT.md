# Next work items

## Current priority: verified lifting

- [x] Add counter-specific interface/state checks and three-way outcomes; find concrete bounded traces for five mutations and reject an extra output. See [pilot](pilot/README.md) and `pilot/results/qualification_summary.json`.
- [x] Map the counter to Nangate45 cells and prove its imported/flattened behavior under the matched-state model. Pin Yosys and Liberty hashes; resolve conflicting library license notices before sharing derived files. The ABC executable and dependencies are not fully pinned.
- [x] Use the existing Yosys binary read-only and record its version/hash. Run a small sequential source-to-generic-netlist equivalence pilot. See [pilot](pilot/README.md).
- [ ] Implement a small algorithmic lifter for a documented set of Yosys gates and flip-flops, with register grouping and then mux/adder recognition. Unsupported constructs must fail explicitly.
- [ ] Check each candidate against its exact input netlist; report proven, failed, unsupported and timeout outcomes separately, with state mapping and reset/initial-state assumptions.
- [ ] Extend to a documented mapping matrix when cell models and libraries are available. Call this a robustness evaluation unless a method is actually trained or tuned with a held-out split.
- [ ] Compare with accessible algorithmic and direct RTL baselines; review novelty in parallel rather than making that review a prerequisite for the first prototype.

## Earlier audit record

- [x] Inspect Memo's paper and artifact for synthesis-flow provenance and correctness evidence. Result: decompilation evaluation is Yosys-oriented; multiple synthesis tools are compared as memory-inference baselines, not as Memo decompilation inputs. Its memory rewrite rules are Lean-proved; this is distinct from an end-to-end proof of every extracted result.
- [ ] Inspect Gate-Breaker's dataset/harness submodules and synthesis scripts; obtain/read the full paper. Its fork says dataset files include netlists, prompts, reference RTL, and testbenches, and describes original-testbench pass rate plus AST/CFG similarity. Synthesis provenance, split hygiene, formal equivalence, and exact reproducibility still need inspection. Do not treat secondary benchmark counts as verified.
- [x] Begin review of ASIC reverse-engineering methods: RELIC-FUN explicitly tests optimized netlists for functional control/data identification; DANA focuses on register/dataflow recovery; DAGNN-RE and RELIC-GNN are learned functional/state-register recognition methods. Full DAGNN-RE protocol and several adjacent papers remain to inspect.
- [x] Preliminary feasibility audit of ORFS, TimingPredict, EDA-Schema-V2, DeepCircuitX, and ForgeEDA. ORFS is the cleanest open-flow generation path; existing datasets have source/license/reproducibility caveats. Details in [research audit](research-audit.md).
- [x] Narrow provisional pilot away from a memory-only target: start with arithmetic/mux/register constructs; keep complete-RTL ASIC recovery and formal checks as the candidate distinction. This is conditional pending Gate-Breaker and direct-baseline audit.
- [x] Inspect GenEDA primary preprint. It directly generates RTL from ASIC netlists for a nine-design arithmetic task; correctness uses supplied testbenches/simulation and similarity scoring rather than formal equivalence. Treat this as a direct baseline and evaluate whether the generalization/formal-proof extension is distinct. Details in [research audit](research-audit.md).
- [x] Corrected GenEDA artifact audit: its official repository is separate from NetTAG and contains Task 3 benchmark data, testbenches, evaluation code, and model code. We have not cloned or run it; check API/checkpoint requirements before attempting reproduction. Details in [baseline comparison](baseline-comparison.md).
- [x] Write a bounded pilot proposal for a 2×2 Nangate45/Sky130HD and area/delay-oriented ABC matrix, with design-held-out splits, structural metrics, and formal-equivalence outcomes. Candidate designs remain open until the project-local ORFS/source/license audit; no synthesis runs have been performed. See [pilot plan](pilot-plan.md).
- [x] Inspect public TimingPredict and EDA-Schema dataset documentation. TimingPredict lists gate-level/physical files but not source RTL or a clear data license; EDA-Schema documents 7,800+ flow instances but its README does not confirm paired RTL, and the repo license is CC BY-NC-SA 4.0. Neither is adopted as the pilot backbone.
- [x] Assess the trending REA (`morluto/rea`) repository. Its official target list is software/app binaries and runtime behavior; it has no stated support for Verilog or standard-cell netlists. Do not use it as a hardware-decompilation baseline or dependency. Its evidence/limitations-oriented workflow may inform our experiment logs; details in [REA assessment](rea-assessment.md).
- [x] Audit available synthesis/formal tools. The user subsequently authorized read-only execution of the existing Yosys binary from another checkout; all generated files stay in this project.
- [ ] Choose a minimal project-local synthesis/formal setup. Skip full ORFS, physical design, and full PDK downloads for the initial pilot.
- [x] Read-only tool inventory completed: Icarus 12.0 and Verilator 5.020 are system-installed; no eligible Yosys/ABC/EQY/formal-solver setup was found. See [environment audit](environment-audit.md). No software was installed or downloaded.
- [x] Checked official YosysHQ suite metadata: Linux x64 bundle is about 749 MB compressed. Project-local download/extraction was declined; do not retry unless the user requests it.
- [x] Start a small generic-gate synthesis/equivalence pilot using the authorized existing binary.
- [ ] Run the novelty gate: obtain Gate-Breaker primary paper; inspect GenEDA Task 3 evaluator/model inputs and determine whether a fair direct baseline is reproducible.
- [ ] Continue novelty review alongside the prototype. Initial flow shifts should be called mapping/optimization shifts unless an independent frontend is verified.
