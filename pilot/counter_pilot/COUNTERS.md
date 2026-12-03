# Counter rules v2: frozen evaluation on 12 real modules (3 December 2026)

Recognizer: `recognize_counters.py` (rules `counter-v2`). Runner: `run_counters.py`. Code hashes: `FREEZE_COUNTERS.json`. Results: `results_counters/development.json`, `evaluation.json`, `analysis.json`.

## What was done

1. **Development** on 14 generated designs (8 with counters, 6 near-miss negatives), 2 libraries x 2 mappings: 56/56 rows correct. The exact checks themselves were qualified to reject an XOR-load register (R1) and a plain data register (R2) on both libraries.
2. **Freeze**, then **one evaluation** on the same 12 real modules as [REAL.md](REAL.md): Nangate45 and Sky130 HD, `default` and `amap` mappings, 48 rows, 14 labelled counters per setting (56 targets). The `dct_mac` accumulator is out of scope.
3. **Post-hoc diagnosis** (`analyze_counters.py`, after the evaluation). It uses source register names to explain errors. It is not source-free recovery and does not change the frozen scores.

**Disclosure.** During development I read the `eth_rxcounters` source, and that informed one rule change: the R2 screen with lower bits forced to the carry pattern, added because high bits of long counters almost never count on random vectors. The real-module feature labels (internal control, async reset, down counting, loads) from REAL.md also shaped the development designs. So `eth_rxcounters` is **development-exposed**: its results are reported but are not independent held-out evidence.

## Recorded prediction and outcome

Prediction (in `evaluation.json` before the run): all 14 labelled counters recovered with the right direction, no false positives, every lifted module proven or inconclusive, none inequivalent.

*Exact* recovery is the frozen score: one recovered register with exactly the target's flip-flops, in order, with the labelled direction. *Accepted* recovery is exact recovery whose lifted module is also proven equivalent to the netlist; an inconclusive proof is not verified recovery.

| Measure | All 48 rows | 40 rows with source ≡ netlist proven | Same, without development-exposed `eth_rxcounters` (36 rows) |
|---|---|---|---|
| Targets | 56 | 48 | 36 |
| Exact recovery (frozen score) | **40** | 36 | 28 |
| Accepted recovery (exact + lifted proof equivalent) | **38** | 36 | 28 |
| False positives (frozen score) | 8 | 8 | 4 |
| Lifted module vs netlist | 46 equivalent, 2 inconclusive, 0 inequivalent | 40 equivalent | 36 equivalent |

Rows fully correct under the frozen rule: 36 / 48. The source-to-netlist check was inconclusive for all 8 rows of `uart_rx` and `dct_mac`, so those pairs are not formally validated ground truth; the 2 inconclusive lifted proofs are both `uart_rx`, so its 2 exact recoveries in those rows are not accepted.

The prediction failed on recovery and false positives; it held on proofs (none inequivalent).

**Across configurations:** no difference was observed in recovery decisions across the four tested library/mapping configurations (every module: same targets, same overlaps, same false positives). Proof outcomes and cost did differ:

| Configuration | Lifted proofs | Recognition (s) | Lifted-proof time (s) |
|---|---|---|---|
| Nangate45 / default | 12 equivalent | 727 | 10 |
| Nangate45 / amap | 11 equivalent, 1 inconclusive | 993 | 308 |
| Sky130 HD / default | 11 equivalent, 1 inconclusive | 1285 | 309 |
| Sky130 HD / amap | 12 equivalent | 1069 | 138 |

## Partial coverage (post-hoc, beside the frozen score)

- Flip-flops of target counters covered by the best-matching recovered register: 472 / 508.
- 4 targets are covered by a contiguous, in-order part of the word: `DlyCrcCnt` in `eth_rxcounters`, 3 of 4 bits, in all four settings. A valid sub-counter is **not** recovery of the intended word, so the frozen score counts it as a miss plus a false positive, and that stays.

## Why targets were missed (post-hoc)

Cause rules, in order: checks that could not run or finish are *inconclusive* (none here); *outside definition* only when an exact check proves a violation; *grouping* only when both exact checks prove the full target qualifies.

| Target | Settings | Cause | Detail |
|---|---|---|---|
| `bit_cnt` (uart_tx, uart_rx), 4 bits | 8 | grouping | R1 and R2 hold on the true word. `bit_cnt` only counts when the 19-bit `prescale_reg` is 0, which random screen vectors hit with probability 2^-19, so no pair edge is ever found. A **screening (sampling) failure**, not a semantic one. |
| `prescale_reg` (uart_tx), 19 bits | 4 | grouping | Recovered as a 20-bit down counter with `txd_reg` as an extra top bit. When the `prescale` input is 0, the reload `(prescale << 3) - 1` gives all ones while `txd_reg` goes to 0 (start bit); for the 20-bit word that looks exactly like 1000…0 → 0111…1. The longer chain also passes R1/R2, so **the definition is too permissive** here. |
| `DlyCrcCnt` (eth_rxcounters), 4 bits | 4 | outside definition | Exact R1 fails on the full word. Two loads with priority: clear to 0 at count 9 overrides load-1 at start of frame (`DlyCrcEn & StateSFD`), so with the same inputs the load value depends on q. Witness with in-range values (the source counts 0..9): q = 3 loads 0001, q = 9 loads 0000, with `DlyCrcEn = StateSFD = 1`. Reachability of the complete state/input combination (all other registers and inputs in the witness) has not been established. The solver's first witness used q = 14, outside the counting range; both are kept in `analysis.json`, with the query file. The top 3 bits do satisfy R1/R2 and were recovered. |

False positives: 4 `sub_word` (the `DlyCrcCnt` top 3 bits) and 4 `crosses_words` (the 20-bit `prescale_reg` + `txd_reg`). None is an invented counter: all were proven equivalent to the netlist.

## Cost

122 minutes in total: recognition 68 minutes, lifted-module proofs 13 minutes, the rest synthesis and source-vs-netlist proofs. `uart_rx` dominates recognition (300–740 s per row, 2,771 exact tie-break checks per row): many flip-flops pass the random screen as possible extensions, and each tie is settled by SAT.

## Dominant limitation

**Candidate generation.** Not the counter definition (4 of 16 misses), and no recovery difference was observed across the tested library/mapping configurations.
- 12 of 16 misses are grouping failures where the true word provably qualifies: 8 from random screening missing a rare count condition, 4 from a chain over-extended by a coincidental load.
- 4 misses are a real definition limit (load priority that depends on q).
- No difference in recovery decisions was observed across the four tested configurations; proof outcomes and runtime did vary (table above).

## What this means for next steps

- Adding GF180 or IHP now would most likely replicate "no observed difference in recovery decisions". A library run should test a specific hypothesis about cell structure (for example, enable or scan flip-flops changing what the recognizer sees), not raise the library count.
- The evidence points at candidate generation: replace or back up the random pair screen with a solver query (does any input make both copies count?), and reject extensions whose R2 witness is only a load in disguise. Either is a rules change and needs fresh designs and a new freeze; this evaluation's numbers stay as they are.
- Register grouping is the bottleneck here, which is the condition under which comparing with DANA (parked, see [docs/dana-feasibility-2026-12.md](../../docs/dana-feasibility-2026-12.md)) becomes worthwhile, provided DANA gets correctly annotated flip-flop pins.

## Limits

12 modules, 14 counters, all synthesized with Yosys/ABC. Register names are used only for scoring and post-hoc diagnosis. Equivalence shows the lifted code is correct, not that its registers match the designer's words.
