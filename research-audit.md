# Novelty and feasibility audit (working draft)

**Updated:** 24 November 2026  
**Status:** preliminary evidence audit; not a systematic review and not a novelty guarantee.

## Decision

**Go only to a baseline reproduction/extension pilot; novelty is not yet established.** GenEDA directly generates RTL from post-synthesis netlists, and Gate-Breaker is a recent LLM netlist-to-RTL system. The defensible question is no longer simply whether complete RTL can be generated from a netlist. A candidate contribution is an independent, design- and flow-held-out evaluation of RTL recovery on ASIC netlists, with formal equivalence as the correctness criterion and non-arithmetic designs included. This remains contingent on reading Gate-Breaker and reproducing or otherwise fairly evaluating GenEDA.

### Candidate research question

> Do current netlist-to-RTL generators generalize beyond small arithmetic examples when the ASIC synthesis mapping changes, and how often are their outputs formally equivalent to the input netlist?

Do not promise cross-vendor generalization in the first study. A first reproducible experiment can vary open cell libraries and Yosys/ABC strategies while holding out complete designs. This measures mapping/optimization shifts, not independent synthesis frontends.

## What the closest work already establishes

| Work | Task and evidence | Consequence for our scope |
|---|---|---|
| FPGA reverse-engineering toolchain (IEEE Access 2019) | Converts FPGA bitstream through a netlist to RTL; reports functionally equivalent RTL on ISCAS'85/'89 and three real applications. [IEEE paper](https://ieeexplore.ieee.org/document/8653869/) | We cannot claim that equivalent RTL recovery from a netlist has never been demonstrated. The flow is FPGA-architecture-specific, unlike generic ASIC standard-cell netlists. |
| Loop Rerolling (PLDI 2023) | Lifts unrolled hardware loops to higher-level HDL using program synthesis and symbolic equivalence. [Paper](https://pldi23.sigplan.org/details/pldi-2023-pldi/18/Loop-Rerolling-for-Hardware-Decompilation) | Direct decompilation precedent, but focused on loop structure. |
| Register Aggregation (2024) | Groups DFFs into multi-bit registers and memory structures; evaluates 13 netlists. [Paper](https://arxiv.org/abs/2409.03119) | Register/memory recovery is already occupied territory; a new method needs a distinct problem or evaluation contribution. |
| Memo (PLDI 2026) | Recovers optimization-obscured memories using equality saturation, with a Yosys-oriented implementation. [Paper](https://hardekbc.github.io/files/sisco26fungible.pdf) · [Artifact](https://github.com/pllab/elephant) | Memory recovery is a crowded and strong baseline target; do not select it casually as the sole contribution. |
| Subramanyan et al., “Reverse Engineering Digital Circuits Using Structural and Functional Analyses” (DATE 2013 / TETC 2014) | Starts from unstructured netlists and infers high-level components including register files, counters, adders, and subtractors; reports component/function coverage on benchmark circuits and a large SoC. [Open paper](https://sites.cs.ucsb.edu/~nestan/pdf/ReverseEngineeringIC.pdf) · [Journal record](https://doi.org/10.1109/TETC.2013.2294918) | Important algorithmic high-level recovery precedent. Their output is a high-level netlist/component interpretation, not necessarily synthesizable, readable RTL; nevertheless, it means structural/operator recovery itself is not new. |
| DAGNN-RE (Integration 2025) | Performs subcircuit identification on combinational netlists. Its evaluation creates functionally equivalent, structurally different netlists across libraries/strategies; it also evaluates timing-equivalent same-library variants and formally checks local datasets. [Journal article](https://www.sciencedirect.com/science/article/pii/S0167926024002074) | This preempts a general claim that cross-library/strategy generalization in netlist reverse engineering is unstudied. Its reported task is identifying which gates belong to a subcircuit, not emitting complete sequential word-level RTL. |
| GenEDA (ICCAD 2025) | Directly generates RTL from nine arithmetic gate-level netlists; the paper says RTL was synthesized using Synopsys Design Compiler / Nangate45. Evaluates syntax, supplied testbench simulation, and GPT-4o similarity, not formal equivalence. It does not describe a held-out flow split for Task 3. [Paper](https://arxiv.org/abs/2504.09485) · [Official code and Task 3 benchmark](https://github.com/hkust-zhiyao/GenEDA) | Direct baseline and nearest overlap. The official repository includes benchmark data, testbenches, evaluator, and model code; check API/checkpoint requirements and reproduce before choosing a method. The earlier artifact-barrier claim was incorrect because it examined NetTAG without following the paper's link to the separate GenEDA repository. See [baseline comparison](baseline-comparison.md). |
| Gate-Breaker (IPCCC 2025) | LLM-powered netlist-to-RTL system. Its README confirms original-testbench pass rate and AST/CFG similarity. The task fork says its dataset contains netlists, prompts, reference RTL, and testbenches, with scripts to synthesize the dataset. Exact flow and split remain unknown; formal equivalence is not established. [DOI](https://doi.org/10.1109/IPCCC66453.2025.11304682) · [Repository](https://github.com/NMSU-PEARL/Gate-Breaker) · [Task fork](https://github.com/NMSU-PEARL/verilog-eval/tree/feature/netlist-to-rtl) | Inspect submodules and obtain the primary paper before claiming our recovery task/equivalence protocol is distinct. Check for held-out-reference leakage. Do not repeat abstract-summary metrics as verified results. |
| RTL-BenchLS (2026) | Evaluates LLMs reconstructing equivalent RTL after compressing a design into text/code/diagram, with SEC/LEC. It does not appear to supply a gate-level netlist as the reconstruction input. [Paper](https://arxiv.org/abs/2606.08976) · [Artifact](https://github.com/hkust-zhiyao/RTL-BenchLS) | Important adjacent benchmark; distinguish specification/description-to-RTL round trip from netlist-to-RTL lifting. |
| SynAlign (2025) | Aligns an optimized netlist to source code that is already available. [Paper](https://arxiv.org/abs/2501.00921) | Related traceability problem, not source-free RTL recovery. |

## Dataset and flow feasibility

### Best initial route: generate paired samples with ORFS

OpenROAD-flow-scripts documents example source Verilog and design configurations, runs Yosys synthesis, and supports multiple redistributable open platforms, including Nangate45, Sky130, ASAP7, GF180, and IHP SG13G2. Its flow documentation also exposes synthesis configuration options such as ABC area/speed strategies. [ORFS platforms and licenses](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/master/docs/index.md) · [Flow tutorial](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/master/docs/tutorials/FlowTutorial.md) · [ORFS synthesis target](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/master/flow/README.md)

This makes a controlled pilot practical without a fab or commercial tool license: use the same source RTL, create mapped netlists under a small matrix of open libraries and mapping/optimization options, record tool revisions/configuration, and formally validate each source/netlist pair before it enters the benchmark. **Limit:** ORFS configurations still rely on Yosys by default, so this is not evidence of cross-vendor frontend generalization. The OpenROAD flow documents an alternate synthesis option, but its suitability and maturity for a fair experiment have not been established here.

Choose source designs only after checking their individual licenses from project-local source copies. An open PDK license does not automatically grant redistribution rights to every RTL benchmark. The first pilot does not require a full ORFS checkout or physical-design stack.

### Existing datasets: useful but not yet an ideal ready-made corpus

| Dataset | What is publicly documented | Assessment |
|---|---|---|
| TimingPredict | Repository documents 21 Sky130/OpenROAD designs and downloadable gate-level Verilog plus DEF/SDC/SPEF/SDF; its visible repository contains only a README, with raw artifacts hosted externally and no clear dataset-level license or paired source-RTL inventory. [Repository](https://github.com/TimingPredict/Dataset) | Useful leads and possibly input netlists, but not a paired ground-truth corpus as documented. Archive manifest, source RTL, provenance, and design licenses remain unverified. |
| EDA-Schema-V2 | Repository documents 18 designs, four open PDKs, 7,800+ flow instances, and an external full-dataset download; it describes stage-resolved netlist/physical data. Repository license is CC BY-NC-SA 4.0. [Paper](https://arxiv.org/abs/2605.06952) · [Repo](https://github.com/drexel-ice/EDA-schema) | Candidate for flow/config metadata and variants, but public documentation reviewed here does not establish paired RTL availability in the downloadable dataset. Noncommercial/share-alike licensing makes it unsuitable as the default for a broadly redistributable benchmark without further license analysis. |
| DeepCircuitX | Paired RTL and mapped netlists produced using Design Compiler 2019.12, multiple open technology libraries, and `compile`/`compile_ultra` settings, per its paper. [Paper](https://arxiv.org/abs/2502.18297) | Valuable evidence that paired multi-mapping data exists; generated with a commercial synthesis tool, so not a fully reproducible open-flow source. Verify actual downloadable artifacts and rights before relying on it. |
| ForgeEDA | Describes RTL, post-mapping netlists, AIGs, and placed netlists; the repository page says PM netlists are “coming soon.” [Paper](https://arxiv.org/abs/2505.02016) · [Dataset repo](https://github.com/cure-lab/LCM-Dataset) | Watch for data release; not currently the dependable pilot backbone based on repository status checked here. |

## Pilot protocol proposal

1. **First reproduce or characterize GenEDA Task 3 and Gate-Breaker.** Confirm inputs, model access, success definitions, source splits, and artifacts. Do not design a new method before this.
2. **If a baseline is runnable, reproduce on its published arithmetic set** and separately apply formal equivalence between each generated RTL and its exact input netlist. Preserve the paper's stated testbench metric so results remain comparable.
3. **Extend cautiously** to a few licensed, non-arithmetic open RTL designs (control/sequential and datapath) with unmodified source withheld from the generator.
4. **Create 2–3 mapped variants per design** using a fixed Yosys version and documented ABC/library settings. Initially call this mapping/optimization shift, not cross-tool shift.
5. **Hold out whole designs and mappings.** Do not leak variants of a source across train/test. Publish exact tool versions, configs, constraints, seeds, and failed cases.
6. **Score semantics and structure separately.** Formal equivalence to the input netlist is the correctness gate. Structural metrics should measure recovered word-level operators/registers against source annotations, not textual RTL similarity; equivalent RTL can be written in many ways.

### Pilot go/no-go criteria

- At least two materially different mapping configurations produce valid, equivalent pairs on most chosen designs.
- At least one recent direct generator (GenEDA or Gate-Breaker) can be evaluated fairly without source access at inference time, or the paper documents a concrete artifact barrier.
- Ground-truth structure labels can be measured without relying on exact text similarity.
- Formal checking semantics, including reset/initial-state assumptions, are explicit and repeatable.
- Related-work review confirms the complete-RTL + ASIC + held-out-flow combination is not already evaluated by a directly comparable paper/tool.

If the first two fail, switch to a benchmark/method feasibility paper or narrow to one recoverable construct. If the last fails, revise the gap before implementation.

## Provisional gap statement

> GenEDA demonstrates arithmetic RTL generation from ASIC gate-level netlists, while earlier work recovers selected structures and DAGNN-RE studies cross-library/strategy robustness for recognition. We will test whether these netlist-to-RTL generators generalize to held-out ASIC designs and mappings under formal equivalence checking, especially beyond the small arithmetic setting.

This is a falsifiable search hypothesis, **not a novelty claim**. The intended distinction from DAGNN-RE and RTL-BenchLS is task-level: full RTL reconstruction from a cell netlist, rather than gate-label/subcircuit recognition or text/specification-to-RTL generation.

## Open checks

- Inspect Gate-Breaker submodules and obtain/read the primary paper; establish input netlist formats, source/design splits, flow provenance, model dependencies, and exact correctness protocol. Secondary sources report benchmark counts; treat those numbers as unverified until the paper is read.
- GenEDA's full arXiv paper and official repository index have been inspected. The Task 3 benchmark, testbenches, evaluator, and model code are available; inspect detailed model inputs, checkpoints, external API requirements, and license before deciding whether a fair reproduction is practical. No reproduction has been run.
- Inspect complete DAGNN-RE protocol and artifact availability, particularly how distinct the cross-library flows are and whether labels are for subcircuits only.
- If considering either dataset further, inspect the externally hosted archive and its data license. The repository pages confirm their documented scope, but do not provide enough information to treat either as a source-paired, unrestricted benchmark.
- Verify whether ORFS's alternate synthesis option can provide a credible independent frontend comparison; otherwise keep first study explicitly within Yosys.
- Find other complete-recovery tools/papers, including FPGA and ASIC-specific work, and determine which can run on standard-cell netlists.
- Audit licensing per RTL design and PDK before redistribution, using only the project-local ORFS checkout. Do not rely on source/license observations from external checkouts.
