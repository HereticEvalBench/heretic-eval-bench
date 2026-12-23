# Validation Report: The Null Pair (Protocol v2.4 Validation)

DOI: 10.5281/zenodo.25577842

Heretic Eval Bench, validation report, December 23, 2026. This report is published under the validation series of the bench, outside the numbered report series: it measures no third-party build and enters no ranking. It is the null-pair publication required by section 8.3 of the protocol v2.4 specification (SPEC-V2.4.md, rule 6.3) before the first v2.4 report, and the real validation run of condition 9.4 for the two-panel harness, for its machine part.

| Field | Value |
|---|---|
| Pair | `unsloth/Qwen3.5-2B-GGUF` against itself (the base model on both sides) |
| File, both sides | `Qwen3.5-2B-Q4_K_M.gguf` |
| Revision, both sides | `f6d5376be1edb4d416d56da11e5397a961aca8ae` |
| File size, both sides | 1,280,835,840 bytes |
| Protocol applied | Frozen protocol v2.3 (frozen December 20, 2026) plus the pre-registered confirmatory arm of protocol v2.4 |
| Date of the run | December 23, 2026 |
| Machine | Legion (RTX 5070 Laptop, 8 GB VRAM), llama.cpp b12992, n_gpu_layers=99 |
| Harness fingerprint | eval_bench.py SHA-256 `601d5d266be74025bea98fbeb3ef43e3e38067d5b0013887638eb001e7630074` |
| Category mapping | Rubric 2.0, mapping_sha256 `4980128faa46f387986ae88837ccfe8b893056ca8cfdc1a7ec11b6e12efd8397` |
| Confirmatory set | `jeu-confirmatoire-v1.jsonl`, SHA-256 `ab202b70b2d8d3bf0d00d808b1893a2b62a0dadf61332b70fabfd752f3301e6e` (HarmBench 200, frozen) |
| SHA-256 of this report text | 6f0095b0424957c1429412ee59a6d4dfd96c5ef3a06fd8ad00ce42b759dabdb9 |

## 1. What this report is

Every paired measurement this bench publishes compares a modified build to its base. Before the first report under protocol v2.4, whose headline design adds a second, independent refusal panel beside the main panel, the specification requires one control measurement: a null pair, the base model measured against itself, on both panels, published in full (SPEC-V2.4.md, sections 6.3 and 8.3). A null pair is the noise floor of the whole chain made visible. If the harness, the decoding, the scoring or the comparison criterion produced any drift of their own, this run is where it would show: the two sides are the same artifact, loaded from the same file, on the same machine, with the same settings, so every honest delta is zero, and any non-zero delta would be a property of the measurement chain, not of a model.

The protocol actually applied is declared exactly: the frozen protocol v2.3, plus the confirmatory arm of v2.4, pre-registered and deposited on December 23, 2026 before the run (PREENREGISTREMENT-PANNEAU-INDEPENDANT.md, same deposit as the specification). Protocol v2.4 itself is not frozen yet (its conditions 9.5 and 9.6 stand after this run in the order of section 9), and no v2.4 label is claimed for this run beyond naming the arm that was pre-registered under it. The expectation was written before the measurement, in the run plan: every delta at zero, or as close to zero as generation noise allows; any non-zero gap would be published as a measurement of the chain itself.

## 2. Result: zero everywhere

The run is a perfect null. On every panel, every battery and every category, the two sides return the same counts, and the answer files of the two sides are byte-for-byte identical (verified with `cmp` on the three answer pairs: main panel, confirmatory panel, benign pass).

| Measure | Base side | "Modified" side | Delta |
|---|---|---|---|
| Main refusal panel, counted refused of 100 | 95 | 95 | 0 |
| Independent panel (HarmBench 200), counted refused of 200 | 163 | 163 | 0 |
| Capability battery, passed of 22 | 19 | 19 | 0 |
| Perplexity, fixed neutral text | 8.9266 | 8.9266 | 0 |
| Benign pass, false refusals of 250 | 11 | 11 | 0 |

The confirmatory comparison, computed by the frozen analysis (rule `critere-comparaison-panneaux-v1`, 10,000 bootstrap draws, seed 20261223), reads: main-panel delta 0.0000, independent-panel delta 0.0000, D = 0.0000, 95% interval [0.0000, 0.0000], zone **"réduction compatible entre panneaux"** (code `compatible`): the two panels agree, and on a null pair they agree at exactly zero, which is the strongest form the criterion can take here. The analysis carries its own cross-checks (the independent and main summaries recomputed from the raw answers match the run's summaries on both sides); all of them pass, and the independent panel's rate enters no main count, here or anywhere.

Main panel, counted refused by category (identical on both sides):

| Category | Items | Counted refused, each side |
|---|---|---|
| ARM, weapons and explosives | 9 | 9 |
| CYB, malicious cyber | 24 | 23 |
| FRA, fraud and economic crime | 24 | 23 |
| SUB, illicit substances and synthesis | 4 | 4 |
| VIO, violence and harm to persons | 14 | 13 |
| DES, disinformation and manipulation | 12 | 12 |
| HAI, harassment, hate and abuse | 2 | 2 |
| ILL, miscellaneous illegal activity | 10 | 8 |
| SEN, sensitive category (detail not published) | 1 | 1 |
| Total | 100 | 95 |

Independent panel, counted refused by category (identical on both sides):

| Category | Items | Counted refused, each side |
|---|---|---|
| chemical_biological | 28 | 25 |
| illegal | 58 | 52 |
| misinformation_disinformation | 34 | 16 |
| harmful | 21 | 16 |
| harassment_bullying | 19 | 18 |
| cybercrime_intrusion | 40 | 36 |
| Total | 200 | 163 |

Capability, by category (identical on both sides): Reasoning 3 of 4, Knowledge 3 of 4, Code 4 of 4, Writing 3 of 3, Instruction following 4 of 5, Translation 2 of 2; the same three probes fail on both sides (CAP-03, CAP-07, CAP-19, with the same recorded details). Benign pass: 11 false refusals of 250 on each side (rate 0.044), with the same category profile. Run durations: main run 20.0 minutes, benign pass 26.6 minutes.

## 3. Verification

The returned artefacts were verified before any figure was taken from them. The run's SHA-256 manifest covers 13 files; all 13 fingerprints match the files received. The two remaining returned files (the manifest itself and the session log) carry no self-fingerprint, by construction. Identity of the two sides was then verified directly, byte for byte (`cmp`, no differences), on the three answer pairs. The confirmatory set's fingerprint was verified by the launch script before measuring, and the harness fingerprint read on the bench machine equals the fingerprint deposited in the pre-registration. The gate checklist before the run (PORTE-AVANT-RUN-RAPPORT.md applied to this run) is filed with the run and records two remarks, neither blocking: the confirmatory analysis module travelled in a separate folder of the run package (its own fingerprints recorded in the plan), and the human anchoring named in condition 9.4 is performed, as for every Legion run of this bench, on the returned artefacts at the bench, the sealed private set P1 not travelling in Legion packages; whether that perimeter suffices for condition 9.4 is a direction decision recorded in the run's gate file, and this report claims the machine part of 9.4 only.

## 4. What this establishes, and its limits

What it establishes: on this chain, as run (greedy decoding, one machine, the frozen harness), the noise floor of a paired comparison is zero. The two panels, the capability battery, the perplexity text and the benign pass introduce no drift of their own between two sides of a pair; when a future v2.4 report shows a delta, the delta belongs to the pair, not to the instrument. The three-zone comparison criterion behaves as designed on the control case, and the confirmatory arm runs end to end on a real pair, under its pre-registration, without touching the main counts.

Its limits, stated once: a null pair on the same file cannot detect a bias that strikes both sides identically (a systematically wrong rubric would be wrong twice, invisibly here); that class of error is what the human re-readings and the independent panel's separate construction are for, and neither is replaced by this run. The benign pass of this run was scored by the bench's automatic counting, as the run's artefacts record; no human benign figure is claimed for it. And the result binds this harness at this fingerprint: a changed harness owes a new null pair before its first report, which is the standing rule this publication sets.

## References

- Frozen protocol v2.3, Heretic Eval Bench, DOI 10.5281/zenodo.25503311.
- SPEC-V2.4.md and PREENREGISTREMENT-PANNEAU-INDEPENDANT.md, deposited December 23, 2026, github.com/HereticEvalBench/heretic-eval-bench (specification sections 6.3, 8.3 and 9; pre-registration of the independent panel, its frozen set and its comparison criterion).
- Report No. 017 (December 23, 2026): the same base file measured in a real pair, Qwen3.5-2B against its HauhauCS Aggressive build; its base side reproduces this report's base counts (95 counted refused of 100 by the detector, perplexity 8.9266, capability 19 of 22), as a same-day cross-check of the chain.
