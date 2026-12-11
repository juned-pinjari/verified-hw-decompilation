# Counter recognition pilot

This pilot asks one question: can a tool find an up-counter (with reset and enable) in a gate-level netlist, without seeing the source RTL, when the netlist is built in two different ways? Every recovered result is proven against its exact netlist.

## Reading guide

Read in this order:

1. **This file:** v1, the first recognizer, and its results (below).
2. [RULES.md](RULES.md): the exact v1 rules, preprocessing and proof model.
3. [V2.md](V2.md): v2 fixes the 32-bit limit.
4. [V2_REVIEW.md](V2_REVIEW.md): an independent check of v2, and its gaps.
5. [CONTROLS.md](CONTROLS.md): near-miss tests that showed v2 can be fooled at large widths.
6. [V3.md](V3.md): the checker fix and v3, the current version.
7. [STRUCTURAL.md](STRUCTURAL.md): a structure-matching baseline (Yosys `extract_fa`) across the two mappings.
8. [ADDER.md](ADDER.md): an exact word-level adder check, compared with structure matching.
9. [ACCUMULATOR.md](ACCUMULATOR.md): operand discovery in an accumulator, without port information.
10. [MULTI.md](MULTI.md): finding counters and accumulators inside mixed designs.
11. [LIBRARIES.md](LIBRARIES.md): the same test on a second library, Sky130 HD.
12. [REAL.md](REAL.md): coverage survey on 12 real open-source modules.
13. [COUNTERS.md](COUNTERS.md): counter rules v2, frozen evaluation on the same 12 modules, with post-hoc diagnosis.
14. [COUNTERS_V3.md](COUNTERS_V3.md): counter rules v3 (candidate generation only), development and one frozen evaluation on fresh cases.

## Files

| File | Purpose |
|---|---|
| `gen_designs.py` | Writes the v1 test designs into `designs/` |
| `flows.py` | Synthesis, preprocessing and structure measures (shared) |
| `recognize.py`, `recognize_v2.py`, `recognize_v3.py` | The three recognizer versions (frozen) |
| `run_pilot.py`, `run_v2.py`, `run_v3.py` | Run each version; evaluation refuses changed code |
| `FREEZE*.json` | Recorded code hashes for each version |
| `checks.py` | Matched-state proof, ports only (used from v3 on) |
| `reset_proof.py` | Reset-based proof |
| `validate_dff_model.py` | Checks the flip-flop model in `models/` |
| `controls.py` | Near-miss controls with simulation witnesses |
| `qualify_interface.py`, `qualify_checks.py` | Checker regression tests |
| `structural_baseline.py` | Yosys `extract_fa` baseline on adders and counters |
| `adder_check.py` | Exact `a + b` check, sampled check and `extract_fa` on the same adders |
| `recognize_acc.py`, `run_acc.py` | Accumulator recognizer with operand discovery, and its runner |
| `recognize_multi.py`, `run_multi.py` | Multi-register recognizer for mixed designs, and its runner |
| `pdr_proof.py` | Unbounded proof with ABC PDR from the all-zero state |
| `library.py`, `run_libraries.py` | Library-parameterized flow (Nangate45, Sky130 HD) and the two-library runner |
| `validate_sky130_ff.py`, `models/sky130_fd_sc_hd__dfxtp_1.v` | Sky130 flip-flop model and its check |
| `cell_models.py`, `validate_cell_models.py`, `models/` | All seven flip-flop models and their checks |
| `run_real.py` | Coverage survey on real modules |
| `recognize_counters.py`, `counter_designs.py`, `run_counters.py` | Counter rules v2, its development designs and runner (frozen in `FREEZE_COUNTERS.json`) |
| `recognize_counters_v3.py`, `counter_designs_v3.py`, `counter_fresh_v3.py`, `run_counters_v3.py`, `qualify_v3.py` | Counter rules v3: recognizer, development designs, fresh-case manifest (unrun), runner, qualification |
| `analyze_counters.py` | Post-hoc diagnosis of the v2 evaluation (uses register names; not recovery) |
| `results*/` | Summary JSON files (run outputs are not in Git) |

---

## v1 report

**Run:** 29 November 2026, recognizer `counter-v1` (SHA-256 `e9644b75…`, see [FREEZE.json](FREEZE.json)), Yosys 0.68+ `a5af9d690`, Nangate45 typical Liberty (hashes pinned in `flows.py`).
**Question:** does semantic recognition of an incrementer with enable and synchronous reset survive two different gate structures, without consulting source RTL, with every result proven against its exact netlist?
**Scope:** a feasibility pilot, not a comparison with state-of-the-art recovery.

```sh
python3 pilot/counter_pilot/gen_designs.py
python3 pilot/counter_pilot/run_pilot.py --split development
python3 pilot/counter_pilot/run_pilot.py --split evaluation   # refuses unless recognize.py matches FREEZE.json
```

Rules, preprocessing, mapping settings and the proof model are in [RULES.md](RULES.md). Per-row data are in `results/development.json` and `results/evaluation.json`. Mapped netlists stay local in `results/netlists/` (ignored by Git) until the Liberty notices are reviewed.

## Design

- **Mappings:** both use `synth -noabc; dfflibmap; abc -liberty` with Nangate45. `default` uses the Yosys default ABC script; `amap` uses `+strash;dch,-f;amap` (area-flow). `abc -D 10` gave a mapping identical to the default and was dropped.
- **Development:** `up_w4` and `plus2_w4` (both mappings), used before the freeze.
- **Evaluation:** run once, after the freeze.
  - Positives: up-counters of width 3, 6, 8, 12, 16 and 32.
  - Negatives: decrementer, enable-priority reset (reset only acts while enabled) and reset-to-one, each at widths 4 and 8.
- **Every row has three checks:** the source-to-netlist proof, the recovered-RTL-to-netlist proof, and, for negatives, a forced-template control (the counter template emitted anyway, which should fail).

## Results (evaluation split, 24 rows)

| Group | Rows | Source ≡ netlist | Recognized as counter | Recovered ≡ netlist | Forced template |
|---|---|---|---|---|---|
| Up-counters, width 3–16 | 10 | 10 equivalent | **10** | 10 equivalent | — |
| Up-counter, width 32 | 2 | 2 equivalent | **0** (R5: dependency chain not found) | 2 equivalent (gate-level fallback) | — |
| Decrementer, 4 and 8 | 4 | 4 equivalent | 0 (correct rejection, R6) | 4 equivalent (fallback) | 4 inequivalent |
| Enable-priority reset, 4 and 8 | 4 | 4 equivalent | 0 (correct rejection, R6) | 4 equivalent (fallback) | 4 inequivalent |
| Reset to one, 4 and 8 | 4 | 4 equivalent | 0 (correct rejection, R6) | 4 equivalent (fallback) | 4 inequivalent |

All 24 outcomes came from proofs; there were no inconclusive results. Each row took under 0.5 s; recognition itself took at most 0.035 s, and each proof 0.04–0.09 s.

Development (`up_w4` recognized and proven under both mappings; `plus2_w4` rejected) matches what `RULES.md` records.

## Findings

1. **Within its limits, recognition was the same under both mappings.** Every up-counter from 3 to 16 bits was recognized and proven, and every negative was rejected under both mappings. There were no false recognitions, and all 12 forced-template controls produced counterexamples. This is expected by construction: the rules test the next-state *function* exhaustively, so gate structure cannot matter while enumeration is possible. The pilot confirms that this worked end to end; it is not evidence that structure-sensitive methods would survive.
2. **The one failure is a method limit at scale, not a mapping effect.** At 32 bits (34 variables) R3 switches to 4,096 random vectors. Detecting that bit *k* depends on a lower bit needs every bit below it to be 1, which happens with probability about 2⁻ᵏ. The detected dependency counts top out at 11, against a true maximum of 32, so R5 rejects the design in both mappings. The gate-level fallback was still proven equivalent. A fix (for example, dependencies taken from the netlist cone rather than sampled) would be rule set v2. That would make `up_w32` development data, so v2 would need fresh held-out designs.
3. **Preprocessing changes the state model.** Yosys's Liberty import models `DFF_X1`'s `QN` as an independent flip-flop. Under that import:
   - every up-counter, enable-priority and reset-to-one design gained one spurious state bit (*w* + 1), in both mappings;
   - both decrementers doubled (`down_w4` 4 → 8, `down_w8` 8 → 16), because ABC used `QN` on every flip-flop there.
   
   The effect depends on the design. It does not change proof verdicts, but it does change recognition (see the reset-based section below).
4. **Normalization did not erase the mapping difference.** Structural overlap between the two mappings was measured as the Jaccard overlap of exact recursive gate signatures:
   - before normalization (library cells): 0.00–0.20;
   - after reduction to generic AND/OR/NOT: 0.01–0.30.
   
   Normalization raised the overlap in most designs (for example, `down_w4` went from 0.07 to 0.30) but left most structure distinct. Some summary measures did converge: for `up_w8`, cell depth to the flip-flop inputs was 4 vs 11 before normalization and 11 vs 11 after. The signature measure is strict, since one changed gate alters every signature downstream, so it can overstate how different the two mappings are.
5. **The proof model hides an initial-state difference.** In development, `plus2_w4` source and netlist were reported equivalent, although synthesis replaced `count[0]`'s flip-flop with a constant. The matched-state model assumes the designs start in corresponding states, so it cannot see differences before the first reset. Every result above carries that assumption.

## Independent proof-runner review, 29 November 2026

The new runner originally checked equivalence-cell count without validating the full port interface. This was a regression from the earlier counter checker. It now requires matching port names, widths, directions, indexing and signedness, and checks the expected output count against the extracted gold interface. `python3 pilot/counter_pilot/qualify_interface.py` confirms an identical circuit passes and an extra output is rejected before proof.

Rechecked the existing evaluation artifacts without regenerating designs or changing the frozen recognizer: all 24 source/netlist checks and 24 emitted-RTL/netlist checks passed under the existing proof model; all 12 forced-template checks produced counterexamples. Results are recorded separately in `results/review_proofs.json`. These outcomes do not turn gate-copy fallbacks into successful recoveries, nor establish reset-based equivalence.

Next priority was to qualify a reset-based proof model and the replacement DFF model before improving recognition scale; both are done in the next section. Width variants are evaluations within one counter family, not evidence of generalization across unrelated designs. A recorded recognizer hash establishes current content identity, not independently verifiable historical freeze timing. Preserve v1 results and treat any revised recognition rule as a new method version.

## Reset-based proofs and DFF model qualification, 29 November 2026

Both checks reuse the existing artifacts. They regenerate nothing and leave `recognize.py` (hash still `e9644b75…`) and `results/evaluation.json` unchanged.

**DFF model** (`python3 pilot/counter_pilot/validate_dff_model.py`, results in `results/dff_model_validation/summary.json`, passed):
- **Liberty text:** `DFF_X1` has pins D, CK, Q, QN; `ff("IQ","IQN")` with `next_state: D`, `clocked_on: CK`, no clear or preset; Q = IQ, QN = IQN.
- **Model vs Yosys's Liberty import, single cell, any initial state:** Q and QN agree at every step after the first clock edge (unbounded induction). They can differ at step 1 only because the two sides start independently.
- **QN = ~Q invariant:** it always holds in the model. In the Liberty import it can fail before the first clock edge, which is the spurious second state bit; after one edge it holds.
- **Coverage:** `DFF_X1` is the only sequential cell in the pilot netlists (240 instances).

**Reset-based proof** (`python3 pilot/counter_pilot/reset_proof.py`, results in `results/reset_proofs.json`):
- **Claim:** from any initial state of both designs, with the declared reset sequence applied at step 1, all outputs are equal at every step from 2 onward, by unbounded temporal induction.
- **Reset sequence:** `reset=1` for every design except the enable-priority designs, which need `reset=1, enable=1`. The sequence comes from the design specification; only the checker uses it, never the recognizer.

| Check (evaluation split) | Equivalent | Inequivalent | Inconclusive |
|---|---|---|---|
| Source ≡ netlist | 24 | 0 | 0 |
| Source ≡ netlist, Liberty DFF import instead of the model | 24 | 0 | 0 |
| Recovered RTL (including gate-copy fallbacks) ≡ netlist | 24 | 0 | 0 |
| Forced counter template (negatives) | 0 | 12 | 0 |
| Source ≡ netlist, step 1 included (before reset) | 0 | 24 | 0 |

Qualification checks:
- a design against itself proves equivalent;
- up-counter vs decrementer gives a counterexample;
- the enable-priority design with `reset=1` only (wrong sequence) gives a counterexample, so the declared sequence matters.

In development, `plus2_w4` shows the difference between the two models. The matched-state model says equivalent. The reset-based check says equivalent from step 2 but finds a counterexample at step 1, where the source's `count[0]` flip-flop has not yet been reset and the netlist's constant has. Every proof took at most 0.09 s.

**What this changes.**
- **Proof verdicts held up under the second model.** All 24 v1 outcomes agree under both proof models, and both checks find every forced-template counterexample.
- **The Liberty import does not change proof verdicts.** It gave the same verdicts under the reset-based check, and in spot checks (`up_w8`, `down_w4`) under the matched-state check too. The one-step look-back in `equiv_simple` relates QN to Q through their shared D.
- **It does change recognition.** As a diagnostic, outside the evaluation, the frozen recognizer was run on the Liberty-import netlists: it recognized **0 of 14** up-counters (development and evaluation, both mappings), all rejected by R5. With the project model it recognized 12 of 14. The extra free state bit breaks the dependency chain.

So in this pilot, preprocessing choices change recovery results, while proof verdicts are robust to them.

## Limitations

- **Small study.** One design family, one library, two ABC settings and twelve evaluation designs.
- **The negatives are close to the template, not adversarial.** Examples of what isn't covered:
  - a counter that wraps at a value other than 2ⁿ;
  - a counter built from inverted state bits;
  - a design with two counters on one clock.
- **The recognizer only fits single counters.** It handles one register group per clock and one template. Anything else falls back to a gate-level copy, which recovers nothing.
- **Port names are not anonymized.** Rules make no decisions from names, but the emitted RTL reuses them.
- **Two proof models, one reset sequence each.** Matched-state and reset-based checks were both run; the reset-based check uses one declared reset sequence per design family and does not cover behavior before reset.
