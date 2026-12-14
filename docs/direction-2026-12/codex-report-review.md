1. **Must-fix** — `docs/boundary-pilot-report.md:51,78,90–91`. All 544 proof records passed from all-zero initialization. Only 228 also passed matched-state and reset-based checks. For the other 316, those checks were inconclusive and inapplicable, respectively. The 28 source proofs use prepared RTL with initialization attributes removed.

2. **Must-fix** — `docs/boundary-pilot-report.md:46–50,93`. All 24 saved traces replayed from the solver start, all-zero, all-one, and eight randomized starts for flops without modeled asynchronous reset. Say “agreed across tested starts.” Reset can stay asserted or recur after the first edge. Reported edges are first violations in the saved traces, with no minimality guarantee.

3. **Must-fix** — `docs/boundary-pilot-report.md:83,86,88`. The down cascade is **3+5 bits**. State that the independent-counter split passed at bit 4. For SPI, v3 recovered five low bits of six-bit `shift_count`. The manifest used all six, and the missing top-bit carry explains the failed intended split.

4. **Must-fix** — `docs/boundary-pilot-report.md:113`. “About 5 per design” contradicts the earlier v3 evaluation’s 17,145 queries across 40 configurations, about 429 per configuration. Separate the 3,517 membership queries from trace searches and equivalence proofs. Avoid generalizing checker cost from this set.

5. **Must-fix** — `docs/boundary-pilot-report.md:10–11,31–40,97,117`. Distinguish transition counterexamples, structural mismatches, and proven absence of carry. Specify one clock edge and one direction shared by both slices. A one-bit flag gives Boolean compatibility. Illustrate sticky overflow with `0x1f → 0x10` at the second wrap. A nonzero load can disqualify one form while leaving the other admissible.

6. **Should-fix** — `docs/boundary-pilot-report.md:7,27,125–130`. All 20 fresh v3 misses involved boundaries, including four chain rejections. Narrow the literature claim to named reference-grouping evaluations and remove ReIGNN from that list. “We found no such controlled comparison in the sources checked. This pilot is workshop-scale at best.”

7. **Should-fix** — `docs/boundary-pilot-report.md:55–78,109`. Disclose the outer two-hour limit removal during the same run. Summarize the two qualification designs and their exclusion from held-out totals. Count designs once. Identify the unresolved `TMR`+`TMROV` cut 1 upper slice and qualify the parser audit as covering saved boundary queries.

8. **Should-fix** — `docs/boundary-pilot-report.md:119–121,134–145`. “Untouched” means previously unevaluated, with source inspected for selection and manifest chains. Restore all three second-round gates from `docs/direction-2026-12/NEXT-STEP.md:24`. Give regeneration commands, pinned input locations, and disclosure that raw logs and mapped artifacts are Git-ignored.

9. **Minor** — `docs/boundary-pilot-report.md:3,23,45`. Define a gate netlist, counter wrap, RTL, and SAT on first use. Move AI collaboration details to a contribution disclosure.

