# Exact word-level adder check vs structure matching, 2 December 2026

```sh
python3 pilot/counter_pilot/adder_check.py --development   # 4-bit designs
python3 pilot/counter_pilot/adder_check.py                 # 8, 16, 32 bits; refuses unless FREEZE_ADDER.json matches
```

Summaries: `results_adder/development.json` and `results_adder/evaluation.json`. Other run outputs are not in Git.

## Why

[STRUCTURAL.md](STRUCTURAL.md) found that Yosys `extract_fa` recovers fewer full adders under the area-flow mapping. Each flow builds a different carry structure, so that count mixes "the matcher missed it" with "the structure changed". This check asks a question that does not depend on carry structure: **does the netlist compute `a + b`?**

## Method

- **Input:** the normalized netlist only, meaning its port widths, directions and bit order. Port names are copied into the output RTL; no decision uses them.
- **Exact check:** for each pair of equal-width input ports A, B and the single output port Y, emit `Y = A + B`, then prove it with a SAT miter against the netlist with every input free. The adder is recognized if exactly one pair holds. A recognized result is therefore also proven correct.
- **Sampled check (for comparison):** the same question on 4,096 seeded random input vectors.
- **Structure match:** `extract_fa` full-adder count on the same netlist, with its result proven equal to the netlist (as in STRUCTURAL.md).
- **Designs** (both Nangate45 mappings):
  - `add`: a correct adder;
  - `sub`: `a − b`;
  - `carry_drop`: drops the carry out of the low half;
  - `rare`: wrong for exactly one input pair (all-ones + 1 gives 0).
- **Freeze:** development used 4-bit designs only (8 of 8 correct). One design was fixed during development: `carry_drop` first dropped more carries than intended. The code was then frozen (`FREEZE_ADDER.json`) and the 8, 16 and 32-bit evaluation was run once.

## Results (evaluation, 24 rows)

| Design | Exact check | Sampled check | `extract_fa` full adders, default / area-flow (ripple reference w−1) |
|---|---|---|---|
| `add`, 8 bits | recognized, both mappings | accepts | 7 / 5 (of 7) |
| `add`, 16 bits | recognized, both mappings | accepts | 12 / 9 (of 15) |
| `add`, 32 bits | recognized, both mappings | accepts | 19 / 17 (of 31) |
| `sub` | rejected (6/6) | rejects | 1–9 / 5–17 |
| `carry_drop` | rejected (6/6) | rejects | 5–22 / 4–16 |
| `rare` | **rejected (6/6)** | **wrongly accepts (6/6)** | 3–16 / 5–16 |

- **Exact check:** 24 of 24 correct decisions.
- **Sampled check:** wrongly accepted all 6 `rare` netlists.
- **`extract_fa`:** all 24 extractions were proven correct.

## What this shows

1. **The word-level operation was recovered under both mappings.** At every width the exact check recognized the adder in both mappings, even though the full-adder count differed (7 vs 5 at 8 bits, 12 vs 9 at 16 bits). In this experiment, the mapping changed what a structure matcher finds, but not whether the operation can be recovered.
2. **A structure count can't tell a right adder from a wrong one.**
   - The area-flow subtractor has the same full-adder count as the area-flow adder (5, 9, 17).
   - The 32-bit `carry_drop` netlist (default mapping) has *more* full adders than the correct 32-bit adder (22 vs 19).
   
   Matched structure is not evidence of the computed function.
3. **Sampling misses rare errors, again.** It accepted the one-wrong-input adder at every width, just as random-vector template checks accepted the counter near-misses in [CONTROLS.md](CONTROLS.md). The exact check rejects them.

## Limits

- **This is verification of a given hypothesis, not discovery.** The check confirms `a + b` when told to look for it. A real recovery method must also *propose* the operation; that harder step is not tested here.
- **Narrow designs.** Each is a single combinational adder with clean port boundaries. Inside a larger design, finding which wires form the operands is the hard part, and this check does not do that.
- **One library and two mappings.** Widths 8–32 at evaluation.
