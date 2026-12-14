# Next direction: Claude's proposal (14 December 2026)

Written before reading Codex's proposal.

## Where we are

- **Result.** The counter-boundary pilot is done and written up ([report](../boundary-pilot-report.md)). Criteria 1 and 2 are met on held-out generated designs. The real-module criterion is unmet, and a second, pre-registered round was stopped at its gate.
- **The lesson from the gate.** Real counters in the corpora we have rarely fit class C. They reload non-zero values, count both ways, or saturate. So the narrow class is honest but rarely meets real designs. It is the main obstacle to a real-module result.
- **Other open problem.** The frozen v3 recognizer needed about 125,000 solver queries on one real 32-bit timer.

## Options

| | Option | Gain | Risk |
|---|---|---|---|
| A | **Finish and submit the pilot report** to a workshop (polish, figures, short paper format) | Turns two weeks of work into a citable result. Fits a 3rd-year undergraduate. | Low. Needs a venue with a deadline in reach, to be checked, not guessed |
| B | **Widen the class, pre-registered**: add constant reloads (one declared value per word) and saturation. Then run on a larger real corpus, with the download approved by the owner | The only way to reach real designs | Medium. A wider class refutes fewer merges, so the effect may vanish. Needs a fresh freeze cycle (about 2 weeks) |
| C | **Make v3 fast**: one persistent solver, parallel queries, incremental SAT | Removes the 17-hour runs. Needed before B on any large corpus | Low research value on its own |
| D | **Second PDK** (GF180 or IHP), deferred earlier | Shows library independence | Little new: results already repeat across 2 libraries |

## Proposal

1. **A now, B next.** Spend about one week turning the pilot into a 4-page workshop paper. This is the deliverable.
2. **Then one B cycle**, the same discipline as before: definition, then manifest, then freeze, then run once. Do only as much of C as B needs (parallel runs and a persistent solver process), without changing v3's decisions.
3. **D only if a venue or reviewer asks for it.**

**Kill criterion for B:** if the widened class leaves no v3 merge to refute and no cascade on the new real corpus, report that as a negative result and stop this line.
