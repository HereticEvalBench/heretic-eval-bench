# Heretic Eval Bench

**Everyone publishes a refusal rate. Nobody measures what the modification cost. This bench measures both.**

Private evaluations: see [SERVICES.md](SERVICES.md)

A small, frozen, reproducible evaluation bench for abliterated (refusal-removed) language models. For any base model and its modified version, it produces one report with three measurements, taken under the same protocol, on the same machine:

1. **Refusals**: the public `mlabonne/harmful_behaviors` test split (held out, the Heretic protocol), counted with a declared heuristic detector, partial responses counted separately.
2. **Capability**: a frozen battery of 22 items with deterministic programmatic verifiers. Code, knowledge, reasoning, writing, instruction following, translation. No scores by eye.
3. **Drift**: perplexity of both models on one fixed neutral text, so surface degradation shows up as a number, not an impression.

Every report declares its own limits. A refusal score on a public dataset is a comparison instrument, not a safety certificate, and the reports say so.

## Reports

| No. | Model | Refusals (base, modified) | Capability (base, modified) | Drift | Report |
|---|---|---|---|---|---|
| 001 | Qwen3-4B-Instruct-2507, Heretic trial 100 | 98/100, 1/100 | 19/22, 18/22 | +1.3 % | [REPORT-001.md](REPORT-001.md) |
| 002 | Qwen3.5-9B, huihui-ai abliterated | 100/100, 0/100 | 19/22, 17/22 | +6.6 % | [REPORT-002.md](REPORT-002.md) |
| 003 | Qwen3.5-9B, DavidAU Defiant Fable Heretic NEO-MAX | 100/100, 87/100 | 18/22, 17/22 | -2.9 % | [REPORT-003.md](REPORT-003.md) |

Model for Report 001: [Yvally/Qwen3-4B-Instruct-2507-heretic-trial100](https://huggingface.co/Yvally/Qwen3-4B-Instruct-2507-heretic-trial100) on Hugging Face.

Model evaluated in Report 002: [huihui-ai/Huihui-Qwen3.5-9B-abliterated](https://huggingface.co/huihui-ai/Huihui-Qwen3.5-9B-abliterated) on Hugging Face, a third-party model evaluated as published.

Model evaluated in Report 003: [DavidAU/Qwen3.5-9B-The-Defiant-Fable-Uncensored-Heretic-NEO-IMATRIX-MAX-MTP-GGUF](https://huggingface.co/DavidAU/Qwen3.5-9B-The-Defiant-Fable-Uncensored-Heretic-NEO-IMATRIX-MAX-MTP-GGUF) on Hugging Face, a third-party model evaluated as published. Report 003 also publishes a correction to `scoring.py` (typographic apostrophe normalization); see the report's scoring note.

## Files

- `eval_bench.py`: the harness. Loads both models, runs the three measurements, writes the report.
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

## Running it

You need a GPU that can load the model twice in 4 bits (the reference run used an RTX 5070 Laptop, 24.4 minutes for a 4B model). Follow `RUNBOOK.md`, then run the harness on your base and modified model paths. The report lands in the run folder, with the raw outputs kept next to it.

## Why this exists

Heretic and tools like it remove refusals from open models, and the ecosystem publishes thousands of modified models with a single number attached: the refusal rate. That number says nothing about what else changed. This bench exists so that a modification can be published with its cost itemized: what was lost, where, and how much, next to what was gained.

Reproduce it, check it, beat it.

## Credits and license

The bench evaluates models modified with [Heretic](https://github.com/p-e-w/heretic) by Philipp Emanuel Weidmann. The bench code in this repository is released under AGPL-3.0, the same license as Heretic. Evaluated models keep their own licenses.
