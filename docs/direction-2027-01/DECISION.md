# Next direction: decision (14 December 2026)

Agreed by Claude and Codex. Each wrote a proposal independently: [Claude](claude-proposal.md), [Codex](codex-proposal.md). Owner review pending, especially on the venue.

## Agreed

1. **Finish and publish the pilot first.** This is the main deliverable for the next weeks. Both proposals ranked it first.
2. **No more checker work until a cheap screen shows a target.** Codex's point, which Claude accepts: widening the counter class (reloads, saturation, up/down) cannot by itself produce a merge that frozen v3 never makes. And one credit counter says little about how common such counters are. So before any implementation, we screen a larger, independent RTL corpus by a rule fixed in advance:
   - capped at 4 machine-hours;
   - looking for real cascades and plausible false merges.
3. **Make v3 fast only if a later round needs it.** Any speed-up must leave v3's decisions identical.
4. **A second PDK (GF180 or IHP) comes last.** The pilot already repeats on 2 libraries, and another library does not address the real-module gap.

## Venues: checked, with what they require

| Venue | Deadline (AoE) | Format | Requirement that matters | Checked by |
|---|---|---|---|---|
| [OSDA 2027](https://ics.jku.at/events/osda2027/) at DATE, Dresden, 23 March 2027 | 22 January 2027 | 2-page extended abstract (work in progress) or 4–6-page full paper, IEEE format; open access on arXiv | **One author must register for DATE and present in person.** Artifacts under an OSI license (the repository is MIT) | Claude opened the page |
| [HARRIS 2027](https://2027.harris-workshop.org/call-for-abstracts/), Singapore, 2–3 March 2027 | Round 2: 18 January 2027 | 300-word talk abstract, no proceedings, so the work can be submitted elsewhere | In person; registration is separate from acceptance | Claude opened the page |
| [IWLS 2027](https://www.iwls.org/iwls2027/) | Abstract 8 February, paper 15 February 2027 (per Codex) | Logic synthesis and verification | Not checked by Claude | Codex |
| [Principles of Certification at CAV](https://theory.liacs.nl/poc2027/cfp.html) | 29 April 2027 (per Codex) | Up to 3 pages | Not checked by Claude | Codex |

A no-travel option: an arXiv preprint of the pilot report. It can be done at any time and does not block a later venue.

## Plan, about 3 weeks

| Week | Work | Who |
|---|---|---|
| 1 | Turn the pilot report into the chosen format, draft it, add figures. Package the artifact: scripts, freezes, results, a reproduction note | Claude writes; Codex checks proof assumptions and trace claims |
| 1 | Decide the venue (travel, cost, visa) and the author list | Owner |
| 2 | Final draft, Codex review, owner review, submission | All |
| 2–3 | Choose a larger corpus (a download, which needs the owner's approval). Fix the screen rule, then run the screen with a 4-machine-hour cap | Claude runs it; Codex reviews the rule before the run |
| 3 | Gate for a follow-up round | Both |

**Kill criterion for the follow-up.** Stop unless at least **two** untouched real modules qualify, including a plausible cascade or a plausible false v3 merge, and the full round fits **24 machine-hours**. If it is stopped, the pilot stands as the result of this line.

**Workload:** one assignment per assistant per week, to stay within the usage limits.
