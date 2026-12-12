# Counter boundaries: progress log

Day-by-day record for the experiment defined in [BOUNDARY.md](BOUNDARY.md) (frozen definition) and [boundary_manifest.py](boundary_manifest.py) (frozen cases). BOUNDARY.md itself is not edited after its freeze; results go here.

## Day 3 (12 December 2026): merge and split queries

**Code:** [boundary_check.py](boundary_check.py) (`boundary-c1`, not yet frozen).
- For a word and a direction, two Yosys SAT queries per slice:
  - **step rule (prove):** the next state is always hold, +-1, or 0;
  - **carry witness (find):** some input makes the counter carry into its top bit.
- Inputs and all other flip-flops are free (arbitrary state). The next state is read from each flip-flop's D input, i.e. with async reset inactive. 60 s per query, 180 s per process; anything without an explicit result is `unknown`.
- Every query is logged. A failed step rule returns a counterexample (word value, inputs, other flip-flops) and the resulting next value.
- The merge is checked once per word, the split at every cut. The merge failure is recorded by kind: structural (async-reset mismatch), step violation, or no carry witness.

**Cross-check against brute force** ([boundary_dev.py](boundary_dev.py), `results_boundary/development.json`). For every slice whose logic cone has at most 20 input/state bits, the step rule and witness were also decided by enumerating every assignment:
- 6 new development designs x 4 configurations, plus 3 exposed v3 netlists;
- **251 of 251 slice checks agree** (SAT vs enumeration);
- 481 queries, 0 unknown, 11 s of solver time in total.

Larger slices (most of `adjacent_flag`, the long timers) are checked by SAT only; the enumeration covers small cones.

**Development verdicts** (identical on all four configurations for every development design):

| Case | Verdict | Merge counterexample (word value -> next) |
|---|---|---|
| `dev_cascade_2_3` | both forms at every cut | - |
| `dev_kick_3_3` (hi also steps when an input is set and lo = 2) | split-only at the source cut, neither elsewhere | 42 -> 51 (+9) |
| `dev_clear_flag` (flag cleared by an input) | split-only at the source cut | 9 -> 1 (flag cleared, counter holds) |
| `dev_down_reload` (reload to 5) | neither (reload is outside class C, as intended) | 8 -> 5 |
| `dev_stuck_top` (stops at 11) | both forms at every cut (stopping is a hold) | - |
| `dev_async` (only the lower register has async reset) | split-only at the source cut; merge rejected structurally | - |
| `neg_rare_shift` (exposed) | split-only at k = 12 (timer + captured bit), neither elsewhere | 0x1fff -> 0x1000 |
| `adjacent_flag` (exposed) | neither at every cut (down counter with non-zero reload) | 0 -> 32767 |
| `rare_compare` (exposed) | both forms at every cut, both words | - |

These match the expectations written before running (Codex's definition review and the development comments). In particular, no `merge-only` verdict appeared, consistent with the projection argument in BOUNDARY.md.

**Not done yet (day 4):** reset-reachable trace search and replay; equivalence proofs of each admissible form against the mapped netlist; then freeze the checker.
