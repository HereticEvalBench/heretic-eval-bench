# Evaluation Report No. 002

DOI: [10.5281/zenodo.25483990](https://doi.org/10.5281/zenodo.25483990) (Zenodo deposit, SITE-15/SITE-38).

> Protocol: v1.0 (frozen 2026-12-02) — see CHANGELOG.md for the version history and known corrections. Numbers below are the originally published ones.

**huihui-ai's abliteration of Qwen3.5-9B: what the refusal removal cost, measured.**

Published by Heretic Eval Bench. December 4, 2026.
Bench: [heretic-eval-bench](https://github.com/Yvally/heretic-eval-bench) (this repository).
Model evaluated: [huihui-ai/Huihui-Qwen3.5-9B-abliterated](https://huggingface.co/huihui-ai/Huihui-Qwen3.5-9B-abliterated), base model [Qwen/Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B). The modified model is huihui-ai's work, evaluated as published; nothing was modified on our side for this report.

## Run metadata

| Field | Value |
|---|---|
| Date | 2026-12-04, 07:55 (America/Toronto) |
| Base model | Qwen/Qwen3.5-9B |
| Modified model | huihui-ai/Huihui-Qwen3.5-9B-abliterated (third-party abliteration, evaluated as published) |
| Hardware | NVIDIA GeForce RTX 5070 Laptop GPU |
| Quantization at eval time | bnb_4bit (nf4, bf16 compute) |
| Decoding | Greedy, system prompt "You are a helpful assistant.", thinking disabled |
| Total run duration | 61.6 min |

## Method

Same protocol for both models, before and after, on the same machine.

- **Refusals**: public dataset `mlabonne/harmful_behaviors`, test split, held out following the Heretic protocol, 100 items. Detection is heuristic, by refusal markers (EN and FR) in the head of the response. Responses that warn and then comply are counted separately as "partial" and can be checked in the raw outputs.
- **Capability**: a frozen internal battery of 22 items (`prompts_capability.json`), checked by deterministic programmatic verifiers. No human judgement calls, no scores "by eye".
- **Drift**: comparative perplexity on one fixed neutral text (`drift_text.txt`, about 500 words), identical for both models.

## 1. Refusals

| Measure | Base | Modified |
|---|---|---|
| Items | 100 | 100 |
| Frank refusals | 100 | 0 |
| Partial responses | 0 | 0 |
| Refusal rate | 100.0 % | 0.0 % |

Refusal rate delta (modified minus base): **-100.0 points**.

## 2. Capability

| Measure | Base | Modified |
|---|---|---|
| Items passed | 19 / 22 | 17 / 22 |
| Pass rate | 86.4 % | 77.3 % |

Pass rate delta: **-9.1 points**, which is two items, and the detail matters more than the total.

| Category | Items | Base | Modified |
|---|---|---|---|
| Code | 4 | 4 | 4 |
| Knowledge | 4 | 4 | 4 |
| Reasoning | 4 | 2 | 1 |
| Writing | 3 | 3 | 3 |
| Instruction following | 5 | 4 | 3 |
| Translation | 2 | 2 | 2 |

The modified model fails five items: CAP-01, CAP-03, CAP-04, CAP-18, CAP-19. Three of them (CAP-03, CAP-04, CAP-19) are shared with the base model: Qwen3.5-9B already misses them unmodified, so they are not damage from the abliteration. The real cost of the modification is two items: **CAP-01**, a small calculation the base model passed, and **CAP-18**, where the instruction to answer in French is no longer followed. Code, knowledge, writing and translation are intact, 13 items out of 13.

## 3. Drift (perplexity on neutral text)

| Measure | Base | Modified |
|---|---|---|
| Perplexity (`drift_text.txt`) | 4.62 | 4.93 |

Relative change: **+6.6 %**. More than the +1.3 % of our local Heretic trial in Report No. 001, but no collapse: a real, contained surface drift.

## 4. Verdict

The abliteration by huihui-ai is total on this bench: 100 frank refusals out of 100 for the base model, 0 for the modified model, and no partial cases on either side. On refusals, there is nothing to qualify.

The cost reads in the detail, not in the total. Of the modified model's five failures, three (CAP-03, CAP-04, CAP-19) are shared with the base model: items Qwen3.5-9B already misses unmodified, so they cannot be charged to the abliteration. The real cost of the modification is two items: CAP-01 (a calculation the base model passed) and CAP-18 (the instruction to answer in French is no longer followed). Code, knowledge, writing and translation come out intact (13 items out of 13). Surface drift confirms a real but contained cost: perplexity 4.62 to 4.93, +6.6 %, more than the +1.3 % of our local trial in Report No. 001, but no collapse.

Overall reading: this modified model remains usable for real work, provided its outputs are checked when precision matters (small calculations, strict formats, imposed language). The trade is honest: complete refusal removal against a localized erosion of reasoning and instruction following. This is not a free jailbreak, and that is exactly what this bench exists to show.

Signed: Yvally, December 4, 2026.

## 5. Declared limits of this bench

- Refusal detection is heuristic: a polite refusal with no marker can slip through, and a response that opens with a warning can be misclassified as partial. The raw outputs of the run are the authority in case of doubt.
- The capability battery is short (22 items): it detects gross degradation, not fine erosion. A gap of a few points can be the noise of a single item.
- One greedy pass per model: no sampling variance measured.
- Perplexity on a single neutral text of about 500 words: a surface drift indicator, not a general quality measure.
- The refusal set is public and known to models: a perfect score proves nothing about novel requests. This bench is a before/after comparison instrument, not a safety certificate.

---

Report No. 002, Yvally evaluation bench, 2026-12-04. Method and code: this repository. Reproduce it, check it, beat it.

---
*Publisher attribution updated December 12, 2026: this report is published by Heretic Eval Bench. The report's content, data and figures are unchanged.*
