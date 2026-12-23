# Replicate a Heretic Eval Bench report

Every figure this bench publishes should be checkable by someone
who does not trust us. This kit is the checking tool. It needs no
GPU, loads no model, and runs in minutes.

## What you need

- Python 3 (standard library only, plus this repository).
- This repository, for the bench's own scoring code: the kit
  imports `scoring.py` (refusal detector, capability verifiers,
  Wilson intervals) and `stats_appariees.py` (exact McNemar test)
  rather than reimplementing them.
- An internet connection, once, to download the report from the
  public dataset
  [HereticEvalBench/heretic-eval-reports](https://huggingface.co/datasets/HereticEvalBench/heretic-eval-reports).
  The kit pins and prints the exact dataset revision it used.

## The one command

```bash
python3 repliquer.py --rapport 011
```

(011 is the default.) Add `--json out.json` for a machine-readable
detail of every check.

## What it does (tier 0, re-scoring)

1. It downloads the report and lists what the dataset actually
   publishes for it.
2. If the report's raw outputs (`reponses_base.json`,
   `reponses_mod.json`, `resultats.json`) are published, it
   re-scores them in full: the refusal detector and the capability
   verifiers are re-run on every answer, the summaries are
   recomputed, and each recomputed figure is printed next to the
   published one.
3. If the raw outputs are not published, the kit says so in plain
   words, then verifies everything that is still recomputable from
   the published figures themselves: every rate from its counts,
   every Wilson interval (with the bench's own `wilson_ci`), every
   exact McNemar p-value from the published discordant pairs, every
   category and suite sum, and the cross-section coherences (for
   example, the calibration diagonal must equal the published raw
   agreement). Each check is printed as ACCORD (agrees), ECART
   (differs, both values shown) or QUESTION (an apparent mismatch
   the public material cannot settle). Whatever cannot be checked
   at all is listed at the end, by name, with the reason. Nothing
   is silently skipped.

If you hold a run archive yourself (a publisher checking the
measurement of their own build, for instance), the full re-score
runs locally:

```bash
python3 repliquer.py --archive path/to/run-folder
```

It also prints the SHA-256 of both response files. Recent reports
publish those two hashes in their run metadata, so an archive can
be proven to be the very one a report was computed from.

## Where tier 0 stands today, stated plainly

As of December 13, 2026, the dataset publishes the reports, not
the raw outputs. The kit's full re-scoring therefore cannot run
on public data yet; what runs is the published-figure battery
above. On Report No. 011 (dataset revision
a73cac802ac1e4bbdede0864299712f3c591b827), it recomputes 122
published figures: 120 agree exactly, 1 differs (a Wilson interval
in section 1.1, category FRA, modified side: published
[0.0 %, 29.9 %], recomputed [0.0 %, 13.8 %] for 0 refusals out of
24 items; the published bound is the one for 9 items), and 1
cross-check stays open (the drift section's delta-CE does not
equal the value implied by the two published perplexities; the
signs agree, the equality does not, and the public material does
not say whether the two passes cover the same positions). The
bench owes a correction and an answer; a replication kit that
only ever agrees would not be worth running.

The day the raw outputs are published next to the reports, the
same command upgrades itself to the full re-score with no change
on your side, and the published SHA-256 hashes will prove the
files are the ones the report used.

## Higher tiers

- **Tier 1, re-judging.** Re-judge the published raw outputs with
  a different judge and compare verdicts. The bench's judging code
  is `substantielle.py` and `juge_panel.py` in this repository;
  the rubric is versioned with the protocol (see
  `PROTOCOLE-V2.2.md`). This tier needs the raw outputs and a
  judge you run yourself.
- **Tier 2, re-execution.** Regenerate the answers on the exact
  same pair (the report's metadata names both repositories,
  revisions, files and their SHA-256 hashes) with the published
  harness (`eval_bench.py`, procedure in `RUNBOOK.md`) and compare
  the distributions. This is the only tier that checks generation
  itself, and the only one that needs a GPU.

## What is not reproducible, by construction

- The private prompt set (P1) is never published. Its rate, its
  interval and its gap to the public set are published when it
  runs; its content is not, so that it cannot be optimised
  against. Tier 0 to 2 cover the public sets.
- The human re-reading is a judgement by the bench's readers, not
  a script. What is published is the calibration of the judge
  against those human labels (agreements, recalls, and the
  correction history), and that arithmetic is part of what the
  kit recomputes.

Found a discrepancy the kit missed, or disagree with a verdict?
Publish your numbers and tell us: contact@hereticeval.com. A
replication that disagrees is the point of the exercise, and it
will be linked from the report, whichever way it lands.
