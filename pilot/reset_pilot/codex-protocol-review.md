**Blockers before freezing `pilot/reset_pilot/PROTOCOL.md`**

- **Reference comparison.** Independent power-up states can make clean SPI disagree with itself on `miso`: reset leaves `data_q` unconstrained, and deselection can expose it. UART TX loads `data_reg` before shifting it, and clean RX clears it at frame start. Compare reference and mutant from corresponding arbitrary initial RTL states. Define added power-up dependence per input trace and observation using paired states where the reference agrees and the mutant diverges. Comparing sets of failing output names misses regressions on already-dependent outputs. Repair must restore reference behavior, including its existing dependence.
- **Localization.** Freeze the output/property, eligible bit groups, and removal order. Greedy removal yields a set where no single member can be dropped, with potentially several valid sets. For F1, pre-reset `ss_q` and SCK history can affect `bit_ct_d`, so equating the initial counter alone can fail. Whole-output equality can also require unrelated SPI state. Score independently validated repairs and allow equivalent causes. Freeze C4’s exact refactor and prove equivalence.
- **Baselines and kill rule.** B2 needs a reference comparison for deterministic faults. Give B1/B2 the same reference, candidate validation, and concrete replay path. An X alone is a hint. Count control regression calls even without blame, and count C1/C5 once. Exclude faults only on independent equivalence proof, regardless of tool votes. Define success as the same faults passing both mappings, with `ceil(0.75 × observable faults)` required. Without Jacquard, limit the comparative conclusion to B1/B2.
- **Mapping and replay.** `pilot/counter_pilot/flows.py` emits `-noattr`. Preserve and validate bit-level provenance, including merged or removed state. Strip initializers symmetrically and check for residual `init` attributes. Qualify mapped cell models, including complementary Q/QN, and verify step 2 samples immediately after one reset edge. Capture complete initial states for replay. Failed induction is inconclusive.

**Fault predictions** from ORFS `flow/designs/src/{spi,uart}`, at the declared commit. All eight have plausible witnesses.

| Fault | Source interpretation and predicted divergence |
|---|---|
| F1 | Deletion holds `bit_ct_q`. Explicitly assign `bit_ct_d` on reset for the stated mutation. Either can produce early `done` on a selected rising SCK. |
| F2 | Exact edit. `miso` differs at step 2. |
| F3 | Specify raw `ss` or registered `ss_q`, and the alternate assignment. `done` can escape reset or be suppressed at completion. |
| F4 | Exact deletion. Retained positive prescale delays `s_axis_tready`. |
| F5 | Exact edit. `busy` differs at step 2. |
| F6 | Specify that the counter holds during reset with `s_axis_tvalid=0`. A retained nonzero count delays ready. |
| F7 | Exact deletion. Retained count 1 can assert `m_axis_tvalid` before any frame. |
| F8 | Exact edit. Forced-low `rxd_reg` starts a phantom frame and asserts `busy` on the first nonreset edge. |

**Non-blocking:** Publish one short witness per fault and separate detection, localization, and replay counts. Static review only.

