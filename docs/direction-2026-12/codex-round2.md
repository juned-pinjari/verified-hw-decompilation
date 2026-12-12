No. For two weeks with Yosys, SAT, and the existing ORFS flow, I’d keep the boundary checker. The strongest addition is to require a replayable trace for a fresh merge that frozen v3 actually accepts. That tests whether the checker changes a recovery decision on unseen data.

## Final agreed plan

**Question.** For a proposed boundary between two counter slices, which descriptions fit the mapped behavior: one counter, two counters, or both?

**Freeze on Day 1.** Compare the same ordered surviving flip-flop bits at one fixed boundary, in one clock domain. Restrict the first experiment to modulo up-counters with hold. The split permits separate enables. The merge requires the upper slice to increment exactly when an enabled lower slice wraps, and to hold otherwise. Specify reset and reload behavior explicitly for both forms. Declare bit correspondence, allowed controls, and state assumptions. Label arbitrary-state witnesses and reset-reachable traces separately. Prove each accepted rewrite against the mapped netlist.

**Milestones**

- **Day 2** — Freeze a manifest of fresh qualification and held-out cases before running them. Pin paired carry and near-miss controls, two untouched ORFS modules, candidate selection, mapping settings, and a 60-second per-query limit. Put all five exposed cases in development only.
- **Day 3** — Implement merged and split SAT queries. Exhaustively cross-check small development cases.
- **Day 4** — Add mapped equivalence and trace replay. Freeze the checker before qualification.
- **Day 5** — Continue only if a fresh cascade proves both forms and a fresh near-miss that frozen v3 merges yields a proven split and a replayable merge violation, all within budget. Otherwise end the evaluation and report a pilot.
- **Days 6–10** — Day 6 maps held-out cases in Nangate45. Day 7 runs v3. Day 8 runs the checker. Day 9 replays witnesses. Day 10 repeats on Sky130.
- **Days 11–14** — Day 11 audits assumptions and unresolved cases. Day 12 tabulates results. Day 13 packages scripts, proof logs, and traces. Day 14 writes the report.

**Reporting and substantive result.** Record each candidate form as `proven-split`, `proven-merge-admissible`, `counterexample-with-trace`, or `unresolved`, with solver calls and wall time. Count each design once. A substantive result requires both forms proven on a held-out cascade, a trace rejecting a held-out v3 merge, and at least one of those outcomes on an untouched real module.

**Novelty.** Gascón et al. already prove subcircuit matches to reference templates, and DANA §5.4 already documents ambiguity in source-name labels. The workshop-scale contribution is a controlled comparison of two decompositions of the same state bits, with replayable evidence for each verdict. [Gascón et al.](https://dddejan.github.io/papers/gascon-fmcad2014.pdf) · [DANA §5.4](https://iacr.steepath.eu/2020/751-DANAUniversalDataflowAnalysisforGateLevelNetlistReverseEngineering.pdf#page=16)

