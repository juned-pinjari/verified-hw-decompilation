# REA repository fit assessment

**Checked:** 2 November 2026  
**Repository:** [morluto/rea](https://github.com/morluto/rea)  
**Purpose of this note:** decide whether REA belongs in this hardware-decompilation project.

## Finding

REA is not a drop-in netlist-to-RTL tool or a baseline for this study. Its published target list covers software/application artifacts such as native binaries, JavaScript/Electron, .NET, Android, firmware, packets, and runtime behavior. It returns findings such as pseudocode, assembly, recovered module relationships, and evidence from program behavior. The repository's listed native analysis providers include Ghidra, IDA, Hopper, and related binary tools. It does not list Verilog, standard-cell netlists, RTL, or synthesis-flow analysis as supported input types. See the [official README](https://github.com/morluto/rea).

An ASIC gate-level netlist is a graph of logic cells and signals, not an instruction stream or software package. Software decompilers therefore cannot directly recover RTL abstractions from it. Pointing REA at a `.v` file would not supply the technology-aware parsing, sequential semantics, word-level inference, or formal-equivalence checks required by our research question.

## What may transfer

REA's evidence-oriented workflow is a useful design reference: keep intermediate observations tied to the artifact and expose uncertainty/limits. We can apply that principle in our own research logs by recording, for every recovered construct, the supporting gates/nets, inference rule/model, confidence, and formal-check result. This is a project practice, not a claim that REA's implementation is part of our method.

## Decision

- Do not install or integrate REA as a project dependency or claim it as a decompilation baseline.
- Do not change the research question to general software reverse engineering.
- Keep the core pipeline hardware-specific: parse mapped netlists, infer word-level structure, emit candidate RTL, and check equivalence.
- Revisit REA only if a later research question explicitly evaluates evidence-grounded agent orchestration across reverse-engineering domains.

No REA code was cloned, installed, or run. This was a read-only review of its official repository README.
