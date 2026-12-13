**Hold re-freezing.** Findings 2 and 5 still have blocking gaps. This was a read-only review. I did not run the pipelines.

1. **Blocking · Finding 2.** Replay can confirm a trace with missing initial-state bits or inputs because it fills them with zero and never checks the first vector against `reset`. It can also crash on a short initial-state string. Validate the decoded trace shape and reset vector before awarding `confirmed`. The eight seeded variants test dependence on sampled initial states. A `false` flag means those samples agreed. [boundary_trace.py:123](pilot/counter_pilot/boundary_trace.py#L123), [boundary_trace.py:137](pilot/counter_pilot/boundary_trace.py#L137), [run_boundary.py:79](pilot/counter_pilot/run_boundary.py#L79)

2. **Blocking · Finding 5.** A step timeout followed by a failed carry query becomes `admissible: "no"` and disappears from `unknown_parts`. A cut can also still become `neither` with an unknown slice. Both violate the frozen rule that a timeout yields `unresolved`. [boundary_check.py:202](pilot/counter_pilot/boundary_check.py#L202), [boundary_check.py:223](pilot/counter_pilot/boundary_check.py#L223), [boundary_manifest.py:27](pilot/counter_pilot/boundary_manifest.py#L27)

3. **Should-fix · Findings 2 and 5.** The JSON distinguishes structural, arbitrary-state, and replayed evidence. The driver summary still prints bare `split-only` for each cut. Render the evidence alongside the verdict so structural and arbitrary-state cases cannot be read as replay-backed v3 refutations. [run_boundary.py:85](pilot/counter_pilot/run_boundary.py#L85), [run_boundary.py:215](pilot/counter_pilot/run_boundary.py#L215), [BOUNDARY.md:56](pilot/counter_pilot/BOUNDARY.md#L56)

4. **Minor · Finding 3.** The code constrains only the first edge, consistent with the intended protocol. The frozen text still says “exactly one edge.” Record explicitly that reset may stay asserted or be reasserted from edge two onward. This clarification needs no constraint change. [boundary_trace.py:114](pilot/counter_pilot/boundary_trace.py#L114), [boundary_manifest.py:30](pilot/counter_pilot/boundary_manifest.py#L30)

5. **Pass on inspection · Findings 4, 6, and 7.** Reset gating matches the brute-force oracle. Decoded evidence is re-evaluated, raw chain bits are validated, and the driver checks the requested pins before running either suite. [boundary_check.py:62](pilot/counter_pilot/boundary_check.py#L62), [boundary_dev.py:88](pilot/counter_pilot/boundary_dev.py#L88), [boundary_check.py:146](pilot/counter_pilot/boundary_check.py#L146), [run_boundary.py:102](pilot/counter_pilot/run_boundary.py#L102), [run_boundary.py:178](pilot/counter_pilot/run_boundary.py#L178)

Both blocking items are closed in the diff. I found no remaining code blocker to re-freezing.

- `pilot/counter_pilot/boundary_trace.py` checks the full step range, binary values and widths for the initial state and every modeled input, and the step‑1 reset vector. The driver only replays `found` traces and only confirms them when replay from the solver’s initial state reproduces the violation.
- `pilot/counter_pilot/boundary_check.py` gives `unknown` precedence for word admissibility and makes any cut with an unknown part `unresolved`. `pilot/counter_pilot/run_boundary.py` prints available evidence alongside displayed cut verdicts.

The existing freeze is tracked, and `--freeze` refuses to overwrite it. Preserve the old record when creating the new freeze. This was a read-only review. `git diff --check` passed, and I ran no pipelines.

