# Literature check: reset initialization and X diagnosis (Claude, 14 December 2026, not committed)

Written before reading Codex's check. Source: one Consensus search (29 results, abstracts only). Rated on what the abstracts say.

## This is an old, established problem

| Work | What it does |
|---|---|
| Saha et al., ASIC Conference **2003** | Formal techniques (BDDs with constant propagation) to **identify uninitialized registers** in SoC designs |
| Khasidashvili et al., **2003** | SAT-based sequential equivalence using three-valued (X) modelling, with X as the reset state |
| **Chou et al., DATE 2010**, "Finding reset nondeterminism in RTL designs" | Scalable **formal X-analysis** for designs that reset only some registers. Partitioning plus waveforms as stimulus. Found **3 real bugs** in an industrial design. This is the closest academic match to our idea |
| OneSpin, FMCAD **2010** | Commercial 4-state (X/Z) formal analysis that detects X-propagation from uninitialized registers |
| "Addressing the Challenges of Reset Verification in SoC Designs", **2015** (DVCon-style) | Static analysis, X-propagation simulation and formal, combined into one reset-verification flow, used on a customer design |
| Hu et al., ATS **2020**; Blackstone et al., **2020** | A unified formal model for X-propagation and taint. Proves that gate-level X-propagation is equivalent to precise information-flow tracking |
| Borchers, AERO 2024 | Shifting the reset state to help formal checks finish |

So formal detection of uninitialized registers and X leaks dates back over 20 years. It is sold by the big vendors (Questa Check X, Jasper and VC Formal X-propagation apps, per Codex), and at least one startup claims the area.

## What might still be open (hypotheses only)

- **Open-source tooling** for this is thin. Yosys `xprop` exists, but I found no paper evaluating an open flow for reset/X diagnosis on gate-level netlists.
- **Gate level after synthesis:** synthesis can change X behaviour ("X-optimism" in RTL simulation vs real gates). Older work is mostly at RTL.
- **Evidence per finding** (a replayed trace, or a proof that the design is fully initialized after N cycles) seems standard in the commercial formal tools, so it is **not** a novelty by itself.

## My reading

- **For a paper:** novelty looks **weak**. The core idea (formally find uninitialized state and X leaks) is 2003–2010 work, and it's commercial. An undergraduate paper would have to be an **open-source implementation plus evaluation**: "how far does an open Yosys flow get on reset/X diagnosis compared with ...". That's a tool or workshop paper, not a new method.
- **For a startup:** the need is proven, because vendors sell it, but we'd be competing with Siemens, Cadence and Synopsys apps plus a startup. The realistic niche is an **open-source tool for the open-silicon community** (SKY130, IHP, GF180 shuttles), where commercial licences are out of reach. That's a community or open-core project, and a paying market is unproven.
