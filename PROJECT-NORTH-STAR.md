# Project north star

**Owner's direction, recorded 24 November 2026**

Find out whether methods that recover readable word-level RTL from synthesized gate-level netlists remain effective when the synthesis mapping or flow changes, and use formal equivalence to determine whether each recovered design is correct.

## Why this matters

Synthesis can transform the same RTL into many structurally different gate networks. A counter written as an increment, reset and enable can become separate single-bit flip-flops and gates. Recovery must identify useful structures, and a method that recognizes one mapping may fail on another. This is a candidate research gap, not an established novelty claim.

The personal aim is a substantial, reproducible flagship project for an AI/EDA career, a credible research paper and potentially a future product. A working tool and trustworthy evidence matter more than extending the literature review indefinitely. Publication, recognition and commercial success are not guaranteed.

## Questions

1. How does recovery quality change across cell libraries and mapping strategies?
2. If a method is trained or tuned on some designs or flows, how well does it work on unseen designs or flows?
3. What fraction of recovered RTL is formally equivalent to its exact input netlist?
4. Which structures are recovered or lost: registers, arithmetic, muxes, memories, FSMs and hierarchy?
5. What are the runtime, memory, timeout costs and failure causes?

## Research and evaluation rules

- Count an output as correct only after formal equivalence to its exact input netlist under stated reset, initial-state, clock, and other relevant assumptions. Prove source-to-netlist equivalence before using a pair as ground truth.
- Report equivalent, inequivalent with a counterexample, and inconclusive outcomes separately. Include unsupported cases, failures, timeouts and denominators.
- Score recovered structures separately from correctness; do not use RTL text similarity as proof of correctness.
- Give recovery methods only the netlist and explicitly permitted cell information. Keep source RTL and reference labels out of inference.
- When training or tuning is performed, split by whole design: variants of the same source cannot appear on both sides. Call tests of a fixed method across mappings a robustness evaluation, rather than implying a trained held-out split.
- Compare baselines on the same netlists and record tool versions, scripts, libraries, constraints, model assumptions and resource budgets. Track licensing before distributing artifacts.

## Experimental direction

Build a small algorithmic lifter as our own runnable artifact. Start with registers, incrementers/adders, muxes, reset and enable, and require every candidate to pass equivalence before counting it as correct. Expand scope only after the verifier and initial recovery work are credible. Study structural, symbolic and learning-based baselines where they are executable.

The initial controlled matrix targets Nangate45 and Sky130HD, each under area-oriented and delay-oriented mapping, with other conditions fixed. First select openly licensed arithmetic, control and small-memory designs, validate library models and source-to-netlist proofs, and confirm the actual area/delay options. Yosys-only mapping changes do not establish cross-tool generalization. Unseen-flow claims require a defined tuning or training protocol.

Intended outputs: a validated paired benchmark, a runnable recovery tool, baseline comparisons, formal outcomes and failure analysis, and scripts/netlists/recovered RTL/logs where rights allow. GenEDA, Gate-Breaker, DAGNN-RE, loop rerolling and register aggregation are important related work; compare evidence before claiming novelty. Formal verification itself is not new.

## Current pilot status

The project has a generic-gate counter and a Nangate45-mapped counter. A counter-specific checker reports three outcomes, checks the port interface and matching state/output bits, and finds bounded counterexamples for five deliberate mutations. The mapped candidate passed under the documented matching-state model. See [pilot/README.md](pilot/README.md).

This is not yet a general verifier, a lifter, a 2×2 experiment, or evidence of recovery across flows. Its bounded trace search cannot prove equivalence when it finds no counterexample. Liberty notices require review before sharing derived files; the ABC executable and dependencies also need reproducibility pins.

## Workspace boundary

All source, changes, experiment outputs and Git history belong in this project folder. The user authorized read-only execution of the existing Yosys binary and read-only use of the local Nangate library in the separate eSim/OpenROAD checkout. Do not modify that checkout or use its circuits as project designs. Ask before installing software or downloading a large tool bundle.
