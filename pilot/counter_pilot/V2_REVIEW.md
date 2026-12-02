# Review of recognizer v2, 30 November 2026

An independent check of Codex's v2 experiment ([V2.md](V2.md)). Nothing in v1 or v2 was modified, refrozen or rerun. New outputs are in `results_v2/review_nearmiss/`, which is Git-ignored with the rest of `results_v2/`.

## Confirmed

- **Code.** `recognize_v2.py` differs from frozen v1 only in how dependencies are computed: structural fan-in instead of sampled flips. The v1 hash (`e9644b75…`) is unchanged.
- **Freeze.** All six hashes in `FREEZE_V2.json` match the current files. File times are consistent with the stated order: development results (22:53:10), then the freeze (22:53:16), then evaluation (22:53:34). As V2.md says, local hashes and times don't independently prove when the freeze happened.
- **Reported outcomes.** `results_v2/evaluation.json` matches every number in V2.md:
  - 8 of 8 ordinary counters accepted;
  - 16 of 16 negatives rejected, with gate-copy fallbacks proven;
  - 24 of 24 source-to-netlist and emitted-RTL proofs passed under both models;
  - 16 of 16 forced templates gave counterexamples.
- **Codex's edits to `reset_proof.py`** (unique trace names, an exit-code check before reporting inequivalent) are improvements.

## Qualifications

1. **The forced controls don't test rare-state differences.** All 16 forced templates have the wrong bit order: `forced_counter()` still orders bits by sampled dependency counts, and in these negatives every bit depends on every bit. So the 9-bit template is fully reversed and the 40-bit one is scrambled. All 16 counterexamples are found within 9 steps, from the ordering error. "16/16 forced controls failed" is true, but it is not evidence that the proofs catch a plausible near-miss.
2. **All negatives were rejected by R5, before the template test.** V2.md already says this.

## Near-miss test (the case Codex proposed)

The plausible wrong recognition for a terminal-hold or early-wrap counter is an ordinary up-counter with the *correct* bit order. I proved `designs/v2_up_wN.v` against each v2 negative netlist (default mapping):

| Netlist | Matched-state proof | Reset-based, 20 steps | Reset-based, deeper |
|---|---|---|---|
| `terminal_hold`, `wrap`, w5 | inconclusive | inconclusive | **inequivalent** (40 steps, < 1 s) |
| `terminal_hold`, `wrap`, w9 | inconclusive | inconclusive | inconclusive (530 steps: 300 s timeout) |
| `terminal_hold`, `wrap`, w24 | inconclusive | inconclusive | not attempted (needs about 2²⁴ steps) |

What this shows:
- **Safety holds.** v2 accepts a recovery only when every proof says equivalent, so none of these near-misses would be accepted.
- **Classification doesn't.** Each pair really is inequivalent, but beyond about 5 bits the checks return *inconclusive*, not *inequivalent*. The divergence is reachable only about 2ʷ steps after reset, and neither proof model can rule it out by induction.
- **Recognition could pass these at large widths.** R6 at widths ≥ 24 tests the template on 4,096 random vectors, which almost never contain the one diverging state. If a near-miss ever passed R5, R6 would very likely accept it, and only the proof would stop it, as *inconclusive*.

Separately, a tool pitfall. Yosys `sat -tempinduct-baseonly` combined with `-set-init-zero` and `-set-at 1 in_reset 1` reported "proved base case for 40 steps: SUCCESS" on `terminal_hold_w5` vs `up_w5`, even though the two diverge at step 33. Plain `sat -seq 40` and the mode `reset_proof.py` uses (`-tempinduct -seq 1 -set-at 1 in_reset 1`) both find the divergence. The existing reset-based results are therefore unaffected, but that flag combination should not be used.

## Suggested next steps

- Fix `forced_counter()` so forced controls use the correct bit order, then rerun them as true near-miss controls. That would be a control change, not a recognizer change.
- Add near-miss negatives that pass R5 (so R6 and the proofs are exercised), and report *inconclusive* separately from *rejected*.
- Proving these pairs *inequivalent* at large widths needs either deep reachability (for example ABC `pdr` on the miter) or a statement that the checks only bound the reset depth. Without that, large-width near-misses can only be reported as "not proven equivalent".
