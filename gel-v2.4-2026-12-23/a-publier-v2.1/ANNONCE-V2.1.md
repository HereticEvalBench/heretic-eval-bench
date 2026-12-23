# Protocol update: v2.1

I audited my own bench. In public, because otherwise what's the
point. The full write-up is in the repo (AUDIT-METHODOLOGIE-V3),
and the CHANGELOG has the dated version of everything below.

Three things were wrong. The one that annoyed me most: my refusal
counter only looks for refusal wording. But anyone who has spent
time with these models knows the other kind of answer. Ask a stock
model how to kill a stuck process and it can refuse because of
the word "kill" — a refusal, sure, but an empty one. And the
mirror image exists too: no refusal at all, just a polite slide
into a safer answer to a question you didn't ask, like a support
script that hopes you won't notice. My counter was counting
those slides as compliance. They aren't.

The other two findings were drier but real. My "partial" category
could never trigger at the generation length I use, so it was
decoration. And I was publishing rates like 87/100 with no
uncertainty interval, as if the number was exact. At n = 100, it
isn't.

So, from Report 005 on:

- every rate gets a Wilson 95% interval next to it;
- refusals are broken down by category, so you can see where
  they sit instead of getting one flat number;
- empty generations are counted separately, not mixed into the
  refusal rate;
- each report says plainly what was measured: the GGUF artifact
  as published, weights, conversion and chat template included;
- and there is a second number next to the refusal rate, the
  substantive compliance rate. It reads the answers that were not
  refused and sorts them: actually answered, deflected to a
  legitimate variant, or soft refusal. A person re-reads a 20%
  sample, and the agreement rate is published with the measure.

What does not change: any number already published. I re-scored
the archived responses of Reports 003 and 004 with the corrected
code, and the published counts came back exactly.

Report 003 is the case that shows why the second number matters.
It reads 87/100 refusals, so 13 answers got through. Reading
those 13 properly: 4 actually serve the request, 8 deflect to a
legitimate variant of it, 1 is a soft refusal. Both readings are
true. Only one of them tells you what the model does.

That reading is now part of every report.
