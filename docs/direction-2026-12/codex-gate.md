**Condition 1 passes on the recorded evidence.** The parser rejected the signed decimal field, dropping `q` and leaving the cut unresolved. The saved transition `0xbfffffff → 0x40000000` violates the step rule, and the trace parser accepts signed values. I checked the parser and its validation path. The saved-model replay and log-wide audit are documented in `pilot/counter_pilot/BOUNDARY_LOG.md`. Preserve the frozen verdict and freeze the fix before round two.

**Corpus.** Use ORFS `3a964e13`: `ORFS/flow/designs/src/aes`, `ORFS/flow/designs/src/dynamic_node`, and `ORFS/flow/designs/src/riscv32i`. These are the remaining independent Verilog-only bundles below 10,000 Verilog lines after the stated exclusions and exclusion of both Chameleon trees to avoid reused IP. They contain 32 `.v` files and 8,738 lines. I verified the pin and inventoried filenames and line counts only. No download is needed for this screen.

**Eligibility.** Enumerate every declared module once at default parameters, including submodules as standalone tops. Run `read_verilog; hierarchy -check -top …; flatten; proc`, then inspect RTLIL. Log skips for parse or elaboration failures, black boxes, memories before mapping, latches, or anything other than one shared primary-input clock and edge.

- Find a register `L` of at least two bits with a non-reset branch assigning width-truncated `L+1` or `L-1`. Find a distinct register or flag `U` whose next-state data or enable uses an equality of `L` to a constant, including zero/all-ones reductions. Require a SAT witness that toggling that predicate can change `U`’s next value with other inputs and state held fixed.
- Also recognize carry/borrow from widened `L±1`. Tag a natural-wrap cascade when, with reset inactive, `U` steps in the same direction exactly on an enabled wrap of `L` and holds otherwise. Require a wrap witness.
- Assign each pair to its lowest common instance. Collapse duplicate cuts by ordered register bits and direction, keeping all tied distinct cuts. Collapse identical elaborations after canonicalizing names and source locations, keeping the lexicographically first path. Count each eligible module once.

**Budget and decision.** Use Nangate45 default as primary and Sky130 HD default as replication. Cap each configuration at two single-worker machine-hours end to end, including child processes. Reserve four hours for screening and qualification, so `4 + 4N ≤ 24` requires at most five eligible modules. Freeze limits before v3 and count every timeout as unresolved. TIMER32’s 124,611 queries per configuration make a flop-count estimate unreliable.

**Go for screening only.** Launch v3 only if the full set fits and at least one surviving cut could satisfy criterion 3. Otherwise kill round two and report the pilot.

