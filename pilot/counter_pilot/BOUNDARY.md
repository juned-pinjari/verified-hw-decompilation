# Counter boundaries: one counter or two? (definition, day 1)

Status: **definition frozen 12 December 2026** (`FREEZE_BOUNDARY_DEF.json`), after review by Codex ([review](../../docs/direction-2026-12/codex-definition-review.md)); the manifest and checker are frozen separately later. Plan: [direction decision](../../docs/direction-2026-12/DECISION.md). Frozen v3 results ([COUNTERS_V3.md](COUNTERS_V3.md)) are not changed by this experiment.

## Question

Given an ordered list of flip-flops B (least significant first) that a method reports as one counter, and a boundary k that splits it into a lower slice L = B[0..k-1] and an upper slice U = B[k..], which descriptions fit the netlist: one counter on B (merge), two counters L and U (split), both, or neither? Every verdict carries a proof or a concrete counterexample.

## Why a stricter counter class is needed

The v2/v3 counter definition allows any "load" whose value does not depend on q (R1). Under that rule, a flag bit that changes only when the counter wraps or reloads is always admissible as an extra top bit: the merged word simply "loads" at those moments. So the v3 definition can never refute a merge, which is exactly the error v3 makes (`adjacent_flag`, `uart_tx` prescale+txd_reg). The checker therefore uses a narrower class, fixed in advance. (Precisely: R1 only requires that, for a fixed context x, every load gives the same value; R2 needs two adjacent counting states under one x. A flag is therefore admissible under v3 in some cases, not all.)

## Definition D (to be frozen)

**Words.** A word W is an ordered list of flip-flops, least significant first, width |W| >= 1, with a direction s = +1 (up) or s = -1 (down) fixed per candidate; a merge and its two slices use the same s. All bits are clocked by the same primary-input clock edge. All bits share the same asynchronous reset/set net and polarity, or none has one (otherwise: *structural rejection*, reported as such). The step rule below is evaluated with the asynchronous reset inactive; the reset polarity and per-bit reset values are checked and reported separately.

**Free context.** x is every primary input and every flip-flop not in W, all unconstrained (arbitrary state, not only reachable states). n_W(q, x) is the netlist's next state of W.

**Step rule (class C).** For every q and x:

    n_W(q, x) in { q (hold),  q + s mod 2^|W| (count),  0 (clear) }

No other synchronous transition is allowed: no loads of values other than 0. The only permitted widening is one constant reload value per word, projected onto the slices, and only if the day-2 manifest declares it before anything runs; arbitrary load data stays excluded.

**Carry witness.** There is an x with n_W(01...1, x) = 10...0 (up) or n_W(10...0, x) = 01...1 (down), i.e. the counter can carry or borrow into its top bit. For |W| = 1 hold and step already cover every transition, so a 1-bit word passes the step rule trivially; its result is labelled *Boolean transition compatibility*, not counter evidence.

**W is a class-C counter** if the step rule holds and the carry witness exists.

**Forms for a candidate (B, k), 1 <= k < |B|:**

- *Merge admissible:* B is a class-C counter.
- *Split admissible:* L and U are each class-C counters, each with the other in its free context x.

**A consequence that follows from the definition (to be checked by test, not assumed):** if B satisfies the step rule, so do L and U. When B counts, L counts (wrapping at its own top) and U counts exactly when L wraps, else holds; when B holds or clears, so do both slices. B's carry witness also gives U's witness; L needs its own. So behaviour inside class C can refute a merge, and a split whose slices pass the step rule fails only through a missing carry witness for L. A carry cascade is therefore admissible in both forms when both slices have witnesses: that ambiguity is real and is reported as such, not as an error.

## Verdicts

For each candidate word B (as reported by frozen v3, or as listed in the manifest):

| Verdict | Meaning |
|---|---|
| `merge-and-split` | B is a class-C counter, and the split at k is admissible. Behaviour does not decide; both forms come with proofs |
| `split-only` (proven split) | L and U are class-C counters, B is not. Comes with a counterexample (q, x) showing a B transition that is not hold/count/clear |
| `merge-only` | B is a class-C counter but a slice lacks a carry witness. Expected to be rare; reported if seen |
| `neither` | Neither form is in class C (for example the bits load other values). Says nothing about v3's wider definition |
| `unresolved` | A query timed out (60 s per query) or the solver gave no explicit result. Never counted as a rejection |

The merge check does not depend on k. For a word of width w, the checker reports the merge verdict once and the split verdict for every k = 1..w-1.

**Evidence for each counterexample, labelled separately:**
1. *Arbitrary-state counterexample:* the solver's (q, x), which may be unreachable.
2. *Reset-reachable trace:* an input sequence from the declared reset that reaches a violating transition, found by bounded search (bound fixed in the manifest) and replayed by simulation of the mapped netlist. If none is found within the bound, reachability is *unresolved* and the counterexample stays arbitrary-state only.

**Declared reset.** For each design the manifest states, before running: the reset pins, polarity, number of reset cycles, the values of other inputs during reset, and any environment assumptions. The search starts from the state that protocol produces; flip-flops the protocol does not reset stay symbolic (any value), and any dependence of a replayed trace on their initial values is disclosed.

**Evidence kinds, reported separately:** structural rejection (clock or async-reset mismatch); proven absence of a carry witness; arbitrary-state step violation; replayed reset-reachable trace.

The `split-only` claim against a v3 merge is made only with a reset-reachable trace; with an arbitrary-state counterexample alone it is reported as `split-only (arbitrary state)`.

**Proof of rewrites.** For every admissible form, the lifted module (that form as RTL, everything else as gates) is proven equivalent to the mapped netlist with the existing three proofs; each form is reported with its proof outcome.

## Scope and limits, fixed now

- Counting by +1 or -1 with hold and clear-to-zero only. Loads of other values and other step sizes are outside class C; words with them get `neither`, which is not evidence against them.
- Arbitrary-state checks are stronger than needed for reachable behaviour; that is why reachable traces are reported separately.
- Behaviour cannot distinguish a wide counter from a carry cascade; the experiment measures how often the netlist *refutes* a merge, and confirms with proofs when it cannot.
- Names are never used by the checker; register names are used only afterwards to compare with the source (post-hoc).

## Expected verdicts on development cases (from Codex's review; to be checked, all exposed)

- `fresh_timer_async`, `fresh_baud`: both forms admissible (a clear of both slices together is legal for the whole word too).
- `neg_rare_shift`: split-only; after a wrap captures 1, the next wrap captures 1 again, so {1, fff} -> {1, 000} violates the merged word.
- `adjacent_flag`, `uart_tx` prescale+txd_reg: decide under the down direction; with reloads to non-zero values they may be `neither`.
- `jpeg_rle1` `zero_cnt`+`den`: a v3 rejection before trimming, not a v3 merge; scored separately if listed in the manifest.

Held-out near-miss suggested for day 2: two multi-bit slices where U also increments together with L only when B = 0 (a "kick"); it passes R1/R2 with the kick disabled and violates class C right after reset. Frozen v3 must be shown to merge it before it counts.

## What comes next (from the plan)

Day 2: freeze the manifest (fresh controls, two untouched ORFS modules, candidate selection, mapping settings, search bound). Days 3-4: implement and qualify the queries and the trace replay, then freeze the checker. Day 5: continue-or-stop check.
