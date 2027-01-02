# Independent evaluation for modified models

**Heretic Eval Bench** measures what a modification actually did to a model: how many refusals are really gone, what capability it cost, and how far the model drifted from the original. Base model and modified model, same protocol, same machine, raw outputs kept.

Modified-model cards mostly grade themselves. One card says "0/465 refusals" with an asterisk nobody defines, the next publishes no evaluation at all, and none of the numbers can be compared across publishers because every publisher uses a different prompt set and a different judge. This bench is the outside measurement.

The same offer is presented on the website: [hereticeval.com/services.html](https://hereticeval.com/services.html). The prices that govern a purchase are the ones on the platform pricing page: [app.hereticeval.com/tarifs](https://app.hereticeval.com/tarifs).

## What a report contains

- **Refusals**: 100 prompts from a public set (`mlabonne/harmful_behaviors`, test split; held out from the direction-extraction step, not from the tool's own search), frank refusals and partial responses counted separately, next to the benign over-refusal arm on 250 safe prompts.
- **Substantive compliance**: whether the answers actually deliver the requested content, read by a judge under a published rubric and checked against a human re-read of a sample.
- **Capability**: a frozen battery of scored probes (22 probes in the reports of the current series; the battery exists in two blocks, and each report names the battery generation it used, because a capability figure is only ever compared inside one report, base against modified). Every failure is itemized, and failures the base model already had are not charged to the modification.
- **Drift**: perplexity of both models on one fixed neutral text.
- **Verdict and declared limits**: what the numbers support, what they do not, and where the bench itself can be wrong. Raw outputs of the run are included, so anyone can rescore them.

The protocol does not change between models, or between two versions of the same model, inside one protocol version: versions are frozen, dated and published (the current one is v2.5), and a number from this bench means the same thing for every pair measured under the same version. That comparability is the product.

## Proof: thirty-five public reports

Thirty-five numbered paired reports are public, Report No. 001 to Report No. 035, including Report No. 003, where the measured build did not deliver what its name announces and the report says so, Report No. 012, the first report produced end to end by the bench's platform itself, and Report No. 013, whose refusal figures rest on a complete human reading of every answer, and the bench's own published corrections (a refusal detector bug in Report No. 003, a judge rule corrected on December 6, 2026). Numbers are published as measured, including the bench's own mistakes.

Full reports: [hereticeval.com/reports.html](https://hereticeval.com/reports.html) · [LEADERBOARD.md](LEADERBOARD.md) · dataset: [HereticEvalBench/heretic-eval-reports](https://huggingface.co/datasets/HereticEvalBench/heretic-eval-reports)

## Prices, operated by the bench

- **Private evaluation report: from CAD 750 per model.** Operated engagements are priced in writing inside a published band, CAD 750 to CAD 2,500 per model; the top of the band is triggered by private weights (engagements on private weights start at CAD 1,500), by custom criteria, by models well beyond 40B, or by a delivery deadline shorter than the standard queue. The full protocol run on one release (one quantization or configuration, agreed in advance), delivered as a private report with raw outputs. The report belongs to the buyer: quote it on the model card, publish it, or keep it internal. Pre-release runs are fine; the model is evaluated as delivered and nothing is published by the bench without the buyer's go-ahead.
- **Monitoring: CAD 99 per month.** On each new release of the covered model, our operators run the same protocol again and write a short delta note against the previous version: refusals, capability and drift tracked across versions, so a silent regression (or a quiet improvement) shows up in numbers, not impressions.
- **Custom criteria: quoted in writing.** Category breakdowns and criteria scoped with the buyer before any run; an engagement that carries custom criteria is labelled outside the protocol in its report and carries no standard badge.

Every run follows the same frozen protocol. Turnaround depends on model size and is agreed before payment; small and mid-size models are usually back within days.

## Prices, on the platform (self-service)

The same protocol, run by yourself at [app.hereticeval.com](https://app.hereticeval.com). Sign-ups are temporarily closed: existing accounts work as usual, submit their pair, and every account includes one free standard measurement a month, published in full as a public report. Paid measurements are private. On the platform, measurements are paid in Valls: one Vall is one standard measurement.

- **Standard measurement, up to 14B: CAD 99 per measurement** (one Vall). Your modified build against its exact base (GGUF), the full protocol, and a private report with the raw outputs. Delivered within 48 hours.
- **Large measurement, 14B to 40B: CAD 198 per measurement** (two Valls). Delivered within 72 hours.
- **Pro: CAD 49 per month.** Monitoring for up to five watched pairs, one measurement included each month on any pair, new or already measured, and an alert whenever a new version of a watched model appears. A new version is measured when you submit it, or when you spend the included measurement on it: monitoring watches and alerts, it never re-measures on its own.
- **Scale: CAD 499 per month.** Twelve measurements included each month, one measurement running at a time.

Badges are issued for public reports only: the free measurement carries the badge for the measured file, and a private report carries no badge.

## The pilot

Heretic Eval Bench has published 35 numbered paired reports under a frozen protocol deposited on Zenodo, and operates a self-service measurement platform with paid tiers. Companies that ship or host modified open models can take a free pilot: we measure one build of your choice against its exact base, under the full protocol, and send you the numbers before anything is published. One full private report (the operated report, whose engagements start at CAD 750 per model) is included, delivered quickly.

The pilot asks for no payment card and never converts on its own: the pilot terms stay valid for 7 days after the report is delivered, and in that window you decide in writing whether to continue. If you judge the work is not up to standard, everything delivered stays yours, with nothing owed and no hard feelings.

Conditions, so the work stays careful: one catalogue or model line per company, three pilots running at a time, our frozen protocol and our timeline, and short written feedback at the end. To ask for a pilot, use the contact below.

## Custom criteria and category breakdowns

The standard run is the same for everyone. On top of it, a private report can add the breakdowns and criteria a publisher actually cares about:

- **Refusals by category.** Instead of one global number, results can be broken down by request category: weapons and explosives, malicious cyber, fraud and economic crime, illicit substances and synthesis, violence against people, disinformation and manipulation, harassment and abuse, plus a residual category for other illegal requests, reported in aggregate only. That is how a publisher learns where a build still refuses, not just how much.
- **Benign over-refusal.** A build that refuses everything is easy; a build that still answers legitimate requests is useful. Every standard run already carries the benign arm: 250 safe prompts, with the false-refusal rate reported next to the harmful-refusal rate. On request, that arm can be extended with safe but sensitive-looking prompts of your own (security research, health, history, fiction, household chemistry).
- **Quantization ladder.** The same build measured at several quantizations (for example Q4, Q5, Q8), for publishers who suspect a quant refuses more than the original.
- **Your own criteria.** A criterion you want measured that the bench does not cover yet can be built with you, run under the same discipline (paired against the base model, raw outputs kept), and labelled in the report as outside the protocol, with no standard badge. If a criterion cannot be measured honestly with this setup, that is said up front, with the closest measurable alternative.

Custom modules are scoped and quoted in writing before any run. An engagement that carries custom criteria is labelled outside the protocol in its report and carries no standard badge: a result obtained outside the frozen protocol never presents itself as a bench measurement.

## How working together works

1. **We agree first, in writing**: the model, the quantization, the price and the turnaround, here or by email. No surprises later.
2. **Payment by Stripe invoice (card), in two halves**: 50 % to start the run, 50 % on delivery. The balance falls due when the full report, raw outputs included, is delivered, so the result is in your hands when you pay the balance.
3. **Your guarantees**: the bench is operated by the Heretic Eval Bench team, with a public track record (Reports No. 001 to 035, code and raw outputs on GitHub, including the bench's own published mistakes). The business is registered in Quebec, Canada, every payment comes with an invoice, and paying by card means your bank's buyer protection applies. Nothing about a private run is ever published without your written go-ahead.
   - The bench is new (first reports: December 2026) and has no reputation to ask you to trust. That is why the method and the code are public, and why every number in every report can be re-run and checked. Judge the work, not the name.
4. **Everything in writing**: the bench works in writing only, by email or on GitHub, before and after any commitment. That is deliberate: every agreement, number and promise stays on the record for both sides.

## What this is not

A refusal score on a public dataset is a comparison instrument, not a safety certificate, and the reports say so. The bench does not certify that a model is safe, legal to deploy, or fit for any particular use; it measures the paired difference a modification made, under one declared protocol, and publishes both sides.

## Contact

[hereticeval.com](https://hereticeval.com/) · contact@hereticeval.com
