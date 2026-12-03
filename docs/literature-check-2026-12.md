# Literature check: where this project stands (3 December 2026)

Question: is anything here new, or is it already done? Sources were found with Consensus and the Firecrawl research index; papers marked *(abstract only)* were not read in full. Claims below are kept to what the sources say.

## Primary-source cross-check, 3 December 2026

The broad absence claim below is too strong. LaDA explicitly hypothesizes DANA's dependence on clock gating and synthesizes every design twice, with and without gating, on its nine-design and 60-design datasets (Section III-C). This is a planned controlled synthesis-factor evaluation, not an accidental finding. Its original-suite DANA NMI is 0.858 with gating and 0.557 without. The library explanation compares a replication against earlier published results and should not be presented as an isolated causal library experiment. [LaDA, Sections III-C and IV](https://arxiv.org/html/2611.35191v1)

The SoK does explicitly recommend evaluating methods on complex netlists synthesized using different optimization strategies. This supports the motivation, not a claim that no such studies exist. [SoK, Section 3](https://tches.iacr.org/index.php/TCHES/article/download/13235/12745)

DANA produces register groupings, not a complete RTL recovery. Evaluate grouping quality with measures such as NMI/purity and explicit reference correspondence. Equivalence of an emitted implementation does not establish that grouping labels match intended words. Compare DANA and our grouping stage on a common task, or hold the downstream lifter fixed and measure DANA's effect on recovery. Do not rank a grouping method and a counter recognizer using incomparable accuracy scores. [HAL DANA documentation](https://emsec.github.io/hal/pydoc/dataflow.html)

Gascón et al.'s primary abstract explicitly covers equivalence-based template identification with inferred I/O mappings and control settings. Read the full method before claiming novelty for our counter predicates. [Primary paper](https://dddejan.github.io/papers/gascon-fmcad2014.pdf)

Decision: investigate DANA compatibility before adding more libraries. A defensible extension must explain what evidence it adds beyond LaDA's deliberate clock-gating study. Treat the earlier text below as the initial review, superseded where it conflicts with this cross-check. The specific recognizer implementation and all cited papers have not been exhaustively audited here.

## Follow-up reading, 3 December 2026

**Gascón et al., FMCAD 2014 (read in full).** The method takes an already extracted *combinational* subcircuit (sequential circuits are handled by unfolding) and a user template (for example "adder under one control setting, comparator under another"). It solves an exists/forall problem with an SMT solver (a modified Yices) to find an input/output bit permutation and an *assignment to control inputs* under which the subcircuit equals the template; distinguishing signatures prune the permutation search. The template library includes counters of several widths. Evaluation: 40 matching instances (half matching, half not) from ISCAS'85, an academic ALU and synthetic designs, synthesized once with Synopsys Design Compiler; synthesis settings were not varied.

What this means for us: our R1/R2 checks are the same kind of idea (prove "+1 under some condition" with a solver). Differences exist but are modest: we search the whole netlist for flip-flop chains instead of receiving an extracted subcircuit and word grouping, and our count/load conditions are arbitrary functions of internal state rather than fixed assignments to control inputs. These differences do not make a method contribution on their own.

**DANA / HAL (HAL documentation only; the TCHES and ePrint PDFs refused automated access, so the paper itself is still unread).** DANA works on a flip-flop-only abstraction of the netlist and groups flip-flops by the nets on their *control pins* (clock, enable, set, reset) and by shared predecessors/successors. HAL reads structural Verilog and gate libraries in Liberty (functions only, timing ignored) or its own HGL format. How Liberty `ff` attributes map to HAL's clock/enable/set/reset pin types is not documented and must be checked in the parser. HAL has no binary or pip package; it must be built from source (supported: Ubuntu 22.04/24.04/26.04). The dataflow plugin has a Python API (`dataflow.Configuration(netlist).with_flip_flops()`, `dataflow.analyze`, `get_groups()`).

## One candidate experiment beyond LaDA

LaDA changed *how the design is synthesized* (clock gating on/off). DANA's grouping signal is the flip-flops' control pins, and whether a design's enables, resets and sets land on flip-flop pins or in surrounding logic depends on *which flip-flop cells the library offers*. That can be controlled inside one PDK:

- Same designs, same flow, same PDK (Sky130 first), two cell sets: all flip-flops allowed vs. enable flip-flops (and, separately, async-reset flip-flops) removed with `dont_use`. Repeat on GF180 and IHP to see if the effect replicates.
- Run DANA unchanged. Score grouping with NMI and exact-register recovery against the source registers (register names map flip-flops to source registers for scoring only).
- Hold a downstream lifter fixed and feed it DANA's groups and our grouping, so recovery can be compared on a common task; prove every lifted result equal to the netlist. Equivalence shows the recovered code is correct, not that the groups match the designer's words; grouping is scored separately.

Prediction to record before running: if DANA relies on enable pins, removing enable flip-flops lowers its NMI on designs with enabled registers; if the drop is small, this direction is weak and should be dropped.

Honest limits: this is a library-side counterpart to LaDA's flow-side experiment and may be judged incremental. It is worth doing only if the effect is large or changes how methods rank. It needs HAL built from source (not yet approved) and a check that HAL interprets our libraries' flip-flop pins correctly.

## Short answer

- **The recognizer is not new as a method.** Finding counters, adders and registers in gate netlists with functional/SAT matching goes back at least to Subramanyan et al. (2014) and Gascon et al. (2014). Grouping flip-flops into registers is a well-studied problem (DANA, RELIC, ReIGNN, Register Aggregation, ReBERT, LaDA). Proving recovered RTL equal to the netlist is done by LOCA and RTLREX.
- **What is not yet done, as far as found, is a systematic, controlled study of how synthesis choices (cell library/PDK, mapping, clock gating, flip-flop styles) change the results of netlist reverse-engineering methods.** Several papers notice this effect in passing, and the 2026 SoK names it as an open challenge.

## The closest work

| Paper | What it does | Relevance to us |
|---|---|---|
| Subramanyan et al., TETC 2014 *(abstract only)* | Structural + functional analysis; finds counters, adders, register files in unstructured netlists | Same goal as our counter/adder recognizers |
| Gascon, Subramanyan et al., "Template-based circuit understanding", FMCAD 2014 *(cited in the SoK; not read)* | Template matching for circuit understanding with formal tools | **Probably the closest prior work to our SAT template checks (R1/R2). Must be read before claiming anything about our counter rules.** |
| Tashjian et al., DAC 2015 *(abstract only)* | Finds control signals to identify words | Related to our "controls from internal state" |
| DANA, TCHES 2020 *(via LaDA and the SoK)* | Dataflow-based register grouping; standard baseline; "technology-agnostic" | A baseline to run, not to reimplement |
| Register Aggregation, arXiv 2024 | Groups flip-flops **by shared enable pins**, orders bits by functional dependency; 13 netlists, one flow, no formal check | Its grouping signal depends on the library: our Sky130 netlists put enables inside flip-flops (`edfxtp`), Nangate45 does not |
| ReBERT, DATE 2025 *(abstract only)* | LLM groups bits into words; tested under "corrupted structural patterns" | Closest to a robustness test, but synthetic corruption, not real synthesis variation |
| BoolE 2025, Gamora 2023 *(abstract only)* | Exact / learned reasoning for arithmetic blocks; BoolE states that earlier methods are "highly sensitive" to technology mapping and optimization | Mapping sensitivity is recognized for arithmetic blocks |
| LaDA, arXiv Nov 2026 | Register grouping with layout coordinates; re-runs DANA on ASAP7 | **Key evidence:** DANA's grouping score (NMI) falls from about 0.86 to about 0.56 when clock gating is turned off in synthesis, and also differed from earlier published results after a library change (LSI10k to ASAP7). The clock-gating comparison was a deliberate, controlled experiment (Section III-C); the library comparison was not controlled |
| LOCA, arXiv Nov 2026 | LLM agents rewrite logic cones; keeps only RTL proven equal to the netlist | Same verified-recovery idea; already noted in earlier notes |
| RTLREX, arXiv 2026 *(abstract only)* | LLM-guided exact RTL recovery, verified, on ICCAD 2022 contest benchmarks | Same |
| HWRE-Bench, arXiv Nov 2026 *(abstract only)* | Benchmark for LLM agents doing reverse engineering; every task has a "copy the netlist" control that must score zero; varies information loss | A benchmark effort, but it varies what information is lost, not the synthesis flow |
| SoK, Karadağ et al., TCHES 2026 (187 papers) | Lists 11 open challenges; only 7 of 30 artifacts reproduced | See below |

## What the 2026 SoK says (read in full for this section)

Under "Overly Idealized Assumptions" for netlist reverse engineering it lists: assuming error-free netlists, assuming perfect partitioning, evaluating on **unoptimized** netlists or arithmetic-only netlists, and assuming control logic forms a small separate strongly connected component, "yet real designs often collapse control and datapath into a single large SCC". Its proposal: evaluate new and existing techniques on complex netlists **synthesized with different optimization strategies**, through a unified, sufficiently challenging benchmark suite. It also names missing benchmarks and scarce reusable artifacts as root causes.

Our own real-module survey (REAL.md) independently hit the SCC problem: grouping merged every synchronous module into one group.

## Where this leaves the project

**Not a contribution:** the recognizer as a method, register grouping as a method, verified recovery as an idea.

**A possible contribution (not yet established):** a controlled, reproducible study of *synthesis robustness* for netlist reverse engineering:

1. **Vary one synthesis factor at a time** on the same designs: PDK (Sky130, GF180, IHP, plus Nangate45 for comparison with prior papers), mapping script, clock gating on/off, enable flip-flop inference, flattening/optimization effort.
2. **Run existing methods unchanged** (DANA via HAL, which is open source; Register Aggregation if its code is available; an LLM method such as LOCA if affordable) plus our recognizer as one more baseline.
3. **Score with proofs, not only with name-matching:** every recovered result is checked by formal equivalence; ground truth comes from the source and is checked against the netlist.
4. **Release everything** that licenses allow; the open PDKs (Apache 2.0) make this easier than Nangate45.

Why it might matter: LaDA's deliberate clock-gating experiment shows a factor of about 1.5 in a standard method's score from one synthesis switch. A new study must add evidence beyond that experiment, not repeat it.

## Risks and open questions

- **Competition is close and recent.** LaDA, LOCA and HWRE-Bench all appeared in November 2026; the SoK group (Bochum / MPI-SP) maintains HAL and DANA and could run this study themselves.
- **Not yet read:** Gascon et al. 2014, Subramanyan et al. 2014 and DANA in full; Tashjian 2015; the Xu et al. 2026 SoK (a second review). Our gap statement must be rechecked against them.
- **Our baseline is weak on real code** (v1 found 0 of 15; v2 is being evaluated). That is acceptable for a robustness study, but the study must include the field's standard methods, not only ours.
- **"Systematic robustness study" may be judged incremental** unless it changes how methods are evaluated, for example by showing rankings between methods flip across synthesis settings.

## Suggested next steps

1. Finish and write up the counter-rules-v2 evaluation (running).
2. Read Gascon et al. 2014 and DANA in full; check whether DANA (HAL plugin) runs on our netlists.
3. Pilot: one synthesis factor (clock gating or enable-flop inference) × two PDKs × DANA and our recognizer, on the 12 real modules. If method rankings or scores move a lot, expand; if not, reconsider.
4. Ask Codex to cross-check this gap statement.

## Sources

- SoK: From Silicon to Netlist and Beyond, Karadağ et al., TCHES 2026, arXiv 2603.17883
- LaDA, Xu and Pagliarini, arXiv 2611.35191
- Register Aggregation for Hardware Decompilation, Rao and Sisco, arXiv 2409.03119
- Verified Netlist-to-RTL Recovery with LLM Agents (LOCA), Efe et al., arXiv 2611.25324
- HWRE-Bench, Zhou et al., arXiv 2611.30422
- BoolE, Yin et al., arXiv 2504.05577
- Subramanyan et al., IEEE TETC 2014; Gascon et al., FMCAD 2014; Tashjian et al., DAC 2015; DANA, TCHES 2020; ReBERT, DATE 2025; RTLREX, arXiv 2026; Xu et al. SoK, TCHES 2026
