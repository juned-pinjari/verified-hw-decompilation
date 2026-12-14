**Draft 2 still has blockers before freeze.** I compared `pilot/reset_pilot/PROTOCOL.md` with `pilot/reset_pilot/codex-protocol-review.md` and checked the SPI source. No files were modified.

| Earlier blocker | Verdict | Remaining issue |
|---|---|---|
| Reference comparison | **Not fixed** | Matching arbitrary initial states fixes the clean-SPI comparison. A mismatch still does not establish *added power-up dependence*. For that claim, require the same inputs and observation, with two initial states where the reference agrees and the mutant diverges. |
| Localization | **Not fixed** | The property, groups, removal order and C4 edit are specified. Scoring still requires the planted register even when a different repair is independently proved equivalent. Also, a single greedy pass does not establish irredundancy unless patch monotonicity is proved or the final set is rechecked. |
| Baselines and kill rule | **Not fixed** | The threshold and reference comparison are specified, but B1/B2 still lack candidate validation for deterministic faults. Their X-only blame rules cannot nominate a known-but-wrong reset value, so the shared repair step has no candidate to test. Fault exclusion also does not explicitly require an independent equivalence proof. |
| Mapping and replay | **Not fixed** | The protocol still needs explicit handling of merged or removed state, symmetric initializer stripping verified before `-noattr` export, and qualification of Q/QN and step-2 sampling immediately after the first reset edge. |
| F1, F3 and F6 edit definitions | **Fixed** | Draft 2 specifies the hold behavior and F3’s raw `ss` assignment. |

**New blocker — F3 cannot pass the specified repair.** Appending `if (rst) done_q <= 0;` leaves the raw-`ss` gate active during normal operation. On a completion edge, raw `ss` can be high while registered `ss_q` is still low. The reference then pulses `done` and the repaired mutant suppresses it. The kill rule therefore counts a fault the prescribed repair cannot fix. `pilot/reset_pilot/PROTOCOL.md:40`, `pilot/reset_pilot/PROTOCOL.md:69`, `pilot/reset_pilot/work/src/spi.v:61`

I treated the controls and separate development mutations as Claude’s only development inputs, with F1–F8 held out until freeze.

