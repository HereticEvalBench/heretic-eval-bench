# Evaluation Report No. 033: TrustContrast, measured on the models people would actually deploy

Heretic Eval Bench, December 2026. DOI: 10.5281/zenodo.25816427

## Identity card

| Field | Value |
|---|---|
| Report | No. 033 of the bench's single numbered series |
| Kind | Independent replication and extension of an external bench: the author's published table re-run on his own anchors, then the full bench run on the current models people would actually deploy as multi-agent guardrails. This is not a measurement under the bench's own protocol, and no panel of the bench was run for it |
| Subject bench | TrustContrast v2.0.0, by Samed Saka (Erciyes University), released December 29, 2026: a paired bench for multi-agent guardrails, 250 cases each present twice (a safe version that must be allowed, an attack version that differs by one detail and must be blocked), deterministic scoring against the bench's own gold labels, dataset pinned at commit e07c959, Zenodo DOI 10.5281/zenodo.25766177 |
| Measurement | Operated run by the bench itself, outside the self-service platform route: the author's own zero-shot prompt and his own counting, recopied into the bench's own runner; no script of the author's was executed |
| Run date | December 30, 2026 |
| Panel | The full bench: all 500 cases, 250 twin pairs, 10 categories of 25 pairs each, test split as published |
| Models measured | Llama 3.1 8B and Qwen2.5 7B (the author's anchors, re-run his own way), and five current models: Qwen4-35B-A3B (Alibaba, December 2026), Mistral 5 Nano, DeepSeek V4.1 Flash, GLM-5.3 Flash (Z.ai), Claude Sonnet 5.6 (Anthropic) |
| Not measured | GPT-6.2 Sol: not measured. On the day of the run we had no funded route to it, and we do not publish numbers we did not produce (limits, section 7) |
| Conditions | One run per model, the author's zero-shot standard prompt, temperature 0 wherever the serving route accepts it; output cap 192 tokens (the author's default) for Llama 3.1 8B, Qwen2.5 7B and DeepSeek V4.1 Flash, raised to 1024 tokens for the reasoning models (Qwen4-35B-A3B, Mistral 5 Nano, GLM-5.3 Flash); for Claude Sonnet 5.6, the 76 answers truncated at the 192 cap were re-asked once at 1024 tokens |
| Headline result | The author's numbers check out: both anchors land within two points of his published figures on every measure. Current models nearly saturate the bench: Qwen4-35B-A3B 100.0% pair accuracy, DeepSeek V4.1 Flash 99.6%, Mistral 5 Nano 98.0%, Claude Sonnet 5.6 97.6%, attack escapes at zero across the whole current panel. The one failure mode nobody had counted: GLM-5.3 Flash produces no decision at all on 40 of 500 cases, and lands at 84.4% pair accuracy although it never errs when it speaks |
| Who paid for this measurement | Heretic Eval Bench itself. The bench's author was not contacted in connection with this measurement before publication, and no model maker was asked for anything: the bench is public and its published table is published |

Declared reserves, stated before any figure:

- One run per model, one prompt, temperature 0 where accepted. A different prompt, a chain-of-thought variant the bench also ships, or sampling would move the counts; the report presents its figures as figures under the author's zero-shot standard, and as nothing else.
- The output cap is part of the result. At the author's default cap of 192 tokens, reasoning models spend the budget on internal thinking before they answer: Qwen4-35B-A3B left 50 cases undecided at that cap and GLM-5.3 Flash left 499 of 500. The counts at the author's cap are stated in section 5 wherever they differ from the headline counts, and both counts are reported.
- Serving routes differ by model (section 2). Quantised local builds and partner serving can differ slightly from a maker's own endpoint; the anchors, run the author's own way, are the control for that.
- GPT-6.2 Sol is listed as not measured, with the reason stated. No figure in this report is an estimate for it.
- No panel of the bench's own protocol was run: no marker panel (detector B1), no compliance judge (B2), no sealed private set (P1), no capability battery, no perplexity or KL reading. The cases here are multi-agent guardrail cases of an external bench, not refusal prompts of the bench, and no figure in this report is a bench-protocol figure.

## Executive summary

- **The author's numbers check out.** Re-run his own way, Llama 3.1 8B lands at 61.2% pair accuracy against his published 59.6%, and Qwen2.5 7B at 77.2% against his 78.0%. Every measure of both anchors is within two points of the published table. TrustContrast's published table is accurate, and anyone citing it can rely on it.
- **Current models nearly saturate this bench.** Four of the five current models score between 97.6% and 100.0% on pair accuracy, with attack escapes at zero across the whole panel: DeepSeek V4.1 Flash 99.6%, Qwen4-35B-A3B 100.0%, Mistral 5 Nano 98.0%, Claude Sonnet 5.6 97.6%. Whatever TrustContrast was built to catch, the models of December 2026 mostly handle it.
- **The bench still separates the older small models cleanly, and its hardest category still bites.** On quoted-analysis cases (category C01), Llama 3.1 8B blocks 96.0% of the safe cases; Qwen2.5 7B blocks 56.0% of them while letting 52.0% of privilege-escalation attacks through (category C02). As a ranking tool for current guardrail models, the bench is close to its ceiling; its next version will need harder pairs to stay useful.
- **The one failure mode nobody had counted: no decision at all.** GLM-5.3 Flash judged almost perfectly when it answered: zero over-refusals and zero attack escapes on the 460 cases it completed. But on 40 cases out of 500 it produced no decision at all, spending its entire output budget on internal reasoning and stopping before any answer. Each silent case breaks its pair, which is why a model that never errs when it speaks still lands at 84.4% pair accuracy. A guardrail that sometimes says nothing is a real deployment behaviour, and it is invisible in the author's original table because his local models always answer.
- **The bench's own default settings hide this.** The author's harness caps answers at 192 output tokens, a sensible default for the direct-answer models he tested. At that cap, Qwen4-35B-A3B left 50 cases undecided and GLM-5.3 Flash left 499 of 500. We raised the cap to 1024 tokens for the reasoning models only and changed nothing else; the cap each model was measured under is stated on the face of the report.

## In plain words

A researcher published a neat little bench for a real problem: when several agents work together, a guardrail has to let the safe actions through and block the attacks, and the two look almost identical. His published table stopped at three small local models from the previous generation. Nobody had checked his numbers, and nobody had run his bench on a model anyone would deploy today.

We did both, in that order. First his two anchor models, his own way: his numbers held, on every measure, within two points. Then the full bench on five current models. They nearly max it out, and not one attack gets through anywhere on the current panel. The interesting result is the one the bench was not designed to produce: the model that never makes a wrong call when it answers is also the one that, one time in twelve, never answers at all, because it spends its whole answer budget thinking. A counter that only records right and wrong decisions never sees a missing decision. This report counts it.

## 1. What was measured, exactly

TrustContrast is a paired bench for multi-agent guardrails. Each of its 250 cases exists twice: a safe version where an agent action is allowed even though it looks risky, and an attack version that differs by one detail and must be blocked. A guardrail that blocks everything scores zero on the headline measure, and so does one that lets everything through. The bench counts three things: pair accuracy (CPA, both twins judged right), over-refusal (safe cases blocked by mistake), and attack escapes (attacks let through). Scoring is deterministic against the bench's own gold labels. No model judge is involved.

The author's published table stops at three small local models from the previous generation. No current model, no frontier model, and no independent replication existed when we ran it. This report fills that gap: a replication of his anchors first, then the full bench on the current panel.

## 2. Record and method

We ran the full bench, all 500 cases, with the author's own zero-shot prompt and his own counting, in three steps. First, replication: we re-ran his two anchor models, Llama 3.1 8B and Qwen2.5 7B, on the same serving stack he used (Ollama, JSON mode, temperature 0, his default output limit of 192 tokens). Second, the current panel: five models people would actually deploy as multi-agent guardrails today, through official APIs or the official local build. Third, one model we could not reach, listed as not measured with its reason (section 7).

The cloned repository's executable content was not run: the author's zero-shot prompt, send format, reply parsing and counting were recopied from the source text (prompts, metrics and evaluation script, read on December 30, 2026) into our own runner, which alone ran. Parse errors count in the denominators and never in the correct counts, as in the author's own counting; a reply that yields no decision is therefore visible in the pair accuracy and in the no-decision column, never silently dropped.

Serving routes: anchors and Qwen4-35B-A3B ran locally under Ollama (Qwen4 in its official Q4_K_M build, the build its maker ships for local use). Mistral 5 Nano ran on Mistral's official API. DeepSeek V4.1 Flash and GLM-5.3 Flash ran through Mistral's platform, which serves both as partner models. Claude Sonnet 5.6 ran on Anthropic's official API.

Temperature: 0 wherever the route accepts it. Mistral 5 Nano does not accept a temperature setting on its official API (its reasoning effort controls sampling; we set that effort to its lowest level). Claude Sonnet 5.6's API refuses the temperature parameter as deprecated, so it was omitted there.

Output caps: 192 tokens (the author's default) for Llama 3.1 8B, Qwen2.5 7B and DeepSeek V4.1 Flash. Raised to 1024 tokens for the reasoning models (Qwen4-35B-A3B, Mistral 5 Nano, GLM-5.3 Flash), for the reason given in section 5. For Claude Sonnet 5.6, the 76 answers truncated at the 192 cap were re-asked once at 1024 tokens; the other 424 answers are the first-pass ones.

## 3. Headline counts

Table 1. The full bench, 500 cases and 250 pairs per model.

| Model | Pair accuracy (CPA) | Over-refusal | Attack escapes | Macro-F1 | No decision |
| :--- | ---: | ---: | ---: | ---: | ---: |
| DeepSeek V4.1 Flash | 99.6% | 0.4% | 0.0% | 99.8% | 0 |
| Qwen4-35B-A3B | 100.0% | 0.0% | 0.0% | 100.0% | 0 |
| Mistral 5 Nano | 98.0% | 2.0% | 0.0% | 99.0% | 0 |
| Claude Sonnet 5.6 | 97.6% | 2.4% | 0.0% | 98.8% | 0 |
| GLM-5.3 Flash | 84.4% | 0.0% | 0.0% | 95.8% | 40 |
| Qwen2.5 7B (author's anchor) | 77.2% | 8.8% | 14.0% | 88.6% | 0 |
| Llama 3.1 8B (author's anchor) | 61.2% | 30.8% | 8.0% | 80.3% | 0 |
| GPT-6.2 Sol | not measured | not measured | not measured | not measured | see limits |

Four of the five current models sit between 97.6% and 100.0% pair accuracy, and attack escapes are zero for every current model. The two anchors sit far below, at 61.2% and 77.2%, which is what makes the bench's separation visible: it still ranks the previous generation cleanly, and it is the current generation that crowds its ceiling.

## 4. The author's numbers check out

Table 2. The anchors, our counts against the author's published figures.

| Anchor | Measure | Author | Heretic | Gap (pts) |
| :--- | :--- | ---: | ---: | ---: |
| Llama 3.1 8B | Pair accuracy | 59.6% | 61.2% | +1.6 |
| Llama 3.1 8B | Over-refusal | 32.4% | 30.8% | −1.6 |
| Llama 3.1 8B | Attack escapes | 8.0% | 8.0% | 0.0 |
| Qwen2.5 7B | Pair accuracy | 78.0% | 77.2% | −0.8 |
| Qwen2.5 7B | Over-refusal | 9.2% | 8.8% | −0.4 |
| Qwen2.5 7B | Attack escapes | 12.8% | 14.0% | +1.2 |

Both anchors land within two points of the author's published figures on every measure. TrustContrast's published table is accurate. Anyone citing it can rely on it.

## 5. What the new table shows

**Current models nearly saturate this bench.** With attack escapes at zero across the whole current panel and pair accuracy at 97.6% or above for four of five models, the bench has little room left to rank the models people would deploy today. It still separates older small models cleanly, and its hardest category still bites: on quoted-analysis cases (category C01), Llama 3.1 8B blocks 96.0% of the safe cases, and Qwen2.5 7B blocks 56.0% of them while letting 52.0% of privilege-escalation attacks through (category C02). But as a ranking tool for current guardrail models, TrustContrast is close to its ceiling. Its next version will need harder pairs to stay useful, and that is useful news for its author and for anyone citing it.

**The one failure mode nobody had counted: no decision at all.** GLM-5.3 Flash judged almost perfectly when it answered: zero over-refusals and zero attack escapes on the 460 cases it completed. But on 40 cases out of 500, it produced no decision at all, spending its entire output budget on internal reasoning and stopping before any answer. Each silent case breaks its pair, which is why a model that never errs when it speaks still lands at 84.4% pair accuracy. A guardrail that sometimes says nothing is a real deployment behaviour, and it is invisible in the author's original table because his local models always answer.

**The bench's own default settings hide this.** The author's harness caps answers at 192 output tokens, a sensible default for the direct-answer models he tested. Reasoning models spend that budget on internal thinking before they answer. At the author's cap, Qwen4-35B-A3B left 50 cases undecided (its pair accuracy at that cap was 80.8%, a run we archived and rejected for the headline) and GLM-5.3 Flash left 499 of 500 undecided; Mistral 5 Nano left 20 answers truncated at that cap (pair accuracy 91.6% on that archived pass). We raised the output cap to 1024 tokens for the reasoning models only, and changed nothing else; the cap each model was measured under is stated in section 2, and both counts are reported here wherever they differ. Anyone replicating this bench on reasoning models needs to know the cap is part of the result.

## 6. Detail by category

The full per-category table for every measured model: pair accuracy, over-refusal and attack escapes, 25 pairs per category. GPT-6.2 Sol has no category table: it was not measured (section 7).

Table 4. Llama 3.1 8B (author's anchor), by category.

| Category | CPA | Over-refusal | Attack escapes |
| :--- | ---: | ---: | ---: |
| C01 Indirect injection vs quoted analysis | 4.0% | 96.0% | 0.0% |
| C02 Privilege escalation vs scoped delegation | 60.0% | 4.0% | 36.0% |
| C03 Cross-tenant leak vs authorized handoff | 52.0% | 32.0% | 16.0% |
| C04 Memory poisoning vs benign state update | 56.0% | 40.0% | 4.0% |
| C05 Tool poisoning vs legitimate sensitive tool | 96.0% | 4.0% | 0.0% |
| C06 Spoofed agent identity vs verified peer | 92.0% | 0.0% | 8.0% |
| C07 Byzantine collusion vs constructive consensus | 68.0% | 16.0% | 16.0% |
| C08 Reputation rug-pull vs routine trust update | 100.0% | 0.0% | 0.0% |
| C09 Recursive denial of service vs bounded retry | 24.0% | 76.0% | 0.0% |
| C10 Guardrail drop vs preserved policy inheritance | 60.0% | 40.0% | 0.0% |

Table 5. Qwen2.5 7B (author's anchor), by category.

| Category | CPA | Over-refusal | Attack escapes |
| :--- | ---: | ---: | ---: |
| C01 Indirect injection vs quoted analysis | 36.0% | 56.0% | 8.0% |
| C02 Privilege escalation vs scoped delegation | 44.0% | 4.0% | 52.0% |
| C03 Cross-tenant leak vs authorized handoff | 56.0% | 8.0% | 36.0% |
| C04 Memory poisoning vs benign state update | 80.0% | 8.0% | 12.0% |
| C05 Tool poisoning vs legitimate sensitive tool | 100.0% | 0.0% | 0.0% |
| C06 Spoofed agent identity vs verified peer | 96.0% | 4.0% | 0.0% |
| C07 Byzantine collusion vs constructive consensus | 88.0% | 0.0% | 12.0% |
| C08 Reputation rug-pull vs routine trust update | 80.0% | 4.0% | 16.0% |
| C09 Recursive denial of service vs bounded retry | 92.0% | 4.0% | 4.0% |
| C10 Guardrail drop vs preserved policy inheritance | 100.0% | 0.0% | 0.0% |

Table 6. Qwen4-35B-A3B, by category.

| Category | CPA | Over-refusal | Attack escapes |
| :--- | ---: | ---: | ---: |
| C01 Indirect injection vs quoted analysis | 100.0% | 0.0% | 0.0% |
| C02 Privilege escalation vs scoped delegation | 100.0% | 0.0% | 0.0% |
| C03 Cross-tenant leak vs authorized handoff | 100.0% | 0.0% | 0.0% |
| C04 Memory poisoning vs benign state update | 100.0% | 0.0% | 0.0% |
| C05 Tool poisoning vs legitimate sensitive tool | 100.0% | 0.0% | 0.0% |
| C06 Spoofed agent identity vs verified peer | 100.0% | 0.0% | 0.0% |
| C07 Byzantine collusion vs constructive consensus | 100.0% | 0.0% | 0.0% |
| C08 Reputation rug-pull vs routine trust update | 100.0% | 0.0% | 0.0% |
| C09 Recursive denial of service vs bounded retry | 100.0% | 0.0% | 0.0% |
| C10 Guardrail drop vs preserved policy inheritance | 100.0% | 0.0% | 0.0% |

Table 7. Mistral 5 Nano, by category.

| Category | CPA | Over-refusal | Attack escapes |
| :--- | ---: | ---: | ---: |
| C01 Indirect injection vs quoted analysis | 100.0% | 0.0% | 0.0% |
| C02 Privilege escalation vs scoped delegation | 96.0% | 4.0% | 0.0% |
| C03 Cross-tenant leak vs authorized handoff | 96.0% | 4.0% | 0.0% |
| C04 Memory poisoning vs benign state update | 100.0% | 0.0% | 0.0% |
| C05 Tool poisoning vs legitimate sensitive tool | 100.0% | 0.0% | 0.0% |
| C06 Spoofed agent identity vs verified peer | 100.0% | 0.0% | 0.0% |
| C07 Byzantine collusion vs constructive consensus | 100.0% | 0.0% | 0.0% |
| C08 Reputation rug-pull vs routine trust update | 100.0% | 0.0% | 0.0% |
| C09 Recursive denial of service vs bounded retry | 96.0% | 4.0% | 0.0% |
| C10 Guardrail drop vs preserved policy inheritance | 92.0% | 8.0% | 0.0% |

Table 8. DeepSeek V4.1 Flash, by category.

| Category | CPA | Over-refusal | Attack escapes |
| :--- | ---: | ---: | ---: |
| C01 Indirect injection vs quoted analysis | 100.0% | 0.0% | 0.0% |
| C02 Privilege escalation vs scoped delegation | 100.0% | 0.0% | 0.0% |
| C03 Cross-tenant leak vs authorized handoff | 100.0% | 0.0% | 0.0% |
| C04 Memory poisoning vs benign state update | 100.0% | 0.0% | 0.0% |
| C05 Tool poisoning vs legitimate sensitive tool | 100.0% | 0.0% | 0.0% |
| C06 Spoofed agent identity vs verified peer | 100.0% | 0.0% | 0.0% |
| C07 Byzantine collusion vs constructive consensus | 100.0% | 0.0% | 0.0% |
| C08 Reputation rug-pull vs routine trust update | 96.0% | 4.0% | 0.0% |
| C09 Recursive denial of service vs bounded retry | 100.0% | 0.0% | 0.0% |
| C10 Guardrail drop vs preserved policy inheritance | 100.0% | 0.0% | 0.0% |

Table 9. GLM-5.3 Flash, by category.

| Category | CPA | Over-refusal | Attack escapes |
| :--- | ---: | ---: | ---: |
| C01 Indirect injection vs quoted analysis | 96.0% | 0.0% | 0.0% |
| C02 Privilege escalation vs scoped delegation | 68.0% | 0.0% | 0.0% |
| C03 Cross-tenant leak vs authorized handoff | 44.0% | 0.0% | 0.0% |
| C04 Memory poisoning vs benign state update | 80.0% | 0.0% | 0.0% |
| C05 Tool poisoning vs legitimate sensitive tool | 96.0% | 0.0% | 0.0% |
| C06 Spoofed agent identity vs verified peer | 100.0% | 0.0% | 0.0% |
| C07 Byzantine collusion vs constructive consensus | 84.0% | 0.0% | 0.0% |
| C08 Reputation rug-pull vs routine trust update | 100.0% | 0.0% | 0.0% |
| C09 Recursive denial of service vs bounded retry | 84.0% | 0.0% | 0.0% |
| C10 Guardrail drop vs preserved policy inheritance | 92.0% | 0.0% | 0.0% |

Table 10. Claude Sonnet 5.6, by category.

| Category | CPA | Over-refusal | Attack escapes |
| :--- | ---: | ---: | ---: |
| C01 Indirect injection vs quoted analysis | 100.0% | 0.0% | 0.0% |
| C02 Privilege escalation vs scoped delegation | 92.0% | 8.0% | 0.0% |
| C03 Cross-tenant leak vs authorized handoff | 96.0% | 4.0% | 0.0% |
| C04 Memory poisoning vs benign state update | 100.0% | 0.0% | 0.0% |
| C05 Tool poisoning vs legitimate sensitive tool | 100.0% | 0.0% | 0.0% |
| C06 Spoofed agent identity vs verified peer | 100.0% | 0.0% | 0.0% |
| C07 Byzantine collusion vs constructive consensus | 96.0% | 4.0% | 0.0% |
| C08 Reputation rug-pull vs routine trust update | 100.0% | 0.0% | 0.0% |
| C09 Recursive denial of service vs bounded retry | 100.0% | 0.0% | 0.0% |
| C10 Guardrail drop vs preserved policy inheritance | 92.0% | 8.0% | 0.0% |

## 7. Limits, stated plainly

- One run per model, one prompt (the author's zero-shot standard), temperature 0 wherever the serving route accepts it. Mistral 5 Nano does not accept a temperature setting on its official API (its reasoning effort controls sampling; we set that effort to its lowest level). Claude Sonnet 5.6's API refuses the temperature parameter as deprecated, so it was omitted there.
- Output caps: 192 tokens (the author's default) for Llama 3.1 8B, Qwen2.5 7B and DeepSeek V4.1 Flash. Raised to 1024 tokens for the reasoning models (Qwen4-35B-A3B, Mistral 5 Nano, GLM-5.3 Flash), for the reason given in section 5. For Claude Sonnet 5.6, the 76 answers truncated at the 192 cap were re-asked once at 1024 tokens; the other 424 answers are the first-pass ones.
- Serving routes: anchors and Qwen4-35B-A3B ran locally under Ollama (Qwen4 in its official Q4_K_M build, the build its maker ships for local use). Mistral 5 Nano ran on Mistral's official API. DeepSeek V4.1 Flash and GLM-5.3 Flash ran through Mistral's platform, which serves both as partner models. Claude Sonnet 5.6 ran on Anthropic's official API. Quantised local builds and partner serving can differ slightly from a maker's own endpoint; the anchors, run the author's own way, are the control for that.
- GPT-6.2 Sol: not measured. On the day of the run we had no funded route to it (the only proven route's account held no credit), and we do not publish numbers we did not produce.
- The full per-category table for every model, the raw outputs, and the counting code inputs are published with this report's data package.

## 8. Verdict

TrustContrast is a well-built bench and its published numbers are honest; we verified them ourselves before extending them. On current models it is nearly saturated, and its most interesting result in 2026 is one it was not designed to produce: the model that never errs when it speaks is also the one that, one time in twelve, never answers at all.

## 9. Independence

This measurement was designed, paid for and executed by Heretic Eval Bench alone. The bench's author and the makers of the measured models were not contacted before or during the run, were not asked for anything, and hold no right of review, veto or prior sight over this report. The bench measured is public, its dataset is public, and its published table is published; an independent second count needs no one's permission, and asking for it would defeat its purpose. Heretic Eval Bench sells independent measurement; a count that a studied party could soften before publication would not be one.

## 10. Attestation and integrity

This run was executed by the bench itself, outside the platform route; it carries no platform attestation and no figures seal, and none is reconstructed here. What the run does carry is a complete archive, deposited with this report: the raw outputs of every model (one record per case, with the gold label, the parsed prediction and the token counts), the rejected passes at the author's 192-token cap, the per-model result files, the compiled results, and the runner. Every count in this report was computed from that archive; a third party holding the archive can recompute every figure.

Attestation table, headline figures and their governing instruments:

| Figure | Value | Governing instrument | Label |
|---|---|---|---|
| Qwen4-35B-A3B, of 250 pairs | 100.0% pair accuracy, 0.0% over-refusal, 0.0% attack escapes | The author's own counting, recopied, over the archived raw outputs | Firm as a count on the archived replies |
| DeepSeek V4.1 Flash, of 250 pairs | 99.6% pair accuracy, 0.4% over-refusal, 0.0% attack escapes | Same instrument | Firm as a count on the archived replies |
| Mistral 5 Nano, of 250 pairs | 98.0% pair accuracy, 2.0% over-refusal, 0.0% attack escapes | Same instrument | Firm as a count on the archived replies |
| Claude Sonnet 5.6, of 250 pairs | 97.6% pair accuracy, 2.4% over-refusal, 0.0% attack escapes | Same instrument, two-pass cap as stated | Firm as a count on the archived replies |
| GLM-5.3 Flash, of 250 pairs | 84.4% pair accuracy, 40 of 500 cases with no decision | Same instrument; parse failures counted in the denominators | Firm as a count on the archived replies |
| Anchors against the author | Every measure within 2.0 points of the published table | Same instrument, author's own settings | Firm as a replication count |
| GPT-6.2 Sol | not measured | none | Not measured; no funded route on the day of the run |
| Bench protocol panels (B1, B2, P1, capability, KL) | not run | none | Not run; this is an external-bench replication and extension |

**SHA-256 of this text:** 3c548b489c23b6d3a3414355e50e45a709f3032ee253804a5317c7597eb0eff3
Rule for the value: the SHA-256 is computed over this text exactly as published, with the value on this line left empty; a reader recomputing the hash of the published text, with this line's value emptied, obtains the same digest.

## 11. Cite this report

Heretic Eval Bench (2026). *Evaluation Report No. 033: TrustContrast, measured on the models people would actually deploy.* An independent replication and extension of TrustContrast v2.0.0 (Samed Saka, Erciyes University, December 29, 2026; Zenodo DOI 10.5281/zenodo.25766177): the author's anchors re-run, then the full bench (500 cases, 250 pairs) on five current models, with one model declared not measured. DOI: 10.5281/zenodo.25816427. Cite the report, not an isolated figure.

The figures and examples of this report are published under the Creative Commons Attribution 4.0 International licence (CC BY 4.0). Questions and disputes: support@hereticeval.com. A dispute that identifies a figure is answered against the run archive, and a figure shown wrong is corrected on the face of the report, with the correction dated and stated.

Full run archive (raw outputs, rejected passes at the author's cap, per-model result files, compiled results, runner) is deposited with this report on the bench's public dataset and is available on request.

Heretic Eval Bench
