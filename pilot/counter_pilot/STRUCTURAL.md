# Structure-matching baseline (Yosys `extract_fa`), 2 December 2026

```sh
python3 pilot/counter_pilot/structural_baseline.py     # about 4 s; summary in results_structural/summary.json
```

## Why

Our own recognizer (v3) checks the counter's *function* exactly, so gate structure cannot fool it. The project's real question is whether **other** recovery methods hold up when synthesis changes. Methods that match gate *structure* are the most likely to break. Yosys has two built-in structure passes, so this is a free, local first test.

## What was tried

- **`extract_counter`: not usable.** It found nothing on our mapped counters. It also found nothing on a plain free-running counter, even before mapping. Its help text says it handles only counters with no reset or an asynchronous reset, and it seems built for one FPGA target. It can't serve as a baseline here.
- **`extract_fa`: used.** It looks for full and half adders in gate-level logic by matching small logic cones. Its documented `-d` and `-b` cone-limit options are rejected by this Yosys build, so only its default settings were tested.

## Method

- **Designs:** combinational adders `a + b` of width 4, 8, 16 and 32, and the existing up-counters of width 8, 16 and 32.
- **Synthesis:** both Nangate45 mappings (`default`, `amap`), with the same preprocessing as the rest of the pilot.
- **Correctness:** in one Yosys session, the netlist is copied, `extract_fa` runs on the copy, and the copy is proved equal to the original. The adders use a combinational SAT miter; the counters use the matched-state proof, ports only.
- **Counting.** Each extracted adder bit is counted as:
  - a *full adder*: 3 real inputs, with sum and carry both used;
  - a *half adder*: 2 real inputs, with both outputs used;
  - *partial*: anything else, a matched XOR or majority piece.

## Results

All 14 extractions were proven equal to their input netlists, so `extract_fa` never changed the circuit's function.

| Design | Default mapping: full / half / partial | Area-flow mapping: full / half / partial |
|---|---|---|
| Adder, 4 bits | 3 / 1 / 0 | 3 / 0 / 2 |
| Adder, 8 bits | 7 / 1 / 0 | 5 / 0 / 10 |
| Adder, 16 bits | 12 / 4 / 2 | 9 / 2 / 22 |
| Adder, 32 bits | 19 / 13 / 10 | 17 / 5 / 49 |
| Counter, 8 bits | 0 / 0 / 2 | 0 / 0 / 6 |
| Counter, 16 bits | 0 / 0 / 2 | 0 / 1 / 10 |
| Counter, 32 bits | 0 / 0 / 2 | 0 / 1 / 14 |

Reference point: `extract_fa` on the **unmapped** generic netlist (Yosys `synth -noabc`) gives:

| Design | Full / half / partial |
|---|---|
| Adder, 8 bits | 4 / 7 / 0 |
| Adder, 16 bits | 8 / 15 / 0 |
| Adder, 32 bits | 16 / 31 / 0 |
| Counter, 16 bits | 0 / 8 / 0 |

## What this shows

1. **Recovery changes with the mapping.** On the same adders, the area-flow mapping gave fewer full adders at 8, 16 and 32 bits, and many more partial matches (10, 22 and 49, against 0, 2 and 10). This is the first mapping-dependent recovery difference in the project.
2. **The cause is mixed, and this run can't separate it.** Not even the unmapped netlist is a simple ripple-carry adder: Yosys builds its own carry structure, where `extract_fa` finds about w/2 full adders and w−1 half adders. Each flow builds a different carry architecture, so a lower count can mean either "the matcher missed it" or "that structure is no longer there". Counting full adders measures the netlist's architecture as much as the matcher's quality.
3. **The incrementer inside the counters is almost invisible to `extract_fa`.** It finds 0–1 half adders in either mapping, against 8 of 15 before mapping. After mapping, the carry logic is merged with the reset and enable logic, so the small cones it matches no longer exist as separate pieces.
4. **Correctness and recovery are separate questions.** Every extracted result was correct, and yet recovery varied a lot. A proof says the result is right, not that it is useful.

## Limits

- One structure-matching tool, using its default settings only (the option to widen its search does not work in this build).
- Counting full and half adders is a rough measure of *structure*, not of word-level recovery: `extract_fa` never says "this is a 16-bit adder".
- One library, two mappings, small designs.

## Possible next step

To separate "matcher missed it" from "structure changed", the measure needs to be independent of architecture: for example, whether a method recovers the word-level operation (`a + b`, `count + 1`) at all. Our v3 recognizer does that for counters. A similar exact check for adders would let the same netlists be scored both ways.
