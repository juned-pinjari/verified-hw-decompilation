# Literature check: counter-triggered ("time-bomb") Trojans in gate netlists (Claude, 14 December 2026)

Written before reading Codex's check. Source: three Consensus searches (about 85 results, abstracts only; full papers not read). Everything below is from abstracts unless stated.

## What the field mostly does

**Machine learning or structural scoring on gate netlists.** These methods rank gates or nets as suspicious; they do not give evidence that a trigger can fire. Examples:
- GNN detectors: Yasaei et al., TCAD 2022; TrojanSAINT, ISCAS 2023; GATE-Net, HOST 2021; NHTD-GL, TC 2023.
- Gradient boosting and XGBoost detectors.
- Controllability/observability scoring: COTD (Salmani, TIFS 2016); SCOAP-based methods.
- Unsupervised sequential-context ranking (VDAT 2026).
- LLMs: TrojanWhisper, IEEE Access 2026, at RTL.

Most are evaluated on Trust-Hub. A 2026 comparison reports gate-level precision around 48% at about 69% recall (Whitten et al., JETTA 2026), so false positives are a known problem.

## Formal and test-generation work: the closest prior work

| Work | What it does | How it relates to us |
|---|---|---|
| **Duque Antón et al., DATE 2024**, "A Golden-Free Formal Method for Trojan Detection in Non-Interfering Accelerators" | Formal property checking at **RTL**. Claims exhaustive detection of **all sequential Trojans** in the Trust-Hub accelerators, without a golden model | **Strongest prior work.** It works at RTL and only for non-interfering accelerators. We would need to show what a gate-level, counter-specific method adds |
| Cruz et al., VLSID 2018, "Hardware Trojan Detection Using ATPG and Model Checking" | ATPG and model checking to activate triggers | Trigger activation with formal tools already exists |
| VeriTrust (Zhang et al., TCAD 2015) | Flags trigger inputs that verification tests never sensitize | Classic baseline. Trojan designs have been built to evade it (DeTrust, "Blinding HT") |
| Hu et al., TDSC 2025, "Design for Assurance" | Extracts properties automatically and checks them formally, on LUT netlists, detecting Trojans from Trust-Hub, ATTRITION and others | Netlist-level and formal, but for FPGA LUT netlists |
| Dai et al., TODAES 2022 | Symbolic detection of Trojans triggered by FSM don't-care transitions | Formal, but for a different trigger kind |
| Lyu et al., TCAD 2020; Pan et al., ASP-DAC 2021 | Test generation to activate rare triggers (clique sampling, reinforcement learning) | Simulation-based, gives no guarantee |
| **SeqCube-HT (Xu et al., Cybersecurity 2026)** | Generates sequential Trojan **benchmarks** whose triggers are executable from reset | Shows that "fires from reset" evidence matters. A possible source of test cases |

## Caution about usefulness

Di Natale et al. (ETS 2026), "Hardware Trojan Horses: Two Decades Later", report that publicly documented, reproducible Trojan incidents in real systems are **extremely rare**, and question how realistic academic threat models are. That bears directly on the owner's goal of industry usefulness.

## My reading so far

- A counter-trigger checker that gives a **replayable firing sequence from reset**, or a **bounded or full proof that the trigger cannot fire**, on **gate netlists**, is not obviously covered by the work above.
- **But the space is close.** Formal RTL detection already exists (DATE 2024), trigger activation with model checking exists (2018), and formal detection on LUT netlists exists (2025).
- A credible contribution would have to be narrow:
  - counter-word recovery that makes reachability tractable, for example a time bomb at count 2^20, which a plain bounded check cannot reach;
  - gate-level evidence, compared directly against VeriTrust/COTD-style flags and a GNN baseline, on Trust-Hub gate-level netlists.
- **The real technical question:** can we prove or refute reachability of a far-away count faster by reasoning about the recovered counter word, rather than unrolling every clock cycle? If yes, that is a concrete technical gain. If no, the idea adds little.
