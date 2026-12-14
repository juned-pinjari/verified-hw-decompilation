# Day-5 gate for the second real-module round (14 December 2026)

Agreed by Claude and Codex. Codex's full proposal: [codex-gate.md](codex-gate.md). The plan it belongs to: [NEXT-STEP.md](NEXT-STEP.md).

## Gate condition 1: evidence integrity

**Passed.** The one unresolved cut was caused by a parsing bug that can only lose a model, never create one. The saved model is a genuine counterexample, and no accepted verdict, proof or trace is affected. Details: [BOUNDARY_LOG.md](../../pilot/counter_pilot/BOUNDARY_LOG.md). The parser fix is frozen before round two.

## Corpus, fixed before screening

The ORFS checkout at commit `3a964e13` (local, no download), restricted to the independent bundles that are Verilog only:
- `ORFS/flow/designs/src/aes`
- `ORFS/flow/designs/src/dynamic_node`
- `ORFS/flow/designs/src/riscv32i`

That is 32 `.v` files and 8,738 lines.

**Excluded:**
- **Already used or inspected:** `ethmac`, `jpeg`, `uart`, `uart-no-param`, `fifo`, `spi`, `gcd`, all of `chameleon` and `chameleon_hier`.
- **SystemVerilog, generated code, or large single-file bundles:** too large for the budget below.

We chose these bundles from directory names, file types and line counts only. No module body was read for counters.

## Eligibility rule, applied by a script

**Unit.** Every declared module is processed once at its default parameters, as its own top: `read_verilog; hierarchy -check -top M; flatten; proc`.

**A module is skipped,** with the reason logged, if any of these holds:
- it fails to parse or elaborate, or contains black boxes;
- it has memories (`$mem*` after `proc`) or latches;
- it has anything other than one clock, driven by a primary input, on one edge.

**Eligible pair (L, U):**
- **L** is a register of at least 2 bits. Some branch assigns it `L+1` or `L-1`, truncated to its width: an `$add` or `$sub` of all L bits and the constant 1, whose low |L| bits reach L's D input through multiplexers.
- **U** is a different register or flag. Its next-state logic uses a **terminal predicate** of L: an equality of L to a constant (including reductions to all-zeros or all-ones), or the carry or borrow bit of a widened `L±1`.
- **SAT witness:** changing only that predicate, with all inputs and all other flip-flops fixed, changes U's next value.
- **Tag:** a pair is tagged *cascade* if U also has its own `±1` update. The tag is informational only.

**Counting:**
- Each pair is counted in the lowest module that contains both registers.
- Duplicate elaborations are collapsed after removing source locations.
- A module is eligible if it has at least one pair, and each eligible module counts once.

## Budget, fixed before v3 is run

- **Configurations:** Nangate45 default is primary; Sky130 HD default is the replication.
- **Per configuration:** each module/configuration gets at most 2 single-worker machine-hours, end to end. Anything that runs out is counted as `unresolved`.
- **Total:** 4 hours are reserved for screening and qualification. So 4 + 4N ≤ 24, which allows **at most N = 5 eligible modules**.

## Decision rule

- **Kill round two and report the pilot** if more than 5 modules are eligible, or if no eligible pair could meet the real-module criterion. There is no subsampling and no change of corpus.
- **Go** otherwise. Next we would write the manifest with predictions, freeze it, and run once.

## Outcome (14 December 2026): round two killed

**The screen.** We implemented the rule in [boundary_screen.py](../../pilot/counter_pilot/boundary_screen.py) and tested it on development designs before using it on the corpus:
- **Flagged, as expected:** the generated cascades and the sticky, toggle and kick designs.
- **Not flagged, as expected:** two independent counters, one wide counter, TIMER32 and spi_master.
- **Negative test:** a dependence that exists only in the structure, with no effect on the result, was rejected by the SAT check.

**One amendment, disclosed.** The first corpus run used plain `proc`. Yosys turned `case` tables into read-only ROMs (`$memrd_v2` with `$meminit`, no write port), so the rule skipped almost every module: all 6 in `aes`, 8 in `dynamic_node` and 5 in `riscv32i`. A ROM holds no state, and the rule was meant to exclude stateful memories. So we switched to `proc -norom`, which keeps case tables as logic, and re-ran the same corpus. The change was made before any module body was read for counters and before v3 was run. Codex accepted it as an explicit amendment. Every module still skipped for memory has a write port: 9 modules, among them `aes_inv_cipher_top`, `regfile`, `datapath`, `riscv` and the `dynamic_*_top` modules. The first run's summary is recorded here only. Its files were overwritten.

**Result:** [screen_round2.json](../../pilot/counter_pilot/results_boundary/screen_round2.json). 48 module declarations in 32 files. Exactly **1 eligible module**: `dynamic_node` `space_avail_top`, with pairs `count_f` → `is_one_f` and `count_f` → `is_two_or_more_f`. Neither pair is tagged as a cascade.

**Why it cannot meet the real-module criterion.** We read its source only after it was selected.
- `count_f` is a credit counter. It counts up and down, stays between 0 and 4, and has a synchronous reset to 4.
- That puts it outside class C, which allows one direction only and clear to zero.
- It also fails v3's rule R1 in both directions. With reset inactive and the same controls, down steps such as 2→1 and 3→2 break the up direction, and up steps such as 1→2 and 2→3 break the down direction. So frozen v3 cannot recognize it, and cannot make any merge with it.
- Codex checked this by exhaustive transition tables, over every bit order that contains all the count bits and either or both flags.
- The flags decode the next count. They are not a cascade, and they give no split with a class-C lower slice.

**Decision: kill round two.** No eligible pair could meet criterion 3, so by the rule above we do not run v3 and we report the pilot. The corpus and the rule stay unchanged.

**Limits of the screen** ([Codex's check](codex-gate-check.md)):
- It keeps only the first matching `±1` update per register, and checks carry or borrow only on that cell.
- The rule that assigns a pair to the lowest common module guesses ownership from signal names.
- A pair with a SAT `unknown` counts as not eligible. No `unknown` occurred in this corpus.

So "exactly one eligible module" is the result of this implementation, not a proven count. It is not used for any claim beyond this gate.
