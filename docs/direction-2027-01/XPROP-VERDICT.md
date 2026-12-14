# Verdict: reset and X diagnosis (14 December 2026, draft, not committed)

Sources: [Claude's notes](claude-lit-xprop.md) (Consensus, abstracts only) and [Codex's notes](codex-lit-xprop.md) (live web search). Claude has not opened Codex's links.

## What already exists

- **Research (2003–2022):** finding uninitialized registers (2003); formal reset-nondeterminism analysis on an industrial design (Chou, DATE 2010); real-vs-false X with SAT (Becker 2015); safely removable resets (DATE 2016); proving outputs don't depend on the power-up state (Moroze 2021).
- **Commercial:** Questa Check X, Jasper XPROP and SEC, VC Formal FXP, VCS X-merge, Real Intent Ascent XV (covers RTL and netlist), Verdi XRCA (root-cause tracing; Intel reported debug falling from about 6 hours to 30 minutes).
- **Open source:** Yosys `xprop`, SymbiYosys, Icarus four-state simulation, and **Jacquard**, which already traces and replays candidate gate-level X sources. That is the closest open tool.
- **Startup:** Tapeout Labs claims reset and X checks.

## What is left (not found in sources checked)

A single open workflow that:
1. links a suspicious mapped flip-flop or reset path back to its RTL line;
2. replays two different power-up states with the same inputs, to show the difference;
3. confirms the cause by repairing it and re-running;
4. or proves that the outputs don't depend on the power-up state after N cycles.

## Agreement and disagreement

- **We agree:** the basic idea is covered. What's left is putting known pieces together in open tools, not a new method.
- **Codex:** run the 1-week pilot. The workflow above is a credible 4–8 week tool paper.
- **Claude:** more cautious. Jacquard already does much of step 2 at gate level, so the margin may be small. A tool paper is realistic, but a research-method paper is not. The startup case ("run on each synthesis build") has no confirmed buyer.

## Pilot, if run (1 week)

- Designs: PicoSoC `simpleuart` and the OpenCores I2C core, two mappings each, plus clean controls.
- Seed 8 faults: missing, miswired or wrong-value resets.
- Baselines: Jacquard, and Yosys `xprop` + SymbiYosys + Icarus.
- Starting code: `pilot/counter_pilot/reset_proof.py`.
- **Kill** if fewer than 6 of 8 are correctly localized and replayed across both mappings, or if the baselines give the same evidence.
