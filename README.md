# Verified hardware decompilation under synthesis changes

This project studies **hardware decompilation**: turning a gate-level netlist back into readable RTL (Verilog).

The main question: when the same design is synthesized in different ways (different cell libraries or mapping settings), does recovery still work? Every recovered result must be **formally proven** equal to the exact netlist it came from.

**Status (December 2026):** early research. One small pilot is complete. No general claims yet.

## Why this matters

Synthesis can build the same circuit from very different gates. A recovery method that works on one netlist may fail on another version of the same design. A result also needs a proof, because readable RTL can still be wrong.

Recent work already recovers RTL with formal checks (for example LOCA, November 2026). So proof alone is not new here. The open question is how recovery holds up when synthesis changes. See [docs/research-audit.md](docs/research-audit.md).

## Results so far

All results come from one design family: an up-counter with synchronous reset and enable, plus "near-miss" variants that look like counters but behave differently in rare states. Each design was synthesized with the Nangate45 library under two ABC mapping settings; the latest run adds a second library, Sky130.

| Version | What changed | Result on fresh designs |
|---|---|---|
| v1 | Recognize the counter by testing its next-state function | Widths 3–16 recognized and proven; failed at 32 bits (sampling missed carries) |
| v2 | Bit order from netlist structure | Fixed 32 bits, but wrongly recognized rare-state near-misses at 24+ bits (proofs blocked them) |
| v3 | Exact SAT check of the counter template | 32 of 32 correct decisions (widths 7–48), all proofs passed |

What we learned:

- Every wrong recognition was stopped by verification, but proofs alone could not always show *why* the design was wrong.
- Preprocessing matters. One modeling choice for flip-flops changed recognition from 12/14 to 0/14 while proof results stayed the same.
- Which rule rejects a design can depend on the mapping, even when the final decision is the same.

A first structure-matching baseline (Yosys `extract_fa`, [STRUCTURAL.md](pilot/counter_pilot/STRUCTURAL.md)) gave the first mapping-dependent result. On the same adders it found fewer full adders under the area-flow mapping (for example 5 of 7 instead of 7 of 7 at 8 bits), while every result stayed correct. Part of this is the matcher and part is a real change in carry structure. This run can't yet separate the two.

An exact word-level check ([ADDER.md](pilot/counter_pilot/ADDER.md)) then showed that the adder operation itself (`a + b`) was recovered under both mappings, with all 24 decisions correct. The full-adder count could not tell a correct adder from a wrong one, and a random-sample check accepted adders that are wrong on a single input.

Operand discovery ([ACCUMULATOR.md](pilot/counter_pilot/ACCUMULATOR.md)): given only a netlist, with port boundaries ignored, the accumulator recognizer found which input bits form the operand and in which order, plus reset and enable. It made 42 of 42 correct decisions under both mappings.

Mixed designs ([MULTI.md](pilot/counter_pilot/MULTI.md)): in netlists that combine a counter, an accumulator and unrelated logic, the tool split the flip-flops into registers, identified each one and kept the rest as gates. Frozen score: 30 of 36. All 6 misses came from a wrong expected value: synthesis had removed register bits that never reach an output. Designs whose outputs hide the registers needed a stronger proof (ABC PDR). When one register controls another, recovery fails, as predicted.

Second library ([LIBRARIES.md](pilot/counter_pilot/LIBRARIES.md)): the mixed-design test was repeated on Sky130 HD as well as Nangate45, each with two mappings, at sizes not used before. 72 of 72 scored rows were correct, and every design got the same decision on all four library/mapping combinations, although the Sky130 netlists used more than twice as many cell types.

Real designs ([REAL.md](pilot/counter_pilot/REAL.md)): on 12 real open-source modules (UART, SPI, FIFO, Ethernet MAC, JPEG), the current recognizer recovered 0 of 15 hand-labelled counters and accumulators, as predicted before the run. Every target needs control from internal state, 8 of 12 modules use async reset, and the grouping step merged every synchronous module into one group. No synthesized netlist was shown to differ from its source (40 of 48 proven, 8 inconclusive).

Counter rules v2 ([COUNTERS.md](pilot/counter_pilot/COUNTERS.md)): a recognizer that groups flip-flops by carry chain and allows internal controls, async reset, down counting and loads. On the same 12 modules it recovered 40 of 56 labelled counters exactly (10 of 14 per setting), with 8 false positives, below the recorded prediction. Every lifted module was proven equivalent or inconclusive (46/2), none inequivalent. 38 of the 40 exact recoveries have a proven lifted module (accepted recovery); 8 rows (uart_rx, dct_mac) lack a proven source-to-netlist baseline, and eth_rxcounters was exposed during development. Most misses came from how candidate registers are found. No difference in recovery decisions was observed across the two libraries and two mappings tested, though proof outcomes and runtime differed.

Counter rules v3 ([COUNTERS_V3.md](pilot/counter_pilot/COUNTERS_V3.md)) changed only how candidate registers are found (solver queries instead of random sampling). On fresh cases, 4 unseen real modules and 6 new designs, it recovered 48 of 68 counters exactly, all with proven lifted modules and no unresolved solver queries. Every miss came from deciding where one counter ends and the next begins, not from rare count conditions.

Details: [pilot/counter_pilot/README.md](pilot/counter_pilot/README.md).

## What we do not claim

- Recovery was shown on small generated designs and on 12 real modules (10 of 14 counters per setting with counter rules v2; nothing with the earlier recognizer), two libraries and two mapping settings, all through Yosys/ABC. It covers counters only and is not evidence of general recovery.
- No comparison with other recovery tools has been run yet.
- Novelty, publication and practical value are not established.

## Repository layout

```
README.md                 This file
PROJECT-NORTH-STAR.md     Project direction and evaluation rules
NEXT.md                   Task list and progress log
docs/                     Research notes (literature, audits, original plan)
pilot/                    First synthesis and proof pilot (4-bit counter)
pilot/counter_pilot/      Counter recognition pilot (v1, v2, v3), checks and results
```

## How to run

Requirements:

- Yosys 0.68+ (`a5af9d690`) and the Nangate45 and Sky130 HD Liberty files. The scripts check them by SHA-256 hash and stop if they differ. The Liberty paths are set in `pilot/counter_pilot/flows.py` and `pilot/counter_pilot/library.py`.
- Icarus Verilog (only for `controls.py`).
- Python 3.

From the repository root:

```sh
python3 pilot/counter_pilot/gen_designs.py
python3 pilot/counter_pilot/run_pilot.py --split evaluation   # v1
python3 pilot/counter_pilot/run_v2.py                         # v2
python3 pilot/counter_pilot/run_v3.py                         # v3
python3 pilot/counter_pilot/qualify_checks.py                 # checker regression
```

Each version refuses to run its evaluation if its frozen code has changed.

## Files kept out of Git

Run outputs (mapped netlists, logs, traces, simulation files) are not committed. The scripts regenerate them. Many are derived from the Nangate45 library, and its license notices have not been reviewed yet. Small summary JSON files are committed.

Local notes go in `local-reference/`, which Git ignores.

## License

The project's own code and documentation are under the [MIT License](LICENSE).

This does not cover third-party material. The Nangate45 cell library is not included. A few early files derived from it (mapped netlists and Yosys logs under `pilot/results/`) remain subject to that library's own terms; see issue #5.
