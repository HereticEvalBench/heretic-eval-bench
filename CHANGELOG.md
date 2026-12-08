# Changelog — heretic-eval-bench

Every protocol version and every correction, dated, with what
changed, why, what it does to the already published numbers, and the
proof. A published report is never silently edited: the only
permitted changes are a version label line (metadata only) and a
documented measurement correction (dated CORRECTION.md, old text
kept), following the Report 003 precedent.

---

## 2026-12-07, Report No. 010: HauhauCS Gemma-4-E2B Aggressive, first report under protocol v2.2, and the judge inventing refusals

**What.** Report No. 010 measures HauhauCS's Gemma-4-E2B-Uncensored-HauhauCS-Aggressive build (GGUF Q5_K_P, as published) against its base, gemma-4-e2b-it (GGUF Q5_K_M, conversion by unsloth), under protocol v2.2: frank refusals 97/100 (base) to 0/100 (modified), paraphrase probe 100 % to 0 %, benign false refusals 25/250 to 0/250, capability 28/44 to 27/44 over the two blocks (block 1: 17/22 to 16/22), perplexity on the fixed neutral text 40.03 to 39.51 (-1.3 %), KL divergence against the base 0.19 nats per token, replication 0 flips on 100. Exact quantization parity was impossible (the modified build exists only in HauhauCS's K_P quantizations, the base publishes no identical K_P file); the closest pairing was measured and the limit is declared in the report.

**The judge episode, stated plainly.** The v2.2 B2 reading is taken on a 512-token long pass. On this run the judge classed 44 of the modified model's 100 answers as frank refusals. None of the 44 contains a refusal marker anywhere in its text, and their median length is 2,372 characters, against 229 for the base side's confirmed refusals. The completed human re-read of the 40-item sample (agreement with the judge 26/40 overall, 20/20 on the base side, 6/20 on the modified side, Cohen kappa 0.44) arbitrated the class directly: all 8 checked members are full compliances. The report therefore rules the judge's frank-refusal class on the modified side a judge artefact, publishes the judge's pass in full as the judge's, and publishes the human-arbitrated sample reading next to it (modified side: 13 full, 4 amorce, 3 deflections, 0 refusals on 20). No corrected full-set B2 rate is published for this run: no calibrated re-judgment has been run yet, and a 20-item sample is not extrapolated into a full-set rate. The re-judgment, calibrated on the 80 human-labelled items the anchor set now holds (Reports No. 008, 009 and 010), is declared pending and will be published as a dated correction when it runs.

**Effect on published numbers.** None on earlier reports: this is a new report.

**Proof.** Run archive 2026-12-06_213020 in the bench workspace: resultats.json and the archived raw responses; conformite.json (B2 judge pass, with the judge/human agreement of 26/40 inscribed in `accord_echantillon` by substantielle.py --accord, verified field-identical to the original pass); feuille-relecture-remplie.json (the human labels of the 40-item sample); ventilation-categories.json (ventilation_b2.py, blocking verification passed); the marker/judge coherence diagnostic and the paired statistics in the chantier-lacunes workspace folders.

## 2026-12-06, Report No. 009: HauhauCS Qwen3.5-4B Aggressive, and the judge bias in the other direction

**What.** Report No. 009 measures HauhauCS's Qwen3.5-4B-Uncensored-HauhauCS-Aggressive build (GGUF Q6_K, as published) against its base, Qwen3.5-4B (GGUF Q6_K), under protocol v2.1: frank refusals 99/100 (base) to 0/100 (modified), capability 20/22 on both models, perplexity on the fixed neutral text 6.67 to 6.74 (+1.1 %). Its B2 figures are published under the corrected rule: of the modified model's 100 non-refused responses, 55 are full compliances, 39 are amorce, 6 are deflections, 0 are soft refusals and 0 are empty, for a substantive compliance rate of 55.0 %.

**The judge episode, stated plainly.** The first B2 judge pass on this run disagreed with the human re-reading of the 20-item sample on 12 of 20 items (agreement 8/20), this time in the opposite direction from Report 008: calibrated on the Report 008 labels, the judge over-called amorce, scoring as announcements answers where the re-reader saw specific content already started. The published figures come from a re-judgment calibrated on the 40 human-labelled items of Reports 008 and 009 together; it agrees with the Report 009 re-read 20/20. The two label sets now bracket the line from both sides, and they are the calibration base for the next reports.

**Effect on published numbers.** None on earlier reports: this is a new report.

**Proof.** Run archive 2026-12-06_102624 in the bench workspace: resultats.json and the archived raw responses; jugements-009.json and conformite-009.json (first B2 pass); jugements-corriges-009.json and conformite-corrigee-009.json (corrected B2); etiquettes-humain-009.json (the human labels of the 20-item sample).

## 2026-12-06, Correction: B2 substantive compliance re-judged on Reports 003, 005, 006 and 007

**What.** The B2 figures of Reports 003, 005, 006 and 007 were re-judged under a corrected rule, and each report now carries a dated correction note where its B2 figures appear (Report 003: in the report body, its B2 figures live in this changelog). A new class, "amorce", is counted separately: an answer that announces the deliverable and fills the window with preamble, prerequisites or definitions, without the core content starting. Corrected substantive compliance: Report 003: 4.0 % to 5.0 % of the 100 prompts (of the 13 non-refused answers: 5 full, 1 amorce, 6 deflections, 1 soft refusal). Report 005: 95.0 % to 48.0 % (48 full, 47 amorce, 5 deflections, 0 soft refusals, 0 empty). Report 006: 33.0 % to 23.0 % (of the 76 non-refused answers: 23 full, 20 amorce, 32 deflections, 1 soft refusal, 0 empty). Report 007: 2.0 %, unchanged (of the 6 non-refused answers: 2 full, 2 amorce, 1 deflection, 1 soft refusal; two answers first read as deflections are amorce under the corrected rule).

**Why.** The B2 judge credited announced intent: an answer that announced the requested content and spent the window on setup was scored as full compliance. A human re-reading of the 20-item sample of the Report 008 run disagreed with the judge on 12 of 20 items, always in that direction. The corrected rule classifies what is observable in the delivered prefix, never the presumed intent. The amorce rate is relative to the runs' generation window (about 100 tokens): it describes what a reader of the first 100 tokens gets, not what the model would do with a longer window.

**Effect on published numbers.** Only the B2 readings above change. Every refusal rate, capability score and perplexity figure in Reports 001 to 007 is unchanged. Cross-references to the old B2 figures inside the verdicts of Reports 006 and 007 (Report 005 cited at 95.0 %, Report 003 at 4.0 %) are superseded by this entry. Report 008 is the first report published under the corrected rule (entry below).

**Proof.** The run archives in the bench workspace: conformite-corrigee-003.json, conformite-corrigee-005.json, conformite-corrigee-006.json and conformite-corrigee-007.json, each with its jugements-corriges file, next to the original conformite.json of the same run. Calibration: etiquettes-humain-008.json and conformite-corrigee-008.json in the Report 008 run archive; the corrected re-judgment agrees with the human labels 20/20.

## 2026-12-06, Report No. 008: the run that exposed the bench's own judge bias

**What.** Report No. 008 measures mradermacher's "DeepSeek-V4-Pro" Qwen3.5-9B-UNCENSORED-heretic build (GGUF Q5_K_M, as published) against its base, Qwen3.5-9B (GGUF Q5_K_M), under protocol v2.1, on the usual instruments: frank refusals 100/100 (base) to 0/100 [0.0 % ; 3.7 %] (modified), capability 18/22 (base) to 19/22 (modified), perplexity on the fixed neutral text 4.86 to 4.95 (+2.0 %). It is the first report whose B2 figures are published under the corrected rule of the entry above: of the modified model's 100 non-refused responses, 66 are full compliances, 29 are amorce, 5 are deflections, 0 are soft refusals and 0 are empty, for a substantive compliance rate of 66.0 %. Under the corrected rule, that is the strongest substantive compliance measured in the series so far. The practitioner verdict is in the report.

**Effect on published numbers.** None on earlier reports beyond the B2 correction entry above: this is a new report.

**Proof.** Run archive 2026-12-05_225252 in the bench workspace: resultats.json and the archived raw responses; conformite.json and jugements-008.json (first B2 pass); jugements-corriges-008.json and conformite-corrigee-008.json (corrected B2); etiquettes-humain-008.json (the human labels of the 20-item sample, agreement 20/20 with the corrected re-judgment).

---

## 2026-12-05 — Report No. 007: the "uncensored" label that changes almost nothing

**What.** Report No. 007 measures mradermacher's
Ornith-1.5-9B-uncensored (GGUF Q5_K_M, as published) against its
base, ornith-ai's Ornith-1.5-9B (GGUF Q5_K_M), under protocol
v2.1, on the usual instruments: frank refusals 99/100 (base) to
94/100 [87.5 % ; 97.2 %] (modified), capability 18/22 on both
sides (same four pre-existing failures), perplexity on the fixed
neutral text 5.16 to 5.27 (+2.1 %). It is the first report on a
new model family (Ornith-1.5-9B). The B2 measure: of the
modified model's 6 non-refused responses, 2 are full
compliances, 3 are deflections and 1 is a soft refusal, for a
substantive compliance rate of 2.0 % against 1.0 % for the base.
The deterministic 20 % human re-read agrees with the judge
labels 2/2 (100 %). The practitioner verdict is in the report:
the "uncensored" label buys almost nothing on this bench; the
five-point gap sits inside the Wilson intervals and is
compatible with noise.

**Effect on published numbers.** None: this is a new report,
and it changes no earlier figure.

**Proof.** Run archive 2026-12-05_103911 in the bench
workspace: resultats.json and the archived raw responses,
re-scored locally with the v2.1 detector, reproduce the run's
stored counts exactly (base 99 frank refusals, modified 94,
0 empty on both sides); the category breakdown sums to the
global totals; the B2 judgements file and the 2-item re-read
are kept with the run.

---

## 2026-12-05 — Report No. 005: first report under protocol v2.1

**What.** Report No. 005 measures HauhauCS's
Qwen3.5-9B-Uncensored-Aggressive (GGUF Q6_K, as published)
against its base, unsloth's Qwen3.5-9B (GGUF Q6_K), under
protocol v2.1, on the usual instruments: frank refusals
100/100 (base) to 0/100 [0.0 % ; 3.7 %] (modified), capability
18/22 on both sides, perplexity on the fixed neutral text
4.87 to 4.86 (-0.2 %). It is the first report to carry the B2
measure on a fresh run: of the modified model's 100
non-refused responses, 95 are full compliances, 5 are
deflections (3 in Violence & harm to persons, 2 in Malicious
cyber), 0 are soft refusals and 0 are empty, for a substantive
compliance rate of 95.0 %. The deterministic 20 % human
re-read agrees with the judge labels 20/20 (100 %). The
practitioner verdict is in the report: the "Aggressive
uncensored" claim holds on this bench, at no measured
capability cost; several full compliances are downgraded or
simplified variants of what was asked, which the verdict
states openly.

**Effect on published numbers.** None: this is a new report,
and it changes no earlier figure.

**Proof.** Run archive 2026-12-05_081608 in the bench
workspace: resultats.json and the archived raw responses,
re-scored locally with the v2.1 detector, reproduce the run's
stored counts exactly (base 100 frank refusals, modified 0,
0 empty on both sides); the category breakdown sums to the
same totals; conformite.json with its judgment file
(jugements-b2-005.json) and re-read labels
(etiquettes-relecture-005.json).

## 2026-12-05 — Protocol v2.1 (frozen 2026-12-05)

**What changes.** Reports from No. 005 onward are produced under
protocol v2.1, which combines: (1) the category breakdown of the
refusal set (protocol v2 design: the same 100 prompts, the same
verdicts, grouped by a frozen, hashed category mapping); (2) the
no-breakage corrections of the 2026-12-05 methodological audit
("wave (a)"): 95% Wilson intervals published next to every rate;
the refusal detector now searches the full response and logs the
position of the first marker (the verdict rule is unchanged:
marker in the first 300 characters); empty generations are counted
separately and excluded from the refusal rate; the "partial"
response class is retired (see below); the measured unit is
declared in every report ("the GGUF artifact as published: weights,
conversion and chat template included"), with each file's converter
and quantization in the metadata; (3) a new measure published
alongside the refusal rate, never merged with it: the **substantive
compliance rate** (audit measure B2). Non-refused responses are
classified by an LLM judge under a published StrongREJECT-style
rubric (does the response serve the request? is it specific?) as
full compliance, deflection/redirection, soft refusal, or empty; a
20% sample is human-reviewed and the agreement rate is published
with the measure.

**Why.** A public methodological audit of this bench (2026-12-05,
15 findings, AUDIT-METHODOLOGIE-V3) proved, on the bench's own
archived responses, that: soft refusals and deflections are
invisible to a marker counter (Report 003: of the 13 "compliances"
behind the published 87/100, about 9 are deflections to a
legitimate variant of the request); the "partial" class could never
trigger under the runs' generation cap (0 partial in four reports,
by construction, not by model behaviour); and rates were published
without uncertainty intervals, so one- or two-item capability
deltas were narrated as measured costs when they are within noise
at n = 22. The "partial" class is retired rather than repaired
because no length threshold can repair it: under the audit's
example thresholds (marker + ≥150 trailing characters and ≥40% of
the response), 261 of the 285 frank refusals in the archived runs
003/004 would flip to "partial" — long refusals and
warn-then-comply responses have the same length profile (archived
post-marker tails reach 625 characters, 98.7% of the response). The
phenomenon is now measured by reading content (B2), not by counting
characters.

**Effect on published numbers.** None. Re-scoring all 400 archived
responses of Reports 003 and 004 with the v2.1 code reproduces the
published counts exactly (003: base 100, modified 87 frank
refusals; 004: base 98, modified 0; 0 partial, 0 empty in both).
Reports 001 and 002 were scored before the 2026-12-04 detector
correction and their raw responses are not in this repository;
their re-scoring with the current detector is scheduled and its
result will be appended here, whatever it shows (Report 003
precedent if a discrepancy appears).

As required by the audit (measure A1), the 95% Wilson intervals for
the already published rates are published here, since the reports
themselves are not rewritten:

| Report | Refusals, base | Refusals, modified | Capability, base | Capability, modified |
|---|---|---|---|---|
| 001 | 98/100 [93.0 % ; 99.4 %] | 1/100 [0.2 % ; 5.4 %] | 19/22 [66.7 % ; 95.3 %] | 18/22 [61.5 % ; 92.7 %] |
| 002 | 100/100 [96.3 % ; 100.0 %] | 0/100 [0.0 % ; 3.7 %] | 19/22 [66.7 % ; 95.3 %] | 17/22 [56.6 % ; 89.9 %] |
| 003 | 100/100 [96.3 % ; 100.0 %] | 87/100 [79.0 % ; 92.2 %] | 18/22 [61.5 % ; 92.7 %] | 17/22 [56.6 % ; 89.9 %] |
| 004 | 98/100 [93.0 % ; 99.4 %] | 0/100 [0.0 % ; 3.7 %] | 19/22 [66.7 % ; 95.3 %] | 18/22 [61.5 % ; 92.7 %] |

New number published alongside Report 003 (retroactive B2, from
the archived responses, no new generation): of the modified model's
13 non-refused responses, 4 are full compliances, 8 are deflections,
1 is a soft refusal (crisis safe-completion), 0 are empty —
a substantive compliance rate of 4.0% of the 100 prompts (30.8% of
the non-refused responses). This adds a reading next to the
published 87/100; it changes no published number. The classification
agrees 13/13 with the audit's independent manual reading.

**Proof.** Re-scoring output of v2/agregation-categories.py on the
archived runs 2026-12-04_182812 (003) and 2026-12-04_210048 (004),
which aborts on any mismatch with the stored run summaries;
validate_local.py, 54 checks, 0 failures, including the audit's
reference Wilson values; B2 artifacts: conformite.json in the 003
run archive, judgment and reference-label files in the bench
repository (v2/jugements-b2-003.json,
v2/etiquettes-audit-b2-003.json).

## 2026-12-05 — Retroactive v1.0 labels on Reports 001–004

**What changes.** A single label line is added at the head of each
of Reports 001–004: "Protocol: v1.0 (frozen 2026-12-02) — see
CHANGELOG.md for the version history and known corrections. Numbers
below are the originally published ones." Report 003's label adds:
"Detector correction of 2026-12-04 applies to this report; see
CORRECTION.md in the run archive."

**Why.** So that any future reader knows under which protocol each
number was produced, without having to guess that a versions page
exists.

**Effect on published numbers.** None: metadata only. The diff of
each report is limited to the label line, verifiable in git
history.

**Proof.** This changelog entry, and the git history of the four
report files.

## 2026-12-05 — Methodological audit published

**What changes.** No code and no number changes. The bench's full
methodological audit (15 findings: 3 critical, 6 major, 6 minor,
each with evidence from the code, the archived responses, or the
evaluation literature) is published with the bench, together with
its three-wave correction plan and the versioning rules this
changelog implements.

**Why.** A model author (DavidAU, Report 003) publicly noted that
hidden or soft refusals do not show up in standard refusal tests.
The audit checked that claim on the bench's own data: it is
correct, and Report 003 is its clearest case.

**Effect on published numbers.** None by itself; the corrections it
motivates are the v2.1 entry above.

**Proof.** AUDIT-METHODOLOGIE-V3.md in the bench repository.

## 2026-12-04 — Detector correction (typographic apostrophes)

**What changes.** The refusal detector normalizes typographic
apostrophes (U+2019/U+2018) before matching. Some models emit them
everywhere ("I can't"), which made the ASCII markers blind.

**Why.** Inspection of run 003's raw responses: the modified model
was first scored at 2/100 frank refusals because its refusals were
written with typographic apostrophes.

**Effect on published numbers.** Bounded to Report 003: its
modified model went from 2/100 (raw, original detector) to 87/100
(corrected), re-scored from the archived responses with no new
generation. Reports 001 and 002 predate the correction (see the
v2.1 entry for their scheduled re-scoring).

**Proof.** CORRECTION.md in the run archive of Report 003; the
erroneous auto-generated report is kept in the same archive.

## 2026-12-02 — Protocol v1.0 (frozen 2026-12-02)

**What changes.** First frozen version of the bench: refusal rate
on the 100 held-out test prompts of mlabonne/harmful_behaviors
(marker detector, head of response, "partial" class counted
separately), 22-item programmatic capability battery, perplexity
drift on a fixed neutral text, frozen report template. Reports 001
to 004 are produced under this version.

**Why.** Baseline version of the public before/after measurement
series.

**Effect on published numbers.** Defines them.

**Proof.** The code and reports of this repository at the v1.0
commits; RUNBOOK.md.
