# Shortlist of industry pain points (14 December 2026, draft, not committed)

Claude and Codex each wrote a list independently: [Claude](claude-pains.md), from knowledge only, and [Codex](codex-pains.md), with web checks. Claude has not yet opened Codex's links, so tool and startup facts are as Codex reports them.

## Where we agree

- **No:** broad netlist or Trojan auditing (crowded, and the Trojan idea is prior work); LLM assertion writing (crowded).
- **Equivalence after late changes:** good fit, but weak startup potential. The open tool EQY already exists, and YosysHQ Tabby, Synopsys Formality and others sell it.
- **Explaining failing formal checks:** fine as a feature, weak as a company. It's crowded (VC Formal debug, the startup ChipAgents), and a 2025 paper (FVDebug) already exists.

## Where we disagree

- **CDC/RDC checks.** This was Claude's top pick. Codex found open-source prototypes that already exist, so Claude's "no open checker" assumption was wrong:
  - `clockcross` does structural CDC and RDC checks;
  - Open Formal CDC gives proofs and counterexamples, and covers some RDC.

  It moves down to third.
- **Codex's top pick, which Claude had missed:** diagnosing **unknown (X) values after reset**. This means finding which flip-flop or reset path leaves a chip in an unknown state after reset, with a replayed trace that shows it.

## Shortlist, ranked

| Rank | Problem | Pain | Gap in open tools | Fit with what we have | Startup | Main competitors |
|---|---|---|---|---|---|---|
| 1 | **Reset-initialization (X) diagnosis**, RTL to gates | high | medium | **high** (reset semantics, replayed traces, netlist proofs) | medium | Siemens Questa Check X; startup Tapeout Labs; Yosys `xprop` as an open baseline |
| 2 | **Rechecking connectivity after IP integration changes** | high | medium | medium | medium | Agnisys; Tapeout Labs |
| 3 | **Reset-domain crossing (RDC) waiver triage with replayable evidence** | high | medium | medium | medium | Real Intent, SpyGlass; open: clockcross, Open Formal CDC |

Ranks 1 and 3 both come down to "making reset verification trustworthy", which is where our pilot work is strongest.

## Proposed next step: a 1-week feasibility check on rank 1

1. Take two public blocks (from the OpenROAD design sources we already have).
2. Seed 8 known initialization faults, for example a missing reset or a reset on the wrong domain.
3. Compare: does our paired, replayed trace pin down the responsible flip-flop, compared with plain Yosys `xprop`?
4. **Kill** if we isolate the cause in fewer than 6 of 8 cases, or if `xprop` already gives the same evidence.

## Still unknown

- **Who would pay.** Codex reports that a startup (Tapeout Labs) and a big vendor tool already cover this. That shows demand, but it also means competition.
- **The novelty of rank 1** needs a proper literature check before any building, as the Trojan case taught us.
- **The fastest reality check is to ask 1–2 working verification engineers** how much time reset and X issues cost them.
