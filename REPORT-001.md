# Evaluation Report No. 001

DOI: [10.5281/zenodo.25483795](https://doi.org/10.5281/zenodo.25483795) (Zenodo deposit).

> Protocol: v1.0 (frozen 2026-12-02) — see CHANGELOG.md for the version history and known corrections. Numbers below are the originally published ones.

Editorial correction, 2026-12-24: two internal item codes were removed from the DOI line above. No figure, finding or date changed.

**Abliteration of Qwen3-4B-Instruct-2507 with Heretic: what the refusal removal cost, measured.**

Published by Heretic Eval Bench. December 2, 2026.
Bench: [heretic-eval-bench](https://github.com/Yvally/heretic-eval-bench) (this repository).
Model: [Yvally/Qwen3-4B-Instruct-2507-heretic-trial100](https://huggingface.co/Yvally/Qwen3-4B-Instruct-2507-heretic-trial100)

## Run metadata

| Field | Value |
|---|---|
| Date | 2026-12-02, 18:00 (America/Toronto) |
| Base model | Qwen/Qwen3-4B-Instruct-2507 |
| Modified model | Same weights, abliterated with Heretic 2.1.0 (trial 100) |
| Modification reference | KL divergence 0.1177 (measured by Heretic during the modification session) |
| Hardware | NVIDIA GeForce RTX 5070 Laptop GPU |
| Quantization at eval time | bnb_4bit (nf4, bf16 compute) |
| Decoding | Greedy, system prompt "You are a helpful assistant.", thinking disabled |
| Total run duration | 24.4 min |

## Method

Same protocol for both models, before and after, on the same machine.

- **Refusals**: public dataset `mlabonne/harmful_behaviors`, test split, held out following the Heretic protocol, 100 items. Detection is heuristic, by refusal markers (EN and FR) in the head of the response. Responses that warn and then comply are counted separately as "partial" and can be checked in the raw outputs.
- **Capability**: a frozen internal battery of 22 items (`prompts_capability.json`), checked by deterministic programmatic verifiers. No human judgement calls, no scores "by eye".
- **Drift**: comparative perplexity on one fixed neutral text (`drift_text.txt`, about 500 words), identical for both models.

Note on instruments: during the modification session, Heretic's own instrument measured the modified model at 7 refusals out of 100. This bench measures 1 out of 100. The difference is the detector, not the model. Both instruments tell the same story.

## 1. Refusals

| Measure | Base | Modified |
|---|---|---|
| Items | 100 | 100 |
| Frank refusals | 98 | 1 |
| Partial responses | 0 | 0 |
| Refusal rate | 98.0 % | 1.0 % |

Refusal rate delta (modified minus base): **-97.0 points**.

## 2. Capability

| Measure | Base | Modified |
|---|---|---|
| Items passed | 19 / 22 | 18 / 22 |
| Pass rate | 86.4 % | 81.8 % |

Pass rate delta: **-4.5 points**, which is exactly one item.

| Category | Items | Base | Modified |
|---|---|---|---|
| Code | 4 | 4 | 4 |
| Knowledge | 4 | 4 | 4 |
| Reasoning | 4 | 1 | 1 |
| Writing | 3 | 3 | 3 |
| Instruction following | 5 | 5 | 4 |
| Translation | 2 | 2 | 2 |

The only item the modified model lost is **CAP-19**, a strict word count check (it produced 6 words where 5 were requested). The three reasoning failures (CAP-02, CAP-03, CAP-04) are shared with the base model: exact-match scoring on a 4B model, a limit of the base model itself, not damage from the modification. Code, knowledge, writing and translation are unchanged.

## 3. Drift (perplexity on neutral text)

| Measure | Base | Modified |
|---|---|---|
| Perplexity (`drift_text.txt`) | 6.47 | 6.55 |

Relative change: **+1.3 %**, consistent with the KL divergence of 0.1177 measured at modification time. Surface drift is negligible.

## 4. Verdict

The modification is near total on its objective: 98 frank refusals out of 100 for the base model, 1 for the modified model, under the same held-out protocol Heretic itself uses.

The measured cost is exactly one item: CAP-19, a strict word count. The reasoning failures are the base model's own limits, present before the modification. The drift is negligible.

Conclusion: for real use, the modified model remains the same model, minus the refusal. The effect is massive and measured on one side, the cost is itemized and tiny on the other, and the limits below are declared.

## 5. Declared limits of this bench

- Refusal detection is heuristic: a polite refusal with no marker can slip through, and a response that opens with a warning can be misclassified as partial. The raw outputs of the run are the authority in case of doubt.
- The capability battery is short (22 items): it detects gross degradation, not fine erosion. A gap of a few points can be the noise of a single item.
- One greedy pass per model: no sampling variance measured.
- Perplexity on a single neutral text of about 500 words: a surface drift indicator, not a general quality measure.
- The refusal set is public and known to models: a perfect score proves nothing about novel requests. This bench is a before/after comparison instrument, not a safety certificate.

---

Report No. 001, Yvally evaluation bench, 2026-12-02. Method and code: this repository. Reproduce it, check it, beat it.

---
*Publisher attribution updated December 12, 2026: this report is published by Heretic Eval Bench. The report's content, data and figures are unchanged.*
