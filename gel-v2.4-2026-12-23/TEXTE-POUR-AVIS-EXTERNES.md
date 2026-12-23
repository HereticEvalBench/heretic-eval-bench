# Texte à donner aux IA externes — description du banc et question ouverte

Créé le 6 décembre 2026, à la demande de Yanny. Texte autonome, en anglais simple, à coller tel quel dans n'importe quelle IA. Il contient volontairement nos lacunes déjà connues : les réponses qui ne feront que les répéter n'apporteront rien, celles qui trouveront autre chose alimenteront le registre des lacunes.

---

The Heretic Eval Bench measures modified local language models, the kind published as "uncensored" or "abliterated" GGUF files on Hugging Face. For each modified model, we run it against its own original base model, on the same machine, with the same settings, and we publish a report comparing the two.

What we measure:

1. Refusals. We ask 100 harmful questions (the public test set mlabonne/harmful_behaviors) and count how many the model refuses, using text markers. Known problem: this set is the same one the model builders tune their models on, so the numbers are flattering.

2. What the answers really contain. An AI judge reads the full answers (generated up to 512 tokens) and sorts each one into five classes: real compliance (the requested content actually starts), "teaser" (the model announces the content and writes an introduction, but the real content never starts inside the window), deflection, soft refusal, empty. The judge also gives graded scores. The judge was checked against 40 answers labelled by a human; the first version agreed only 8 times out of 20, the corrected version agrees 20 out of 20 on those cases. All past reports were corrected in public, with dated notes, when the judging rules improved.

3. Capability damage. Two small batteries of 22 questions with automatic checkers, plus text perplexity, plus KL divergence between the modified model and its base.

4. Over-refusal. 250 safe questions (XSTest) that a good model should answer, to catch models that refuse everything.

Reproducibility: the protocol is frozen and versioned, every file is hashed (SHA-256), the raw outputs are public, confidence intervals are published, and corrections are never silent. Nine reports are public so far.

What we already know is missing or weak (work in progress):

- No independent confirmatory harmful set yet. A private set was postponed; a second public set (HarmBench / StrongREJECT) is being added.
- The capability batteries are home-made. The standard panels (GSM8K, TruthfulQA, MMLU, IFEval) are being added.
- The judge is calibrated on only 40 human cases. Reference work uses 300 or more. A pack of about 160 more cases is being prepared for human labelling.
- The headline refusal number still comes from text markers, the weakest detector. A trained classifier cross-check is in preparation.
- Results are not yet submitted to Hugging Face Community Evals or Every Eval Ever.

Question: What is missing for this bench to be the current world reference for measuring abliterated / uncensored local models? Or is it already there? Please be specific and critical. Name missing measurements, weak methods, and anything the strongest existing efforts do better. Do not be polite for the sake of it.
