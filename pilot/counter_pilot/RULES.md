# Counter recognition rules, `counter-v1`

Frozen before the evaluation split was run; the SHA-256 of `recognize.py` is in `FREEZE.json` and `run_pilot.py` refuses to evaluate if it differs. Development used only `up_w4` and `plus2_w4` under both mapping configurations.

## Input

A normalized Yosys JSON netlist (see Preprocessing). Source RTL is never read. Port names are copied into the output RTL but no decision uses them.

## Rules

- **R1 — one clock.** All flip-flops are positive-edge and share one clock net driven by a primary input. Otherwise: unsupported.
- **R2 — data inputs.** Every other primary input bit is a data input.
- **R3 — test vectors.** Variables are the data inputs plus every flip-flop output. With at most 20 variables, all assignments are enumerated (bit-parallel); with more, 4,096 seeded random vectors are used. Recognition from random vectors is a hypothesis only; the proof decides.
- **R4 — dependencies.** A next-state bit depends on a variable if flipping that variable changes it on some vector.
- **R5 — bit order.** Sort flip-flops by how many flip-flops their next state depends on. They must form an LSB-first chain: bit *k* depends on exactly bits 0..*k*. Otherwise: not recognized.
- **R6 — template and roles.** For every ordered pair (*r*, *e*) of distinct data inputs, compare every next-state bit with `r ? 0 : (e ? q + 1 : q)` on all vectors. Exactly one pair must match, and no other data input may appear in any next-state dependency. Otherwise: not recognized.
- **R7 — outputs.** Every output bit must be one of the recognized register bits. Otherwise: not recognized. This is conservative: development showed `plus2_w4` (where synthesis turned `count[0]` into a constant) is rejected here, even though a 3-bit counter on `count[3:1]` would be correct.

When recognized, the output is a single `always` block with the synchronous reset, the enable and `+ 1`. Otherwise the output is the gate-level fallback: flip-flops packed by clock and every gate copied. It is still proved, but it recovers nothing.

## Preprocessing (identical for both mapping configurations)

Read the mapped netlist with the Nangate45 Liberty functional models, except `DFF_X1`, which uses [models/DFF_X1.v](models/DFF_X1.v). Then `flatten; proc; opt_clean`, with no logic optimization. Yosys's Liberty import models the cell's `IQN` as a second independent flip-flop, adding a spurious state bit (9 instead of 8 for `up_w8` in development checks). The project model keeps one state bit and derives `QN` from it. Each row records the state-bit count under both imports.

## Mapping configurations

`synth -noabc; dfflibmap; abc -liberty`, with ABC either at its Yosys default script (`default`) or with `-script +strash;dch,-f;amap` (`amap`, area-flow mapping). `abc -D 10` was tried and gave a mapping identical to the default, so it is not used.

## Proof model (stated with every result)

Equivalence points on every output bit; `equiv_simple` then `equiv_induct`, which relate state through the outputs it drives. This assumes the two designs start in corresponding states: development showed it reports `plus2_w4` source and netlist as equivalent even though synthesis made `count[0]` constant, which differs from the source's uninitialized flip-flop before the first reset. If the proof fails, an 8-step bounded search from zero initial state with reset high at step 1 looks for a counterexample. Outcomes are *equivalent*, *inequivalent* (counterexample found) or *inconclusive*.

## Controls

For every negative design, the counter template is also emitted for the best-scoring roles regardless of the rules and proved; it should be inequivalent. That is expected only when the design really isn't a counter on its register bits (development: `plus2_w4`'s forced template proved equivalent, for the reason under R7).
