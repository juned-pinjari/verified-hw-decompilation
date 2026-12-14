# Industry pain points: Claude's list (14 December 2026)

Written before reading Codex's list. This comes from my own knowledge, without a fresh literature search, so every "gap" below is a **hypothesis to check**, not a finding.

**Goal:** a publishable paper that could become a startup. Each pain point is rated on:
- **Pain:** do engineers lose real time or money?
- **Gap:** is the current fix weak, especially in open-source flows?
- **Fit:** does it use what we have (Yosys, ABC, SAT, equivalence proofs, reset semantics)?
- **Startup:** would someone pay?

## 1. Clock- and reset-domain crossing (CDC/RDC) checks for open-source flows

- **Pain:** CDC and reset bugs are a classic cause of silicon failures, and they are hard to catch in simulation. Commercial checkers exist (Synopsys SpyGlass, Siemens Questa CDC, Cadence Conformal), but they are expensive and closed.
- **Gap (hypothesis):** I know of no mature open-source CDC/RDC checker for Yosys/OpenROAD users, who are growing in number (SKY130, IHP, GF180 shuttles). Formal evidence for each finding, meaning a replayed failing trace or a proof of safety, could be a selling point.
- **Fit:** high. The reset semantics, async-reset modelling and replayed traces from the pilot transfer directly.
- **Startup:** plausible as an open-core tool for the open-silicon community and small chip teams. The paying market is uncertain.
- **Risk:** academic CDC work exists; it needs a literature check.

## 2. Equivalence checking after late design changes in open-source flows

- **Pain:** after clock gating, retiming, scan insertion or late fixes (ECOs), teams must show that the netlist still matches the RTL. Commercial LEC tools (Formality, Conformal) are standard, and open flows have weaker coverage.
- **Gap (hypothesis):** open tools exist (Yosys `eqy`, others), but *sequential* changes (retiming, clock gating) are hard.
- **Fit:** high. Equivalence and PDR are what we already do.
- **Startup:** moderate. It's needed, but YosysHQ already sells a commercial suite.
- **Risk:** the space is active and close to YosysHQ's own products.

## 3. Explaining failing formal checks

- **Pain:** when an equivalence or property check fails, engineers spend hours understanding the counterexample: which signals matter, and where the bug is.
- **Gap (hypothesis):** counterexample minimization and root-cause localization exist in research, but are weak in open tools.
- **Fit:** medium. We handle and replay counterexamples already.
- **Startup:** possible as a feature, less as a company.
- **Risk:** commercial tools have debuggers, and it's partly UI work.

## 4. Auditing third-party IP received as gates

- **Pain:** integrators get hard IP or netlists from vendors and cannot easily check what is inside: hidden features, licensing, Trojans.
- **Gap:** partly covered. Netlist reverse engineering (DANA, our lifter, LOCA, RTLREX) and Trojan detection exist, so we have just seen how crowded this is.
- **Fit:** high, but **novelty is low**, as the Trojan check showed.
- **Startup:** mostly defense and government, a small market.

## 5. Writing assertions and properties for formal verification

- **Pain:** writing SVA properties is slow and needs experts.
- **Gap:** crowded. Many recent LLM-for-assertions papers exist, and some startups already work on it.
- **Fit:** low to medium.
- **Startup:** real demand, but crowded.

## My ranking

1. **CDC/RDC for open-source flows.** Best fit with what we have, a clear pain, and a possibly open gap. Literature check first.
2. **Sequential equivalence after late changes.** Good fit, but YosysHQ competes directly.
3. **Counterexample explanation.** Smaller, but could be a paper.

Items 4 and 5: no.
