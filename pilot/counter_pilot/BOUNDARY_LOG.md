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

## Day 4 (12 December 2026): traces, replay, proofs; checker frozen

**Code:** [boundary_trace.py](boundary_trace.py) and [run_boundary.py](run_boundary.py), frozen with boundary_check.py in `FREEZE_BOUNDARY_CHECKER.json`. The freeze also covers the definition, the manifest, counter-v3 and the shared proof code; the driver refuses to run if any of them changed.

- **Reset-reachable trace:** Yosys `sat -seq` on a sequential model of the mapped netlist with a monitor for the word's step rule. Reset protocol from the manifest (reset active and other inputs 0 for one step), then free inputs for 40 edges. Steps with one of the word's async resets active are not counted. The solver returns *a* violating trace, not necessarily the shortest.
- **Replay:** the trace is re-run with this project's own bit-level evaluator (not the SAT solver), three times: with the solver's initial values, and with flip-flops the reset does not set at all 0 and all 1. The first violating edge is reported for each.
- **Proofs of forms:** each admissible form is emitted as class-C RTL (`if (count) q <= q +/- 1; else if (next == 0) q <= 0;` otherwise hold), not as v2's general count-or-load form, so the proof fails if the step rule is false. Accepted only with verdict `equivalent` from the three existing proofs.

**Development run** ([boundary_dev4.py](boundary_dev4.py), `results_boundary/development_day4.json`; 6 development designs x 4 configurations + 3 exposed netlists, 1.8 minutes):
- every admissible form (merges and splits) proven equivalent;
- **negative control: all 14 non-admissible merges (excluding the structural rejections), emitted as class-C RTL, were proven inequivalent**, so the proofs do test the claim (corrected from 13 after Codex's review; the JSON always had 14);
- every step violation got a reset trace and a replay, except `neg_rare_shift`: its violation needs two wraps of a 12-bit timer (over 4,000 cycles), so it is "none within bound" and its reachability is unresolved, as the rules require;
- all replays agree across the three initial-value variants (no dependence on unreset flip-flops).

A driver smoke test on a development design also confirmed that a missing register gives "bit map incomplete" rather than a guess.

**Next (day 5):** run `run_boundary.py --qualify` on the two qualification designs and apply the continue-or-stop criterion.

## Day 5 (12 December 2026): continue-or-stop check — CONTINUE

Frozen checker, `run_boundary.py --qualify`, the two qualification designs x 4 configurations, 1.5 minutes (`results_boundary/qualification.json`).

Pre-registered rule: continue only if, within budget, a fresh cascade proves both forms, and a fresh near-miss that frozen v3 merges gets a proven split and a replayable trace violating the merge.

| Design | Frozen v3 | Merge | Split | Evidence |
|---|---|---|---|---|
| `bnd_cascade` | one 10-bit word, all 4 configs | admissible, proven equivalent | admissible at all 9 cuts, all proven equivalent | 38 queries per config, 0 unknown |
| `bnd_kick` | one 8-bit word (merged), all 4 configs | **refuted**: step violation | **split-only at k = 4**, proven equivalent; neither at the other cuts | reset trace 0x00 -> 0x11 on edge 1 (edge 2 on Sky130 amap, where the solver kept reset on one more step), replayed with identical results for all three initial-value variants; 23 queries per config, 0 unknown |

All parts of the rule hold on all four configurations, so the experiment **continues**. Both outcomes match the recorded prediction (kick: "split-only with a reset trace of at most 2 cycles"). These two designs are excluded from the final scores, as pre-registered.

Caveat: both qualification designs were written by us and are small; passing here shows the pipeline works as designed, not that it generalizes. The held-out designs and the two untouched real modules test that.

## 13 December 2026: review findings fixed, checker re-frozen

Before the held-out run, Codex reviewed the frozen checker ([review](../../docs/direction-2026-12/codex-checker-review.md)) and found two blocking bugs and several gaps. **The held-out cases had not been run**, so fixing and re-freezing does not touch any held-out result. The first freeze is kept as `FREEZE_BOUNDARY_CHECKER_v1.json` and the first qualification run as `results_boundary/qualification_v1.json`.

| Finding | Fix | By |
|---|---|---|
| 1 (blocking): async resets were not applied in the trace model, so the search could start from a stale state after reset and report impossible traces | Async reset forces the flip-flop value in both the SAT trace model and the replay; reset feedback loops rejected | Codex (reviewed by Claude) |
| 2 (blocking): a trace was reported as found even if the replay did not reproduce it | A trace counts only if it is complete, its first step follows the reset protocol, and the replay reproduces it from the solver's initial values; replay also runs from 8 random mixed initial states | Claude |
| 3: reset duration ambiguous | No protocol change. Reset is applied on the first step only; from the second step on, the reset input is free like every other input and may stay asserted or be re-asserted (steps with the word's own async reset active are never counted) | documented |
| 4: arbitrary-state queries did not exclude async-reset steps | Step-rule and witness queries ignore steps with the word's async reset active (brute-force reference updated to match) | Claude |
| 5: timeouts could end in a rejection; evidence kind not reported | Strict rule: any unknown query makes the word's membership unknown and the cut `unresolved`. Every cut records its evidence kind and unknown parts | Claude |
| 6: counterexamples were not re-checked; bit maps could silently drop bits | Every counterexample and witness is re-evaluated; anything that does not re-check becomes unknown. Bit maps read raw register bits and reject constants, non-flip-flop and repeated bits | Claude |
| 7: freeze did not cover real sources and tools | The driver refuses to run unless the ORFS sources, cell models, Liberty files, Yosys, flip-flop models and ABC match the manifest freeze | Claude |
| 8: log said 13 negative controls | Corrected to 14 | Claude |

**Evidence the old code was wrong:** on Codex's async-reset prescaler design the pre-fix trace search reported a violation in all four configurations where none is reachable; in two of them the pre-fix replay (with the same flaw) "confirmed" it.

**Codex re-reviewed the fixes** twice; its last check found no remaining blocker.

**Re-run on the final code** (code hashes checked before and after):
- SAT vs brute force: 251/251 agree, 0 unknown.
- Full pipeline on development cases: 67/67 admissible forms proven equivalent; 14/14 negative controls proven inequivalent; 13 traces complete and replayed, 1 none within bound; no initial-value dependence (including 8 random mixed starts).
- Codex's async-reset tests: 12/12.

**Checker re-frozen** (`FREEZE_BOUNDARY_CHECKER.json`, rules `boundary-c2`). **Qualification re-run** on the re-frozen checker (1.4 minutes): same outcome as before. `bnd_cascade` is admissible in both forms at every cut, all proven. The `bnd_kick` merge made by frozen v3 is refuted by a complete, replayed reset trace (0x00 -> 0x11 on edge 1, edge 2 on Sky130 amap) with no initial-value dependence. Its split is proven, and there are 0 unknown queries. The continue decision stands.

## 13–14 December 2026: held-out evaluation (frozen, run once)

Run with the re-frozen checker (`boundary-c2`), no flags, once. It took **17.4 hours** (started 13 Dec, finished 03:01 on 14 Dec). The outer 2-hour wall-clock limit Claude had put on the shell command was removed while the run was in progress so that it would not be cut short. The run itself was not touched: same process, code, settings and freeze. Results: `results_boundary/evaluation.json`. 5 held-out generated designs and 2 untouched real modules, each on 4 configurations (28 rows).

**Totals:** 544 lifted forms proven, all equivalent, none inequivalent. 3,517 boundary queries, 1 unresolved. Every source proof equivalent. Every reset trace found was complete, reproduced by the replay, and independent of initial values (8 random mixed starts).

| Design | Frozen v3 words | Checker verdict | Predicted |
|---|---|---|---|
| `bnd_wide` (9-bit) | one 9-bit word | merge-and-split at all 8 cuts, all proven | both forms ✓ |
| `bnd_down_cascade` (4+4, down) | **merged** into one 8-bit word | merge-and-split at all 7 cuts, all proven | both forms ✓ |
| `bnd_toggle_flag` (5-bit + flag that toggles on wrap) | **merged** into one 6-bit word | merge-and-split at all 5 cuts, all proven (the toggle flag really is the counter's next bit) | both forms ✓ |
| `bnd_sticky` (4-bit + sticky overflow flag) | **merged** into one 5-bit word | **merge refuted** by a replayed reset trace (edge 35–40 after reset, inside the 40-edge bound); split at the counter/flag boundary proven; other cuts neither | split-only, trace ≤ 40 ✓ (whether v3 merges was not predicted: it does) |
| `bnd_indep` (two unrelated 4-bit counters) | kept separate | both words admissible; the manifest's merged chain refuted by a replayed trace (edge 1–6); split proven | split-only, not merged by v3 ✓ |
| TIMER32 (real) | `TMR` 32-bit and `clkdiv` 32-bit, kept separate | each word merge-and-split at all 31 cuts, proven; `clkdiv`+`TMR` and `TMR`+`TMROV` chains split-only at bit 32 with replayed traces | ✓ |
| spi_master (real) | `clk_count` 8-bit and `shift_count` 5-bit, kept separate | each word merge-and-split at all cuts, proven; `clk_count`+`shift_count` merge refuted by a replayed trace, no admissible split | neither ✓ |

**Against the pre-registered prediction:** every design-level verdict matched. Two sub-claims missed:
- "No unresolved queries": **1 unresolved** (TIMER32, Nangate45 default, `TMR`+`TMROV` chain, cut 1, upper slice). The solver returned a step-rule counterexample that did not re-check when the netlist was re-evaluated, so under the strict rule it was recorded as unknown, not as evidence. Not yet investigated (left as recorded; the code is frozen).
- "Verdicts identical on all four configurations": that one cut is unresolved on one configuration and `neither` on the other three. All other verdicts repeat exactly. Trace lengths differ across configurations, which the prediction allowed.

**Against the substantive criterion** ([DECISION](../../docs/direction-2026-12/DECISION.md)):
1. Both forms proven on a held-out cascade: **met** (`bnd_down_cascade`, also `bnd_wide` and `bnd_toggle_flag`).
2. A replayed trace rejecting a merge that frozen v3 actually makes on a held-out design: **met** (`bnd_sticky`, all 4 configurations).
3. At least one of these on an untouched real module: **not met, as predicted.** On TIMER32 and spi_master frozen v3 made no wrong merge, and the internal cuts of their counters are proven both ways but are not cascades. The real-module chains were refuted with replayed traces, but those merges come from the manifest, not from v3, so they do not count.

So by the rule we wrote in advance, this is a **pilot result**, not the full substantive result. It is reported as such.

**Cost of the frozen v3 recognizer:** on TIMER32 it issued 124,611 solver queries per configuration (about 4 hours each, one query at a time), against about 5 per design in the earlier v3 evaluation. Its random-sample screen almost never settles a candidate on this design, so nearly every candidate goes to the solver. The boundary checker itself is cheap (3,517 queries in total). This is a scalability limit of the current recognizer, not of the checker.

## 14 December 2026: the one unresolved cut, diagnosed

**Cause: a parsing bug in `boundary_check.parse_model`.** Yosys prints each signal of a solver model with a decimal column. For a 32-bit value whose top bit is 1, that column is negative (`-1073741825` for `0xbfffffff`). The pattern `SHOW` only accepts digits or dashes there. So the line for `q` did not match, parsing stopped, and `q` and every flip-flop value after it were lost. With `q` missing, `decode` could not re-check the model, and the strict rule correctly recorded the query as unknown. The model in the log was a real counterexample all along.

**Re-check (scratch copy with the pattern fixed, frozen code not changed):** the saved model decodes to q = `0xbfffffff`, n = `0x40000000`. That is neither q, q+1 nor 0, so it re-checks as a valid step-rule violation. With it, the cut would be `neither`, the same as on the other three configurations.

**Effect on the reported results:**
- The bug can only **lose** a model, never create one. Parsing stops at the first line that does not match. Only multi-bit values can be negative, and they come before the flip-flop values, so a model is either read in full or ends up without `q` and becomes unknown. Every model that was counted as evidence had already passed an independent re-check against the netlist.
- Across all saved boundary queries (development, qualification and held-out), this is the **only** solver model with a negative decimal column. No accepted verdict, proof or trace is affected.
- The reset-trace parser (`boundary_trace.ROW`) accepts negative values, so traces are not affected.
- `analyze_counters.py`, an older diagnostic script that is not used by this pipeline, has the same narrow pattern. There it would skip such a line instead of stopping.

The frozen held-out result stays as recorded (1 unresolved cut). The fix, accepting an optional minus sign, goes into the next frozen version, before any second round.
