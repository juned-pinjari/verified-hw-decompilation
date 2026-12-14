**Hold the freeze.**

- **Qualification gate — fixed.** Amendment 1 replaces the second proof engine with co-simulation. The gate checks qualification and hashes, and Q2’s extended replay diverges only at frame 1 in both mappings. All five saved hashes match. `pilot/reset_pilot/run.py:124`, `pilot/reset_pilot/results/qualification.json:1650`
- **Counterexample fidelity — not fixed.** ABC phase and frame checks are fixed, and B2 now replays Q2 successfully. B1 can still confirm a different output at the reported frame, and B2 retains only the aggregate `bad` signal. `pilot/reset_pilot/baselines.py:49`, `pilot/reset_pilot/baselines.py:196`
- **Baseline scoring bias — not fixed.** B1 now tries each detecting seed until a replay confirms, and both baselines use the fixed mixed-state samples. B2’s never-X query covers the whole register, so an unrelated X bit can mask valid blame on another bit. `pilot/reset_pilot/baselines.py:21`, `pilot/reset_pilot/baselines.py:208`
- **Repair validation — fixed.** Provenance gates repaired builds, and every omission must produce a failing regression check. `pilot/reset_pilot/run.py:27`
- **Kill decision and budget — not fixed.** The scorer implements both stop conditions and Amendment 1’s drop rule. ABC’s subprocess timeout still allows 30 seconds beyond the remaining budget. `pilot/reset_pilot/run.py:198`, `pilot/reset_pilot/rr.py:249`

**New blocker.** An Icarus replay timeout escapes and aborts the entire evaluation. A timeout should produce an inconclusive result for that check. `pilot/reset_pilot/rr.py:454`, `pilot/reset_pilot/run.py:188`

Read-only review. No files modified and no F1–F8 runs.