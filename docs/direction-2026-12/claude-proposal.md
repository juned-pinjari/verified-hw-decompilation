# Claude's proposal for the next 1-2 weeks (12 December 2026)

Draft for discussion with Codex. Not a decision.

## Where we are

- Method: a SAT-based counter recognizer that lifts gate netlists to RTL, every lift proven equivalent. As a *method* this is not new (Subramanyan 2014, Gascon 2014; verified lifting in LOCA, RTLREX).
- Robustness question: across 2 libraries x 2 mappings we saw no difference in recovery decisions. For an exact functional method this is close to "by construction" at the cone level; structural methods (`extract_fa`) did change with mapping. LaDA already did a deliberate synthesis-factor study (clock gating) for DANA, so "a robustness study" alone is likely incremental.
- What the last two evaluations actually taught us: **every remaining error is a word-boundary decision**, and several of these "errors" are not errors in behaviour:
  - `fresh_baud` `{b, s}`: `b` steps exactly when the 3-bit `s` wraps, so the pair *is* a 7-bit counter behaviourally. The source says two registers; the netlist cannot tell.
  - `ByteCnt[5:1]`: a genuine +1 counter inside an out-of-definition register.
  - Bits removed by synthesis (MULTI.md), registers renamed or merged.
  - Yet register-grouping papers (DANA, ReIGNN, Register Aggregation, LaDA) score against **one** source-name labelling with NMI/purity.

## Proposal: "Which register words can a netlist determine?" — identifiability-aware ground truth

Question: when a method's grouping disagrees with source names, how often is the method wrong, and how often is the source labelling not determinable from the netlist's behaviour?

1. **Define** the set of *admissible* word decompositions of a netlist for a stated class (start: counters under our R1/R2 definition, plus plain registers/shift registers if time allows): every partition into words that each satisfy the class predicate, proven by SAT, with the lifted design proven equivalent.
2. **Compute it** exactly or bounded (cascades, adjacent wrap bits, sub-words) with the existing solver machinery; report when enumeration is incomplete.
3. **Re-score** with set-valued ground truth: a grouping is *correct*, *admissible but not the source's*, or *wrong*. Measure on our 26 + 4 real modules and generated cases, all 4 configurations.
4. **Show the effect on evaluation**: how many of our "misses" and "false positives" become admissible; how NMI-vs-names would rank methods differently. If HAL/DANA later becomes available, apply the same re-scoring to DANA.

Deliverable: a short paper-style note + released scripts: "name-based ground truth over/under-counts errors by X% on these cases", with every admissible alternative carrying a proof.

## Why this might be new (calibrated)

I have not seen, in the papers we read, a grouping evaluation that defines ground truth as a formally checked *set* of behaviourally admissible decompositions. The SoK criticises idealised assumptions but does not propose this. This needs a targeted literature check (identifiability, "ground truth" in register grouping/word identification, e.g. Tashjian 2015, ReBERT, HWRE-Bench's controls) before any novelty claim.

## Risks

- May be judged a scoring tweak unless the numbers are large or rankings change.
- Admissibility depends on the chosen class (counters); with a richer class almost anything is "admissible". Must fix the class in advance.
- Enumeration may blow up on wide designs; needs bounds and honest "incomplete" reporting.
- Without a second real method (DANA) the "rankings change" claim cannot be tested in 2 weeks.

## Alternatives considered

- B. Word-boundary heuristics v4 (trim on reset mismatch, wrap-bit rule): useful engineering, not new.
- C. DANA library-cell study (LaDA counterpart): needs HAL build (not approved), likely incremental.
- D. LLM method (LOCA-style) under our checks: needs API cost, LOCA code not public.

## 2-week plan if chosen

Days 1-2 literature check + freeze class definition and manifest. Days 3-6 admissible-set computation + tests. Days 7-9 re-score all existing results (no re-running methods). Days 10-12 fresh cases, write-up. Freeze before any fresh run.
