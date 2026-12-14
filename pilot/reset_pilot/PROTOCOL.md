# Reset-regression pilot: protocol (draft 5, 14 December 2026)

Drafts 2–4 fix the blocking issues in Codex's reviews: [first](codex-protocol-review.md), [second](codex-protocol-review2.md), [third](codex-protocol-review3.md).

Written before any tool is built or run. Codex reviews it before the first run. After the freeze, any change is logged in `LOG.md` with its reason.

## Question

Can an open, proof-backed workflow find a **reset regression** in a mapped gate-level netlist, name the responsible register in the RTL, and back the finding with **evidence**: a replayed trace, or a proof? And does it do this better than the open tools people use today?

A **reset regression** is a change after which there exist a starting state and an input sequence such that, after the reset protocol, the faulty design's outputs differ from the **reference** (the last known-good revision) started in the same state with the same inputs.

This pilot does **not** claim to separate "added power-up dependence" from "wrong but deterministic reset value". The planted faults include both kinds, and the report names the kind only as a description of the planted edit.

## Designs (local, unmodified ORFS sources, copied into a git-ignored folder)

Sources: OpenROAD-flow-scripts `flow/designs/src`, commit 3a964e13.
- `spi` (`spi/spi.v`)
- `uart_tx` and `uart_rx` (`uart/`), DATA_WIDTH = 8

This deviates from Codex's suggestion (PicoSoC `simpleuart`, OpenCores I2C), which would need downloads. These designs are similar in size and style, and they are already on disk.

**Power-up model:** every flip-flop starts in an arbitrary state. Verilog initializers (`reg x = 0`) are removed, because ASIC flip-flops ignore them.

**Mappings:** Nangate45 with ABC configurations `default` and `amap`, the same as the counter pilot.

## Reset protocol (declared per design, fixed now)

- Step 1: `rst = 1`; every other input is free (any value).
- After that, `rst` is free (it may be re-asserted), and all other inputs are free.
- An output is **checked from step 2 onward**.
- No second, idle-input protocol is used in this pilot.

## Planted faults (fixed now; each is a small edit to the RTL)

| # | Design | Kind | Edit |
|---|---|---|---|
| F1 | spi | missing reset | remove `bit_ct_q <= 3'b0;` from the reset branch, so `bit_ct_q` **holds** during reset |
| F2 | spi | wrong value | `miso_q <= 1'b1` becomes `miso_q <= 1'b0` in reset |
| F3 | spi | miswired reset enable | in the reset branch, `dout_q <= 8'b0;` becomes `if (ss) dout_q <= 8'b0;`, so `dout_q` **holds** during reset when `ss = 0` |
| F4 | uart_tx | missing reset | remove `prescale_reg <= 0` from reset |
| F5 | uart_tx | wrong value | `busy_reg <= 0` becomes `busy_reg <= 1` in reset |
| F6 | uart_tx | miswired reset | in the reset branch, `bit_cnt <= 0;` becomes `if (s_axis_tvalid) bit_cnt <= 0;`, so it **holds** when `s_axis_tvalid = 0` |
| F7 | uart_rx | missing reset | remove `bit_cnt <= 0` from reset |
| F8 | uart_rx | wrong value | `rxd_reg <= 1` becomes `rxd_reg <= 0` in reset |

**Controls** (the right answer is "no regression"):
- C1–C3: each design unchanged, compared with itself after re-synthesis.
- C4: uart_tx refactor. `txd_reg <= 1;` is removed from the reset branch, and `if (rst) txd_reg <= 1;` is added as the last statement of the same `always` block. The behaviour is identical, and the check itself must prove that.
- C5: spi with `data_q` (no reset in the original) left without reset. This is the same as C1, but it is scored on whether the tool blames `data_q`. **Note:** in the reference, `miso` may already depend on power-up through `data_q`. Regressions are judged *relative to the reference*.

A planted fault is dropped from the count only if it is **proved** equal to the reference by both ABC `pdr` and Yosys `sat -tempinduct` on the same harness. Tool votes do not decide this. (The engines are independent; the harness is shared, and it is qualified below.)

All planted edits change reset behaviour only. (Draft 2's F3 also changed normal operation, so no reset repair could fix it. It was replaced.)

## Our workflow (to be built)

1. **Synthesize** the faulty RTL with both mappings. Initializers are stripped from the reference and the faulty RTL in the same way, before synthesis and before any export. The run stops if any `init` attribute remains in a design read by a check. Each mapped flip-flop is named by the net on its Q pin. Yosys keeps the RTL name there (for example `bit_ct_q[1]`); this is checked on every netlist.
2. **Provenance check:** prove that the mapped netlist equals its own faulty RTL when the two start from **corresponding** arbitrary states (matched by name) and run for every input sequence. If this fails, the name mapping is not trusted, and the case is "inconclusive".
   - Merged state (one mapped flip-flop carrying several RTL names) is matched only if every name belongs to the same RTL bit; otherwise the flip-flop is unmatched.
   - Removed state (an RTL bit with no mapped flip-flop) simply starts arbitrary in the RTL copy.
   - An unmatched mapped flip-flop starts arbitrary. The provenance proof must still pass.
3. **Regression check:** the reference RTL and the faulty mapped netlist, started from **corresponding arbitrary states** and given the same inputs, with the reset protocol at step 1. Prove all outputs equal from step 2 on (ABC `pdr`; unbounded). This compares behaviour per input trace, so outputs that were already power-up dependent in the reference (spi `miso` through `data_q`) are handled correctly: a regression exists only where the reference and the faulty design disagree from the same start. Flip-flops in the faulty netlist without a reference partner start arbitrary.
4. **Evidence:**
   - Failure: the counterexample (complete initial state and inputs) is **replayed in Icarus Verilog** on the reference RTL and the mapped netlist with Nangate cell models. The replay must show the same output divergence.
   - Success: the PDR proof. A timeout or "no verdict" is **inconclusive**, never a pass.
5. **Localization:**
   - Candidate groups are RTL registers (all bits of one register together), in alphabetical order.
   - The tool proves the check with a "patch": right after every step where `rst = 1`, the patched registers in the faulty design are set equal to the reference's.
   - Start with all registers patched (if that does not pass, localization fails), then try removing each register in order and keep it out if the proof still passes.
   - The final set is re-checked: removing any single member must make the proof fail. Only then is it called irredundant. It may not be the only such set.
6. **Repair confirmation:**
   - For each blamed register, the tool computes the reference's value right after a reset step (it must be a constant; if not, there is no repair).
   - It inserts `if (rst) <reg> <= <value>;` as the last statement of that register's `always` block in the faulty RTL, then re-synthesizes and re-runs steps 2–3.
   - The repair is confirmed only if the check then passes. This repair is generic: it does not know the planted edit.

## Qualification (before the frozen run; development inputs only)

The harness is tested only on the unmodified designs and on development mutations that are **not** F1–F8:
- **Q1:** each unmodified design compared with itself must pass (both engines).
- **Q2:** a development mutation that changes an output **only at step 2** must be caught at step 2, and the replay must show the divergence at step 2 and nowhere else. The mutation is spi `done_q <= 1'b0;` becoming `done_q <= 1'b1;` in reset. After reset, `bit_ct_q = 0`, so `done_d = 0` at step 2, and `done` differs only at step 2.
- **Q3:** a mutation that changes the design only when reset is **not** asserted must be caught (this checks that the reset protocol does not hide normal behaviour).
- **Q4:** the mapped netlists use the project's `DFF_X1` model (one state bit, with QN = not Q). This is checked by a provenance proof on each unmodified design. The **Icarus replay model** is checked separately:
   - for each unmodified design and mapping, the RTL and the flattened netlist are co-simulated from 20 random corresponding initial states for 200 random-input cycles each, and must agree at every cycle;
   - the number of flip-flops whose QN pin is used is reported, and at least one design must use QN.
- **Q5:** a mutation that is proved harmless must pass. The mutation adds a reset to uart_rx `data_reg`, which is always cleared before use.

F1–F8 stay unseen by every tool until all qualification tests pass and the code is frozen.

## Baselines

- **B1, Icarus four-state simulation:** every flip-flop of the mapped faulty netlist and the reference RTL starts at X. Then the reset protocol (step 1: `rst = 1`, other inputs random) and 1,000 cycles of random inputs (reset re-asserted with probability 0.05), with 5 seeds. It reports outputs whose values differ from the reference (X counts as differing only where the reference is not X). It blames registers that, right after the first reset step, are X in the faulty design but not in the reference, or hold a different known value from the reference.
- **B2, Yosys `xprop` with `sat`:** the same reference comparison as B1, done formally. Both designs are `xprop`-encoded, start all-X, get the reset protocol, and are checked with bounded `sat` for 25 steps for any output that is non-X in the reference and X or different in the faulty design. It blames registers that, right after the reset step, can be X in the faulty design but are never X in the reference, or can hold a different known value from the reference.
- **Same treatment for all:** B1 and B2 get the same reference, the same replay path (any concrete trace they produce is replayed in Icarus), and the same repair confirmation (step 6, applied to their blamed registers).
- **B3, Jacquard:** NOT installed. Installing it needs a download, which needs the owner's approval. Without it, the comparison is incomplete, and the report must say so.

## Scoring (per fault and per mapping)

- **Detected:** the tool reports a regression (or "none" for controls).
- **Localized:** the repair of the blamed set is confirmed (step 6), **and** the set is irredundant. That is checked the same way for every tool: for each member, repairing the set without that member must fail the regression check. Whether the set equals the planted register is reported separately. A different, independently confirmed repair still counts as localized.
- **Evidence:** a replayed concrete trace, or a proof. An X alone is a hint, not evidence.
- **False alarm:** in a control, reporting a regression, or blaming any register. C1 and C5 are one case, counted once.
- **Success per fault** means detected, localized (which includes a confirmed repair) and with evidence, **in both mappings**.

Detection, localization, evidence and repair counts are reported separately, with one short witness per fault.

## Kill criterion (fixed now)

Stop this line if either:
1. our workflow succeeds (as defined above) on fewer than `ceil(0.75 × observable faults)`, which is 6 if all 8 are observable; or
2. a baseline does the same on at least as many faults with no more false alarms, so our evidence adds nothing.

Without Jacquard, the comparison covers B1 and B2 only, and the report must say so.

## Time budget

One week. A per-check limit of 300 seconds; a timeout is counted as inconclusive, and therefore as a failure for that fault.


## Amendment 1 (before the frozen run; F1–F8 still unseen)

Made after [Codex's pre-freeze code review](codex-code-review.md) and the qualification runs logged in [LOG.md](LOG.md).

1. **Second engine replaced.** Yosys `sat -tempinduct` (40 steps) and ABC interpolation (`int`, 300 s) did not close **any** proof that PDR closes, including spi compared with itself. Wherever this protocol asks for "both engines" (Q1, and the rule for dropping a planted fault), the second engine is replaced by **random co-simulation in Icarus**:
   - the reference RTL and the mapped design, from 20 seeded random corresponding start states;
   - 1,000 cycles each, reset at step 1, then re-asserted with probability 0.05;
   - no output mismatch from step 2 on.

   This is evidence, not a proof. It is independent of the proof harness.
2. **Proof budget.** One 300 s budget per check, shared by both ABC phases. Phase 1 runs `scorr`, then `pdr` (or `iprove` when no latches remain); only a proof is accepted from it. Phase 2 runs plain `pdr` on the original network, decides failures, and writes the counterexample. A counterexample must have contiguous frames, and its length must match the failing frame ABC reports.
3. **Evidence rule, the same for every tool.** A concrete replay must show reset at step 1, no X anywhere, and an output divergence **at the frame the tool reported as failing**.
   - B1 and B2 start from X, so their input traces are replayed from a fixed set of concrete start states: all-0, all-1, and 8 seeded random states. Every detecting B1 seed is tried.
   - Evidence is confirmed if any of these replays shows the divergence.
4. **B2 blame rule as written.** "Can be X in the faulty design while the reference bit is never X" is checked with a universal query (the reference bit is never X right after the reset step), not on one trace.
5. **Repair checks.**
   - Every repaired build passes the provenance check before its regression check.
   - "Needed" means: the repair without that register gives a regression check that **fails**. For a single-register set, that is the unrepaired design.
   - If a reduced repair cannot be built, the register does not count as needed.
6. **Gate and scorer.**
   - `run.py run` refuses to start unless qualification passed with the same code and the frozen file hashes match.
   - The scorer (`run.py score`) applies the success definition, the drop rule, the control alarms (detection **or** blame; C1 and C5 are one case) and both stop conditions.
   - Stop condition 2 is: a baseline has at least as many successes as ours, with no more false-alarm controls.

## Amendment 2 (before the frozen run; F1–F8 still unseen)

After [Codex's re-check](codex-code-recheck.md):

1. **Evidence on the same output.** A baseline's concrete replay must diverge at its reported failing frame **on an output it reported as failing**. For B2, each output has its own failure signal.
2. **B2 blame per bit.** A register is blamed if, for some bit, the reference bit is never X after the reset step and the faulty bit can be X; or if both bits are known and can differ.
3. **Timeouts.**
   - ABC gets no time beyond the remaining 300 s budget.
   - An Icarus replay timeout makes that replay inconclusive (not confirmed) instead of stopping the run.
   - In co-simulation, a timeout counts as a mismatch.
