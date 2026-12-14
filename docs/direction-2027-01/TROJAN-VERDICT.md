# Time-bomb Trojan detection: literature verdict (14 December 2026)

Claude and Codex searched separately: [Claude's notes](claude-lit-trojan.md) (Consensus, abstracts only) and [Codex's notes](codex-lit-trojan.md) (live web search). This note combines them.

## The idea is mostly taken

Codex found prior work that Claude's search missed. It covers most of the idea:
- **Nahiyan et al., ITC 2017.** Already detects **counter-triggered Trojans in synthesized netlists** by recovering state machines, and extracts activation sequences. It also documents a bounded formal check **missing a long-delay counter**.
- **Subramanyan et al., 2014** (also WordRev, 2013). Already recover counter words. The 2014 paper recovered the Trojan counter in `oc8051` and its trigger logic.
- **Bomberman, S&P 2021.** Targets ticking time bombs directly, including distributed counters, using simulation.
- **Duque Antón et al., DATE 2024.** Formal detection, at RTL, of every sequential Trojan in the Trust-Hub accelerators.
- **Formal trigger activation:** Cruz et al., 2018, with model checking plus ATPG.
- **Formal trust properties:** Rajendran et al., 2015–16; Hu et al., 2016.

So "find hidden counters and show how to fire them" is **not new**, at either RTL or gate level.

## What is left, narrowly

Not found in the sources we checked: a **gate-level** method that, for each recovered counter trigger, gives evidence checked against the original gates, in one of four forms:
- a replayed trace from reset that fires it;
- a proof that it cannot fire within k cycles;
- a proof that it can never fire;
- an honest `unknown`.

The real technical question is this. When the trigger sits far away (count 2^20 or more), does **reasoning about the recovered counter word** resolve more cases, or resolve them faster, than **bit-level model checking of the same trigger** with the same time budget? Nahiyan et al. report that a bounded check missed exactly such a case, which is why the question matters. But modern unbounded checkers (IC3/PDR, which we already use through ABC) may handle many counter cases anyway.

## Usefulness for industry, honestly

- **Value:** evidence (a firing trace, or a proof that the trigger cannot fire) is more useful to an engineer than another "suspicious gate" score. Gate-level ML detectors report low precision (around 48% in a 2026 comparison).
- **Caution:** Di Natale et al. (ETS 2026) find that documented, reproducible Trojan incidents in real chips are extremely rare. And reachability alone cannot show that something is malicious, because benign timers fire too.

## Recommendation

**Do not start a full project yet.** Run one small, decisive experiment first, at most 1 week:
1. Build 10–20 small gate-level test designs with counter triggers:
   - triggers that fire near and far from reset (count 2^4 up to 2^24);
   - triggers that can never fire;
   - benign timers.
2. On each, compare:
   - (a) bit-level checking with ABC `bmc` and `pdr`, which we already have;
   - (b) a word-level method built on our counter recovery.

   Use the same time limit and record, per trigger: fired (with a replayed trace), proven unreachable, or unknown.
3. **Kill criterion:** if bit-level PDR/BMC already resolves the same cases about as fast, the word-level angle adds nothing, and we stop this line.

If (b) clearly wins on deep triggers, a 3–6 week project follows. It would use Trust-Hub, TRIT or open gate-level counter benchmarks (Trust-Hub needs the owner's free account), and compare against Nahiyan and Bomberman.
