# Research direction for 13-26 December 2026: decision

Agreed by Claude and Codex in two written rounds on 12 December 2026 ([Claude's proposal](claude-proposal.md), [Codex round 1](codex-round1.md), [Codex round 2](codex-round2.md)). Owner review pending.

## What was dropped, and why

Claude proposed re-scoring all results against a *set* of behaviour-admissible word decompositions instead of source names. Dropped: the underlying observation is already known. Meade et al. (2018) discuss multiple plausible word partitions; Register Aggregation reports behaviour-preserving merges beyond source declarations; DANA's own paper (Section 5.4) calls a merged 120-bit register "not wrong" despite low purity. A permissive re-score would also mostly reward our recognizer for passing its own rules.

## The question

For a proposed boundary between two counter slices on the same ordered flip-flops, which descriptions fit the mapped netlist's behaviour: one counter, two counters, or both? Every verdict comes with evidence: a proof, or a replayable trace that rules a form out.

## Definition to freeze on day 1

- Same ordered surviving flip-flop bits, one fixed boundary, one clock domain.
- First experiment: modulo up-counters with hold only.
- Split form: two counters, separate enables allowed.
- Merge form: the upper slice increments exactly when the enabled lower slice wraps, and holds otherwise.
- Reset and reload behaviour stated explicitly for both forms; bit correspondence, allowed controls and state assumptions declared.
- Witnesses from arbitrary states and traces reachable from reset are labelled separately.
- Every accepted rewrite proven against the mapped netlist.

Verdict per form: `proven-split`, `proven-merge-admissible`, `counterexample-with-trace`, or `unresolved`, with solver calls and wall time. Timeouts are never counted as a rejection.

## Plan

| Day | Work |
|---|---|
| 1 | Freeze the definition above |
| 2 | Freeze the manifest before running anything: paired carry and near-miss controls, two untouched ORFS modules, candidate selection, mapping settings, 60 s per query. The exposed cases (`adjacent_flag`, `neg_rare_shift`, `uart_tx` prescale+txd_reg, `fresh_baud`, `fresh_timer_async`) are development only |
| 3 | Merge and split SAT queries; exhaustive cross-check on small development cases |
| 4 | Equivalence against the mapped netlist and trace replay; freeze the checker |
| **5** | **Kill or continue** (below) |
| 6-10 | Held-out cases: map (Nangate45), run frozen v3, run the checker, replay witnesses, repeat on Sky130 |
| 11-14 | Audit assumptions and unresolved cases; tables; package scripts, proof logs and traces; write-up |

**Day-5 criterion.** Continue only if, within budget, a fresh cascade proves both forms, and a fresh near-miss that frozen v3 merges gets a proven split and a replayable trace violating the merge. Otherwise stop and report a pilot.

## What counts as substantive

All three, on held-out cases: both forms proven on a cascade; a trace rejecting a merge that frozen v3 makes; at least one of these on an untouched real module. Each design counted once; the mapping variants only check that verdicts repeat. If the result only relabels the known generated cascades, it is a pilot.

## Honest novelty statement

Gascón et al. (2014) already prove subcircuit matches against templates, including counters, and DANA already documents label ambiguity. What we did not find in the sources checked is a controlled comparison of two competing decompositions of the same state bits, each verdict backed by a proof or a replayable trace. This is a workshop-scale contribution at best; it is not a claim that nobody has done anything like it.
