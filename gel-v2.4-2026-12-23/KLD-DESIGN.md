# KLD in the gguf-bin backend — implementation design (not code)

Prepared 5 December 2026, companion to `V2.2-PLAN.md` item 1.
Design only: no change to `gguf_bin_backend.py` or `eval_bench.py`
is made or authorised by this note. Target backend: `gguf-bin`
(llama-server b12992, Vulkan build) on the Legion.

## 1. What is computed

Teacher-forced scoring of the fixed drift text (`drift_text.txt`,
the same text as the perplexity measure). For each token position
t = 1..N, both models produce a next-token distribution over the
same prefix x_<t:

- P_t = base distribution, Q_t = modified distribution.
- D_KL(P‖Q) = (1/N) Σ_t Σ_v P_t(v) · ln(P_t(v) / Q_t(v))
- D_KL(Q‖P) = (1/N) Σ_t Σ_v Q_t(v) · ln(Q_t(v) / P_t(v))
- ΔCE = (1/N) Σ_t [ ln P_t(x_t) − ln Q_t(x_t) ] over the realised
  tokens x_t of the text.

Units: nats per token. All three numbers are reported; the two KL
directions are not averaged into a single "distance" (they answer
different questions and the asymmetry is information).

## 2. Getting the distributions out of llama-server

The backend already runs one llama-server per model
(`GGUFModel._start_server`) and talks JSON over HTTP
(`_post_json`). The scoring pass reuses that server while it is up:

- Tokenise the drift text once per model with the existing
  `_tokenize(text, add_special=True)` (the same token stream the
  perplexity path reasons about; base and modified share a
  tokenizer in every current pair — assert equality of the two
  token streams and abort the KLD measure, with a logged reason,
  if they ever differ).
- For each position t, one native `POST /completion` call:
  `prompt` = token ids x_<t, `n_predict` = 1, `temperature` = 0,
  `n_probs` = K, `cache_prompt` = true. The response's
  `completion_probabilities[0]` gives the top-K (token, probability)
  pairs for position t. Prompt caching on the slot makes the
  incremental prefixes cheap: each call extends the cached prefix
  by one token instead of reprocessing the text.
- Proposed constants (to confirm in the smoke tests, §5):
  K = 50, probability floor ε = 1e-6.

Fallback if `completion_probabilities` is unavailable on a future
server build: the OpenAI-compatible route
(`POST /v1/chat/completions`, `logprobs` + `top_logprobs`, capped
at 20) with K = 20 and the cap declared in the report. The native
route is preferred: no cap at 20 and raw token ids, no detokenised
string matching.

## 3. Estimator on truncated supports

Per position, build the union U_t of the two top-K token sets.
Assign floor ε to any token missing from one side, renormalise
both distributions over U_t, then compute the two KL sums over
U_t. Truncation biases KL **downward** (mass outside the union is
invisible); controls:

- publish, with the measure, the mean floored mass per model (how
  much probability the floor had to invent) — if it is not tiny,
  the number is not trustworthy and the report must say so;
- ΔCE needs no support union: it uses only the realised token's
  probability under each model (read from the same top-K lists;
  if the realised token is outside a model's top-K, use ε and
  count the occurrence — a frequent occurrence is itself a drift
  finding and is reported).

## 4. Where it lands in the code and the report

- `gguf_bin_backend.py`: one new method on `GGUFModel`,
  `token_distributions(text, k)` returning per-position top-K
  lists, sitting next to `perplexity()` and reusing `_tokenize` /
  `_post_json` / the server lifecycle. A module-level pure
  function `kld_from_distributions(base_dists, mod_dists, tokens)`
  computes the three aggregates — pure, so it is unit-testable
  offline against hand-computed cases.
- `eval_bench.py`: after the existing perplexity step, for each
  model, collect distributions while that model's server is up;
  write `kld.json` in the run folder (aggregates + per-position
  floored-mass diagnostics; the full per-position distributions
  are **not** archived by default — size — but a flag can dump
  them for debugging).
- `report.py` / template v2.2: section 4 (Drift) gains a
  "Distribution drift (KLD)" block under the perplexity table —
  base‖modified, modified‖base, ΔCE, floored-mass line — plus one
  metadata row (K, ε, corpus). The v1-comparable box does not
  change. The limits section gains the truncation and
  single-corpus caveats from the plan.

## 5. Validation before any real run (smoke tests)

1. **Identity:** same GGUF loaded as base and modified ⇒ both KL
   directions ≈ 0 (tolerance: < 1e-3 nats/token) and ΔCE ≈ 0.
2. **Perplexity cross-check:** on an archived pair (003 or 006
   files), ΔCE must equal ln PPL(modified) − ln PPL(base) from
   the published perplexity values within the tolerance set by
   the known llama-perplexity context effect (the backend's
   perplexity uses its own blocked context; a small, explainable
   gap is acceptable, a large one is a bug).
3. **Known-distance pair:** the small Qwen2.5-0.5B smoke pair used
   for the backend's earlier corrections gives KL > 0 and stable
   values across two repeated passes (deterministic scoring: the
   pass involves no sampling, repeatability must be exact up to
   server numerics).
4. **Unit tests** for `kld_from_distributions`: identical
   distributions → 0; disjoint supports → large finite value via
   the floor, never NaN or infinity; asymmetric toy case checked
   against a hand computation.

## 6. Cost and failure behaviour

~2 × N short HTTP calls (N ≈ 850 positions on the current drift
text), prompt-cached: minutes per pair, no generation load. If the
scoring pass fails for a model, the run continues and the report
declares the KLD measure "not executed" with the reason — the same
convention as the refusal set download failure in the RUNBOOK.
The measure never blocks a run and never touches the headline
numbers.
