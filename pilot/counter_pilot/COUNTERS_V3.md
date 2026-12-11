# Counter rules v3: candidate generation (development, 4 December 2026)

Status: **frozen 11 December 2026 (`FREEZE_COUNTERS_V3.json`), fresh evaluation run once** (results at the end). v2's frozen results ([COUNTERS.md](COUNTERS.md)) are unchanged.

## What changed from v2

Only how candidate chains are found (`recognize_counters_v3.py`). The counter definition (R1, R2) is v2's, and `qualify_v3.py` checks that v3's solver queries are byte-identical to v2's exact checks.

1. **Solver-backed screen.** Random vectors are kept only as a shortcut: a sampled R1 counterexample rejects, a sampled R2 witness accepts. When samples are silent, an exact R2 query with a 20 s time limit decides: SAT accepts, UNSAT rejects, and unknown is neither. An unknown is listed as unresolved, and the module is flagged "candidate search incomplete". Every query is logged with its purpose, result and time.
2. **Nearest candidate (V2c).** The solver, unlike sampling, also finds carries that pass through free bits in between, so a bit far above the chain passes too. Among passing candidates v3 keeps those whose logic cone contains no other passing candidate; if none remain, all are kept and v2's exact tie-break decides.
3. **Leftover rounds (V3b).** Bits that were inside a built chain but ended in no accepted counter can start chains of their own in a further round; accepted bits are never reused. Without this, `rare_compare`'s event counter was lost after the timer chain swallowed and then dropped its bits.

Items 2 and 3 were found during development (on `rare_compare` and `wide_cascade`) and added before any fresh case was run.

## Development results (136 rows: 34 designs x 2 libraries x 2 mappings)

| Group | Rows correct | Targets exact | Accepted (exact + lifted proof) | False positives | Lifted proofs |
|---|---|---|---|---|---|
| v2 development designs and negatives | 56/56 | 40/40 | 40 | 0 | 56 equivalent |
| v3 development designs and negatives | 20/32 | 28/44 | 28 | 12 | 32 equivalent |
| Regression: the 12 real modules of the v2 evaluation | 38/48 | **48/56** (v2: 40/56) | **44** (v2: 38) | 8 (v2: 8) | 46 equivalent, 2 inconclusive |

Solver: 93,530 queries, **0 unknown**, 0 unresolved candidates, 85 minutes of solver time. Recognition took 88 minutes in total; the whole run took 149 minutes. Qualification passed: same query text in all cases, the same verdicts as v2 on the qualification chains, and a forced timeout comes out as unknown and is logged.

The regression modules were inspected during v2's diagnosis, so these numbers show that the known failures are fixed. They are not held-out evidence.

## What v3 fixed

- **`bit_cnt` in uart_tx and uart_rx** (8 v2 misses): recovered on all four configurations. Each counts only when the 19-bit prescaler is 0, which sampling never hit; the solver finds the witness.
- Rare-enable designs `rare_prescaled` and `rare_compare`, and the 24-bit `wide_load_down`: correct on all configurations.

## What remains: where a word ends (not candidate generation)

| Case | Rows | What v3 returns | Why |
|---|---|---|---|
| `uart_tx` | 4 | `prescale_reg` + `txd_reg` (20 bits) | The reload sets `txd_reg` exactly when the prescaler wraps, so the 20-bit word also satisfies R1/R2 |
| `adjacent_flag` | 4 | counter + flag (16 bits) | Same pattern, by design |
| `neg_rare_shift` | 4 | 12-bit timer + first shift bit (13 bits) | The shift bit loads exactly when the timer wraps; with input 1 this looks like a carry |
| `wide_cascade` | 4 | `{big, low}` as one 42-bit counter | `big` steps exactly when `low` carries: one 42-bit counter under the definition, and arguably also in behaviour. A genuine boundary ambiguity |
| `eth_rxcounters` `DlyCrcCnt` | 4 | top 3 of 4 bits | Outside the definition (load priority), as in v2 |
| `uart_rx` | 2 | both counters exact | Lifted proof inconclusive (the source baseline is also unproven), so not accepted |

The first three cases are an extra bit that changes only at the counter's wrap or reload. The definition accepts the longer word, and v3 deliberately does not change the definition. Telling these apart needs a separately defined and tested criterion: for example, preferring the shorter word when the extra bit's "count" happens only through a load at the wrap. The cascade case may not be decidable from behaviour at all.

## Cost

Most designs need tens to hundreds of queries. The expensive cases are wide or tightly coupled: `wide_cascade` 3,900–5,100 queries (85–210 s) per row, `uart_rx` about 6,400 queries (340–420 s), `wide_load_down` about 3,700.

## Fresh evaluation (frozen, run once, 11 December 2026)

Cases (`counter_fresh_v3.py`, written and hashed before the first run): 4 ORFS modules not used before (`eth_fifo`, `eth_transmitcontrol`, `jpeg_rle1`, `eth_miim`) and 6 new generated designs; 2 libraries x 2 mappings = 40 rows. `eth_miim` also contains `eth_clockgen`'s `Counter`, seen in v2; it is reported as exposed, apart from the fresh targets.

Recorded prediction: every fresh target inside the definition recovered on all four configurations; `eth_fifo` `cnt` (up/down), `eth_transmitcontrol` `ByteCnt` (step 2) and the LFSR not recovered; an adjacent bit might extend a counter; no unknown solver results; no inequivalent proof.

| Measure | All 40 rows | 36 rows with source ≡ netlist proven (without `eth_fifo`) |
|---|---|---|
| Fresh targets, exact recovery | **48 / 68** | 40 / 60 |
| Fresh targets, accepted (exact + lifted proof equivalent) | **48 / 68** | 40 / 60 |
| Exposed target (`clkgen.Counter`) | 4 / 4 | 4 / 4 |
| False positives | 12 | 12 |
| Out-of-definition registers recovered as whole words | 0 | 0 |
| Lifted module vs netlist | 40 equivalent | 36 equivalent |
| Solver | 17,145 queries, **0 unknown**, 0 unresolved | |

Fresh real modules: 20 / 24 fresh targets (both `eth_fifo` pointers, `eth_transmitcontrol` `DlyCrcCnt`, `jpeg_rle1` `sample_cnt`, `eth_miim` `BitCounter`; missed: `jpeg_rle1` `zero_cnt`). Fresh generated designs: 28 / 44. Recovery decisions were the same on all four configurations for every case; query counts and time differed (for example `fresh_timer_async` 565 to 1,755 queries, 13 to 61 s). Total run time 11 minutes.

**The prediction failed** on recovery (48 of 68, not all) and on false positives. It held on proofs, on unknowns, and on not recovering the out-of-definition registers as whole words.

### Why fresh targets were missed (post-hoc, using register names)

| Case | Rows | What v3 returned | Cause |
|---|---|---|---|
| `fresh_baud` `s` (3 bits) and `b` (4 bits) | 4 | one 7-bit counter `{b, s}` | Cascade: `b` steps exactly when `s` carries. Same as development's `wide_cascade` |
| `fresh_timer_async` `pre` (3) and `t` (28) | 4 | one 31-bit counter `{t, pre}` | Cascade, same pattern |
| `jpeg_rle1` `zero_cnt` (4 bits) | 4 | nothing | The chain grows into `den`, which is set exactly when `zero_cnt` is all ones (an adjacent bit). `den` has an async reset and `zero_cnt` has none, so the shared-reset rule (inherited from v2) rejects the whole chain instead of dropping the top bit; every leftover round repeats this |

False positives: 8 are the two cascades above; 4 are `ByteCnt[5:1]` in `eth_transmitcontrol`. `ByteCnt` steps by 1 or 2, so as a whole it is outside the definition, but its upper 5 bits do count by exactly 1 and pass R1/R2: a valid sub-counter of an out-of-definition register.

`fresh_adjacent_toggle` (a status bit toggled at reload) was recovered correctly; the predicted over-extension did not happen there.

### What this shows

- **The v3 change works on held-out cases.** Every fresh miss is a word-boundary problem, none is a rare condition missed by sampling. The rare-step counters (`fresh_watchdog` `trips`, `fresh_pwm` `cycles`, `eth_miim` `BitCounter`, which steps only on the clock-divider enable) were recovered, with no solver unknowns.
- **Word boundaries are now the main limit**, in three forms seen across development and the fresh cases: cascades merge into one wide counter; an adjacent bit that changes at the wrap extends a counter; and an extension can make the reset rule reject the whole chain. The last is a candidate-generation bug that a trimming rule would fix; the first two need a defined criterion for where a word ends, which behaviour alone may not decide for cascades.
- 10 fresh cases are a small set; the generated ones were written by me, so they test the categories I thought of.

## Next

A separate, defined word-boundary experiment: (1) trim instead of reject when the top bits break the shared-reset rule; (2) a stated criterion for extra bits that change only at a wrap or reload; (3) for cascades, decide whether to report both splits as equally valid rather than pick one. Develop on the cases above (now all exposed), and evaluate on new fresh cases.
