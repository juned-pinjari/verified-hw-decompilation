Draft 2 addresses items **2–4**. The other six need small corrections. Line numbers refer to `docs/boundary-pilot-report.md`.

1. **Partial** (116, 149). Name the two checks and their outcomes for the 316 forms: matched-state inconclusive, reset-based inapplicable.
2. **Pass.** Replay starts, reset recurrence, and saved-trace edge qualification are correct.
3. **Pass.** The 3+5 cascade, bit-4 split, and SPI width and carry details are correct.
4. **Pass.** The earlier query average is corrected, and membership queries are reported separately.
5. **Partial** (18, 54, 146). Some rejections have no transition counterexample. Structural rejection includes clock mismatch. A nonzero load can disqualify one form without implying `neither`.
6. **Partial** (9–12). The literature scope is fixed. Add the four chain rejections.
7. **Pass.** Run-limit disclosure, qualification, design counting, and the unresolved query and audit scope are covered.
8. **Partial** (168–192). Restore “after D” and “full eligible set.” Give pinned input locations and identify Git-ignored outputs.
9. **Partial** (14). Definitions and disclosure are present. Wrap only describes up-counting.

Two additional unsupported claims: the driver does not hash-check the qualification checkpoint (74), and regeneration requires the existing ORFS sources (192). Draft 1 was unavailable for checking when those claims appeared.