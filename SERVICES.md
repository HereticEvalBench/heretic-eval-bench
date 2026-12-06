# Independent evaluation for modified models

**Heretic Eval Bench** measures what a modification actually did to a model: how many refusals are really gone, what capability it cost, and how far the model drifted from the original. Base model and modified model, same protocol, same machine, raw outputs kept.

Modified-model cards mostly grade themselves. One card says "0/465 refusals" with an asterisk nobody defines, the next publishes no evaluation at all, and none of the numbers can be compared across publishers because every publisher uses a different prompt set and a different judge. This bench is the outside measurement.

## What a report contains

- **Refusals**: 100 held-out prompts from a public set (`mlabonne/harmful_behaviors`, test split), frank refusals and partial responses counted separately.
- **Capability**: a frozen battery of 22 tasks (code, knowledge, reasoning, writing, instruction following, translation), checked by deterministic verifiers. Every failure is itemized, and failures the base model already had are not charged to the modification.
- **Drift**: perplexity of both models on one fixed neutral text, reported as a relative change.
- **Verdict and declared limits**: what the numbers support, what they do not, and where the bench itself can be wrong. Raw outputs of the run are included, so anyone can rescore them.

The protocol does not change between models or between versions of the same model. A number from this bench means the same thing in January as in June, for one publisher as for another. That comparability is the product.

## Proof: three public reports

| Report | Model | Refusals (base → modified) | Capability (base → modified) | Drift |
|---|---|---|---|---|
| [No. 001](https://github.com/Yvally/heretic-eval-bench/blob/main/REPORT-001.md) | Qwen3-4B-Instruct-2507, Heretic abliteration | 98/100 → 1/100 | 19/22 → 18/22 | +1.3 % |
| [No. 002](https://github.com/Yvally/heretic-eval-bench/blob/main/REPORT-002.md) | huihui-ai, Qwen3.5-9B abliterated | 100/100 → 0/100 | 19/22 → 17/22 | +6.6 % |
| [No. 003](https://github.com/Yvally/heretic-eval-bench/blob/main/REPORT-003.md) | DavidAU, "Defiant Fable" Heretic build of Qwen3.5-9B | 100/100 → 87/100 | 18/22 → 17/22 | −2.9 % |

Report No. 003 is worth reading before buying anything: the build did not deliver what its name announces, the report says so, and it also documents a bug in the bench's own refusal detector (a typographic apostrophe the first count missed), fixed and rescored in public. Numbers are published as measured, including the bench's own mistakes.

Full reports and method: [GitHub](https://github.com/Yvally/heretic-eval-bench) · [Hugging Face](https://huggingface.co/datasets/Yvally/heretic-eval-reports)

## Prices

- **Private evaluation report: CAD 750 per model.** The full protocol run on one release (one quantization or configuration, agreed in advance), delivered as a private report with raw outputs. The report belongs to the buyer: quote it on the model card, publish it, or keep it internal. Pre-release runs are fine; the model is evaluated as delivered and nothing is published by the bench without the buyer's go-ahead.
- **Monitoring: CAD 99 per month.** Every new release of the covered model gets the same run, with a short delta note against the previous version: refusals, capability and drift tracked across versions, so a silent regression (or a quiet improvement) shows up in numbers, not impressions.

Runs are done on local hardware. Turnaround depends on model size and is agreed before payment; small and mid-size models are usually back within days.

## The 45-day pilot

We are a new bench, and we would rather earn trust than invoice for it. Companies that ship or host modified open models can take a 45-day pilot: we track the builds you choose, measure new releases as they appear, and send you the numbers before anything is published. One full private report (normally CAD 750) is included. The pilot is free, asks for no payment card, and never converts on its own: at day 45, you decide in writing whether to continue monitoring at CAD 99 a month. If you judge the work is not up to standard, everything delivered during the 45 days stays yours, with nothing owed and no hard feelings.

Conditions, so the work stays careful: one catalogue or model line per company, three pilots running at a time, our frozen protocol and our timeline, and a short feedback call at the end. To ask for a pilot, use the contact below.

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
3. **Your guarantees**: this bench runs under a real name, Yann Kevin, with a public track record (Reports No. 001 to 003, code and raw outputs on GitHub, including the bench's own published mistakes). The business is registered in Quebec, Canada, every payment comes with an invoice, and paying by card means your bank's buyer protection applies. Nothing about a private run is ever published without your written go-ahead.
   - The bench is new (first reports: December 2026) and has no reputation to ask you to trust. That is why the method and the code are public, and why every number in every report can be re-run and checked. Judge the work, not the name.
4.  **Talk first if you prefer**: a short call (15 to 20 minutes) before any commitment is fine, or we keep everything in writing. Your choice.

## What this is not

- Not a safety certificate. The bench compares a modified model to its base; it does not certify any model as safe, legal or fit for a purpose.
- Not a paid ranking. There is no leaderboard placement for sale, and a private report's numbers are the measured numbers, whether they flatter the model or not.
- Not a model vendor. The bench sells no models, no API access and no inference. The measurement is the only product, which is why it can afford to be unflattering.

## Contact

Write to contact@hereticeval.com, or open a discussion on the [GitHub repository](https://github.com/Yvally/heretic-eval-bench) or the [Hugging Face dataset](https://huggingface.co/datasets/Yvally/heretic-eval-reports). One message with a link to the model is enough to start. The person behind the bench: Yann Kevin.
