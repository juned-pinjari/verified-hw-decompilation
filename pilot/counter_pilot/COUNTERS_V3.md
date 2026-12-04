# Counter rules v3: candidate generation (development, 4 December 2026)

Status: **development finished, not yet frozen, fresh cases not run.** v2's frozen results ([COUNTERS.md](COUNTERS.md)) are unchanged.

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

## Next

Freeze the code and the fresh manifest (`counter_fresh_v3.py`: 4 unseen ORFS modules and 6 new generated designs, with labels and a recorded prediction), then run the fresh evaluation once. Not done yet, pending review.
