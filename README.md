# Trustworthy Hardware Decompilation Under Synthesis-Flow Changes

**Project status:** Counter verification pilot; algorithmic lifter next  
**Started:** 20 October 2026  
**Working directory:** this folder  
**Provisional research question:**

> Do current netlist-to-RTL generators generalize beyond small arithmetic examples when ASIC synthesis mappings change, and how often are their outputs formally equivalent to the input netlist?

## Project boundary

Keep temporary research references and working notes in `local-reference/`, which is ignored by Git. Version project documentation and reproducibility evidence deliberately; review third-party redistribution terms before publishing artifacts.

All project files, checkouts, scripts, generated data, and logs belong under this project directory. The existing Yosys executable and Nangate library in the separate eSim/OpenROAD checkout are authorized for read-only use. Do not modify that checkout or take project circuits from it.

The owner's current research direction, evaluation rules, workspace boundary, and pilot status are recorded in [PROJECT-NORTH-STAR.md](PROJECT-NORTH-STAR.md).

The topic is **gate-level hardware decompilation**: lifting structural netlists into readable, higher-level RTL. The focus is generalization under synthesis-flow changes, with formal equivalence as a correctness requirement.

## Why this question

Hardware decompilation already includes work on loop recovery, sequential register/memory aggregation, and recent learning-based netlist-to-RTL approaches. Therefore, “convert a netlist to RTL” alone is not the research claim. The candidate gap is whether existing recovery methods remain reliable when synthesis choices change, and whether recovered word-level structure can be validated formally on circuits and flows not used during method development.

This gap is plausible, not established. GenEDA already generates RTL from ASIC gate-level netlists, and Gate-Breaker is another direct LLM netlist-to-RTL system. The proposed distinction is broader design coverage, held-out synthesis mappings, and formal equivalence, subject to a full comparison with both systems. See [research-audit.md](research-audit.md) and [literature-review.md](literature-review.md). Do not claim this gap is novel until those comparisons are complete.

## Intended contribution, pending evidence

A reproducible evaluation of **flow-shift robustness** for hardware decompilation, paired with a recovery method or adaptation that improves performance on unseen synthesis flows while preserving formal equivalence.

Potential outputs, in order of importance:

1. A precise definition and controlled benchmark for synthesis mapping/optimization shifts, using a minimal synthesis/formal setup first; independent-front-end shifts are a later question.
2. A rigorous comparison of structural, symbolic, and learning-based recovery methods.
3. A method that recovers useful word-level constructs across held-out flows.
4. Formal-equivalence results and failure analysis, not just compilable RTL.
5. Open scripts, configurations, netlists, recovered RTL, and logs where licensing permits.

Do not claim novelty, superiority, or publication readiness until the related-work and pilot gates are passed.

## Research questions

- **RQ1 — Shift sensitivity:** How much does recovery quality change across synthesis tools, scripts/settings, optimization levels, and standard-cell libraries?
- **RQ2 — Held-out generalization:** Does a method tuned on some designs and flows recover word-level structure on unseen designs and unseen flows?
- **RQ3 — Correctness:** What fraction of recovered RTL is formally equivalent to the source RTL or reference netlist under clearly specified assumptions?
- **RQ4 — Usefulness:** Which high-level structures are recovered (registers, memories, arithmetic, muxes, FSMs, hierarchy), and how much are they simplified or lost?
- **RQ5 — Cost and failure modes:** What are runtime, memory cost, timeout rate, and dominant failure causes as design size and flow shift increase?

## Experimental principles

- Split by **design**, and separately hold out synthesis flows/settings. Never place variants of one source design in both train and test splits.
- Preserve the source RTL and constraints as ground truth for evaluation; do not expose them to the recovery method at inference time.
- Generate multiple netlists per source using controlled flow changes. Record exact tool versions, commands, scripts, libraries, constraints, and seeds.
- Evaluate both structure and semantics. Structural similarity alone can penalize equivalent but differently organized RTL; equivalence alone can accept unreadable gate-level output. Report both.
- Formal equivalence is a gate for a candidate to count as a correct recovery. State treatment of reset, initialization, undefined values, black boxes, memories, and environmental assumptions.
- Include strong baselines and ablations. Compare each method on identical netlists and resource budgets.
- Keep failed runs and report denominators, timeouts, and unsupported cases. Do not silently filter hard designs.
- Use licensed, redistributable benchmarks and synthesis tools, or clearly separate public and restricted artifacts.

## Initial benchmark strategy

Begin with a small, reproducible pilot rather than immediately adopting a large dataset:

- Select a compact set of open RTL designs spanning combinational logic, counters/FSMs, arithmetic, and memories.
- Synthesize each source under at least two meaningfully different flow configurations.
- Verify the generated netlists are equivalent to the source before decompilation; otherwise the example cannot serve as a clean ground-truth pair.
- Run one existing non-learning recovery baseline and one learning-based or LLM baseline if artifacts are available and executable.
- Run formal equivalence on every recovered candidate.

The TimingPredict dataset may be investigated as a supplementary source, but its suitability is unconfirmed: establish source availability, licenses, design overlap, flow provenance, and whether its netlists cover the structures needed for decompilation before adopting it.

## Metrics to define before the full run

### Semantic correctness

- Formal-equivalence pass rate and proof completion rate.
- Separate equivalent, inequivalent, and inconclusive/timeout outcomes.

### Structural recovery

- Register and memory width/count recovery.
- Arithmetic/mux/FSM recognition precision and recall where ground truth is meaningful.
- Word-level operator coverage and hierarchy recovery.
- A blinded human readability assessment only if a reproducible rubric and sufficient reviewers are available.

### Robustness and cost

- Performance delta from in-distribution to held-out flow conditions.
- Per-design and aggregate metrics, with confidence intervals where sample size supports them.
- Runtime, peak memory, timeout rate, and scaling with netlist size.

## First milestones

### Milestone 0 — Literature and artifact audit

Create a paper matrix covering hardware decompilation, word-level netlist recovery, formal equivalence for recovered RTL, learning/LLM approaches, and robustness/generalization evaluations. Read the closest papers in full. Inspect released code and benchmark artifacts where available. Identify whether flow-shift generalization is already evaluated. This audit is underway; GenEDA and DAGNN-RE materially narrow the initial claim, while Gate-Breaker’s public repository and primary paper still need inspection.

Continue this audit alongside prototype work and update the gap statement as evidence arrives.

### Milestone 1 — Pilot reproduction

Choose a small open benchmark, reproduce at least one existing approach, generate netlists under controlled flow shifts, and run formal equivalence on recovered RTL. Publish a short experiment log with every failure included.

**Exit condition:** a result showing either a measurable generalization failure/opportunity or evidence that the proposed gap is already addressed.

### Milestone 2 — Method and full evaluation

Build the small algorithmic lifter alongside the audit, then lock splits and metrics before the full evaluation and package artifacts for independent reproduction.

### Milestone 3 — Paper and recognition

Choose a venue based on the demonstrated contribution and its scope. Draft only after the evidence and artifact package are stable. Publication or recognition cannot be guaranteed by the plan.

## Novelty gate: questions the literature review must answer

1. Which existing methods already decompile loops, registers/memories, arithmetic, and FSMs?
2. Do any papers evaluate across distinct synthesis tools, scripts, optimization settings, or technology libraries?
3. Do existing evaluations use design-level and flow-level held-out splits?
4. Is recovered RTL formally checked against the source or netlist, and under what semantics?
5. Are there public datasets with paired source RTL, netlists from multiple flow configurations, constraints, and formal ground truth?
6. What is the strongest reproducible baseline, and can it actually be run on the proposed benchmark?
7. What artifact licenses and tool dependencies constrain release?

## Initial related-work anchors

These are starting points, not a complete review:

- [Loop Rerolling for Hardware Decompilation (PLDI 2023)](https://pldi23.sigplan.org/details/pldi-2023-pldi/18/Loop-Rerolling-for-Hardware-Decompilation)
- [Register Aggregation for Hardware Decompilation (2024)](https://arxiv.org/abs/2409.03119)
- [Fungible Memories for Automated Technology Mapping and Retargeting (PLDI 2026)](https://pldi26.sigplan.org/details/pldi-2026-papers/51/Fungible-Memories-for-Automated-Technology-Mapping-and-Retargeting)
- [Gate-Breaker: An LLM-Powered Netlist-to-RTL Reverse Engineering Tool (2025)](https://doi.org/10.1109/IPCCC66453.2025.11304682)

## Project log

- **2026-10-20:** Created this research project around trustworthy gate-level hardware decompilation under synthesis-flow changes. Novelty remains unverified; the literature and artifact audit is underway.
