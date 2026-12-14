**Finish the pilot and target OSDA’s two-page work-in-progress track.** In `docs/boundary-pilot-report.md`, two criteria passed on held-out generated designs. The real-module criterion remains unmet, and `docs/direction-2026-12/GATE.md` records why round two stopped before running v3.

### Independent ranking

1. **Finish and submit.** A proof of both decompositions and a replayable trace refuting an actual v3 merge make a reproducible pilot. The small, generated-heavy evaluation limits the claim.
2. **Screen a larger, independent RTL corpus first.** Freeze the corpus version and eligibility rule before screening. Look for genuine cascades and plausible false merges. This cheaply tests whether another round has a worthwhile target. The screen can miss cases, so record exclusions.
3. **Widen the class if the screen passes.** Stage constant reloads, saturation, and up/down behavior. These cover more realistic counter behavior, but looser templates can admit bad merges. Use the exposed `space_avail_top` for development, then preregister a fresh round with a frozen candidate proposer, cuts, proof assumptions, and timeouts.
4. **Make v3 scale if runtime blocks that round.** TIMER32 took 124,611 solver queries per configuration. Reusing a solver could cut runtime, but verify that decisions stay identical.
5. **Add another process design kit (PDK) last.** GF180 or IHP would broaden mapping evidence. The pilot already uses Nangate45 and Sky130 HD cell libraries, and another mapping leaves the real-module gap open.

### Where Claude and I differ

I drafted the ranking before opening `docs/direction-2027-01/claude-proposal.md`. We agree on submitting first and deferring another PDK. I’d gate widening **before implementation**. One eligible credit counter outside class C shows a coverage gap, but gives little evidence about how common it is. Widening the checker alone also cannot produce a merge that frozen v3 never proposes.

### Published 2027 deadlines

- **HARRIS** — January 18, AoE. Hardware reverse-engineering talk abstract, no proceedings. [Call for abstracts](https://2027.harris-workshop.org/call-for-abstracts/)
- **OSDA at DATE** — January 22, AoE. Two-page work-in-progress abstract. Requires in-person presentation and openly licensed artifacts. [Call for papers](https://ics.jku.at/events/osda2027/)
- **IWLS** — February 8 abstract, February 15 paper, both AoE. Logic synthesis and verification. [Workshop dates](https://www.iwls.org/iwls2027/)
- **Principles of Certification at CAV** — April 29. Up to three pages, with a fit for independently replayed witnesses. [Call for papers](https://theory.liacs.nl/poc2027/cfp.html)

### Three weeks

- **Week 1:** Claude drafts the OSDA abstract and packages the artifact. Codex checks proof assumptions and trace replay. Juned checks licensing and attendance.
- **Week 2:** Finalize the submission package. Cap the preregistered source screen at four machine-hours.
- **Week 3:** Kill the follow-up unless two untouched modules qualify, including a plausible cascade or false-merge test, and the full round fits 24 machine-hours. If it passes, freeze the experiment. Keep one assignment per assistant per week.

No repo files changed.

