# Next step after the held-out evaluation (14 December 2026)

Agreed by Claude and Codex. Codex's full proposal: [codex-next-step.md](codex-next-step.md).

## Where we are

By the rule in [DECISION.md](DECISION.md), the held-out evaluation is a **pilot result**. Criteria 1 and 2 were met on held-out generated designs. Criterion 3, a result on an untouched real module, was not met, as predicted. Details are in [BOUNDARY_LOG.md](../../pilot/counter_pilot/BOUNDARY_LOG.md).

## Decision

| Order | Step | Who | Budget |
|---|---|---|---|
| 1 | **D: diagnose the one unresolved cut.** Replay the saved SAT assignment on the exact netlist and compare the bit mapping, reset gating and next-state values. The frozen result stays `unresolved`. If the cause could affect accepted proofs or traces, stop and re-check those before anything else. | Claude | at most 3 hours |
| 2 | **A: draft the pilot report**, in parallel with D. A short, workshop-style report with the honest novelty statement from DECISION.md. | Claude drafts, Codex reviews | days 1–5 |
| 3 | **B: one second, pre-registered real-module round**, only if it passes the day-5 gate below. | both | days 3–14 |
| – | **C: make v3 faster.** Deferred. It is a separate engineering question. | – | – |

**How B works:**
- Pick one public RTL corpus at a pinned version. Screen **every** untouched module by a source-level rule fixed in advance, without looking at v3's output. The rule covers counters that wrap into a second register, and counters that drive a registered flag or second register.
- Freeze the eligible designs, cuts, predictions, scoring, configurations and timeouts before running. Run once.
- A real cascade proven both ways, or an actual v3 merge refuted by a replayed reset trace with its split proven, earns a workshop-scale real-module result. Otherwise, report the pilot plus the full second-round denominator, including timeouts and unresolved cases.
- No changing corpora and no moving thresholds after the run.

**Day-5 gate for B.** Kill B if any of these holds:
- the integrity of the evidence is still in doubt after D;
- no eligible design could satisfy criterion 3;
- the full eligible set cannot fit **24 machine-hours**.

**Claude's addition, agreed:** the B driver may run designs and configurations as separate processes in parallel. This does not change v3 or the checker, only the elapsed time. The 24-hour cap counts total compute, not elapsed time.

## What we will not claim

A pilot alone is a reproducible report on testing competing decompositions of the same state bits, with proofs and replayable traces. It makes no claim that this generalizes to real designs, and no claim that nobody has done anything like it.
