# Memo artifact audit

**Date:** 20 October 2026  
**Question:** Does Memo evaluate decompilation across multiple synthesis flows, and what exactly is formally proved?

## Finding

**The published decompilation evaluation uses Yosys-generated inputs.** The paper explicitly says the reduced equality-saturation implementation assumes netlists synthesized from Yosys; the initial e-graph is Yosys JSON, with equality information carried through Yosys net IDs. In the microbenchmark evaluation it states that the netlists are synthesized with Yosys using standard scripts including ABC.

The paper does compare its memory recovery results with Yosys and a proprietary synthesis toolchain, but it explains that these are **memory-inference baselines operating on the original HDL**. That is not a cross-tool evaluation of Memo's decompiler inputs. Thus, based on the paper and scripts inspected, multiple decompilation synthesis flows are not evaluated.

Memo does explicitly address optimizations that obscure memory structures: it uses equality saturation and inverse transformations to recover memory structure when a straightforward rewrite sequence is insufficient. So the candidate must not be phrased as “existing decompilers do not handle synthesis optimizations.” The possible distinction is **systematic generalization across synthesis frontends/flow outputs and technology mappings**, beyond robustness heuristics within a Yosys-oriented input representation.

## Correctness evidence

The paper defines behavioral equivalence for fungible memories and mechanically verifies the memory algebra rewrite rules in Lean 4. This is meaningful formal evidence for those rules. The automatic decompilation path also uses rewrites and heuristics to identify a memory, but the sources reviewed do not show a separate end-to-end sequential-equivalence proof for every extracted memory or for the recovered circuit as a whole. Do not say Memo has no formal reasoning; state the exact boundary between proven rules and automatically inferred matches.

## Artifact evidence

- The artifact repository is [pllab/elephant](https://github.com/pllab/elephant). GitHub now marks it archived and says it moved to Codeberg; the Codeberg page did not load in this inspection.
- The artifact separates the compiler and the memory decompiler. Its `test-decompiler.sh` invokes `decompiler/baseline/run-tests.py`.
- The experimental `export_to_blif.sh` calls Yosys to read SystemVerilog, run `proc; opt; memory; opt; fsm; opt; techmap; opt; dffunmap; flatten; opt; ...`, and emit BLIF plus RTLIL/statistics.
- The artifact's visible experiment script emits BLIF using a fixed Yosys command sequence; the paper separately describes its reduced-eqsat equality representation as based on Yosys JSON net IDs. Treat the accepted artifact input format and internal representation as two related, but not identical, details.
- The paper's Yosys/ABC statement shows a real synthesis-flow assumption in its reported evaluation. The published table's proprietary inference baseline must not be counted as another decompiler flow.

## What this means for our project

The high-level candidate remains viable, but it is no longer a generic decompilation pitch. A more defensible working question is:

> How do synthesis frontend, optimization recipe, and technology mapping affect recovery of selected word-level structures and formal-equivalence outcomes, and can a decompiler make those results portable across held-out flows?

Memo is a direct baseline for memory structures, not for every possible word-level abstraction. A feasible initial study should either (a) focus narrowly on memory recovery and compare/extend Memo, or (b) choose constructs where another reproducible baseline exists. The novelty gate is still open until other decompilers and full Gate-Breaker are reviewed.

## Sources inspected

- [Full PLDI 2026 paper](https://hardekbc.github.io/files/sisco26fungible.pdf): Section 3.2 proves the fungible-memory rewrite rules in Lean 4; Sections 5.5–6.2 discuss optimization-obscured structures, Yosys assumptions, JSON input, and implementation; Sections 7.1.2–7.2 describe evaluation.
- [Artifact repository](https://github.com/pllab/elephant): README, decompiler/eval tree, memory-decomp-experiments/eval scripts.
- [Yosys BLIF export script](https://github.com/pllab/elephant/blob/main/memory-decomp-experiments/eval/export_to_blif.sh).
- [Artifact decompiler test script](https://github.com/pllab/elephant/blob/main/test-decompiler.sh).
