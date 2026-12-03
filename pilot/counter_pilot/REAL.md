# Real designs: a coverage survey, 3 December 2026

```sh
python3 pilot/counter_pilot/validate_cell_models.py   # check every flip-flop model
python3 pilot/counter_pilot/run_real.py               # the survey (about 55 minutes)
```

Summaries: `results_real/cell_models.json` and `results_real/survey.json`. Sources, netlists and logs are not in Git (see Licenses below).

## Why

Every earlier test used designs written for this project. This survey asks a plain question: **on real open-source modules, what does the current recognizer find?** Nothing was tuned. The recognizer is the frozen one from issue #3, and the runner refuses to start if its hash differs from `FREEZE_MULTI.json`.

## The modules

Twelve modules from the design collection that ships with OpenROAD-flow-scripts (already on disk, nothing downloaded):

| Module | From | Target registers (hand-labelled) |
|---|---|---|
| `uart_tx`, `uart_rx` | UART (Alex Forencich) | `prescale_reg` (19 bits), `bit_cnt` (4 bits) in each |
| `spi` | simple SPI slave | `bit_ct_q` (3 bits) |
| `rptr_empty`, `wptr_full` | async FIFO (Cummings paper) | `rbin`, `wbin` (5 bits) |
| `eth_clockgen` | OpenCores Ethernet MAC | `Counter` (8 bits) |
| `eth_txcounters` | OpenCores Ethernet MAC | `NibCnt`, `ByteCnt` (16 bits), `DlyCrcCnt` (3 bits) |
| `eth_rxcounters` | OpenCores Ethernet MAC | `ByteCnt` (16), `IFGCounter` (5), `DlyCrcCnt` (4) |
| `dct_mac` | JPEG encoder | `result` (27-bit multiply-accumulate) |
| `eth_random`, `eth_crc`, `eth_shiftreg` | OpenCores Ethernet MAC | none (negatives: LFSR, CRC, shift register) |

That is 14 counters and 1 accumulator. Before any run, I read each source and listed what every target needs beyond the issue-#3 templates (`q <= r ? 0 : (e ? q + 1 : q)` and `q <= r ? 0 : (e ? q + x : q)`, with `r`, `e`, `x` primary inputs):

| Needed feature | Targets |
|---|---|
| control (clear, enable, load) computed from internal state, not a primary input | **15 of 15** |
| asynchronous reset | 9 |
| loads a value other than 0 | 7 |
| counts down | 5 |
| wraps at a constant | 1 |
| adds a value held in another register | 1 |

**Prediction (written into the runner before the run):** no target recovered; the 8 modules with async reset reported unsupported; negatives recover nothing.

## New flip-flop models

Real modules use flip-flop cells the generated designs never did: async reset and set (Nangate45 `DFFR_X1`, `DFFS_X1`; Sky130 `dfrtp_1`, `dfstp_2`) and, on Sky130 only, a flip-flop with a built-in enable (`edfxtp_1`). Each has a project-written model ([cell_models.py](cell_models.py), [models/](models/)), checked by [validate_cell_models.py](validate_cell_models.py) against its Liberty text and against Yosys's Liberty import. All 7 models pass, and deliberately broken models are rejected. For the enable cell, the check starts after the first clock with the enable on, since before that the cell keeps its unknown start value.

## Results

48 rows (12 modules × 2 libraries × 2 mappings), 54 minutes.

**Recovery: 0 of 15 targets, as predicted.**

- **8 async-reset modules (32 rows): unsupported.** The recognizer only accepts plain flip-flops.
- **4 synchronous modules (16 rows): nothing recovered.** In every one, the grouping step put *all* flip-flops into a single group (35, 44, 25 and 51 bits), which is not a carry chain. Real registers control each other, so connected-component grouping merges the whole module. This is the coupled-register failure from issue #3 (now issue #9), and it is not a corner case: it happened in every synchronous module.
- **Negatives:** nothing recovered (all three have async reset, so they were rejected before recognition).

**Synthesis checks: no difference found anywhere.**

- Source vs netlist: 40 of 48 proven equal, 8 inconclusive (`uart_rx` and `dct_mac`, all 4 rows each). No proof reported a difference.
- Recognizer output vs netlist (the 16 synchronous rows; the output is the netlist rewritten as gates): 14 proven, 2 inconclusive (`uart_rx`).
- PDR closed most proofs. The matched-state proof rarely closes on real code, because synthesis renames and restructures state.
- Inconclusive means a time or step limit was reached: `uart_rx` has a 19-bit prescale counter, and `dct_mac` an 8 × 16 multiplier, both hard for these solvers.

**Libraries:** Sky130 again used its enable flip-flop where Nangate45 used logic (for example all 51 flip-flops of `dct_mac`, and 8 or 9 in each UART and SPI module). Every decision was still the same on all four library/mapping combinations, but since every decision was "nothing found", this says little.

## Two harness bugs found by a first, partial run

A first run (stopped after 32 rows when the session ended) exposed two bugs in the proof setup, not in the recognizer. Both were fixed before the full run reported here.

1. **False "inequivalent" from the reset-based proof.** That proof assumes the reset sets every register that reaches an output. `spi` has registers without reset, so the proof reported a difference even for the netlist against its own gate-level copy. Now each source is first proven against itself under the same proof; if that is not proven, the reset-based proof is reported "not applicable" for that module. (The runner's message in that case says the reset "does not set all state"; when the self-check is only inconclusive, as for `eth_rxcounters`, `eth_random` and `uart_tx`, the accurate wording is "could not confirm that the reset sets all state".)
2. **PDR export failure.** Flattening `spi`'s source left undefined (`x`) values in branches that are always overridden. These are now removed with `opt_expr -mux_undef`, as synthesis does, and preparation stops if any remain.

## What this shows

1. **The templates cover none of the real targets.** Every one of the 15 needs control from internal state, and most need more.
2. **The first blocker is grouping, not the templates.** Even before template matching, connected-component grouping merges every synchronous real module into one group. Fixing grouping (issue #9) is the precondition for any of the other extensions.
3. **Async reset is the second blocker.** 8 of 12 modules use it.
4. **The proof side carried over to real code**, with limits: no false difference after the harness fix, but deep counters and multipliers leave some proofs inconclusive.

## Suggested next step

Rules v2, developed on generated designs that reproduce each feature, and evaluated once on these 12 real modules as the held-out set:

1. Group flip-flops by register, using carry-chain structure, not by connected components.
2. Allow controls (clear, enable, load) to be any internal net, and find them from the netlist.
3. Accept async-reset flip-flops (`$adff`), with the reset value as part of the template.
4. Add down-counting and load-a-value variants.

## Licenses

The module sources are under several licenses (MIT, LGPL, BSD-style, and two with no stated license). This repository does not include them or anything derived from them. Only the summaries are committed: cell counts, proof statuses, recognizer reasons and the hand labels above.

## Limits

- **12 modules,** chosen by me for having counters, from one collection.
- **Async reset in proofs** is handled with `async2sync`, which treats it as taking effect at the clock edge.
- **Hand labels** are my reading of the sources; they are in `survey.json` for checking.
