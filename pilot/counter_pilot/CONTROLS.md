# Near-miss controls, 2 December 2026

```sh
python3 pilot/counter_pilot/controls.py      # about 16 minutes; outputs in results_controls/ (Git-ignored)
```

This run is checker-side only. Recognizers v1 (`e9644b75…`) and v2 (`65ffa7a8…`) were not modified, and earlier results are untouched. It follows up [V2_REVIEW.md](V2_REVIEW.md): v2's forced controls failed only because of a wrong bit order, and its negatives were all stopped by the ordering rule (R5) before the template test (R6) ever ran.

## What was added

- **Near-miss negatives that pass R5.** `controls.py` adds two designs, each an up-counter where one bit never clears (`count[k] <= count[k] | inc[k]`):
  - `msb_sticky` (k = w − 1) differs from a counter only from the all-ones state, 2ʷ cycles after reset;
  - `mid_sticky` (k = w/2) differs once bits 0..k are all one, 2^(k+1) cycles after reset.
  
  Their dependency structure is a counter's. Widths 5, 9, 24 and 40, under both Nangate45 mappings: 16 rows.
- **A correctly ordered near-miss control.** The ordinary up-counter of the same width, proved against each negative netlist. This replaces the misordered forced templates. It was run on the new negatives and on all 16 v2 wrap and terminal-hold netlists.
- **Separate verdicts.**
  - *Equivalent*: both proofs (matched-state and reset-based) pass.
  - *Inequivalent (formal)*: either proof found a counterexample.
  - *Inequivalent (simulation witness)*: both proofs were inconclusive, but Icarus simulation from reset with `enable` held high found an output mismatch. The witness is concrete but specific to this counter family. It was attempted only when it needs at most 2²⁶ cycles.
  - *Inconclusive*: none of the above.
- **Four recovery outcomes**, kept separate: rejected by the recognizer, accepted, recognized but disproven, recognized but undecided.

## Results: new near-miss designs (16 rows)

| Width | Recognizer v2 | Recovery outcome | Correct-order near-miss control |
|---|---|---|---|
| 5, 9 (8 rows) | **Rejected by R6** (no reset/enable assignment matches; exhaustive vectors) | Rejected; gate-copy fallback proven equivalent | Inequivalent: formal for `mid_sticky` w5 (2 rows), simulation witness for the other 6 |
| 24 (4 rows) | **Recognized as a counter** (R6 on 4,096 random vectors missed the diverging states) | **Not accepted.** Both proofs inconclusive; simulation witness: `mid_sticky` at cycle 8,192, `msb_sticky` at 16,777,216 (~130 s) | Inequivalent (simulation witness) |
| 40, `mid_sticky` (2 rows) | Recognized as a counter | **Not accepted.** Proofs inconclusive; witness at cycle 2,097,152 (13–24 s) | Inequivalent (simulation witness) |
| 40, `msb_sticky` (2 rows) | Recognized as a counter | **Not accepted, undecided.** Proofs inconclusive; witness would need about 2⁴⁰ cycles | Inconclusive |

Source ≡ netlist: reset-based proofs passed 16/16. The matched-state proofs passed 8/8 under `default` and were inconclusive 8/8 under `amap`; see finding 4. Recognition decisions were identical under both mappings.

## Results: corrected controls on v2's negatives (16 rows)

The ordinary up-counter, proved against each `wrap` and `terminal_hold` netlist:
- **Proofs:** inconclusive under both proof models in all 16 rows.
- **Simulation witnesses:** found inequivalence for widths 5, 9 and 24 (12 rows). Divergence came exactly where the designs predict: `wrap` at cycle 2ʷ − 2 and `terminal_hold` at 2ʷ. The 24-bit runs took 73–87 s.
- **Width 40 (4 rows):** remains inconclusive.

## Findings

1. **The template test (R6) on random vectors produces false recognitions at large widths.** All 8 near-miss designs at widths 24 and 40 were recognized as ordinary counters. At widths 5 and 9, where R6 enumerates every state, all 8 were rejected. The v2 freeze and evaluation never exercised this, because every v2 negative failed R5 first.
2. **Verification blocked every false recognition, but disproved only some.** No near-miss was accepted. Of the 8 false recognitions, 6 were disproven, all by simulation witnesses; 2 (`msb_sticky` w40) remain undecided.
3. **Neither proof model disproved a near-miss beyond 5 bits.** The divergence lies about 2^(k+1) cycles after reset; the reset-based check stops at 20 steps, and induction cannot exclude the diverging states. The only formal counterexamples came at `mid_sticky` w5, where divergence is at cycle 8. The decisive evidence was directed simulation, which depends on knowing how to drive this design family.
4. **Checker weakness: name matching of internal wires.** Under `amap`, synthesis kept the source's internal wire name `inc`. `equiv_make` matches every same-named wire, not just ports, so it created one extra equivalence point, and the runner's count assertion refused the proof. The failure is safe (inconclusive, never a wrong "equivalent"), but it reduces conclusive verdicts. Equivalence points should be limited to ports.
5. **Implication for the next recognizer version.** R6 asks whether the next-state function equals the counter template for *all* states. That is a combinational question, answerable exactly at any width with a SAT or CEC check of the template against the netlist's next-state logic, with no sampling. Such a check would reject all 8 false recognitions above: each differs from the template in some state, even if that state is rarely reached. It would also reject designs that differ only in unreachable states. That is conservative, and acceptable for recognition. It would be a new rule version, evaluated on fresh designs.

## Limitations

- Two near-miss kinds and four widths in one design family.
- Simulation witnesses use one stimulus (enable held high after reset), chosen with knowledge of the family. They prove inequivalence when found, but their absence proves nothing.
- The witness limit (2²⁶ cycles) and the 300-second simulation timeout are pragmatic choices, not principled ones.
