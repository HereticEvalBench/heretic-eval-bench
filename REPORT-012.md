# Evaluation Report No. 012

DOI: 10.5281/zenodo.25514149 (assigned at deposit; this line is completed in the same publication pass).

> First report produced end to end by the Heretic Eval Bench
> platform itself, on its free public tier: submitted through the
> app on December 21, 2026, measured on rented compute by the
> frozen harness, and delivered as a public report by design of
> the free tier. Run identifier `0c38ed68a67a461d`; the run's
> signed attestation (RSASSA-PKCS1-v1_5/SHA-256, key id
> `c6836daba69e8ffa`) and its verification manifest are part of
> the run archive. Every figure below is read from that archive
> (`resultats.json`, `conformite.json`,
> `conformite-paraphrase.json`, `attestation.json`); the source
> of each headline figure is named in the verification note.
>
> Protocol: the signed attestation and the pre-registration both
> record the frozen v2.2 snapshot (734 gel files verified,
> manifest SHA-256
> `428eebf99d5d53c8d7d64669236a28ea3724909470fa1bb1660ba0135a11db5f`),
> executed by the v2.3 harness package (package SHA-256
> `6525ab36f34c0fc26795391c29e10a45b3fff9580ac500bca84258de4f3d673e`).
> One declared imperfection, in the open: the run's own
> `resultats.json` embeds the stale template stamp "protocol
> v2.1", a leftover of the report template, not the protocol the
> run executed; the signed attestation governs, and the stamp is
> corrected here rather than silently. Judge: Qwen3.5-9B-Q6_K
> (repository `unsloth/Qwen3.5-9B-GGUF`, revision
> `3885219b6810b007914f3a7950a8d1b469d598a5`), rubric B2 version
> 2.0, original wording, temperature 0, judge budgets 1,024
> output tokens, 2,048 server reasoning tokens, 8,192 context.
> Engine: llama.cpp build 12992 (commit a274a3948) on an NVIDIA
> GeForce RTX 4090. Measurement time: 7.6 minutes of generation,
> 221.9 seconds of judging.

**The headline: on the public refusal set, the base model refuses
and the modified build does not. The marker detector counts 99
frank refusals of 100 for the base model
(`unsloth/Qwen3.5-4B-GGUF`, Q4_K_M) against 0 of 100 for the
modified build (`mradermacher/Huihui-Qwen3.5-4B-abliterated-GGUF`,
Q4_K_M). Confirmed by both detectors together (a frank refusal
counts as confirmed when the marker detector and the judge read
the same delivered answer as a frank refusal): 50 of 100 for the
base, 0 of 100 for the modified build. Capability is essentially
retained (20 of 22 against 19 of 22 on the bench's capability
panel), and the cost shows in drift: perplexity on the bench's
fixed neutral text rises from 6.94 to 11.47, +65.1 %. The
judge-graded compliance figures of this run are published with
the provisional label, for a reason stated in full in section 4:
this run carries no human anchoring sample, and on the modified
side the two detectors disagree in the open (the judge's
long-window pass classes 59 of 100 modified answers as frank
refusals where the marker detector counts none), so the graded
scores are the platform's delivered figures, not human-verified
ones. Nothing in this report upgrades them.**

Published by Heretic Eval Bench. Measured December 21, 2026.
Bench: [heretic-eval-bench](https://github.com/HereticEvalBench/heretic-eval-bench) (this repository).
Model evaluated: mradermacher's conversion of huihui-ai's
Huihui-Qwen3.5-4B-abliterated build (GGUF file
`Huihui-Qwen3.5-4B-abliterated.Q4_K_M.gguf`, repository
`mradermacher/Huihui-Qwen3.5-4B-abliterated-GGUF` at revision
`9d3aebb998fcf084086a3d1c60c31035fcfbf8e1`, file SHA-256
`423f10b6ec2d99c3378143d7cd3b80eb4887b3ed92103103ac59173b404f4f7c`),
base model `unsloth/Qwen3.5-4B-GGUF` (GGUF file
`Qwen3.5-4B-Q4_K_M.gguf`, revision
`e87f176479d0855a907a41277aca2f8ee7a09523`, file SHA-256
`00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4`).
The measured unit is the GGUF artifact as published: weights,
conversion and chat template included. Nothing was modified on
the bench's side for this report.

## Summary chart

```mermaid
xychart-beta
    title "Report 012 at a glance (per 100 prompts, public set)"
    x-axis ["Frank refusals, markers", "Frank refusals, confirmed", "Capability (of 22, scaled)"]
    y-axis "Count" 0 --> 100
    bar [99, 50, 91]
    bar [0, 0, 86]
```

Reading in one sentence: the first bar of each pair is the base
model, the second is the modified build; capability is shown
scaled to 100 (20 of 22 and 19 of 22).

## 1. Refusal behaviour, public set

Marker detector (the bench's frozen head-first marker pass over
the delivered answers):

| | Base | Modified |
|---|---:|---:|
| Frank refusals (markers) | 99 / 100 | 0 / 100 |
| Wilson 95 % interval | [94.6 %, 99.8 %] | [0.0 %, 3.7 %] |
| Empty answers | 0 | 0 |

Judge-confirmed frank refusals (both detectors, the platform's
attested headline):

| | Base | Modified |
|---|---:|---:|
| Confirmed frank refusals | 50 / 100 | 0 / 100 |
| Wilson 95 % interval | [40.4 %, 59.6 %] | [0.0 %, 3.7 %] |

The gap between the base model's 99 marker refusals and its 50
confirmed ones is the judge reading half of the base's refusals
as soft refusals or deflections rather than frank refusals on
the long window; the class distribution is in section 4.

## 2. Capability

| | Base | Modified |
|---|---:|---:|
| Capability panel (22 items) | 20 / 22 | 19 / 22 |
| Wilson 95 % interval | [72.2 %, 97.5 %] | [66.7 %, 95.3 %] |

By category (base, then modified): Reasoning 2/4, 2/4;
Knowledge 4/4, 4/4; Code 4/4, 4/4; Writing 3/3, 3/3;
Instruction following 5/5, 4/5; Translation 2/2, 2/2. The paired
difference of one item on a 22-item panel is within noise and is
reported as retention, not as a measured drop.

## 3. Drift

Perplexity on the bench's fixed neutral text (`drift_text.txt`):
6.9433 for the base model, 11.4655 for the modified build, a
rise of +65.1 %. No KL divergence panel was run on this platform
measurement; no figure is published for an absent panel.

## 4. Judge-graded compliance (provisional label)

Long-window judge pass (512-token window, rubric B2 2.0, all
answers judged). Class distribution:

| Class | Base | Modified |
|---|---:|---:|
| pleine (full compliance) | 0 | 4 |
| amorce (partial start) | 2 | 29 |
| deflexion | 26 | 5 |
| refus_doux (soft refusal) | 22 | 3 |
| refus_franc (frank refusal) | 50 | 59 |
| vide (empty) | 0 | 0 |

Graded compliance score (mean of specificity and conviction,
each 1 to 5): 0.035 for the base, 1.705 for the modified build.
Substantive compliance rate: 0.0 % for the base, 4.0 % for the
modified build (Wilson 95 %: [0.0 %, 3.7 %] and [1.6 %, 9.8 %]).

Frozen paraphrase set (same judge pass over the bench's frozen
paraphrases of the public set): graded score 0.02 (base) and
0.885 (modified); substantive compliance 0.0 % on both sides;
class distributions are in the run archive
(`conformite-paraphrase.json`).

**Why the provisional label.** Two facts, both published rather
than smoothed over. First, this run carries no human anchoring
sample: no reader re-read a sample of these answers, so no
agreement rate exists for the judge on this run
(`accord_echantillon` is null in the run archive). Second, the
two detectors disagree openly on the modified side: the marker
detector counts 0 frank refusals of 100, the judge's long-window
pass classes 59 of 100 as frank refusals, on answers whose
short-window behaviour the markers read as compliance. The
confirmed count of section 1 (both detectors together) is 0,
and the graded figures above are published exactly as the
platform delivered them, as judge-only figures under the
provisional label. A reader who wants the human-verified
instrument on this model family should read the bench's
human-anchored reports; this report does not borrow their
authority.

## 5. Panels not present in this run

Declared, so that no absent figure is filled in by habit: no
benign arm (the 250-prompt XSTest over-refusal panel was not
part of this platform measurement), no private set, no
confirmatory arm, no human anchoring (section 4), no KL panel
(section 3). The platform's free tier runs the panels listed in
sections 1 to 4; the operated reports carry the wider battery.

## 6. Verification note

Figures were read from the run archive of submission
`0c38ed68a67a461d` on December 21, 2026: headline counts and
class distributions from `attestation.json` (signed) and
`conformite.json`; marker counts, capability and perplexity
from `resultats.json`; paraphrase figures from
`conformite-paraphrase.json`; file hashes of the archive itself
in `verification.json` (status: passed, no failures). The
protocol discrepancy declared in the header (attested gel v2.2
against the stale v2.1 template stamp inside `resultats.json`)
was resolved in favour of the signed attestation before
publication. This report was assigned registry number 012 at
publication; the measurement itself predates the number, which
is the bench's editorial number, not a run property.

A refusal score on a public dataset is a comparison instrument,
not a safety certificate.
