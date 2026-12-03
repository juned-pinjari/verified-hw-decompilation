# A second cell library: Sky130 HD (issue #4), 3 December 2026

```sh
python3 pilot/counter_pilot/validate_sky130_ff.py              # check the Sky130 flip-flop model
python3 pilot/counter_pilot/run_libraries.py --development     # widths 4/4, plus controls
python3 pilot/counter_pilot/run_libraries.py                   # fresh widths; refuses unless FREEZE_LIBRARIES.json matches
```

Summaries: `results_sky130/ff_validation.json`, `development.json` and `evaluation.json`. Other run outputs are not in Git.

## Why

Every earlier result used one library (Nangate45). Two mappings of one library is a narrow test of "robust to synthesis changes". This run adds a second, quite different library and repeats the mixed-design test from issue #3 on a 2 × 2 grid: two libraries × two mappings.

## What changed, and what did not

- **Unchanged:** the designs, the recognizer (`recognize_multi.py`), the three proofs, and `flows.py` (so earlier frozen runs still reproduce).
- **New:** [library.py](library.py) runs the same flow with the library as a parameter. For Sky130 it uses the typical corner (`sky130_fd_sc_hd__tt_025C_1v80`, pinned by hash) and excludes the cells that the OpenROAD-flow-scripts Sky130 platform forbids (`lpflow_*`, `probe*`, `fill*`). Without that list, the default mapping used `lpflow` isolation cells, which a real flow would not.
- **New flip-flop model:** every Sky130 flip-flop mapped to `sky130_fd_sc_hd__dfxtp_1` (plain D flip-flop, no reset or enable). [models/sky130_fd_sc_hd__dfxtp_1.v](models/sky130_fd_sc_hd__dfxtp_1.v) models it with one state bit. [validate_sky130_ff.py](validate_sky130_ff.py) checks it against the Liberty text (pins, `ff`, `next_state`, `clocked_on`, no clear/preset, `Q = IQ`) and proves it equal to Yosys's Liberty import after the first clock. A control check from step 1 correctly fails (the two sides start independently), so the check can see a difference. Result: passed.

## Expected results, checked against the netlist

The `mix2` lesson from issue #3 is built in. Expected results were fixed before the run, with `mix2` expecting registers of width `min(wc, wa)` (synthesis removes bits that never reach an output). Each row also checks the netlist itself: its flip-flop count must equal the expected register widths plus the unrelated register, every flip-flop must be the known cell, and no forbidden cell may appear. A row that fails this would be reported as "expected_unverified", not scored. None did.

## Controls (development)

- On both libraries, all three proofs reject a deliberately wrong `mix2` (`acc - x`).
- For Nangate45, `library.py` produces byte-identical netlists to `flows.py` under both mappings, so Nangate45 rows are comparable with earlier runs.
- Development (widths 4/4): 24 of 24 scored rows correct, plus 4 stress rows. The code was then frozen (`FREEZE_LIBRARIES.json`).

## Results (evaluation)

Widths 5/7, 10/13 and 16/20 (not used in any earlier run), 7 design kinds, 2 libraries, 2 mappings: 84 rows, run once, 5.7 minutes.

| | Nangate45 default | Nangate45 amap | Sky130 default | Sky130 amap |
|---|---|---|---|---|
| Scored rows correct | 18 / 18 | 18 / 18 | 18 / 18 | 18 / 18 |
| Stress rows (`coupled`) | 3, nothing recovered | 3, nothing recovered | 3, nothing recovered | 3, nothing recovered |
| Logic cells, all rows | 2687 | 2920 | 2645 | 2811 |

- **72 of 72 scored rows correct.** The recovered registers matched the expected list and the emitted module was proven equal to the netlist.
- **Same decision everywhere.** For every design, all four library/mapping combinations recovered exactly the same registers.
- **All 84 source-to-netlist pairs proven.**
- **The proof pattern did not depend on the library.** `mix2` (hidden registers) was inconclusive under the two induction-based proofs and proven by PDR, on both libraries. Every other kind was proven by all three.
- **The netlists really are different.** Nangate45 netlists used 24 distinct cell types; Sky130 used 54, including cells Nangate45 does not have (for example `maj3`, and many gates with one inverted input such as `nand2b`, `a21bo`).
- Recognition took at most 0.3 seconds per design.

## What this shows

The result from issue #3 carries over to a second library: after flattening cells to generic gates, the recognizer's decisions and the proofs did not change across two libraries and two mappings. This is expected for a method that checks function rather than structure, and now it is measured rather than assumed.

## Limits

- **Two libraries, both mapped by Yosys/ABC.** A commercial or differently-optimized flow could restructure logic more (retiming, register merging), which this does not test.
- **Plain flip-flops only.** Every flip-flop mapped to a cell with no built-in reset or enable. Sky130 has such cells (`dfrtp`, `edfxtp`), but Yosys's `dfflibmap` did not choose them for these synchronous-reset designs. Netlists that use them would need a model for each and a check that the recognizer handles enable inside the flip-flop.
- **Generated designs only,** the same seven kinds as issue #3. Real designs are the next step.
- **Typical corner only,** which does not matter for function but is noted for completeness.
