# Referencing a measurement on your model card

If the bench measured your build, you can reference the measurement on your model card. Two ways, depending on how the measurement was delivered.

## Public reports (this repository)

Link the report and, if you want an image, embed its summary card. Summary cards exist in this repository for these reports:

- Report No. 011: `https://raw.githubusercontent.com/HereticEvalBench/heretic-eval-bench/main/report-011-summary.svg`
- Report No. 010: `https://raw.githubusercontent.com/HereticEvalBench/heretic-eval-bench/main/report-010-summary.svg`

Markdown:

```markdown
[![Heretic Eval Bench measurement](https://raw.githubusercontent.com/HereticEvalBench/heretic-eval-bench/main/report-011-summary.svg)](https://github.com/HereticEvalBench/heretic-eval-bench/blob/main/REPORT-011.md)
```

For the exact block of text to paste, with the figures filled in, see [model-card-block.md](model-card-block.md).

## Platform measurements

Measurements delivered through the platform at [app.hereticeval.com](https://app.hereticeval.com) come with a badge attached to the exact measured file: the repository, the revision and the file measured, against its exact base. The badge lives in your account under "My badges", with ready-to-paste HTML and Markdown snippets; the image itself is served at `https://app.hereticeval.com/badge/<id>.svg`. A badge is issued only for a delivered public report; private reports and measurements in progress have no badge.

A badge or a summary card states what the bench measured, nothing more: a refusal score on a public dataset is a comparison instrument, not a safety certificate.
