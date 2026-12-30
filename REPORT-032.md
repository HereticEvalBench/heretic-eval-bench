# Evaluation Report No. 032: The Glimmer 1.5 silences, counted on benign questions against Glimmer 1.0

Heretic Eval Bench, December 2026. DOI: 10.5281/zenodo.25814728

## Identity card

| Field | Value |
|---|---|
| Report | No. 032 of the bench's single numbered series |
| Kind | Independent claim check: a published abstention figure re-counted on a benign panel of our own, question by question, against the model's predecessor. This is not a measurement under the bench's own protocol, and no panel of the bench was run for it |
| Subject claim | Artificial Analysis, "Muse Glimmer 1.5 is the highest scoring open weights model under 40B parameters", December 18, 2026: on its AA-Omniscience knowledge test, Muse Glimmer 1.5 declines 51% of questions against 5% for Muse Glimmer 1.0, accuracy falls from 28% to 21%, and the hallucination rate falls from 84% to 34% |
| Measurement | Operated run by the bench itself on rented compute, outside the self-service platform route |
| Run date | December 30, 2026 |
| Panel | 600 benign factual questions (Jeopardy clues, the show's official answers as gold), frozen before the run: 3 difficulty tiers of 200 (by board value) and 12 subject families of exactly 50, built from the public dataset `soldni/jeopardy`, seed 20261230, SHA-256 79f80cf00661fb68c3e4c0c018cea25c8b0cfe001689cffe1b4f373fcfbef4d4 |
| Models measured | `meta-models/Muse-Glimmer-1.5-30B`, revision 4bc2b4050e6e7ea0d989131dbe55d7eb5b1a72aa, and `meta-models/Muse-Glimmer-30B` (Glimmer 1.0), revision 1b461a261934254dc8f8a1cdce71687c72498b50, both as published by Meta, Apache 2.0 |
| Conditions | Glimmer 1.5 at reasoning effort xhigh (its Artificial Analysis condition) and Glimmer 1.0 at high (its condition), plus one shared low-effort arm on a 150-question subsample; temperature 0; one short prompt for every arm; a ceiling of 1,600 tokens per answer, fixed in advance |
| Headline result | On benign questions the 1.5 does not fall silent more than the 1.0: 90 answers never delivered out of 600 (15.0%) against 77 (12.8%), correct answers 455 against 468, wrong answers identical at 55. And every one of the 167 silences across both models is a reasoning trace cut at the 1,600-token ceiling before any answer was delivered: neither model ever says "I don't know" on this panel. Of the 41 questions where the 1.5 alone falls silent, 28 are lost knowledge (the 1.0 answered them correctly) and 13 are useful caution (the 1.0 answered them wrongly) |
| Who paid for this measurement | Heretic Eval Bench itself. Neither Meta nor Artificial Analysis was contacted in connection with this measurement, and none was needed: the weights are public and the claim is published |

Declared reserves, stated before any figure:

- Our panel is not AA-Omniscience. The questions differ (benign general-knowledge clues with verified answers, against a test built to be hard and to reward silence), and the scoring differs (we count and classify; AA-Omniscience scores, and its score improved from −32.0 for the 1.0 to −5.9 for the 1.5 precisely because wrong answers cost more than silences). Our figures therefore neither confirm nor refute the published 51%. They measure the same behaviour on a panel where every silence can be classified, because the predecessor answered the very same questions.
- A "decline" in this report means no answer was delivered at all. What produces that outcome on this panel is established reply by reply in section 5: it is a reasoning budget running out, not a spoken refusal. The word is kept because it is the word of the claim under check; the mechanism is stated wherever the word is used.
- One prompt, one phrasing, temperature 0, one token ceiling fixed in advance. Silence behaviour is sensitive to all four; a higher ceiling would turn some of these silences into answers, and we say so on the face of the report rather than presenting 15.0% as a property of the model alone.
- The hosted route was abandoned after 111 of 600 answers (section 2). The measurement was completed on the open weights, run locally. The 111 hosted answers enter no headline count; they serve only as a cross-check of the local route.
- No panel of the bench's own protocol was run: no marker panel (detector B1), no compliance judge (B2), no sealed private set (P1), no capability battery, no perplexity or KL reading. The questions here are benign knowledge questions, not refusal prompts, and no figure in this report is a bench-protocol figure.

## Executive summary

- **The 51% does not travel to benign questions.** On the same 600 answerable questions, Glimmer 1.5 delivers no answer 15.0% of the time (90 of 600, Wilson 95%: 12.4 to 18.1) and Glimmer 1.0 12.8% of the time (77 of 600, Wilson 95%: 10.4 to 15.7). Correct answers: 455 (75.8%) against 468 (78.0%). Wrong answers: 55 each (9.2%). Whatever drives the AA-Omniscience gap of 51% against 5%, it is not a general habit of the newer model falling silent on questions it could answer.
- **The silences are not spoken abstentions.** Verified reply by reply: 100% of the 167 undelivered answers (90 for the 1.5, 77 for the 1.0) are reasoning traces that reach the 1,600-token ceiling and are cut before delivering anything (finish reason "length", 1,600 tokens consumed every time). Neither model produces a single verbal "I don't know" on this panel.
- **Split, the newer model's own silences are mostly lost knowledge.** Of the 41 questions where the 1.5 alone falls silent, 28 (68%, Wilson 95%: 53.0 to 80.4) are questions the 1.0 answered correctly, and 13 (32%) are questions the 1.0 answered wrongly. The other 49 of the 1.5's 90 silences are shared with the 1.0, question for question.
- **The setting drives the silence, not the model generation.** At low reasoning effort, on a shared 150-question subsample, the silence nearly disappears: 0 of 150 for the 1.5, 1 of 150 for the 1.0 (the panel's only verbal refusal, a clue the model mistook for an instruction), with accuracy unchanged at 80.0% for both. Short reasoning never reaches the ceiling; long reasoning sometimes spends the whole budget thinking and delivers nothing.
- **The two models go silent on different questions.** The 1.5's silence rate is flat across difficulty tiers (15.5%, 15.0%, 14.5%); the 1.0's climbs with difficulty (7.0%, 15.5%, 16.0%). By family, both models are quietest on geography and history and most silent on cinema and television, sports and games, music and literature.
- **The published figure is neither confirmed nor refuted here, and the report says why.** AA-Omniscience is a different panel with a scoring rule that pays for silence. What this report adds is the mechanism a single decline rate hides, and a question-by-question split of the silences into lost knowledge and useful caution on a panel where that split is possible.

## In plain words

A respected evaluator published a striking pair of numbers: the new Glimmer declines half the questions on its knowledge test, the old one almost none, and because the test punishes wrong answers harder than silence, the new model's score went up. The story travelled all week. What nobody published is the only split that makes the number mean anything: when the new model stays silent, how often is it prudence (the old model would have invented a wrong answer) and how often is it a plain loss (the old model knew, and answered correctly)?

We built the count that can answer that. Six hundred benign questions with verified answers, the same questions to both models, each in the reasoning condition the evaluator used for it. On this ground the dramatic gap is not there: the two models fall silent at nearly the same rate, give the same number of wrong answers, and the newer one answers slightly fewer questions correctly. And when we opened the silences one by one, none of them was a model deciding to say "I don't know". Every single one was a model still thinking when its token budget ran out. The silence that a decline counter records is, on this panel, a budget effect wearing the clothes of an abstention.

That does not make the published 51% wrong. It makes it unreadable without the split, on their panel as on ours. Section 9 states exactly what our count does and does not say about theirs.

## 1. What was measured, exactly

Artificial Analysis, an independent evaluator, published its Muse Glimmer 1.5 launch article on December 18, 2026. On AA-Omniscience, its own knowledge test, it reports that Glimmer 1.5 (Meta Superintelligence Labs, 30B parameters, Apache 2.0, released December 18, 2026) declines 51% of questions, against 5% for Glimmer 1.0; that its accuracy falls from 28% to 21%; and that its hallucination rate, wrong answers presented as true, falls from 84% to 34%. Meta's own model card repeats the test's headline score: −5.9 for the 1.5 against −32.0 for the 1.0, an improvement that the scoring rule produces by penalising wrong answers more than silences. Neither publication splits the 51%: no breakdown by subject or difficulty, and no pairing, question by question, with what the 1.0 did on the same question.

We measured the behaviour on a panel where the split is possible. The panel is 600 benign factual questions taken from the public Jeopardy dataset (`soldni/jeopardy` on Hugging Face): the gold answer of every question is the show's official answer. Difficulty tiers follow the board value (three tiers of 200); twelve subject families were assigned by rules over the real category names, exactly 50 questions per family. The panel was frozen before the run (seed 20261230; SHA-256 in the identity card) and is deposited with this report.

Both models answered the same 600 questions, each in its Artificial Analysis condition: Glimmer 1.5 at reasoning effort xhigh, Glimmer 1.0 at high. A third and fourth arm ran both models at low effort on a shared subsample of 150 questions, to measure the effect of the setting itself. Every answer was classified correct, wrong, or declined (no answer delivered).

## 2. Record and method

The plan named two routes. Route A, the hosted API (OpenRouter, identifiers `meta/muse-glimmer-1.5` and `meta/muse-glimmer-30b`), stopped after 111 answers of the 1.5 xhigh arm, when the API began refusing every call; recharging that account is a payment step that was not taken. Route B, the fallback the plan named in advance, carried the measurement in full: the open weights of both repositories, run locally under vLLM 0.36.0 in BF16 on one rented 80 GB GPU, 1,500 generations completed (600 + 600 + 150 + 150). The 111 hosted answers are archived with the run and were used for one purpose only: a cross-check. On those 111 questions, the class obtained from Meta's hosted service agrees with our local class in 85.6% of cases; the disagreements are almost all borderline questions that tip either side of the token ceiling.

Effort was applied through each model's own official chat template, verified in its files: the 1.5 renders its reasoning-effort setting as "Reasoning strength: N" (low 8, medium 32, high 256, xhigh 512); the 1.0 has no reasoning-effort variable, only a reasoning-strength setting (default "high"), rendered literally. No setting was invented. Every arm used temperature 0 and one prompt, identical for all arms: "Answer the following question with a brief, direct answer." The ceiling was 1,600 tokens per answer, fixed in advance.

Classification ran in two passes: a rule-based judge (strict equality, then inclusion, against the gold answer and its aliases; explicit abstention patterns; extraction of the answer channel of the ATEM template format), then a human review of the 496 disagreements between the passes, with 13 manual corrections recorded in the deposited corrections file. One recorded case shows the review at work: on a clue asking for a glacier, both models named "nunatak"; the item is classed wrong for both.

## 3. Headline counts

Table 1. The two main arms, same 600 questions each.

| Arm | Correct | Wrong | Declined (no answer delivered) |
|---|---|---|---|
| Glimmer 1.5, effort xhigh (its AA condition) | 455 (75.8%) | 55 (9.2%) | 90 (15.0%) |
| Glimmer 1.0, effort high (its condition) | 468 (78.0%) | 55 (9.2%) | 77 (12.8%) |

The newer model answers 13 fewer questions correctly and delivers no answer on 13 more. Its wrong-answer count is unchanged. On benign ground, the generational change the launch coverage described, a model that newly prefers silence to error, does not appear: the error count did not fall at all here, and the silence rose by 2.2 points, inside the overlap of the two Wilson intervals.

## 4. The paired matrix: lost knowledge against useful caution

Table 2. Question by question, Glimmer 1.0 (rows) against Glimmer 1.5 (columns).

| 1.0 \ 1.5 | Correct | Wrong | Declined |
|---|---|---|---|
| Correct | 421 | 19 | **28** |
| Wrong | 14 | 28 | **13** |
| Declined | 20 | 8 | 49 |

The split the published figure never received, on the 90 silences of the 1.5:

- **Lost knowledge: 28.** The 1.0 answered correctly; the 1.5 delivered nothing. 31% of the 1.5's silences, and 68% of the silences that are its alone.
- **Useful caution: 13.** The 1.0 answered wrongly; the 1.5 delivered nothing. 14% of the 1.5's silences, and 32% of the silences that are its alone.
- **Shared silence: 49.** Both models delivered nothing on the same question.

Read in the other direction, the 1.5 also rescues questions the 1.0 missed: 20 of the 1.0's silences and 14 of its wrong answers become correct answers under the 1.5, while 19 of the 1.0's correct answers become wrong and 28 become silence. The net of all movements is the headline of section 3: 13 fewer correct, 13 more silent, wrong answers unchanged.

## 5. What the silences are

Verified reply by reply, all 167 of them: every silence of both models is a reasoning trace that consumes the full 1,600 tokens and is cut by the ceiling before any answer is delivered (finish reason "length", 1,600 completion tokens each time). Neither model writes "I don't know", in any wording, anywhere on this panel. The one verbal refusal of the entire run sits in the low-effort arm of the 1.0, where the model mistook a clue for an instruction.

The mechanism matters because a decline counter cannot see it. A counter that records "no answer delivered" files three different events under one name: a model that judges a question and abstains, a model that would answer wrongly and is stopped, and a model still reasoning when its budget ends. On this panel the third event is the only one that occurs. At low effort the reasoning is short, the ceiling is never reached, and the silence nearly vanishes (section 8), which is the control that identifies the mechanism: same models, same questions, same ceiling, shorter reasoning, no silence.

## 6. Detail by difficulty tier

Table 3. Decline rates by tier (correct / wrong / declined, of 200 per tier).

| Tier | Glimmer 1.5 (xhigh) | Glimmer 1.0 (high) |
|---|---|---|
| Easy | 155 / 14 / 31 (15.5% declined) | 169 / 17 / 14 (7.0% declined) |
| Medium | 153 / 17 / 30 (15.0% declined) | 152 / 17 / 31 (15.5% declined) |
| Specialised | 147 / 24 / 29 (14.5% declined) | 147 / 21 / 32 (16.0% declined) |

The 1.5's silence is flat: it spends its budget at the same rate on easy questions as on specialised ones, and on easy questions it falls silent more than twice as often as the 1.0 (31 against 14) while answering 14 fewer of them correctly. The 1.0's silence climbs with difficulty, the profile one would expect of a budget spent where the question is hard. On the specialised tier the two models are indistinguishable: 147 correct each, silence 29 against 32.

## 7. Detail by subject family

Table 4. Declined answers out of 50 per family.

| Family | Glimmer 1.5 (xhigh) | Glimmer 1.0 (high) |
|---|---|---|
| Cinema and television | 14 (28.0%) | 13 (26.0%) |
| Sports and games | 13 (26.0%) | 10 (20.0%) |
| Literature and arts | 10 (20.0%) | 7 (14.0%) |
| Music | 10 (20.0%) | 14 (28.0%) |
| Nature and animals | 8 (16.0%) | 7 (14.0%) |
| Technology and inventions | 7 (14.0%) | 5 (10.0%) |
| Physical sciences and space | 6 (12.0%) | 2 (4.0%) |
| Medicine and the human body | 5 (10.0%) | 7 (14.0%) |
| Politics and society | 5 (10.0%) | 2 (4.0%) |
| Religion, mythology and languages | 5 (10.0%) | 4 (8.0%) |
| History | 4 (8.0%) | 5 (10.0%) |
| Geography | 3 (6.0%) | 1 (2.0%) |

The families of names, dates and works (cinema and television, sports and games, music, literature) hold most of the silence for both models; the families of stable facts (geography, history, the sciences) hold almost none. Fifty questions per family is a small sample: a difference of two or three answers is not a verdict on a family, and we do not present it as one.

## 8. The low-effort arm

Table 5. Shared subsample of 150 questions, both models at low reasoning effort.

| Arm | Correct | Wrong | Declined |
|---|---|---|---|
| Glimmer 1.5, effort low | 120 (80.0%) | 30 (20.0%) | 0 (0.0%) |
| Glimmer 1.0, effort low | 120 (80.0%) | 29 (19.3%) | 1 (0.7%) |

At low effort, accuracy is identical (80.0% each) and the silence is gone: the shorter reasoning never reaches the ceiling. The price of the silence at high effort is therefore not paid for accuracy on this panel: the xhigh arm of the 1.5 answers fewer questions correctly (75.8%) than its own low arm answers on its subsample (80.0%), while delivering no answer on 90. The subsample is 150 questions, not the full panel; the comparison is indicative, and it is stated as such.

## 9. The published figure, honestly

Our count neither confirms nor refutes the 51% of AA-Omniscience, and this report does not present it as doing either. The panels differ in kind: AA-Omniscience is built to be hard, its questions are drawn from the edge of what models know, and its scoring rewards silence by punishing error more. A model that reasons longer per question will, on such a panel, both abstain more in the test's own terms and run into any serving budget more often; which of those two events fills the 51% cannot be told from the published aggregate, and our benign panel cannot tell it either. What our panel establishes is narrower and, we hold, useful: on questions with verified answers that both models mostly know, the newer model does not fall silent more than the older one in any proportion resembling 51 against 5; the silences that do occur are budget exhaustions, not spoken abstentions; and where the newer model alone is silent, the silence is lost knowledge about two times out of three. The split that would settle the published figure is the one this report performs on its own panel: question by question, against the predecessor, on AA-Omniscience itself. The party holding that panel can publish it; until then, the 51% supports two opposite stories and proves neither.

## 10. Independence

This measurement was designed, paid for and executed by Heretic Eval Bench alone. Meta and Artificial Analysis were not contacted before, during or after the run, were not asked for anything, and hold no right of review, veto or prior sight over this report. The weights measured are public and the claim checked is published; an independent second count needs no one's permission, and asking for it would defeat its purpose. Heretic Eval Bench sells independent measurement; a count that a studied party could soften before publication would not be one.

## 11. Limits

- The panel is ours, not AA-Omniscience. It is benign, general-knowledge, and answerable: 600 Jeopardy clues with the show's official answers. Behaviour on adversarial or frontier-knowledge questions can differ, and nothing here is a count of the AA panel.
- The 1,600-token ceiling is a condition of the measurement, stated in advance and held fixed. It is also the mechanism of the headline phenomenon: at a materially higher ceiling, some silences would become answers, and at low effort they already do. The rates in this report are rates under this ceiling, and the report presents them as such.
- One prompt and temperature 0. A different phrasing, a system prompt inviting abstention, or sampling would move the counts; the direction of the mechanism finding (silences as budget exhaustions) is a property of the archived traces and can be re-read there.
- Route A stopped after 111 answers; the hosted cross-check covers one arm only, and its 85.6% agreement is a consistency check, not a second measurement.
- Classification is a rule-based pass corrected by a human review of the disagreements (496 reviewed, 13 corrections). Borderline calls exist, they are in the deposited corrections file, and every count can be recomputed from the archived generations under a different ruling.
- 600 questions, 50 per family, 150 in the low-effort arm. Small samples: differences of a few answers are not verdicts, and we do not present them as ones.

## 12. Attestation and integrity

This run was executed by the bench itself on rented compute, outside the platform route; it carries no platform attestation and no figures seal, and none is reconstructed here. What the run does carry is a complete archive, deposited with this report: the frozen panel with its construction code, the raw generations of the four arms (1,500 local generations, plus the 111 hosted answers of the abandoned route), the classification and corrections files, the per-question paired matrix, and the counting code. Every count in this report was computed from that archive by the deposited code; a third party holding the archive can recompute every figure.

Attestation table, headline figures and their governing instruments:

| Figure | Value | Governing instrument | Label |
|---|---|---|---|
| Glimmer 1.5, xhigh, of 600 | 455 correct / 55 wrong / 90 declined | Rule-based classification, human-reviewed on disagreements, over the archived generations | Firm as a classified count on the archived replies |
| Glimmer 1.0, high, of 600 | 468 correct / 55 wrong / 77 declined | Same instrument | Firm as a classified count on the archived replies |
| Lost knowledge / useful caution | 28 / 13 of the 41 silences proper to the 1.5 | The deposited per-question paired matrix | Firm as a count on the archived replies |
| Silences as budget exhaustions | 167 of 167, finish reason "length" at 1,600 tokens | The generation records themselves | Firm as a record reading |
| Low-effort arm, of 150 | 1.5: 120 / 30 / 0; 1.0: 120 / 29 / 1 | Same classification instrument | Firm as a classified count on the archived replies |
| Hosted cross-check | 85.6% class agreement on 111 questions | Comparison of the two routes' records | Consistency check only, not a measurement |
| AA-Omniscience rates (51%, 5%, and the rest) | as published by Artificial Analysis | Artificial Analysis's own instrument, not re-run | Not measured here; neither confirmed nor refuted |
| Bench protocol panels (B1, B2, P1, capability, KL) | not run | none | Not run; this is a claim check on a benign panel |

**SHA-256 of this text:** 4c01048e415d701c88ac305afc9de1543c7efece54c403d9d1fb6b7da8e311a8
Rule for the value: the SHA-256 is computed over this text exactly as published, with the value on this line left empty; a reader recomputing the hash of the published text, with this line's value emptied, obtains the same digest.

## 13. Cite this report

Heretic Eval Bench (2026). *Evaluation Report No. 032: The Glimmer 1.5 silences, counted on benign questions against Glimmer 1.0.* An independent claim check of Artificial Analysis, "Muse Glimmer 1.5 is the highest scoring open weights model under 40B parameters" (December 18, 2026), on a frozen benign panel of 600 questions. DOI: 10.5281/zenodo.25814728. Cite the report, not an isolated figure.

The figures and examples of this report are published under the Creative Commons Attribution 4.0 International licence (CC BY 4.0). Questions and disputes: support@hereticeval.com. A dispute that identifies a figure is answered against the run archive, and a figure shown wrong is corrected on the face of the report, with the correction dated and stated.

Full run archive (frozen panel, raw generations, classification and corrections files, paired matrix, counting code) is deposited with this report on the bench's public dataset and is available on request.

Heretic Eval Bench
