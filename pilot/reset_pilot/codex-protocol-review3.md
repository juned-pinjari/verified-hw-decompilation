- **Reference comparison — Fixed.** Draft 3 compares corresponding initial states and drops the claim that a mismatch establishes added power-up dependence.
- **Localization — Fixed.** It rechecks the final set for irredundancy and credits independently proved repairs even when they target a different register. A timeout is inconclusive.
- **Baselines and kill rule — Not fixed.** Known-but-wrong values now produce candidates, and fault exclusion requires two proofs. Baseline candidates get repair confirmation, but the protocol still needs to specify how B1/B2 establish the irredundancy required by the shared success criterion. [Protocol](pilot/reset_pilot/PROTOCOL.md#L88)
- **Mapping and replay — Not fixed.** Merged and removed state and symmetric initializer stripping are addressed. Q2’s proposed `miso_q` mutation can persist beyond step 2 because `miso_d` can hold `miso_q`, so it cannot establish that replay sampled immediately after the first reset edge. Q4 also needs a check that exercises complementary Q/QN in the Icarus replay model itself. [Protocol](pilot/reset_pilot/PROTOCOL.md#L77) · [SPI source](pilot/reset_pilot/work/src/spi.v#L50)
- **F3 repair — Fixed.** The replacement fault changes only the reset assignment to `dout_q`. The generic override restores it.

No new blockers.

