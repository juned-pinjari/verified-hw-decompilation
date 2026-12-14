**Kill the v3 launch and report the pilot.** Neither observed pair can satisfy criterion 3. The corpus-wide claim that exactly one module qualifies remains provisional.

1. **Screen.** All 48 source declarations across 32 files appear in the report. The only pairs dropped by the hierarchy filter in this run are the two replicated under `dynamic_output_top.space`. The SAT test correctly shares inputs and current register values between the two predicate settings. However, `pilot/counter_pilot/boundary_screen.py:124–150,239–247` keeps only the first matching update and checks carry or borrow only on that cell, missing separately computed widened predicates. The hierarchy filter guesses ownership from signal names and can discard a parameterized child’s pair even when its default elaboration lacks it. SAT `unknown` also leaves a pair ineligible. None of the saved corpus witnesses returned `unknown`.

2. **`-norom`.** Accept it as an explicit amendment to `docs/direction-2026-12/GATE.md`. Plain `proc` and the `$mem*` exclusion were literal rules. Disclose that the first run exposed ROM lowering, that `-norom` was adopted before counter-source inspection or v3, and that the same corpus was rerun. Preserve both run summaries if available. I verified that all nine memory-skipped modules in the rerun contain write ports.

3. **Frozen v3.** With reset inactive and identical controls, down gives `2→1, 3→2`, refuting up-R1. Up gives `1→2, 2→3`, refuting down-R1. Each pair gives distinct loads under `pilot/counter_pilot/recognize_counters.py`. I also exhaustively checked the source transition table across bit orders containing all count bits and either or both flags. Every order fails R1 in both directions, so R2 cannot rescue it. The synchronous reset to 4 is allowed by R1 but violates class C. The flags decode the next count. Neither can supply a cascade or a split with a class-C lower slice.

No files were modified.

