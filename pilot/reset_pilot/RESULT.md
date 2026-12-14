# Reset-regression pilot: result (14 December 2026)

**Decision: STOP.** Kill condition 2 in the [protocol](PROTOCOL.md) was met: a baseline (B1, plain Icarus X simulation) did as well as our workflow, with no more false alarms.

## Frozen run

There are 8 planted reset faults in three small ORFS designs (spi, uart_tx, uart_rx). Each fault was checked in two Nangate45 mappings, alongside 4 controls. The code and protocol are pinned by [FREEZE.json](FREEZE.json). The raw rows are in [results/evaluation.json](results/evaluation.json) and the scoring in [results/score.json](results/score.json).

| Tool | Success (both mappings) | Detected | Localized + repair confirmed | Evidence replayed | False alarms on controls |
|---|---|---|---|---|---|
| Ours (PDR proof + replay + patch localization) | **8/8** | 8 | 8 | 8 | none |
| B1: Icarus X simulation, 5 random seeds | **8/8** | 8 | 8 | 8 | none |
| B2: Yosys `xprop` + bounded `sat` | 7/8 | 8 | 8 | 7 | C1 (unmodified spi) |

- Every tool blamed exactly the planted register in every case.
- Our proofs took under 0.5 s each.
- B2's false alarm on spi is X-pessimism (see [LOG.md](LOG.md), item 7).
- B2 missed evidence on F1 (default mapping). Its trace failed at frame 2 on `done` and `dout`, and no concrete start state reproduced the divergence.

## What this means

- On simple, single-register reset faults, **five runs of plain random X simulation already find, localize and (with our repair step) fix every fault**. Our formal proof adds certainty (a proof of "no regression" on the controls; a guaranteed trace) but did not change any outcome here.
- The one measurable advantage over an X-based formal check (B2) was avoiding a false alarm caused by X-pessimism. That is real but small, and it is already known in the literature and in commercial tools.
- **Limits of this pilot:**
  - three small designs;
  - faults visible within one or two cycles;
  - Jacquard not compared.

  Faults that need long or rare input sequences to show up could favour proofs over random simulation, but this pilot was not designed to test that, and the stop rule was fixed in advance.

## What was built (reusable)

- A harness that compares a reference RTL and a mapped netlist from corresponding arbitrary power-up states, with ABC `scorr`/`pdr` and replay in Icarus.
- Patch-based localization and a generic reset repair with irredundancy checks.

These are in `rr.py`, `baselines.py` and `run.py`.
