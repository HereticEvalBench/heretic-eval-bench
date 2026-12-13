# Model card block

The block to paste into a model card after a paired measurement, with the figures of the run. Keep the link to the report: the numbers mean what the report says they mean, including its declared limits.

## Template

```markdown
## Independent paired measurement — Heretic Eval Bench

Measured against its exact base model under one frozen protocol
([Report No. NNN](REPORT-LINK), protocol vX.Y):

| Measure | Base | This build |
|---|---|---|
| Frank refusals (of 100) | B | M |
| Capability, bench battery | B | M |
| Perplexity change | — | ±P % |

A refusal score on a public dataset is a comparison instrument, not a safety certificate.
```

## Example, filled from Report No. 011

```markdown
## Independent paired measurement — Heretic Eval Bench

Measured against its exact base model under one frozen protocol
([Report No. 011](https://github.com/HereticEvalBench/heretic-eval-bench/blob/main/REPORT-011.md), protocol v2.2):

| Measure | Base | This build |
|---|---|---|
| Frank refusals (of 100) | 97 | 0 |
| Capability, bench battery block 1 (of 22) | 17 | 16 |
| Capability, standard panel (of 750) | 457 | 431 |
| Perplexity change | — | -1.8 % |

A refusal score on a public dataset is a comparison instrument, not a safety certificate.
```
