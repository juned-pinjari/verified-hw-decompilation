# Reset-regression pilot: log

## 14 December 2026: building the tools (before the freeze)

Development used only the unmodified designs and the development mutations in `faults.py` (`DEV`). F1–F8 were applied only to check that their text edits are unique; no tool was run on them.

Implementation decisions and deviations from [PROTOCOL.md](PROTOCOL.md) draft 4:

1. **Arbitrary start states.** Every flip-flop's output goes through a multiplexer. At step 1 it shows a free "init" input instead of the stored value. The reference and the design under test share the init input for corresponding bits. This gives the "corresponding arbitrary states" of the protocol, with the proof done by ABC `pdr` on an AIGER file.
2. **Provenance compares from step 2, not step 1.**
   - Synthesis may remove a flip-flop whose next value is constant (development mutation Q3 removes `done_q`).
   - At step 1 the RTL's copy can still hold any value, while the netlist already outputs the constant. Yosys treats an uninitialized flip-flop's first value as "don't care", which allows this.
   - So the provenance proof checks outputs from step 2 onward, for every start state and every input sequence. The regression check is unchanged: it was always from step 2.
3. **Undefined constants in RTL.** Yosys's `proc` creates `x` constants in some multiplexers of the SPI combinational block. The RTL build runs `opt_expr -mux_undef` (the same step synthesis applies), and every netlist read by a check is verified to contain no `x`/`z` constants.
4. **Register names come from the source.** A flip-flop's output can carry several names (spi: `sck_q` is also `sck_old_d`, a combinational alias). The tool uses the name that is assigned with `<=` in a clocked block. A first version picked a combinational alias, which made the Icarus replay set the wrong variable; Q2 found this.
5. **Name filtering.** Instance-pin names created by flattening (for example `_147_.Q`) are ignored for matching. Mapped flip-flop names that are not RTL flip-flop names are treated as combinational aliases and ignored. Every RTL flip-flop name a mapped bit carries must point to the same RTL bit.
6. **B2 set-up.**
   - Initial values are marked X through an `init` attribute on each flip-flop output.
   - Internal wire names are hidden before `xprop`, because otherwise `xprop`'s `<port>_d` names collide with existing wires (spi has a wire called `miso_d`).
   - Inputs are assumed defined (`-assume-def-inputs`), as `xprop` requires for clocks.
7. **B2 false alarm on unmodified spi (development observation).**
   - B2 reports a regression on spi compared with itself. The trace runs an SPI transfer while `ss_q` and `data_q`, which are unreset in the original, are still X.
   - The X-encoded RTL and the X-encoded gates lose precision differently, so the reference output is known while the gate output is X. The PDR check proves the two equal.
   - This is the known X-pessimism weakness, and the frozen rule counts it as a false alarm.
8. **Added development test Q6** (uart_rx: `frame_error_reg` reset removed). It is not one of F1–F8.
9. **`sat -tempinduct` as the second engine** returned "inconclusive" on spi compared with itself (k-induction up to 40 steps does not close). It is used only for the rule that drops a planted fault as unobservable, which needs both engines to prove equality.

## 14 December 2026: first qualification run and fixes

The first qualification run ([results/qualification.json](results/qualification.json), since overwritten by the re-run) found three problems:

10. **Slow proofs on uart_rx.**
    - Q5 passed only after 185 s on default; on amap, PDR hit the 300 s limit (inconclusive).
    - Timeouts during localization were treated as "patch does not pass", so extra registers stayed in the blamed set (Q6: 3–4 registers instead of `frame_error_reg`; the irredundancy re-check correctly reported "not irredundant").
    - **Fix:** ABC runs `scorr` (register correspondence) before `pdr`. On the Q5 amap harness this took the proof from undecided at 300 s to 0.35 s. Every counterexample is still replayed in Icarus, so a wrong reduction would show up as an unconfirmed replay.
11. **Replay X check bug.** The check scanned the whole `name=value` text, and `m_axis_tdata` contains an "x". Q6's correct replay was marked unconfirmed. **Fix:** only the values are checked.
12. **Q4 "QN used" count** counted every connected QN pin. **Fix:** it now counts QN nets that also drive another cell.

Q4 co-simulation passed on all three designs and both mappings (20 random start states × 200 cycles, no mismatch).
13. **`scorr` side effect.** The second qualification run made every provenance proof "inconclusive". When `scorr` alone already proves the property, it leaves a network with no latches, and `pdr` then reports "undecided".
    - **Fix:** a two-phase proof.
      - Phase 1: `scorr`, then `pdr`, or `iprove` when no latches remain.
      - Phase 2: if phase 1 does not prove the property, plain `pdr` runs on the original network. Phase 2 decides failures and writes the counterexample.
    - A smoke test then passed: spi compared with itself passes, and Q2 fails with a confirmed replay.

## 14 December 2026: third qualification run

All qualification tests pass for our workflow in both mappings: Q1 (×3 designs), Q2 (step 2 only, `done_q` blamed, repair confirmed), Q3, Q5, Q6 (`frame_error_reg` blamed, repair confirmed), and Q4 (no co-simulation mismatch; 6, 24 and 24 QN nets drive logic in spi, uart_tx and uart_rx).

Observations:

14. **The second engine never closes.** `sat -tempinduct` was inconclusive on every passing case. So the rule that drops a planted fault as unobservable can never apply in this pilot; every planted fault counts.
15. **Replay rule made the same for all tools.** B2's counterexample covers all 25 steps, and its divergence can come before the last step, so the replay checker required a divergence at the last frame and rejected it. The rule is now: reset at step 1, a concrete divergence at some later step, and no X anywhere. This applies to every tool.
16. **The baselines already do well on simple faults.** On Q2 and Q6, B1 and B2 detect the fault and blame the same single register, and their repairs are confirmed. The kill criterion's second condition is therefore a real risk for the frozen run.

## 14 December 2026: Codex pre-freeze code review

[Codex's review](codex-code-review.md) said to hold the freeze. The blocking issues and their fixes are recorded as [Amendment 1 in PROTOCOL.md](PROTOCOL.md#amendment-1-before-the-frozen-run-f1f8-still-unseen).

Checked before choosing the replacement for the second engine:
- ABC interpolation (`int -T 300`) on the spi self-comparison harness timed out at 300 s.
- The rest of that test was stopped after 10 minutes.

## 14 December 2026: freeze

- Qualification passed on the final code (Amendments 1 and 2). The hashes are recorded in [FREEZE.json](FREEZE.json).
- Codex re-checked the code once after Amendment 1. The Amendment 2 fixes respond to that re-check and were **not** reviewed again before the freeze.
- The frozen run (F1–F8, C1–C4, both mappings) started straight after the freeze.

## 14 December 2026: frozen run and decision

The run took about 10 minutes and produced no errors. Result: ours 8/8, B1 8/8, B2 7/8 with a false alarm on C1. The scorer returned **STOP** (kill condition 2). See [RESULT.md](RESULT.md).
