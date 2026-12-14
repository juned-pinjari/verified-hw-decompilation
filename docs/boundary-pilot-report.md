# One counter or two? Checking counter boundaries in gate netlists with proofs and replayable traces

*Pilot report, draft 2, 14 December 2026. Revised after a review by Codex ([review](direction-2026-12/codex-report-review.md)).*

## Summary

A *gate netlist* is a circuit after synthesis: logic gates and flip-flops, with the original register names and structure mostly gone. Reverse-engineering tools try to recover higher-level descriptions (RTL, the register-transfer level that designers write) from it. One common target is the **counter**, a group of flip-flops whose value goes up or down by one. A counter *wraps* when it passes its last value: from all ones back to zero when counting up, or from zero to all ones when counting down. To recover counters, a tool has to decide where one counter ends and the next begins.

Our own counter recognizer (v3) failed on held-out designs mostly at this point. All 20 targets it missed involved word boundaries:
- two counters merged into one;
- a counter merged with a flag;
- a chain rejected as a whole (4 of the 20).

Scoring against source register names cannot settle whether a merge is wrong. A carry cascade, where one counter's wrap drives the next one, really can be described either way.

We built a checker that answers a narrower question. Take a word of flip-flops and a proposed cut inside it. Does the netlist's behaviour admit **one counter**, **two counters**, **both**, or **neither**? Every answer comes with evidence:
- each accepted form is proven equivalent to the mapped netlist;
- each rejected form comes with its reason: a counterexample (and where possible an input sequence from reset that reaches it, replayed independently), a proof that the needed carry cannot happen, or a structural mismatch.

We fixed the definition, the test cases, the predictions and the checker in advance, then ran the held-out set once. The results:
- On held-out generated designs, the checker proved both forms on carry cascades.
- It refuted a wrong merge that frozen v3 actually made (a counter and its sticky overflow flag), with a replayed reset trace, and proved the correct split.
- On two real modules not used before, v3 made no wrong merge, so there was nothing of v3's to refute. We had predicted this.

By the success rule we wrote before running, this is a **pilot result**: two of three criteria are met, and the real-module criterion is not.

## 1. The problem

Counter boundaries are often ambiguous. A 3-bit counter whose wrap enables a 5-bit counter behaves exactly like one 8-bit counter. A counter plus a flag that changes only on wrap may or may not behave like a wider counter. That depends on what the flag does.

Several register-grouping methods are evaluated against one reference grouping taken from the source (DANA, LaDA, Register Aggregation), and prior work notes that such references are ambiguous:
- Meade et al. (2018) discuss multiple plausible word partitions;
- DANA (Section 5.4) calls a merged register "not wrong" despite low purity;
- Register Aggregation reports behaviour-preserving merges beyond the source declarations.

In the sources we checked, we found no controlled comparison of two competing decompositions of the same state bits in which each verdict is backed by a proof or a replayable trace. This pilot is workshop-scale at best. It is not a claim that nobody has done anything like it.

## 2. The checker

**Counter class.** We use a deliberately narrow class, called class C. Take a word W of flip-flops, least significant bit first. All bits use the same clock edge, and the word has one direction s = +1 (up) or -1 (down). Every other signal is left free: all inputs and all other flip-flops, in any state. W is a class-C counter if:
- **Step rule:** from every value q, the next value is q (hold), q + s modulo 2^|W| (count) or 0 (clear), with the word's asynchronous reset inactive;
- **Carry witness:** some input makes the word carry into its top bit (01…1 → 10…0 when counting up);
- **Shared reset:** all bits share one asynchronous reset net and polarity, or none has one.

A one-bit word passes the step rule trivially. Its result is labelled *Boolean compatibility* and is not counted as counter evidence.

**Verdicts.** For a word B and a cut k into a lower slice L and an upper slice U, both slices use B's clock edge and direction:
- *merge* is admissible if B is in class C;
- *split* is admissible if L and U each are.

That gives four verdicts: `merge-and-split`, `split-only`, `merge-only` and `neither`. If any query needed for a verdict is unknown, the verdict is `unresolved`, and an unresolved verdict never counts as a rejection. A load of a non-zero value can rule out one form while leaving the other admissible, so it does not by itself mean `neither`.

**Kinds of evidence**, reported separately:
1. *Structural rejection:* the bits do not share one clock edge or one asynchronous reset.
2. *No carry witness:* proven absent by the solver.
3. *Step violation from an arbitrary state:* the state found may be unreachable.
4. *Replayed reset trace:* a reachable violation.

**How evidence is checked.**
- Every query runs on a SAT solver (Yosys `sat`, which decides whether a logic formula can be satisfied).
- Every counterexample or witness the solver returns is re-evaluated on the netlist. If it does not re-check, it becomes `unknown`.
- For a refuted merge, a bounded search from the declared reset looks for a reachable violation. The search applies one reset step, with the other inputs at 0. After that, every input is free for up to 40 steps, and that includes the reset input, which may stay asserted or be asserted again.
- A trace counts only if all of these hold:
  - it is complete;
  - its first step follows the reset protocol;
  - an independent replay of the netlist reproduces it from the solver's initial values.
- The replay is also run from 10 other starts: all-zero, all-one, and 8 random settings of the flip-flops without an asynchronous reset. The reported step is the first violation in the saved trace. It is not guaranteed to be the shortest.
- Every admissible form is written as RTL and checked for equivalence with the mapped netlist using three methods. A form is accepted if at least one method proves it equivalent and none finds a difference.

**Example: the sticky flag.** Write the merged word as {flag, 4-bit counter}. After the first wrap the word is 0x10. At the second wrap it goes from 0x1f to 0x10: the counter wraps, but the sticky flag stays 1. A 5-bit counter would go to 0x00, and hold or clear would give 0x1f or 0x00. So the merged word breaks the step rule. A wrap-toggled flag behaves differently, as section 4 shows.

## 3. How we kept ourselves honest

The steps ran in this order, with the definition, manifest and checker fixed by file hashes; the driver refuses to run if any of them changed:
1. the definition;
2. the manifest: test designs, cuts, settings and written predictions;
3. the checker;
4. the qualification checkpoint;
5. the held-out run, once.

The manifest freeze also pins the real source files, the Liberty files, the flip-flop models, Yosys and ABC.

**Qualification.** Two designs, used only for the checkpoint and excluded from the held-out totals:
- a carry cascade: both forms proven at every cut;
- a near-miss that v3 merges: the merge was refuted by a replayed reset trace and the split proven.

**Re-freeze before the held-out run.** Codex reviewed the frozen checker and found two blocking bugs:
- asynchronous resets were missing from the trace model;
- a trace could count without being reproduced.

We fixed these and the smaller findings, re-ran all development tests and the checkpoint (same outcome), and re-froze the checker. The first freeze and the first checkpoint are kept, and the change is disclosed. No held-out case had been run at that point.

**Development checks on the final code:**
- **Solver against brute force:** 251 of 251 verdicts agree, on small designs.
- **Admissible forms:** 67 of 67 proven equivalent.
- **Negative controls:** 14 of 14 proven inequivalent. These are wrong merges deliberately written as counters, to show the proofs can fail.
- **Asynchronous-reset tests:** 12 of 12 pass.

**During the held-out run.** The run was started under a 2-hour wall-clock limit on the shell command. We removed that limit while the run was in progress so it would not be cut short. The process, code, settings and freeze were unchanged.

## 4. Held-out results

The held-out set had 5 generated designs and 2 real modules from the OpenROAD-flow-scripts design sources: TIMER32 and spi_master, from the chameleon IPs. "Untouched" means that no earlier evaluation had used them. We did read their source to choose them and to list their register chains in the manifest. Each design ran on 2 cell libraries (Nangate45, Sky130 HD) × 2 mapping scripts, which makes 4 configurations. Each design counts once; the configurations only check that verdicts repeat.

| Design | What frozen v3 did | Checker verdict | First violating step in the saved trace | As predicted? |
|---|---|---|---|---|
| `bnd_wide`, one 9-bit counter | one word | both forms at all 8 cuts, proven | – | yes |
| `bnd_down_cascade`, 3-bit + 5-bit, counting down | merged into one 8-bit word | both forms at all 7 cuts, proven | – | yes |
| `bnd_toggle_flag`, 5-bit counter + flag toggled on wrap | merged into one 6-bit word | both forms at all 5 cuts, proven (the toggled flag acts as the next counter bit) | – | yes |
| `bnd_sticky`, 4-bit counter + sticky overflow flag | **merged into one 5-bit word** | **merge refuted**; split at bit 4 proven; other cuts neither | 35–40 | yes (we had not predicted whether v3 would merge it) |
| `bnd_indep`, two unrelated 4-bit counters | kept separate | each word proven; the manifest's merged 8-bit chain refuted; split at bit 4 proven | 1–6 | yes |
| TIMER32 | `TMR` and `clkdiv`, 32 bits each, kept separate | each word proven both ways at all cuts; manifest chains `clkdiv`+`TMR` and `TMR`+`TMROV` refuted, split at bit 32 proven | 1–19 | yes |
| spi_master | `clk_count` (8 bits) and the low 5 bits of the 6-bit `shift_count`, kept separate | each recovered word proven both ways; the manifest chain (`clk_count` + all 6 bits of `shift_count`) refuted, no admissible split, because the full `shift_count` stops at 31 and has no top-bit carry | 3–28 | yes |

Totals:
- 544 accepted forms. All passed the all-zero-initialization proof (PDR). 228 also passed the other two methods. For the other 316, the matched-state proof was inconclusive and the reset-based proof did not apply. None was found inequivalent.
- 28 of 28 source-to-netlist proofs were equivalent.
- 3,517 checker queries for class membership, 1 unresolved. Trace searches and equivalence proofs are counted separately.
- 24 reset traces: all complete, all reproduced by the replay, and in agreement across all 11 tested starts.

Verdicts repeated across all four configurations except at one cut. The first violating step varies by configuration.

**Against the success rule fixed in advance.**

| Criterion | Result |
|---|---|
| Both forms proven on a held-out cascade | met (`bnd_down_cascade`) |
| A replayed trace refuting a merge that frozen v3 actually makes | met (`bnd_sticky`) |
| One of the two on an untouched real module | **not met**, as predicted |

The real-module chains were refuted, but those merges came from our manifest, not from v3, so they do not count. Internal cuts of a single real counter are proven both ways, but they are not cascades.

**Predictions that missed.** We predicted no unresolved queries and identical verdicts on all four configurations. One cut missed both: TIMER32, Nangate45 default, the `TMR`+`TMROV` chain, cut 1, upper slice.
- **Cause:** a parsing bug. Yosys prints a 32-bit value with its top bit set as a negative decimal number. Our parser did not accept the minus sign, so it lost the model, and the re-check then turned it into `unknown`, as designed.
- **The model itself is valid:** re-read with the fix, it is a genuine counterexample, and the cut matches the other three configurations.
- **No other result is affected:** this bug can only lose a model, never create one. Among all saved boundary-query models, this is the only one affected.

The frozen result is left as recorded.

## 5. Cost

On TIMER32, the frozen v3 recognizer needed 124,611 solver queries per configuration, run one at a time. Its earlier evaluation averaged about 430 per configuration (17,145 over 40). On this design v3's random-sample screen almost never settles a candidate, so nearly every candidate goes to the solver. The held-out run took 17.4 hours, almost all of it in v3. In this run the checker's membership queries were few by comparison (3,517 in total). We do not generalize the checker's cost beyond this set.

## 6. Limits

- **Narrow class.** Counting is by ±1, with hold and clear-to-zero only. Words that load other values fail class C, which is not evidence against them in a wider counter definition.
- **Arbitrary-state queries are stronger than reachable behaviour.** That is why reset traces are reported separately. The trace search is bounded at 40 steps. A merge refuted only from an arbitrary state would be labelled as such; this did not happen in the held-out set.
- **Small held-out set.** 5 generated designs, written by us, and 2 real modules from one corpus, chosen after reading their source. The real modules gave no wrong v3 merge, so the main finding rests on a generated design.
- **Proof strength varies.** For 316 of the 544 accepted forms, the equivalence rests on one method (PDR from all-zero initialization). The 28 source proofs use RTL prepared with initialization attributes removed.
- **One recognizer.** We compared against our own v3, not against DANA or other published tools.
- **One synthesis tool.** The configurations come from 2 libraries and 2 mapping scripts of Yosys.

## 7. Related work

- Gascón et al. (FMCAD 2014) already match subcircuits against templates, including counters, with formal checks.
- DANA, LaDA and Register Aggregation evaluate register grouping against a reference taken from the source.
- DANA (Section 5.4) and Meade et al. (2018) document that such references are ambiguous.
- Register Aggregation reports behaviour-preserving merges beyond source declarations.

We do not claim a new recognizer. The pilot tests competing boundaries on the same bits, with evidence for each verdict.

## 8. A second real-module round was considered and stopped

We tried to meet the real-module criterion with one more pre-registered round ([gate](direction-2026-12/GATE.md)). The steps:
- We fixed the corpus in advance: the Verilog-only bundles of the same ORFS checkout not used before, which are `aes`, `dynamic_node` and `riscv32i`.
- We fixed a source-level eligibility rule in advance and applied it with a script, without running v3.

One amendment was made and disclosed. Yosys turned case tables into ROMs, which the memory rule would have skipped, so we elaborated with `proc -norom` instead. The change was made before any module was read for counters.

The screen found one eligible module, a saturating up/down credit counter with a synchronous reset to 4. It is outside both class C and v3's class, so v3 cannot merge it, and its flags are not a cascade. By the gate rule we stopped the round without running v3. The real-module criterion therefore remains unmet. The screen has known gaps, listed in the gate record, so "one eligible module" is a property of this implementation, not a proven count.

The parser fix described in section 4 would go into any future frozen version.

## Reproducing

Everything is in `pilot/counter_pilot/` on the `rules-v2` branch:
- **Definition:** `BOUNDARY.md`.
- **Manifest:** `boundary_manifest.py`.
- **Checker:** `boundary_check.py`, `boundary_trace.py`, `run_boundary.py`.
- **Freezes:** `FREEZE_*.json`.
- **Summary results:** `results_boundary/*.json`.
- **Step-by-step record:** `BOUNDARY_LOG.md`.

Commands, run from `pilot/counter_pilot/`:
- `python3 boundary_dev.py`: solver against brute force;
- `python3 boundary_dev4.py`: full pipeline and negative controls;
- `python3 boundary_trace_test.py`: asynchronous-reset tests;
- `python3 run_boundary.py --qualify`: checkpoint;
- `python3 run_boundary.py`: held-out run.

The run needs the pinned Yosys (0.68+, commit a5af9d690) and its ABC, the Nangate45 and Sky130 HD Liberty files (paths in `library.py`), and a local OpenROAD-flow-scripts checkout at commit 3a964e13 for the real-module sources (path in `run_real.py`). The freeze files hold their hashes. The real-module sources are not copied into the repository. Everything under `results_boundary/` except the top-level JSON summaries is Git-ignored: raw logs, netlists, queries and traces. The scripts regenerate them, given the inputs above.

The reviews and the decision record are in `docs/direction-2026-12/`.

## Contributions

Juned Pinjari directed the project. Claude (Anthropic) wrote most of the code and this report. Codex (OpenAI) reviewed the definition, the manifest, the checker and this report, and wrote the asynchronous-reset fix and its tests.
