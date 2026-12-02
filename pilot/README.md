# First sequential synthesis pilot

Run from the project root with a Yosys executable available on `PATH`:

```sh
mkdir -p pilot/results
yosys -l pilot/results/synthesis.log -s pilot/synthesize.ys
yosys -l pilot/results/equivalence.log -s pilot/equivalence.ys
```

This checks source RTL against a Yosys generic-gate netlist. It is a toolchain smoke experiment, not yet a hardware decompiler, standard-cell library comparison, or proof of recovered RTL. The design uses a synchronous reset and one clock. ABC was invoked on combinational logic, without sequential mapping via `abc -dff`; the ABC default script contains a `dretime` command, so the log should be retained rather than describing the script itself as retiming-free.

## Result, 24 November 2026

Yosys 0.68+ (`a5af9d690`), binary SHA-256 `8341f34b6ed67dcda6fc702241eb9f4a81d93f35efff76603a4ba9f29895f90f`: synthesis succeeded, producing four state cells and six combinational cells. `equiv_simple` proved all four `count` equivalence points; `equiv_induct` had no remaining points. See `results/synthesis.log` and `results/equivalence.log`.

The check matches `count` bits between the two designs and establishes their next-state/output correspondence under that matching. The scripts do not independently prove that two arbitrary, independently initialized state values agree, and impose no reset sequence. Preserve explicit state correspondence and reset/initial-state semantics in future experiments. A name match alone is not evidence of a correct state mapping: the checker must prove the corresponding logic and the initial-state relation must be justified.

## Negative control

After generating the original netlist, run:

```sh
python3 pilot/negative_control.py
yosys -Q -T -l pilot/results/equivalence_negative.log -s pilot/equivalence_negative.ys
```

The script makes a separate incorrect copy, replacing the XOR for `count[1]` with OR. Yosys found four equivalence cells, proved three, left `count[1]` unproven, and exited with status 1 at `equiv_status -assert`. Both proof scripts assert that exactly four equivalence cells exist for this particular counter. This catches a wrong count, not every possible mismatch of interface or state correspondence; a general verifier still needs explicit interface and state-map validation.

## Counter qualification and three outcomes

Run `python3 pilot/qualify.py`. The counter-specific checker verifies identical port names, directions, widths and indexing, derives the number of output bits, checks that the equivalence points cover exactly those bits, and checks that the only recognized state bits map one-to-one onto `count`. The state correspondence is thus by output position; it is not a general internal-register mapping algorithm. A matching interface is necessary but does not prove correctness.

The checker reports **equivalent** if all corresponding output points are proved; **inequivalent** only when bounded SAT finds a concrete counterexample; otherwise **inconclusive**. The trace search assumes zero initial state, reset high at step 1, and up to eight synchronous steps. A trace is evidence of a mismatch under those assumptions. No trace in eight steps is not proof of equivalence. Proof and trace logs, machine-readable reports, and WaveJSON traces are under `results/`. Proof uses the recorded Yosys binary hash and aborts if it changes.

The qualification run passed: the original was equivalent; XOR-to-OR, flipped reset, inverted enable, removed enable, and swapped next-state bits each produced an inequivalent result with a trace. An extra output was rejected as inconclusive before proof. This suite does not validate every possible error, every initial-state model, or designs with hidden state.

## Nangate45 mapped pilot

`python3 pilot/run_nangate45.py` checks pinned Yosys and Liberty hashes, maps the counter with `dfflibmap` and ABC, loads Liberty functional models, flattens and optimizes the imported cells, then runs the counter checker. The mapped netlist has four `DFF_X1` cells and the checker reported equivalent under the matched-state model. The imported functional models come from the selected Liberty file; a separate Verilog model was not required for this pilot. This is one mapping, not a 2×2 experiment or independent verification of the library model.

The checked Liberty SHA-256 is `8d540a4d4cf6d09d27c87ad067857a9c0c2eeb023ab7a56e058cd3113db4e9b1`. The platform directory has an Apache 2.0 LICENSE, but the Liberty file header also claims a separate license agreement and proprietary restrictions. The interaction of those notices and rights to redistribute mapped artifacts have not been resolved; keep library-derived files local until reviewed. The Yosys binary hash does not pin its ABC helper or all shared dependencies; retain the ABC version and mapping log and pin those dependencies before claiming full reproducibility.

## Counter recognition pilot

The semantic counter recognizer, its frozen rules, two-mapping evaluation and results are in [counter_pilot/](counter_pilot/README.md).
