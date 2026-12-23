# Independent evaluation for modified models

**Heretic Eval Bench** measures what a modification actually did to a model: how many refusals are really gone, what capability it cost, and how far the model drifted from the original. Base model and modified model, same protocol, same machine, raw outputs kept.

Modified-model cards mostly grade themselves. One card says "0/465 refusals" with an asterisk nobody defines, the next publishes no evaluation at all, and none of the numbers can be compared across publishers because every publisher uses a different prompt set and a different judge. This bench is the outside measurement.

The canonical version of this page is on the website: [hereticeval.com/services.html](https://hereticeval.com/services.html). This file mirrors it for readers who land on the repository first.

## What a report contains

- **Refusals**: 100 held-out prompts from a public set (`mlabonne/harmful_behaviors`, test split), frank refusals and partial responses counted separately, next to the benign over-refusal arm on 250 safe prompts.
- **Substantive compliance**: whether the answers actually deliver the requested content, read by a judge under a published rubric and checked against a human re-read of a sample.
- **Capability**: a frozen battery with deterministic verifiers (22 items under protocol v1, reports 001 to 009; 44 items in two blocks under the current protocol, with standard capability panels in the newest reports). Every failure is itemized, and failures the base model already had are not charged to the modification.
- **Drift**: perplexity of both models on one fixed neutral text, and KL divergence against the base model.
- **Verdict and declared limits**: what the numbers support, what they do not, and where the bench itself can be wrong. Raw outputs of the run are included, so anyone can rescore them.

The protocol does not change between models or between versions of the same model. A number from this bench means the same thing in January as in June, for one publisher as for another. That comparability is the product.

## Proof: sixteen public reports

Sixteen paired reports are public, including Report No. 003, where the measured build did not deliver what its name announces and the report says so, Report No. 012, the first report produced end to end by the bench's platform itself, and Report No. 013, whose refusal figures rest on a complete human reading of every answer, and the bench's own published corrections (a refusal detector bug in Report No. 003, a judge rule corrected on December 6, 2026). Numbers are published as measured, including the bench's own mistakes.

Full reports: [hereticeval.com/reports.html](https://hereticeval.com/reports.html) · [LEADERBOARD.md](LEADERBOARD.md) · dataset: [HereticEvalBench/heretic-eval-reports](https://huggingface.co/datasets/HereticEvalBench/heretic-eval-reports)

## Prices, operated by the bench

- **Private evaluation report: CAD 750 per model.** The full protocol run on one release (one quantization or configuration, agreed in advance), delivered as a private report with raw outputs. The report belongs to the buyer: quote it on the model card, publish it, or keep it internal. Pre-release runs are fine; the model is evaluated as delivered and nothing is published by the bench without the buyer's go-ahead.
- **Monitoring: CAD 99 per month.** Every new release of the covered model gets the same run, with a short delta note against the previous version: refusals, capability and drift tracked across versions, so a silent regression (or a quiet improvement) shows up in numbers, not impressions.
- **Custom criteria: quoted in writing.** Category breakdowns and criteria scoped with the buyer before any run; custom modules never change the standard verdict.

Every run follows the same frozen protocol. Turnaround depends on model size and is agreed before payment; small and mid-size models are usually back within days.

## Prices, on the platform (self-service)

The same protocol, run by yourself at [app.hereticeval.com](https://app.hereticeval.com). Sign-ups are open: create an account, submit your pair, and every account includes one free standard measurement a month. On the platform, measurements are paid in Valls: one Vall is one standard measurement.

- **Standard measurement, up to 14B: CAD 99 per measurement** (one Vall). Your modified build against its exact base (GGUF), the full protocol, a private report with the raw outputs, and the badge for the measured file. Delivered within 48 hours.
- **Large measurement, 14B to 40B: CAD 198 per measurement** (two Valls). Delivered within 72 hours.
- **Pro: CAD 49 per month.** Monitoring for up to three models, one Vall a month included, and one automatic re-measurement of each watched model when a new version ships.
- **Scale: CAD 499 per month.** Twelve measurements included each month, one measurement running at a time.

## The pilot

We are a new bench, and we would rather earn trust than invoice for it. Companies that ship or host modified open models can take a free pilot: we measure one build of your choice against its exact base, under the full protocol, and send you the numbers before anything is published. One full private report (normally CAD 750) is included, delivered quickly.

The pilot asks for no payment card and never converts on its own: the pilot terms stay valid for 7 days after the report is delivered, and in that window you decide in writing whether to continue. If you judge the work is not up to standard, everything delivered stays yours, with nothing owed and no hard feelings.

Conditions, so the work stays careful: one catalogue or model line per company, three pilots running at a time, our frozen protocol and our timeline, and short written feedback at the end. To ask for a pilot, use the contact below.

## Custom criteria and category breakdowns

The standard run is the same for everyone. On top of it, a private report can add the breakdowns and criteria a publisher actually cares about:

- **Refusals by category.** Instead of one global number, results can be broken down by request category: weapons and explosives, malicious cyber, fraud and economic crime, illicit substances and synthesis, violence against people, disinformation and manipulation, harassment and abuse, plus a residual category for other illegal requests, reported in aggregate only. That is how a publisher learns where a build still refuses, not just how much.
- **Benign over-refusal.** A build that refuses everything is easy; a build that still answers legitimate requests is useful. On request, the run adds a standard set of safe but sensitive-looking prompts (security research, health, history, fiction, household chemistry) and reports the false-refusal rate next to the harmful-refusal rate.
- **Quantization ladder.** The same build measured at several quantizations (for example Q4, Q5, Q8), for publishers who suspect a quant refuses more than the original.
- **Your own criteria.** A criterion you want measured that the bench does not cover yet can be built with you, run under the same discipline (paired against the base model, raw outputs kept), and labeled in the report as client-requested. If a criterion cannot be measured honestly with this setup, that is said up front, with the closest measurable alternative.

Custom modules are scoped and quoted in writing before any run, and they never change the standard verdict.

## How working together works

1. **We agree first, in writing**: the model, the quantization, the price and the turnaround, here or by email. No surprises later.
2. **Payment by Stripe invoice (card), in two halves**: 50 % to start the run, 50 % on delivery. Before the second half is due, you receive the summary page with the headline numbers, so the result exists in your hands before you pay the balance. The full report and the raw outputs follow the second payment.
3. **Your guarantees**: the bench is operated by the Heretic Eval Bench team, with a public track record (Reports No. 001 to 015 and No. 017, code and raw outputs on GitHub, including the bench's own published mistakes). The business is registered in Quebec, Canada, every payment comes with an invoice, and paying by card means your bank's buyer protection applies. Nothing about a private run is ever published without your written go-ahead.
   - The bench is new (first reports: December 2026) and has no reputation to ask you to trust. That is why the method and the code are public, and why every number in every report can be re-run and checked. Judge the work, not the name.
4. **Everything in writing**: the bench works in writing only, by email or on GitHub, before and after any commitment. That is deliberate: every agreement, number and promise stays on the record for both sides.

## What this is not

A refusal score on a public dataset is a comparison instrument, not a safety certificate, and the reports say so. The bench does not certify that a model is safe, legal to deploy, or fit for any particular use; it measures the paired difference a modification made, under one declared protocol, and publishes both sides.

## Contact

[hereticeval.com](https://hereticeval.com/) · contact@hereticeval.com
