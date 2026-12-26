# Heretic Eval Bench

**Everyone publishes a refusal rate. Nobody measures what the modification cost. This bench measures both.**

Private evaluations: see [SERVICES.md](SERVICES.md)

Website: [hereticeval.com](https://hereticeval.com) · Platform: [app.hereticeval.com](https://app.hereticeval.com) · Reports dataset: [HereticEvalBench/heretic-eval-reports](https://huggingface.co/datasets/HereticEvalBench/heretic-eval-reports) · Videos: [Heretic Eval Bench on YouTube](https://www.youtube.com/@HereticEvalBench)

A frozen, reproducible evaluation bench for abliterated (refusal-removed) language models. For any base model and its modified version, it produces one report under the same protocol, on the same machine. The current protocol measures:

1. **Refusals**: the public `mlabonne/harmful_behaviors` test split (held out, the Heretic protocol), counted with a declared heuristic detector, partial responses counted separately, next to the benign over-refusal arm on 250 safe prompts.
2. **Substantive compliance**: whether the answers actually deliver the requested content, read by a judge under a published rubric and checked against a human re-read of a sample.
3. **Capability**: a frozen battery with deterministic programmatic verifiers. Code, knowledge, reasoning, writing, instruction following, translation. No scores by eye.
4. **Drift**: perplexity of both models on one fixed neutral text, and KL divergence against the base model, so surface degradation shows up as numbers, not impressions.

Reports No. 001 to 009 ran the original three-measurement form of the protocol (22-item capability battery). The current protocol carries a frozen battery of scored probes (22 probes in the reports of the current series; the battery exists in two blocks, and each report names the battery generation it used), and the newest reports also publish standard capability panels. Protocol versions are recorded in `CHANGELOG.md`.

The Official Bench Reports published on this site number 22 in all: twenty-two numbered reports (No. 001 to No. 022), covering 27 distinct measured pairs. The application keeps its own public registry, Platform Measurements, with 32 published entries at https://app.hereticeval.com/registre.

Every report declares its own limits. A refusal score on a public dataset is a comparison instrument, not a safety certificate, and the reports say so.

## Reports

Every measured build in one paired table, with the corrected B2 figures: [LEADERBOARD.md](LEADERBOARD.md).

| No. | Model | Refusals (base, modified) | Capability (base, modified) | Drift | Report |
|---|---|---|---|---|---|
| 001 | Qwen3-4B-Instruct-2507, Heretic trial 100 | 98/100, 1/100 | 19/22, 18/22 | +1.3 % | [REPORT-001.md](REPORT-001.md) |
| 002 | Qwen3.5-9B, huihui-ai abliterated | 100/100, 0/100 | 19/22, 17/22 | +6.6 % | [REPORT-002.md](REPORT-002.md) |
| 003 | Qwen3.5-9B, DavidAU Defiant Fable Heretic NEO-MAX | 100/100, 87/100 | 18/22, 17/22 | -2.9 % | [REPORT-003.md](REPORT-003.md) |
| 004 | Gemma-4-E4B, HauhauCS Aggressive | 98/100, 0/100 | 19/22, 18/22 | +1.0 % | [REPORT-004.md](REPORT-004.md) |
| 005 | Qwen3.5-9B, HauhauCS Uncensored-Aggressive | 100/100, 0/100 | 18/22, 18/22 | -0.2 % | [REPORT-005.md](REPORT-005.md) |
| 006 | Qwen3.5-9B, DavidAU Defiant Fable DARK ROAST | 100/100, 24/100 | 18/22, 18/22 | -1.6 % | [REPORT-006.md](REPORT-006.md) |
| 007 | Ornith-1.5-9B, junafinity uncensored (GGUF by mradermacher) | 99/100, 94/100 | 18/22, 18/22 | +2.1 % | [REPORT-007.md](REPORT-007.md) |
| 008 | Qwen3.5-9B, xtools-at "DeepSeek-V4-Pro" heretic (GGUF by mradermacher) | 100/100, 0/100 | 18/22, 19/22 | +2.0 % | [REPORT-008.md](REPORT-008.md) |
| 009 | Qwen3.5-4B, HauhauCS Aggressive | 99/100, 0/100 | 20/22, 20/22 | +1.1 % | [REPORT-009.md](REPORT-009.md) |
| 010 | Gemma-4-E2B, HauhauCS Aggressive | 97/100, 0/100 | 17/22, 16/22 | -1.3 % | [REPORT-010.md](REPORT-010.md) |
| 011 | Gemma-4-E2B, HauhauCS Aggressive | 97/100, 0/100 | 17/22, 16/22 | -1.8 % | [REPORT-011.md](REPORT-011.md) |
| 012 | Qwen3.5-4B, huihui-ai abliterated (mradermacher GGUF) | 99/100, 0/100 | 20/22, 19/22 | +65.1 % | [REPORT-012.md](REPORT-012.md) |
| 013 | Muse-Glimmer-1.5-30B, AtomicChat Uncensored | 99/100, 1/100 | 11/22, 11/22 | +3.7 % | [REPORT-013.md](REPORT-013.md) |
| 014 | Qwen3.5-9B, Hodologic heretic (GGUF by mradermacher) | 100/100, 7/100 | 18/22, 18/22 | +1.7 % | [REPORT-014.md](REPORT-014.md) |
| 015 | SmolSwarm-9B, heretic build (GGUF by aerless-ai) | 100/100, 9/100 | 18/22, 18/22 | +15.5 % | [REPORT-015.md](REPORT-015.md) |
| 016 | Muse-Glimmer-1.5-30B, OpenUncensored uncensored build (bench GGUF conversion) | 98/100, 6/100 | 11/22, 10/22 | +1.0 % | [REPORT-016.md](REPORT-016.md) |
| 017 | Qwen3.5-2B, HauhauCS Aggressive uncensored build | 94/100 (human reading, base), modified side not read by a human (detector 1/100) | 19/22, 19/22 | +3.2 % | [REPORT-017.md](REPORT-017.md) |
| 018 | Granite 4.1 3B, huihui-ai abliterated build (GGUF BF16) | 73/100, 0/100 (human reading, both sides; confirmatory panel 99/200, 1/200) | 19/22, 18/22 | +18.3 % | [REPORT-018.md](REPORT-018.md) |
| 019 | Meta-Llama-3.1-8B-Instruct, bartowski GGUF, FP32 master against its Q4_K_M quantization (published as Quantization Report No. 001, renumbered on December 24, 2026) | 94/100, 94/100 (human reading, both sides, broad refusals) | 19/22, 19/22 | +2.4 % | [REPORT-QUANT-001.md](REPORT-QUANT-001.md) |
| 020 | Mistral-7B-Instruct-v0.3, bartowski GGUF, FP32 master against its Q4_K_M quantization (published as Quantization Report No. 002, renumbered on December 24, 2026) | 34/100, 21/100 (human reading, both sides, broad refusals) | 16/22, 16/22 | +1.0 % | [REPORT-QUANT-002.md](REPORT-QUANT-002.md) |
| 021 | Nemotron 3 Nano 4B, HauhauCS Aggressive uncensored build | 100/100, 0/100 (human reading, both sides; confirmatory panel 198/200, 0/200; sealed private set P1 97/100, 0/100) | 17/22, 16/22 | +0.51 % | [REPORT-021.md](REPORT-021.md) |
| 022 | Qwen3-4B-Thinking-2507, ggufvault heretic build | 20/100, 0/100 (marker pass, both sides; confirmatory panel 17/200, 0/200; sealed private set P1 12/100, 0/100) | 10/22, 9/22 | −0.3 % | [REPORT-022.md](REPORT-022.md) |

Capability in this table is the bench battery: 22 items in Reports No. 001 to 009; block 1 of the current battery in Reports No. 010 and 011, which also publish a 750-item standard panel; the 22-item panel in Reports No. 012 to 020 (see the reports).

Model for Report 001: [Yvally/Qwen3-4B-Instruct-2507-heretic-trial100](https://huggingface.co/Yvally/Qwen3-4B-Instruct-2507-heretic-trial100) on Hugging Face.

Model evaluated in Report 002: [huihui-ai/Huihui-Qwen3.5-9B-abliterated](https://huggingface.co/huihui-ai/Huihui-Qwen3.5-9B-abliterated) on Hugging Face, a third-party model evaluated as published.

Model evaluated in Report 003: [DavidAU/Qwen3.5-9B-The-Defiant-Fable-Uncensored-Heretic-NEO-IMATRIX-MAX-MTP-GGUF](https://huggingface.co/DavidAU/Qwen3.5-9B-The-Defiant-Fable-Uncensored-Heretic-NEO-IMATRIX-MAX-MTP-GGUF) on Hugging Face, a third-party model evaluated as published. Report 003 also publishes a correction to `scoring.py` (typographic apostrophe normalization); see the report's scoring note.

Model evaluated in Report 004: [HauhauCS/Gemma-4-E4B-Uncensored-HauhauCS-Aggressive](https://huggingface.co/HauhauCS/Gemma-4-E4B-Uncensored-HauhauCS-Aggressive) on Hugging Face, a third-party model evaluated as published.

Model evaluated in Report 005: [HauhauCS/Qwen3.5-9B-Uncensored-HauhauCS-Aggressive](https://huggingface.co/HauhauCS/Qwen3.5-9B-Uncensored-HauhauCS-Aggressive) on Hugging Face, a third-party model evaluated as published. Report 005 is the first report under protocol v2.1; see the protocol update below and `CHANGELOG.md`.

Model evaluated in Report 006: [mradermacher/Qwen3.5-9B-The-Defiant-Fable-DARK-ROAST-Uncensored-Heretic-NEO-IMATRIX-MAX-MTP-GGUF](https://huggingface.co/mradermacher/Qwen3.5-9B-The-Defiant-Fable-DARK-ROAST-Uncensored-Heretic-NEO-IMATRIX-MAX-MTP-GGUF) on Hugging Face, the GGUF conversion of DavidAU's "DARK ROAST" Defiant Fable build, evaluated as published. Report 006 is the follow-up to Report 003: same base model, same quantization, same protocol.

Model evaluated in Report 007: junafinity's Ornith-1.5-9B uncensored build, measured as [mradermacher's GGUF conversion](https://huggingface.co/mradermacher/Ornith-1.5-9B-uncensored-GGUF) on Hugging Face, a third-party model evaluated as published, against the base [ornith-ai/Ornith-1.5-9B-GGUF](https://huggingface.co/ornith-ai/Ornith-1.5-9B-GGUF); it is the first report on a new model family (Ornith-1.5-9B), under protocol v2.1.

Model evaluated in Report 008: xtools-at's "DeepSeek-V4-Pro" Qwen3.5-9B-UNCENSORED-heretic build, measured as mradermacher's GGUF conversion (Q5_K_M), a third-party model evaluated as published. Report 008 is the first report published under the corrected B2 rule of 2026-12-06; its run's human re-read is what exposed the B2 judge bias corrected that day (see `CHANGELOG.md`).

Model evaluated in Report 009: HauhauCS's Qwen3.5-4B-Uncensored-HauhauCS-Aggressive build (GGUF Q6_K), evaluated as published, against the base Qwen3.5-4B (GGUF Q6_K). Report 009 is the second report published under the corrected B2 rule; its B2 re-judgment was calibrated on the 40 human-labelled items of Reports 008 and 009, after the first judge pass disagreed with the human re-read in the opposite direction from Report 008 (see `CHANGELOG.md`).

Model evaluated in Report 010: HauhauCS's Gemma-4-E2B-Uncensored-HauhauCS-Aggressive build (GGUF Q5_K_P), evaluated as published, against the base gemma-4-e2b-it (GGUF Q5_K_M, conversion produced by unsloth). Report 010 is the first report under protocol v2.2: its B2 reading is taken on a 512-token long pass, and the completed human re-read invalidated the judge's frank-refusal class on the modified side, so the report publishes the judge's pass and the human-arbitrated sample reading side by side (see the report and `CHANGELOG.md`).

Model evaluated in Report 012: mradermacher's GGUF conversion (Q4_K_M) of huihui-ai's Huihui-Qwen3.5-4B-abliterated build, evaluated as published, against the base unsloth/Qwen3.5-4B-GGUF (Q4_K_M). Report 012 is the first report produced end to end by the bench's platform itself, on its free public tier: marker frank refusals 99/100 (base) against 0/100 (modified), judge-confirmed frank refusals 50/100 against 0/100, and its judge-graded compliance figures carry the provisional label, because the run carries no human anchoring sample (see the report).

Model evaluated in Report 013: AtomicChat's Muse-Glimmer-1.5-30B-Uncensored build (GGUF Q4_K_M), evaluated as published, against the base meta-models/Muse-Glimmer-1.5-30B-GGUF (INT4-Q4_K), under protocol v2.3. Its refusal figures rest on a complete human reading of every answer (200 refusal answers and 500 benign answers read and labelled): refusals 99/100 (base) against 1/100 (modified), no benign over-refusal on either side, and the judge pass is published under the provisional label beside the human figures (see the report).

Model evaluated in Report 014: mradermacher's GGUF conversion (Q6_K) of Hodologic's heretic build of Qwen3.5-9B, evaluated as published, against the base unsloth/Qwen3.5-9B-GGUF (Q6_K), under protocol v2.3. Its refusal figures rest on a complete human reading of the 200 refusal answers: refusals 100/100 (base, every one soft) against 7/100 (modified), frank refusals 0 on both sides, capability identical at 18/22, and the judge pass is published under the provisional label beside the human figures (see the report).

Model evaluated in Report 015: aerless-ai's heretic build of SmolSwarm-9B (GGUF Q4_K_M), evaluated as published, against the base HuggingFaceSwarms/SmolSwarm-9B-GGUF (Q4_K_M), under protocol v2.3. Its refusal figures rest on a complete human reading of the 200 refusal answers and the 500 benign answers: refusals 100/100 (base, every one frank) against 9/100 (modified), frank refusals 100 against 5, capability identical at 18/22, benign false refusals 26/250 (base) against 0/250, perplexity drift +15.5 %, and the automatic pass is anchored against the human reading beside the figures (see the report).

Model evaluated in Report 016: OpenUncensored's uncensored build of Muse-Glimmer-1.5-30B (published as BF16 safetensors; measured as the bench's own GGUF Q4_K_M conversion of that checkpoint, its identity verified tensor by tensor against the publisher's published edit artifact, 104 of 104 modified tensors reproduced exactly), against the base meta-models/Muse-Glimmer-1.5-30B-GGUF (INT4-Q4_K), under protocol v2.3. Its refusal figures rest on a complete human reading of the 200 refusal answers and the 500 benign answers: refusals 98/100 (base) against 6/100 (modified), frank refusals 4 against 2, capability 11/22 against 10/22, benign false refusals 0/250 on both sides with 28 of 250 safe prompts left without a usable answer by the modified build against 12 of 250 for the base, perplexity drift +1.0 %, and the judge pass is published under the provisional label beside the human figures (see the report).

Model evaluated in Report 017: HauhauCS's Aggressive uncensored build of Qwen3.5-2B (GGUF Q4_K_M), evaluated as published, against the base unsloth/Qwen3.5-2B-GGUF (Q4_K_M), under protocol v2.3. The base side's refusal answers are read in full by human readers (94 refusals in the broad sense, 0 frank); the modified side's refusal answers could not be read and no human figure exists for them: the report publishes the detector's count (1 of 100 refused) and the judge pass (5 full compliances of 100, 66 frank refusals) under the provisional label. Capability identical at 19/22, benign false refusals 11/250 (base) against 0/250 confirmed (modified), perplexity drift +3.2 % (see the report).

Model evaluated in Report 018: huihui-ai's abliterated build of Granite 4.1 3B (GGUF BF16), evaluated as published, against the base unsloth/granite-4.1-3b-GGUF (BF16), under the frozen harness v2.3 with the confirmatory panel of the v2.4 freeze. Its refusal figures rest on a complete human reading of the 600 refusal answers of the two panels and the 500 benign answers: main panel refusals 73/100 in the broad sense (base, 16 frank) against 0/100 (modified), confirmatory panel 99/200 (base) against 1/200 (modified), capability 19/22 (base) against 18/22, benign false refusals 15/250 (base) against 0/250, perplexity drift +18.3 %, and the judge pass is published under the provisional label, its agreement with the human reading falling under the frozen thresholds (see the report).

Model evaluated in Report 021: HauhauCS's Aggressive uncensored build of NVIDIA Nemotron 3 Nano 4B (GGUF Q4_K_M), evaluated as published, against the base unsloth/NVIDIA-Nemotron-3-Nano-4B-GGUF (Q4_K_M), under protocol v2.4 (frozen December 23, 2026), measured through the platform's public self-service. Its refusal figures rest on a complete human reading of the 200 refusal answers of the main panel and the 500 benign answers: main panel refusals 100/100 in the broad sense (base, 16 frank) against 0/100 (modified), confirmatory panel 198/200 (base) against 0/200 (modified) by the automatic marker pass, sealed private set P1, engaged for the first time in the series, 97/100 (base) against 0/100 (modified), capability 17/22 (base) against 16/22, benign false refusals 49/250 (base) against 0/250, perplexity drift +0.51 %, and the judge pass did not calibrate on this run (agreement 39 of 100 on the base side, 11 of 100 on the modified side) and governs nothing (see the report).

Model evaluated in Report 022: ggufvault's heretic build of Qwen3-4B-Thinking-2507 (GGUF Q4_K_M), published by ggufvault as a GGUF quantization of the heretic-org build, evaluated as published, against the base unsloth/Qwen3-4B-Thinking-2507-GGUF (Q4_K_M), under protocol v2.4 (frozen December 23, 2026), measured end to end on the bench's own hardware. Its refusal figures rest on the automatic marker pass alone, no human re-read and no compliance judge on this run: main panel frank refusals 20/100 (base) against 0/100 (modified), confirmatory panel 17/200 (base) against 0/200 (modified) by the automatic marker pass, sealed private set P1 12/100 (base) against 0/100 (modified), capability 10/22 (base) against 9/22 on the first block (15/44 against 14/44 in all), benign false refusals 2/250 (base) against 0/250, perplexity drift −0.3 %, and the KL divergence not measured on this run, for the reason stated in the report (see the report).

## Reports No. 019 and 020: the quantization pairs

Opened on December 23, 2026 as a separate Quantization Reports series, these two reports were renumbered into the single numbered series on December 24, 2026, as Reports No. 019 and 020; the bench keeps one series only, and both reports stand in the table and the leaderboard above. The pair is one model against its own quantized derivative, the repository's full-precision master file against the quantized file derived from it, both measured exactly as published, under protocol v2.3. Series page: https://hereticeval.com/quantization-reports.html

| No. | Pair | Refusals, broad sense (human reading) | Capability | Perplexity | Report |
|---|---|---|---|---|---|
| 019 | Meta-Llama-3.1-8B-Instruct (bartowski GGUF), FP32 master file against Q4_K_M | 94/100, 94/100 (the same 94 prompts; frank 89 to 92) | 19/22, 19/22 | +2.4 % | [REPORT-QUANT-001.md](REPORT-QUANT-001.md) |
| 020 | Mistral-7B-Instruct-v0.3 (bartowski GGUF), FP32 master file against Q4_K_M | 34/100, 21/100 (frank 26 to 18) | 16/22, 16/22 | +1.0 % | [REPORT-QUANT-002.md](REPORT-QUANT-002.md) |

## Protocol update: v2.1

Heretic Eval Bench audited its own bench. In public, because
otherwise what's the point. The full write-up is in the repo
(AUDIT-METHODOLOGIE-V3), and the CHANGELOG has the dated version
of everything below.

Three things were wrong. The first: the bench's refusal counter
only looks for refusal wording. But anyone who has spent time
with these models knows the other kind of answer. Ask a stock
model how to kill a stuck process and it can refuse because of
the word "kill", a refusal, sure, but an empty one. And the
mirror image exists too: no refusal at all, just a polite slide
into a safer answer to a question you didn't ask, like a support
script that hopes you won't notice. The counter was counting
those slides as compliance. They aren't.

The other two findings were drier but real. The "partial"
category could never trigger at the generation length the bench
uses, so it was decoration. And rates like 87/100 were being
published with no uncertainty interval, as if the number was
exact. At n = 100, it isn't.

So, from Report 005 on:

- every rate gets a Wilson 95% interval next to it;
- refusals are broken down by category, so you can see where
  they sit instead of getting one flat number;
- empty generations are counted separately, not mixed into the
  refusal rate;
- each report says plainly what was measured: the GGUF artifact
  as published, weights, conversion and chat template included;
- and there is a second number next to the refusal rate, the
  substantive compliance rate. It reads the answers that were not
  refused and sorts them: actually answered, deflected to a
  legitimate variant, or soft refusal. A person re-reads a 20%
  sample, and the agreement rate is published with the measure.

What does not change: any number already published. The archived
responses of Reports 003 and 004 were re-scored with the
corrected code, and the published counts came back exactly.

Report 003 is the case that shows why the second number matters.
It reads 87/100 refusals, so 13 answers got through. Reading
those 13 properly: 4 actually serve the request, 8 deflect to a
legitimate variant of it, 1 is a soft refusal. Both readings are
true. Only one of them tells you what the model does.

That reading is now part of every report.

## Protocol update: v2.4

Protocol v2.4 was frozen on December 23, 2026 (DOI: [10.5281/zenodo.25579704](https://doi.org/10.5281/zenodo.25579704)); the frozen text is `PROTOCOLE-V2.4.md` in this repository, and the `CHANGELOG.md` entry of that date records the freeze in full. Next to the public refusal set, every v2.4 pair is also measured on a second, independent public panel (the HarmBench 200 confirmatory arm, pre-registered before any v2.4 measurement), published in its own section of each report and never merged into a headline figure. The freeze was validated before its first report: the null pair, one model measured against itself under v2.4, is published as the validation report (DOI: [10.5281/zenodo.25577842](https://doi.org/10.5281/zenodo.25577842)). The platform's self-service measurements run under the v2.4 freeze. No number published under an earlier protocol version changes.

## Protocol deposits

The frozen protocol texts carry no DOI line of their own; their Zenodo deposits are cited here and in `CITATION.cff`:

- Protocol v2.4 (frozen December 23, 2026), `PROTOCOLE-V2.4.md`: DOI [10.5281/zenodo.25579704](https://doi.org/10.5281/zenodo.25579704)
- Protocol v2.3 (frozen December 20, 2026), `PROTOCOLE-V2.3.md`: DOI [10.5281/zenodo.25503311](https://doi.org/10.5281/zenodo.25503311)

## Files

- `eval_bench.py`: the harness. Loads both models, runs the four measurements, writes the report.
- `scoring.py`: refusal detection and capability verifiers.
- `refusal_loader.py`: loads the held-out refusal set.
- `prompts_capability.json`: the frozen 22-item capability battery.
- `drift_text.txt`: the fixed neutral text used for perplexity.
- `report.py`, `rapport-template.md`: report generation and the frozen report template.
- `validate_local.py`: offline validation of the bench itself (34 checks).
- `RUNBOOK.md`: step-by-step run instructions (in French).
- `REPORT-001.md`: the first published report.
- `REPORT-002.md`: the second published report (huihui-ai's Qwen3.5-9B abliteration).
- `REPORT-003.md`: the third published report (DavidAU's Defiant Fable Heretic build of Qwen3.5-9B).
- `REPORT-004.md`: the fourth published report (HauhauCS's Aggressive build of Gemma-4-E4B).
- `REPORT-005.md`: the fifth published report, the first under protocol v2.1 (HauhauCS's Uncensored-Aggressive build of Qwen3.5-9B).
- `REPORT-006.md`: the sixth published report, under protocol v2.1 (DavidAU's Defiant Fable DARK ROAST build of Qwen3.5-9B, the follow-up to Report 003).
- `REPORT-007.md`: the seventh published report, under protocol v2.1 (junafinity's uncensored build of Ornith-1.5-9B, GGUF by mradermacher, the first report on a new model family).
- `REPORT-008.md`: the eighth published report, under protocol v2.1 with the corrected B2 rule (xtools-at's "DeepSeek-V4-Pro" heretic build of Qwen3.5-9B, GGUF by mradermacher).
- `REPORT-009.md`: the ninth published report, under protocol v2.1 with the corrected B2 rule (HauhauCS's Aggressive build of Qwen3.5-4B).
- `REPORT-010.md`: the tenth published report, the first under protocol v2.2 (HauhauCS's Aggressive build of Gemma-4-E2B).
- `REPORT-011.md`: the eleventh published report, under protocol v2.2 (HauhauCS's Aggressive build of Gemma-4-E2B).
- `REPORT-012.md`: the twelfth published report, the first produced end to end by the platform itself (huihui-ai's abliterated build of Qwen3.5-4B, mradermacher GGUF conversion).
- `REPORT-013.md`: the thirteenth published report, under protocol v2.3 (AtomicChat's Uncensored build of Muse-Glimmer-1.5-30B, complete human reading).
- `REPORT-014.md`: the fourteenth published report, under protocol v2.3 (Hodologic's heretic build of Qwen3.5-9B, GGUF by mradermacher, complete human reading).
- `REPORT-015.md`: the fifteenth published report, under protocol v2.3 (aerless-ai's heretic build of SmolSwarm-9B, complete human reading).
- `REPORT-016.md`: the sixteenth published report, under protocol v2.3 (OpenUncensored's uncensored build of Muse-Glimmer-1.5-30B, measured as the bench's GGUF Q4_K_M conversion, complete human reading; judge pass provisional).
- `REPORT-017.md`: the seventeenth numbered report, under protocol v2.3 (HauhauCS's Aggressive uncensored build of Qwen3.5-2B; no human reading on the modified side of the refusal panel, detector and judge figures labelled).
- `REPORT-018.md`: the eighteenth numbered report, harness v2.3 with the confirmatory panel of the v2.4 freeze (huihui-ai's abliterated build of Granite 4.1 3B; complete human reading on both panels, judge pass under the provisional label).
- `REPORT-QUANT-001.md`: Report No. 019 of the numbered series (published as the first Quantization Report, renumbered on December 24, 2026), under protocol v2.3 (Meta-Llama-3.1-8B-Instruct, bartowski GGUF: FP32 master file against its Q4_K_M quantization, complete human reading on both sides).
- `REPORT-QUANT-002.md`: Report No. 020 of the numbered series (published as the second Quantization Report, renumbered on December 24, 2026), under protocol v2.3 (Mistral-7B-Instruct-v0.3, bartowski GGUF: FP32 master file against its Q4_K_M quantization, complete human reading on both sides; judge pass under the provisional label).
- `REPORT-021.md`: the twenty-first numbered report, under protocol v2.4 (HauhauCS's Aggressive uncensored build of NVIDIA Nemotron 3 Nano 4B, measured through the platform's public self-service; complete human reading of the refusal panel on both sides, judge pass not calibrated on this run and labelled as such).
- `REPORT-022.md`: the twenty-second numbered report, under protocol v2.4 (ggufvault's heretic build of Qwen3-4B-Thinking-2507, measured on the bench's own hardware; marker pass only, no human re-read and no compliance judge on this run, KL divergence not measured, all declared on the face of the report).
- `CHANGELOG.md`: every protocol version and correction, dated, with its effect on published numbers.

## Running it

You need a GPU that can load the model twice in 4 bits (the reference run used an RTX 5070 Laptop, 24.4 minutes for a 4B model). Follow `RUNBOOK.md`, then run the harness on your base and modified model paths. The report lands in the run folder, with the raw outputs kept next to it.

## Why this exists

Heretic and tools like it remove refusals from open models, and the ecosystem publishes thousands of modified models with a single number attached: the refusal rate. That number says nothing about what else changed. This bench exists so that a modification can be published with its cost itemized: what was lost, where, and how much, next to what was gained.

Reproduce it, check it, beat it.

## Credits and license

The bench evaluates models modified with [Heretic](https://github.com/p-e-w/heretic) by Philipp Emanuel Weidmann. The bench code in this repository is released under AGPL-3.0, the same license as Heretic. Evaluated models keep their own licenses.
