# Finding operations inside mixed designs (issue #3), 3 December 2026

```sh
python3 pilot/counter_pilot/run_multi.py --development   # 4-bit designs, plus a PDR check
python3 pilot/counter_pilot/run_multi.py                 # fresh sizes; refuses unless FREEZE_MULTI.json matches
```

Summaries: `results_multi/development.json` and `results_multi/evaluation.json`. Other run outputs are not in Git.

## Why

Earlier tests gave the tool a netlist that contained only the target operation. Real recovery has to work on designs where several registers and unrelated logic are mixed together. It must decide *which* operation each register performs, not just confirm a given one.

## The recognizer

[recognize_multi.py](recognize_multi.py) reads only the netlist and ignores port boundaries.

1. **Split into registers.** Flip-flops are grouped by the netlist's dependency structure: two flip-flops join the same group when one feeds the other's next-state logic.
2. **Check each group.** A group is a candidate only if its bits form a carry chain (bit k depends on bits 0..k).
3. **Choose the operation.** The pattern of input bits feeding a group decides which template to try: **counter** (`q <= r ? 0 : (e ? q + 1 : q)`) or **accumulator** (`q <= r ? 0 : (e ? q + x : q)`). For an accumulator it also finds the operand bits and their order.
4. **Prove.** Every candidate role assignment is screened on test vectors, then checked exactly with SAT. Exactly one must hold.
5. **Emit.** One module: recovered registers as word-level RTL, and everything else (unrecognized registers, output logic) kept as gates that read the recovered register names.

## A third proof method

In one design kind (`mix2`), the outputs show only `count ^ acc`, so they don't reveal each register. There, both earlier proofs were inconclusive, even for source against netlist, because induction can't pin down the hidden state.

[pdr_proof.py](pdr_proof.py) adds an unbounded proof with ABC's PDR. Starting with every flip-flop at 0, it proves the outputs equal at every step for every input sequence. The reset input is free, so it also covers every behavior after a reset. The ABC binary is pinned by hash. In development, it proved the correct `mix2` pairs and correctly rejected a deliberately wrong `mix2` (`acc - x`).

A design counts as **proven** when at least one of the three proofs says equivalent and none says inequivalent.

## Designs

Every design mixes a counter, an accumulator and unrelated logic, with all registers under one reset:

| Kind | Contents | Expected recovery |
|---|---|---|
| `mix1` | counter + accumulator + shift register, all outputs visible | counter, accumulator |
| `mix2` | same, but outputs are only `count ^ acc` (low bits) and one shift-register bit | counter, accumulator (see below) |
| `mix3` | counter + accumulator + 8-bit LFSR | counter, accumulator |
| `mix_shared` | counter and accumulator share one enable | counter, accumulator |
| `mix_neg` | down-counter + subtracting accumulator | nothing |
| `mix_rare` | counter + accumulator wrong in one state (top bit only) | counter only |
| `coupled` (stress) | the accumulator's enable comes from the counter's state | not scored; expected to fail |

**Development:** counter and accumulator widths 4 and 4 (12 of 12 correct, PDR qualification passed). The code was then frozen (`FREEZE_MULTI.json`). **Evaluation:** widths 6/8, 12/16 and 20/24, under both mappings, run once.

## Results (evaluation)

**Frozen score: 30 of 36 scored rows correct**, plus 6 stress rows.

| Kind | Rows | Result |
|---|---|---|
| `mix1`, `mix3`, `mix_shared` | 18 | 18 correct: both registers found, the rest kept as gates, all three proofs equivalent |
| `mix_neg` | 6 | 6 correct: nothing recovered, design kept as gates, proven |
| `mix_rare` | 6 | 6 correct: counter recovered; the rare-state accumulator rejected by the exact check |
| `mix2` | 6 | **0 by frozen scoring**: see below. All 6 proven equivalent by PDR only |
| `coupled` (stress) | 6 | nothing recovered (as predicted); gate-level output proven |

The two mappings gave identical results on every design. All 42 source-to-netlist pairs were proven. The whole evaluation took 2.4 minutes.

### The 6 `mix2` rows

The recognizer reported an accumulator of width 6, 12 or 20, where the scoring expected 8, 16 or 24. The netlists show why: in `mix2` only the low bits of `acc` reach an output, so **synthesis removed the unused upper bits**. For example, the 8-bit case has 16 flip-flops (6 counter + 6 accumulator + 4 shift register), against 18 in `mix1`. So the recognizer found exactly what the netlist contains; the expected value was wrong because it came from the source code, not the netlist.

The frozen score stays 30/36. Scored against what the netlists actually contain, all 36 rows are correct. Lesson for future runs: derive expected results from the netlist (for example, from its flip-flop count), not from the source.

## What this shows

1. **Registers can be separated and identified inside mixed designs.** Counters and accumulators were found next to shift registers, LFSRs and each other, with shared enables, and the unrelated logic was correctly left as gates.
2. **Hidden state needs a stronger proof.** When outputs don't reveal each register, k-induction stays inconclusive. PDR closed every such proof here.
3. **The mapping still made no difference** to any decision.
4. **The coupled case fails, as predicted.** When one register's enable comes from another register's state, the grouping step merges them into one group, and nothing is recovered. Fixing this needs control signals that can be internal nets, not only primary inputs.

## Limits

- **Two templates only.** Every register is a counter, an accumulator or neither.
- **Grouping fails on coupled registers.** It uses connected components, so coupled registers merge (the stress rows).
- **One clock, synchronous resets, one library, two mappings.**
- **PDR's claim is from the all-zero state.** It matches the reset state only when every register resets to 0 (true for every design here except `mix3`'s LFSR, where the other proofs also passed).
