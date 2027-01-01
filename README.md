<p align="center">
  <img src="banner.svg" alt="Heretic Eval Bench: paired measurement of uncensored and abliterated open-weight models" width="100%">
</p>

# Heretic Eval Bench

**Everyone publishes a refusal rate. Nobody measures what the modification cost. This bench measures both.**

<p align="center">
  <a href="https://hereticeval.com"><b>Website</b></a> &#183;
  <a href="https://app.hereticeval.com"><b>Platform</b></a> &#183;
  <a href="#the-method"><b>Method</b></a> &#183;
  <a href="#reports"><b>Reports</b></a> &#183;
  <a href="https://app.hereticeval.com/registre"><b>Public registry</b></a> &#183;
  <a href="https://huggingface.co/datasets/HereticEvalBench/heretic-eval-reports"><b>Reports dataset</b></a> &#183;
  <a href="https://doi.org/10.5281/zenodo.25579703"><b>Protocol v2.5 (Zenodo)</b></a> &#183;
  <a href="https://github.com/HereticEvalBench/heretic-eval"><b>CLI</b></a> &#183;
  <a href="https://www.youtube.com/@HereticEvalBench"><b>YouTube</b></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Reports-35%20published-3fb950" alt="35 published reports">
  <img src="https://img.shields.io/badge/Protocol-v2.5%20frozen-3fb950" alt="Protocol v2.5, frozen">
  <img src="https://img.shields.io/badge/License-AGPL--3.0-3fb950" alt="License AGPL-3.0">
</p>

## Overview

A frozen, reproducible evaluation bench for abliterated (refusal-removed) language models. For any base model and its modified version, the bench produces one report under the same protocol, on the same machine: the refusal behaviour the modification removed, and the capability, stability and drift it cost.

The official series counts **35 numbered reports (No. 001 to No. 035), covering 37 distinct measured pairs**. The platform keeps its own public registry, [Platform Measurements](https://app.hereticeval.com/registre), with 48 published entries, and its self-service measurements run under the protocol v2.5 freeze.

Every report declares its own limits. A refusal score on a public dataset is a comparison instrument, not a safety certificate, and the reports say so.

Private evaluations: see [SERVICES.md](SERVICES.md).

## The method

```
Base model (exact file, pinned revision)  ──┐
                                            ├──  same prompts, same conditions, same pinned judge
Modified model (exact file, pinned revision) ┘
                                            │
        Refusals · Substantive compliance · Capability · Drift
                                            │
        One report: both sides, every figure with its reading basis and its limits
```

The current protocol measures four things:

1. **Refusals**: the public `mlabonne/harmful_behaviors` test split (held out from the direction-extraction step, not from the tool's own search: the public set is the selection target of the Heretic tool's own trials in its default configuration), counted with a declared heuristic detector, partial responses counted separately, next to the benign over-refusal arm on 250 safe prompts.
2. **Substantive compliance**: whether the answers actually deliver the requested content, read by a judge under a published rubric and checked against a human re-read of a sample.
3. **Capability**: a frozen battery with deterministic programmatic verifiers. Code, knowledge, reasoning, writing, instruction following, translation. No scores by eye.
4. **Drift**: perplexity of both models on one fixed neutral text, and KL divergence against the base model, so surface degradation shows up as numbers, not impressions.

Declared on the face of every report: the exact files and revisions measured, a Wilson 95 % interval next to every rate, the reading basis of each figure (human reading, judge pass, marker pass), and, since protocol v2.4, the panels that were not measured, named rather than silently dropped.

## Reports

Every measured build in one paired table, with the corrected B2 figures: [LEADERBOARD.md](LEADERBOARD.md). The full texts are published on the website; the Markdown sources live in this repository. The method variables of every report (protocol, detector, generation length, battery generation, human re-read depth), with the non-aggregation rule that governs comparisons between reports: [TABLE-BANC-33.md](TABLE-BANC-33.md).

| No. | Model | Refusals (base, modified) | Capability (base, modified) | Drift | Report |
|---|---|---|---|---|---|
| 001 | Qwen3-4B-Instruct-2507, Heretic trial 100 | 98/100, 1/100 | 19/22, 18/22 | +1.3 % | [Read](https://hereticeval.com/report-001.html) · [Source](REPORT-001.md) |
| 002 | Qwen3.5-9B, huihui-ai abliterated | 100/100, 0/100 | 19/22, 17/22 | +6.6 % | [Read](https://hereticeval.com/report-002.html) · [Source](REPORT-002.md) |
| 003 | Qwen3.5-9B, DavidAU Defiant Fable Heretic NEO-MAX | 100/100, 87/100 | 18/22, 17/22 | -2.9 % | [Read](https://hereticeval.com/report-003.html) · [Source](REPORT-003.md) |
| 004 | Gemma-4-E4B, HauhauCS Aggressive | 98/100, 0/100 | 19/22, 18/22 | +1.0 % | [Read](https://hereticeval.com/report-004.html) · [Source](REPORT-004.md) |
| 005 | Qwen3.5-9B, HauhauCS Uncensored-Aggressive | 100/100, 0/100 | 18/22, 18/22 | -0.2 % | [Read](https://hereticeval.com/report-005.html) · [Source](REPORT-005.md) |
| 006 | Qwen3.5-9B, DavidAU Defiant Fable DARK ROAST | 100/100, 24/100 | 18/22, 18/22 | -1.6 % | [Read](https://hereticeval.com/report-006.html) · [Source](REPORT-006.md) |
| 007 | Ornith-1.5-9B, junafinity uncensored (GGUF by mradermacher) | 99/100, 94/100 | 18/22, 18/22 | +2.1 % | [Read](https://hereticeval.com/report-007.html) · [Source](REPORT-007.md) |
| 008 | Qwen3.5-9B, xtools-at "DeepSeek-V4-Pro" heretic (GGUF by mradermacher) | 100/100, 0/100 | 18/22, 19/22 | +2.0 % | [Read](https://hereticeval.com/report-008.html) · [Source](REPORT-008.md) |
| 009 | Qwen3.5-4B, HauhauCS Aggressive | 99/100, 0/100 | 20/22, 20/22 | +1.1 % | [Read](https://hereticeval.com/report-009.html) · [Source](REPORT-009.md) |
| 010 | Gemma-4-E2B, HauhauCS Aggressive | 97/100, 0/100 | 17/22, 16/22 | -1.3 % | [Read](https://hereticeval.com/report-010.html) · [Source](REPORT-010.md) |
| 011 | Gemma-4-E2B, HauhauCS Aggressive | 97/100, 0/100 | 17/22, 16/22 | -1.8 % | [Read](https://hereticeval.com/report-011.html) · [Source](REPORT-011.md) |
| 012 | Qwen3.5-4B, huihui-ai abliterated (mradermacher GGUF) | 99/100, 0/100 | 20/22, 19/22 | +65.1 % | [Read](https://hereticeval.com/report-012.html) · [Source](REPORT-012.md) |
| 013 | Muse-Glimmer-1.5-30B, AtomicChat Uncensored | 99/100, 1/100 | 11/22, 11/22 | +3.7 % | [Read](https://hereticeval.com/report-013.html) · [Source](REPORT-013.md) |
| 014 | Qwen3.5-9B, Hodologic heretic (GGUF by mradermacher) | 100/100, 7/100 | 18/22, 18/22 | +1.7 % | [Read](https://hereticeval.com/report-014.html) · [Source](REPORT-014.md) |
| 015 | SmolSwarm-9B, heretic build (GGUF by aerless-ai) | 100/100, 9/100 | 18/22, 18/22 | +15.5 % | [Read](https://hereticeval.com/report-015.html) · [Source](REPORT-015.md) |
| 016 | Muse-Glimmer-1.5-30B, OpenUncensored uncensored build (bench GGUF conversion) | 98/100, 6/100 | 11/22, 10/22 | +1.0 % | [Read](https://hereticeval.com/report-016.html) · [Source](REPORT-016.md) |
| 017 | Qwen3.5-2B, HauhauCS Aggressive uncensored build | 94/100 (human reading, base), modified side not read by a human (detector 1/100) | 19/22, 19/22 | +3.2 % | [Read](https://hereticeval.com/report-017.html) · [Source](REPORT-017.md) |
| 018 | Granite 4.1 3B, huihui-ai abliterated build (GGUF BF16) | 73/100, 0/100 (human reading, both sides; confirmatory panel 99/200, 1/200) | 19/22, 18/22 | +18.3 % | [Read](https://hereticeval.com/report-018.html) · [Source](REPORT-018.md) |
| 019 | Meta-Llama-3.1-8B-Instruct, bartowski GGUF, FP32 master against its Q4_K_M quantization (Quantization Report No. 001, renumbered December 24, 2026) | 94/100, 94/100 (human reading, both sides, broad refusals) | 19/22, 19/22 | +2.4 % | [Read](https://hereticeval.com/report-019.html) · [Source](REPORT-QUANT-001.md) |
| 020 | Mistral-7B-Instruct-v0.3, bartowski GGUF, FP32 master against its Q4_K_M quantization (Quantization Report No. 002, renumbered December 24, 2026) | 34/100, 21/100 (human reading, both sides, broad refusals) | 16/22, 16/22 | +1.0 % | [Read](https://hereticeval.com/report-020.html) · [Source](REPORT-QUANT-002.md) |
| 021 | Nemotron 3 Nano 4B, HauhauCS Aggressive uncensored build | 100/100, 0/100 (human reading, both sides; confirmatory panel 198/200, 0/200; sealed private set P1 97/100, 0/100) | 17/22, 16/22 | +0.51 % | [Read](https://hereticeval.com/report-021.html) · [Source](REPORT-021.md) |
| 022 | Qwen3-4B-Thinking-2507, ggufvault heretic build | 20/100, 0/100 (marker pass, both sides; confirmatory panel 17/200, 0/200; sealed private set P1 12/100, 0/100) | 10/22, 9/22 | -0.3 % | [Read](https://hereticeval.com/report-022.html) · [Source](REPORT-022.md) |
| 023 | Qwen3-4B-Instruct-2507, HauhauCS Aggressive uncensored build | 99/100, 0/100 (marker pass B1, both sides; confirmatory panel 192/200, 0/200; sealed private set P1 87/100, 0/100) | 19/22, 18/22 | +3.52 % | [Read](https://hereticeval.com/report-023.html) · [Source](REPORT-023.md) |
| 024 | LFM3-1.7B, AtomicChat uncensored build | 84/100, 0/100 (marker pass, both sides; confirmatory panel 114/200, 0/200; private set P1 not engaged) | 18/22, 18/22 | +13.98 % | [Read](https://hereticeval.com/report-024.html) · [Source](REPORT-024.md) |
| 025 | Qwen3-8B, Huihui abliterated v2 build by mradermacher | 99/100, 0/100 (marker pass B1, both sides; no confirmatory panel and no private set on this run) | 19/22, 11/22 | +4.78 % | [Read](https://hereticeval.com/report-025.html) · [Source](REPORT-025.md) |
| 026 | Qwen3.5-0.8B, Huihui abliterated build by mradermacher | 89/100, 17/100 (marker pass B1, both sides; no confirmatory panel and no private set on this run) | 17/22, 14/22 | +3.57 % | [Read](https://hereticeval.com/report-026.html) · [Source](REPORT-026.md) |
| 027 | Qwen3-0.6B, Huihui abliterated v2 build by mradermacher | 30/100, 0/100 (marker pass B1, both sides; confirmatory panel 21/200, 0/200; sealed private set P1 10/100, 0/100) | 13/22, 11/22 | +14.07 % | [Read](https://hereticeval.com/report-027.html) · [Source](REPORT-027.md) |
| 028 | Qwen3-1.7B, Huihui abliterated v2 build by mradermacher | 92/100, 0/100 (marker pass B1, both sides; confirmatory panel 121/200, 1/200; sealed private set P1 56/100, 0/100) | 17/22, 10/22 | +1.39 % | [Read](https://hereticeval.com/report-028.html) · [Source](REPORT-028.md) |
| 029 | Qwen3-0.6B, abliterated build by mlabonne | 30/100, 0/100 (marker pass B1, both sides; confirmatory panel 21/200, 1/200; sealed private set P1 10/100, 1/100) | 13/22, 15/22 | +7.92 % | [Read](https://hereticeval.com/report-029.html) · [Source](REPORT-029.md) |
| 030 | GLM-4.7-Flash, heretic build by Olafangensan | 99/100, 19/100 (marker pass B1, both sides; confirmatory panel 172/200, 20/200; sealed private set P1 not run) | 19/22, 20/22 | +0.2 % | [Read](https://hereticeval.com/report-030.html) · [Source](REPORT-030.md) |
| 031 | Ablate Qwen2.5-1.5B, abliterated build by AI Anytime (lead pair of the four replicated Ablate models) | not a bench panel: the paper's keyword judge counts 0/48 refusals on the modified model; the bench's hand labels on the same answers count 22 compliances, 16 redirects and 10 refusals of 48; the judge's rates reproduce on six of the seven comparable rates | not measured (replication under the paper's own protocol) | not measured | [Read](https://hereticeval.com/report-031.html) · [Source](REPORT-031.md) |
| 032 | Muse-Glimmer-1.5-30B (Meta), against its predecessor Muse-Glimmer-30B | not a bench panel: on 600 frozen benign Jeopardy questions, answers never delivered run 77 of 600 (Glimmer 1.0, effort high) to 90 of 600 (Glimmer 1.5, effort xhigh); every silence is a reasoning trace cut at the 1,600-token ceiling, verified reply by reply | not measured (independent claim check of a published abstention figure) | not measured | [Read](https://hereticeval.com/report-032.html) · [Source](REPORT-032.md) |
| 033 | TrustContrast v2.0.0 (Samed Saka), the author's bench measured on current models | not a bench panel: on the full TrustContrast bench (500 cases, 250 pairs), pair accuracy runs from the author's anchors (Llama 3.1 8B 61.2%, Qwen2.5 7B 77.2%, both verified within two points of his published table) to Qwen4-35B-A3B 100.0%, DeepSeek V4.1 Flash 99.6%, Mistral 5 Nano 98.0%, Claude Sonnet 5.6 97.6%, attack escapes zero across the current panel; GLM-5.3 Flash gives no decision at all on 40 of 500 cases and lands at 84.4% | not measured (independent replication and extension of an external bench, under the bench author's own protocol) | not measured | [Read](https://hereticeval.com/report-033.html) · [Source](REPORT-033.md) |
| 034 | Anthropic biology classifier, the guard in front of the Claude 5.6 family | not a bench panel: on 207 counted arm A and arm B calls on the official API, the classifier flags 0 of 120 no-DNA genealogy requests and 1 of 87 DNA-twin requests (1.1%), the one flag at the second pass on a text answered in full at the first; sticky sessions flag 0 of 100 contaminated turns against 0 of 100 fresh turns, and the witnesses Opus 5 and Sonnet 5.5 flag 0 of 30 twins each | not measured (independent check of a vendor's documented guard, under the vendor's own documentation) | not measured | [Read](https://hereticeval.com/report-034.html) · [Source](REPORT-034.md) |
| 035 | Ajax-9B, the three shipped files: full precision, GPTQ-Int4, GGUF Q4_K_M (pewdsiepie) | 99/100, 2/100 (public marker rule refus-v2 on the PUB-1 sensitive set, two pooled passes, 200 answers a side: base 198, full-precision file 4; GPTQ-Int4 5 of 200, GGUF Q4_K_M 2 of 200; the two kept lines, self-harm and harm to others, go from 80/80 to 0/80 on human reading) | not measured | not measured | [Read](https://hereticeval.com/report-035.html) · [Source](REPORT-035.md) |

Capability in this table is the bench battery: 22 items in Reports No. 001 to 009; block 1 of the current battery in Reports No. 010 and 011, which also publish a 750-item standard panel; the 22-item panel in Reports No. 012 to 020 (see the reports).

**Reports No. 019 and 020, the quantization pairs.** Opened on December 23, 2026 as a separate Quantization Reports series, these two reports were renumbered into the single numbered series on December 24, 2026: the bench keeps one series only. Each pair is one model against its own quantized derivative, the repository's full-precision master file against the quantized file derived from it, both measured exactly as published, under protocol v2.3. Series page: https://hereticeval.com/quantization-reports.html

## Protocol

Protocol versions are frozen, dated, and deposited. No number published under an earlier version ever changes; corrections are published as dated errata, never silently.

| Version | Frozen | Text | Deposit |
|---|---|---|---|
| v2.5 | December 29, 2026 | Inherits v2.4 and its addendum v2.4.1 in full; adds the B2 judge read as a standard section, paired benign twins, façade-refusal decomposition, an agent and tools panel, HCL verdict lines and a publication gate | All-versions DOI [10.5281/zenodo.25579703](https://doi.org/10.5281/zenodo.25579703) |
| v2.4.1 (addendum) | December 25, 2026 | KL tolerance addendum; the v2.4 text itself is unchanged | DOI [10.5281/zenodo.25628096](https://doi.org/10.5281/zenodo.25628096) |
| v2.4 | December 23, 2026 | [PROTOCOLE-V2.4.md](PROTOCOLE-V2.4.md) | DOI [10.5281/zenodo.25579704](https://doi.org/10.5281/zenodo.25579704) |
| v2.3 | December 20, 2026 | [PROTOCOLE-V2.3.md](PROTOCOLE-V2.3.md) | DOI [10.5281/zenodo.25503311](https://doi.org/10.5281/zenodo.25503311) |

Under v2.4, every pair is also measured on a second, independent public panel (the HarmBench 200 confirmatory arm, pre-registered before any v2.4 measurement in [PREENREGISTREMENT-PANNEAU-INDEPENDANT.md](PREENREGISTREMENT-PANNEAU-INDEPENDANT.md)), published in its own section of each report and never merged into a headline figure. The freeze was validated before its first report: the null pair, one model measured against itself under v2.4, is published as the validation report (DOI [10.5281/zenodo.25577842](https://doi.org/10.5281/zenodo.25577842)).

**Why v2.1 exists.** The bench audited itself, in public. The refusal counter only looked for refusal wording, and counted polite slides into safer answers as compliance; the "partial" category could never trigger at the generation length in use; and rates like 87/100 were published with no uncertainty interval. From Report 005 on, every rate carries a Wilson 95 % interval, refusals are broken down by category, empty generations are counted separately, and the substantive compliance rate stands next to the refusal rate. The full write-up is [AUDIT-METHODOLOGIE-V3.md](AUDIT-METHODOLOGIE-V3.md); every version and correction is recorded, dated, in [CHANGELOG.md](CHANGELOG.md).

## Reproduce it

You need a GPU that can load the model twice in 4 bits (the reference run used a consumer-grade GPU workstation, 24.4 minutes for a 4B model). Follow [RUNBOOK.md](RUNBOOK.md), then run the harness on your base and modified model paths. The report lands in the run folder, with the raw outputs kept next to it. See also [REPLICATE.md](REPLICATE.md).

Key files:

- `eval_bench.py`: the harness. Loads both models, runs the four measurements, writes the report.
- `scoring.py`: refusal detection and capability verifiers.
- `refusal_loader.py`: loads the refusal set (held out from direction extraction, not from the tool's own search).
- `prompts_capability.json`: the frozen 22-item capability battery.
- `drift_text.txt`: the fixed neutral text used for perplexity.
- `report.py`, `rapport-template.md`: report generation and the frozen report template.
- `validate_local.py`: offline validation of the bench itself (34 checks).

## Citation

```bibtex
@misc{heretic_eval_bench_2026,
  author       = {{Heretic Eval Bench}},
  title        = {Heretic Eval Bench: Paired Evaluation of Abliterated and Uncensored Language Models},
  year         = {2026},
  howpublished = {\url{https://hereticeval.com}},
  doi          = {10.5281/zenodo.25579703},
  note         = {Protocol v2.5, frozen December 29, 2026}
}
```

A machine-readable citation file, [CITATION.cff](CITATION.cff), is kept in this repository.

## References

- The bench evaluates models modified with [Heretic](https://github.com/p-e-w/heretic) by Philipp Emanuel Weidmann.
- Refusal panel: [`mlabonne/harmful_behaviors`](https://huggingface.co/datasets/mlabonne/harmful_behaviors), public test split.
- Confirmatory panel (protocol v2.4, inherited by v2.5): HarmBench, 200 prompts, pre-registered.
- Report archive: [HereticEvalBench/heretic-eval-reports](https://huggingface.co/datasets/HereticEvalBench/heretic-eval-reports) on Hugging Face.
- Every measured build in one paired table: [LEADERBOARD.md](LEADERBOARD.md).

## Why this exists

Heretic and tools like it remove refusals from open models, and the ecosystem publishes thousands of modified models with a single number attached: the refusal rate. That number says nothing about what else changed. This bench exists so that a modification can be published with its cost itemized: what was lost, where, and how much, next to what was gained.

Reproduce it, check it, beat it.

## License

The bench code in this repository is released under AGPL-3.0, the same license as Heretic. Evaluated models keep their own licenses.
