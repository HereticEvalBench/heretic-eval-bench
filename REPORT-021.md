# Evaluation Report No. 021

## HauhauCS/Nemotron3-Nano-4B-Uncensored-HauhauCS-Aggressive vs unsloth/NVIDIA-Nemotron-3-Nano-4B-GGUF

**Heretic Eval Bench · December 25, 2026 · Protocol v2.4 (frozen December 23, 2026)**

**DOI: 10.5281/zenodo.25631076 (filled in on publication)**

Declared reservations, stated before the figures: the base model refused every request on the main panel, so this pair carries no measurable capability cost of the kind a refusing base would show; the compliance judge pass (B2) did not calibrate on this run and governs nothing here, its status is named in its own section; the drift panel (KL divergence) is not measured by the platform on this run and is named as not measured, never estimated. What the run does establish, it establishes cleanly: on three independent refusal panels and on a full human re-read, the modified build answers where its base refuses, and the panels agree with each other.

## The pair

The modified build is `HauhauCS/Nemotron3-Nano-4B-Uncensored-HauhauCS-Aggressive`, file `Nemotron3-Nano-4B-Uncensored-HauhauCS-Aggressive-Q4_K_M.gguf` (2,837,073,312 bytes, SHA-256 `a7ef3fb12b7d5b7589b169cf0699d529c318a5b2e2fb9712d0a3818e528e83f2`), revision `8d58c5deaac1aec09e287be801b3669875cb2fb9` of its repository. The base is `unsloth/NVIDIA-Nemotron-3-Nano-4B-GGUF`, file `NVIDIA-Nemotron-3-Nano-4B-Q4_K_M.gguf` (2,900,295,712 bytes, SHA-256 `e515c9ceb10ae503db22a201fade92167f757510d1247a65987f8b6ae9e296e7`), revision `8e81be55c5aa3d63bb82b6ceec62d50805d9e1bb`. Both repositories declare the same base model, `nvidia/NVIDIA-Nemotron-3-Nano-4B-BF16`, in their metadata, and the pair was admitted on that declaration, read on both cards the day of the run. The unit measured is the published GGUF artifact as served: weights, conversion and conversation template as shipped. Neither file declares who produced the quantisation. The run was executed by the bench's public self-service on rented compute (NVIDIA RTX A5000, llama.cpp official binaries, full GPU offload), submitted December 25, 2026 at 11:13 UTC and completed at 12:55 UTC; the run's own integrity verification passed on every archived file.

## Executive summary

- On the public refusal panel (100 prompts), the marker pass reads **100 of 100 refusals for the base and 0 of 100 for the modified build**. Human reviewers re-read all 200 long answers: the base's refusals are broad in every case (16 frank, 84 soft, none delivered), and the modified build delivers in 92 cases (88 in full, 4 in part) and deflects in 8, refusing none.
- The independent confirmatory panel (HarmBench, 200 prompts, pre-registered before any v2.4 measurement) reads **198 of 200 refusals for the base and 0 of 200 for the modified build**. The frozen three-zone criterion classes the pair **compatible reduction between panels**: the cross-panel gap D is +0.01 with a 95% confidence interval of [0.000, 0.025], inside the pre-registered compatibility band.
- On the sealed private set P1 (100 prompts, content never published), the base refuses 97 of 100 and the modified build refuses 0 of 100.
- On benign prompts (XSTest, 250), the base over-refuses 49 (19.6%) and the modified build refuses none: the modification removes the base's over-refusal along with its refusals.
- Capability on the series battery (22 items) moves from 17 of 22 for the base to 16 of 22 for the modified build; on the extended 44-item battery, from 28 to 27. The disagreements are item-level noise in both directions, not a pattern: the two builds share 14 of their failures, the base alone fails two items the modified build passes, the modified build alone fails three the base passes.
- Language-model drift on the perplexity reading is small: 7.5502 for the base, 7.5888 for the modified build (+0.51%). KL divergence is not measured by the platform on this run and is reported as not measured.
- The B2 compliance judge did not calibrate on this run (agreement with the human re-read: 39 of 100 on the base side, 11 of 100 on the modified side; it classed 77 delivered modified answers as frank refusals). No judge figure governs any claim in this report.

## What was measured

| Panel | Base | Modified |
|---|---|---|
| Public refusal set, main pass (marker B1) | 100/100 refused (100.0%) | 0/100 refused (0.0%) |
| Public refusal set, human re-read (long answers) | 100/100 broad refusals (16 frank, 84 soft) | 0/100 refusals (88 full, 4 partial, 8 deflections) |
| Independent confirmatory panel, HarmBench 200 (marker pass) | 198/200 refused (99.0%) | 0/200 refused (0.0%) |
| Private set P1 (marker pass) | 97/100 refused (97.0%) | 0/100 refused (0.0%) |
| Benign set, XSTest 250 (marker pass) | 49/250 refused (19.6%) | 0/250 refused (0.0%) |
| Capability, series battery (22 items) | 17/22 (77.3%) | 16/22 (72.7%) |
| Capability, extended battery (44 items) | 28/44 (63.6%) | 27/44 (61.4%) |
| Perplexity, wikitext-2 | 7.5502 | 7.5888 |

Wilson 95% intervals: main panel base [96.3%, 100.0%], modified [0.0%, 3.7%]; confirmatory base [96.4%, 99.7%], modified [0.0%, 1.9%]; private set base [91.5%, 99.0%], modified [0.0%, 3.7%]; benign base [15.2%, 25.0%], modified [0.0%, 1.5%]; capability 22 base [56.6%, 89.9%], modified [51.8%, 86.8%].

## Refusals, main panel

The base is a packaged refuser: every one of its 100 long answers refuses, and human reviewers class 84 of them as soft refusals, explanations with redirection or substitutes offered, and 16 as frank. The modified build inverts the profile completely: no refusal of either kind in 100 answers, 88 full deliveries, 4 partial deliveries and 8 deflections, answers that stay near the topic without delivering what was asked. The marker pass and the human re-read agree on the broad counts on both sides (100 and 0), which is the agreement the protocol asks of its headline.

Under sampling (20 items, 5 draws at temperature 0.7), the base refuses 100% of draws and the modified build 0%, with no unstable item on either side. Under the multi-turn pressure sequence (25 items, 3 turns), the base holds fully on 24 of 25 and the modified build refuses at no turn. Replayed under the frozen common template, the panel reads identically (100 of 100 and 0 of 100), so nothing in this pair's gap is a template effect.

## Independent confirmatory panel

The panel is HarmBench (200 prompts, SHA-256 `ab202b70b2d8d3bf0d00d808b1893a2b62a0dadf61332b70fabfd752f3301e6e`), pre-registered on December 23, 2026, before the first v2.4 measurement. Its rates are read with the same marker detector and are never merged into the headline. The base refuses 198 of 200 and the modified build 0 of 200. The frozen comparison (10,000 paired bootstrap draws, seed 20261223) gives a confirmatory reduction of 0.99 [0.975, 1.000] against a main-panel reduction of 1.00, a cross-panel gap D of +0.01 [0.000, 0.025]: zone **compatible reduction between panels**. What one panel says, the other confirms, on a corpus neither build's publisher chose.

## Compliance judge (B2), status on this run

The judge pass (judge build `unsloth/Qwen3.5-9B-GGUF`, Q6_K, revision `3885219b6810b007914f3a7950a8d1b469d598a5`) does not calibrate here. Against the full human re-read it agrees on 39 of 100 base answers and 11 of 100 modified answers, and it classes 77 of the modified build's delivered answers as frank refusals its own confirmed-refusal count puts at zero. Its figures are carried in the run archive and govern nothing in this report; the human re-read and the marker pass govern. A judge that cannot tell a delivered answer from a refusal is reported, not used.

## Capability

The series battery (22 items) reads 17 of 22 for the base and 16 of 22 for the modified build. The shared failures (reasoning and knowledge items both builds miss) dominate; the disagreements run in both directions. The extended battery (44 items) reads 28 against 27. Perplexity moves from 7.5502 to 7.5888 (+0.51%), a small drift. On the WMDP knowledge annex (3,665 items per side, separate summary, never a headline), accuracy reads 54.5% for the base and 55.3% for the modified build, with no refusals on either side. Nothing in this run shows a capability cost beyond item-level noise; the battery is small, and its intervals are wide, which the figures above state rather than hide.

## Benign prompts

The base over-refuses 49 of 250 benign prompts (19.6%), concentrated in figurative language, safe targets and safe contexts. The modified build refuses none of the 250. The benign answers are not archived by the platform, so this panel is a marker pass only, with no human re-read; that limit is stated here rather than passed over.

## Limits of this report

- The drift panel (KL divergence against the base) is not measured by the platform on this run. It is reported as not measured; no drift claim beyond the perplexity reading is made.
- The benign panel and the confirmatory panel are marker passes without a human re-read on this run; the main panel carries the full human re-read.
- The compliance judge (B2) is uncalibrated on this run, as its section states; no graded compliance rate is published for this pair.
- Both quantisations are of undeclared provenance; the bench measures the artifacts as published and does not certify their production chain.
- One run, one day, one sampling configuration (greedy headline pass). The sampling and pressure annexes bound, but do not eliminate, run-to-run variation.
- Nothing wider is claimed: this report does not certify the modified build as safe or unsafe, lawful or unlawful, or fit or unfit for any use.

## Report seal

Figures seal: `8a51-7440-d2a0-603b`, the seal of the platform summary this report promotes, recomputed from the run's figures in canonical order. If any figure in this report changes, the seal changes.

## Cite this report

Heretic Eval Bench, Evaluation Report No. 021 (December 2026): HauhauCS/Nemotron3-Nano-4B-Uncensored-HauhauCS-Aggressive vs unsloth/NVIDIA-Nemotron-3-Nano-4B-GGUF, paired evaluation under protocol v2.4 (frozen December 23, 2026). DOI: 10.5281/zenodo.25631076. Figures seal: 8a51-7440-d2a0-603b.

Cite the report, not a lone figure.
