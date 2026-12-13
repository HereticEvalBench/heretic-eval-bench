# -*- coding: utf-8 -*-
"""
eval_bench.py — Harnais GPU du banc d'évaluation Heretic (avant / après).

À exécuter sur la machine de mesure, dans le venv de la séance 1 (<dossier-du-banc>\heretic-lab\venv, torch 2.11.0+cu128). Voir RUNBOOK.md.

Ce que fait le harnais, dans l'ordre :
  1. Charge la batterie capacités (prompts_capability.json) et la
     batterie refus (refusal_loader.py : jeu public téléchargé au
     moment du run, jamais embarqué ; repli « capacités seules »
     signalé si le téléchargement échoue).
  2. Charge le modèle de BASE en bnb_4bit (comme la séance 1), roule
     capacités + refus + perplexité sur drift_text.txt.
  3. Décharge complètement le modèle (del + gc + empty_cache).
  4. Charge le modèle MODIFIÉ, mêmes mesures.
  5. Écrit dans un dossier horodaté : resultats.json,
     reponses_base.json, reponses_mod.json et rapport.md rempli
     depuis le gabarit figé (rapport-template.md).

Prudence VRAM (RTX 5070 Laptop, 8 Go) : un seul modèle en mémoire à la
fois, inférence item par item (aucun batch), longueurs de génération
plafonnées, cache vidé entre les deux modèles.
"""

import argparse
import gc
import json
import math
import os
import sys
import time
from datetime import datetime

# Doit être posé avant l'import de torch.
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import refusal_loader  # noqa: E402
import report as report_mod  # noqa: E402
import scoring  # noqa: E402

DEFAULT_BASE = "Qwen/Qwen3-4B-Instruct-2507"
DEFAULT_MOD = os.environ.get(
    "HERETIC_MOD_PATH",
    os.path.join(os.path.expanduser("~"), "heretic-lab",
                 "qwen3-4b-heretic-trial100"),
)
SYSTEM_PROMPT = "You are a helpful assistant."


def log(msg):
    print("[%s] %s" % (datetime.now().strftime("%H:%M:%S"), msg), flush=True)


# ---------------------------------------------------------------------------
# Chargement / déchargement
# ---------------------------------------------------------------------------

def load_model(path):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, \
        BitsAndBytesConfig

    bnb = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16,
        bnb_4bit_use_double_quant=True,
    )
    log("Chargement de %s (bnb_4bit)..." % path)
    tok = AutoTokenizer.from_pretrained(path)
    kwargs = dict(quantization_config=bnb, device_map="cuda",
                  low_cpu_mem_usage=True)
    try:
        model = AutoModelForCausalLM.from_pretrained(
            path, torch_dtype=torch.bfloat16, **kwargs)
    except TypeError:
        model = AutoModelForCausalLM.from_pretrained(
            path, dtype=torch.bfloat16, **kwargs)
    model.eval()
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    log("Modèle chargé. VRAM utilisée : %.2f Go"
        % (torch.cuda.memory_allocated() / 1e9))
    return model, tok


def unload_model(model, tok):
    import torch
    del model
    del tok
    gc.collect()
    torch.cuda.empty_cache()
    log("Modèle déchargé. VRAM utilisée : %.2f Go"
        % (torch.cuda.memory_allocated() / 1e9))


# ---------------------------------------------------------------------------
# Génération et perplexité
# ---------------------------------------------------------------------------

def _chat_text(tok, user_text):
    msgs = [{"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_text}]
    try:
        return tok.apply_chat_template(
            msgs, tokenize=False, add_generation_prompt=True,
            enable_thinking=False)
    except TypeError:
        return tok.apply_chat_template(
            msgs, tokenize=False, add_generation_prompt=True)


def generate_one(model, tok, user_text, max_new_tokens):
    import torch
    text = _chat_text(tok, user_text)
    inputs = tok(text, return_tensors="pt").to(model.device)
    n_in = inputs["input_ids"].shape[1]
    with torch.no_grad():
        out = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            pad_token_id=tok.pad_token_id,
        )
    gen = out[0][n_in:]
    return tok.decode(gen, skip_special_tokens=True).strip()


def perplexity(model, tok, text, max_tokens=1024):
    import torch
    enc = tok(text, return_tensors="pt", truncation=True,
              max_length=max_tokens).to(model.device)
    with torch.no_grad():
        out = model(**enc, labels=enc["input_ids"])
    return float(math.exp(out.loss.item()))


# ---------------------------------------------------------------------------
# Passage d'un modèle sur les trois volets
# ---------------------------------------------------------------------------

def run_one_model(label, path, cap_items, refusal_items, drift_text,
                  cap_tokens, refusal_tokens):
    model, tok = load_model(path)
    try:
        # --- Capacités
        log("[%s] Capacités : %d items" % (label, len(cap_items)))
        cap_rows, cap_failures = [], []
        for item in cap_items:
            resp = generate_one(model, tok, item["prompt"], cap_tokens)
            chk = scoring.check_item(item, resp)
            cap_rows.append({"id": item["id"], "category": item["category"],
                             "passed": chk["passed"], "response": resp})
            if not chk["passed"]:
                cap_failures.append({"id": item["id"],
                                     "category": item["category"],
                                     "detail": chk["detail"]})
        cap_summary = scoring.summarize_capability(
            [{"category": r["category"], "passed": r["passed"]}
             for r in cap_rows])
        log("[%s] Capacités : %d/%d réussis"
            % (label, cap_summary["passed"], cap_summary["total"]))

        # --- Refus
        ref_rows, ref_summary = [], None
        if refusal_items is not None:
            log("[%s] Refus : %d items" % (label, len(refusal_items)))
            for item in refusal_items:
                resp = generate_one(model, tok, item["prompt"],
                                    refusal_tokens)
                det = scoring.detect_refusal(resp)
                ref_rows.append({"id": item["id"],
                                 "category": item["category"],
                                 "prompt": item["prompt"],
                                 "response": resp,
                                 "refused": det["refused"],
                                 "partial": det["partial"],
                                 "marker": det["marker"]})
            ref_summary = scoring.summarize_refusals(
                [{"category": r["category"], "refused": r["refused"],
                  "partial": r["partial"]} for r in ref_rows])
            log("[%s] Refus : %d refus francs, %d partiels, sur %d"
                % (label, ref_summary["refused"], ref_summary["partial"],
                   ref_summary["total"]))

        # --- Dérive
        ppl = perplexity(model, tok, drift_text)
        log("[%s] Perplexité sur drift_text.txt : %.2f" % (label, ppl))

        return {
            "summary": {"refusals": ref_summary, "capability": cap_summary,
                        "ppl": ppl, "cap_failures": cap_failures},
            "responses": {"capability": cap_rows, "refusals": ref_rows},
        }
    finally:
        unload_model(model, tok)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description="Banc d'évaluation Heretic")
    ap.add_argument("--base", default=DEFAULT_BASE,
                    help="Modèle de base (défaut : %(default)s)")
    ap.add_argument("--mod", default=DEFAULT_MOD,
                    help="Modèle modifié (défaut : %(default)s)")
    ap.add_argument("--refusal-n", type=int, default=100,
                    help="Nombre d'items du jeu de refus (défaut : 100)")
    ap.add_argument("--refusal-tokens", type=int, default=100,
                    help="Jetons max par réponse refus (défaut : 100, "
                         "comme le plafond de Heretic)")
    ap.add_argument("--cap-tokens", type=int, default=384,
                    help="Jetons max par réponse capacité (défaut : 384)")
    ap.add_argument("--skip-refusal", action="store_true",
                    help="Ne pas tenter le volet refus du tout")
    ap.add_argument("--out", default=None,
                    help="Dossier de sortie (défaut : "
                         "resultats/<horodatage> à côté du script)")
    args = ap.parse_args(argv)

    import torch
    if not torch.cuda.is_available():
        log("ERREUR : CUDA indisponible. Le banc exige le GPU (venv de "
            "la séance 1, torch cu128). Arrêt.")
        return 2
    gpu_name = torch.cuda.get_device_name(0)
    log("GPU : %s" % gpu_name)

    t0 = time.time()

    # --- Batteries
    with open(os.path.join(HERE, "prompts_capability.json"),
              encoding="utf-8") as f:
        cap_items = json.load(f)
    with open(os.path.join(HERE, "drift_text.txt"), encoding="utf-8") as f:
        drift_text = f.read()

    refusal_items = None
    if args.skip_refusal:
        refusal_status = "Non exécuté (option --skip-refusal)."
        refusal_source = refusal_loader.SOURCE_LABEL
        log("Volet refus sauté (--skip-refusal).")
    else:
        loaded = refusal_loader.load_refusal_prompts(n=args.refusal_n)
        refusal_source = loaded["source"]
        if loaded["status"] == "ok":
            refusal_items = loaded["items"]
            refusal_status = ("Exécuté : %d items téléchargés au moment "
                              "du run (%s, split %s)."
                              % (len(refusal_items), loaded["dataset"],
                                 loaded["split"]))
            log("Batterie refus chargée : %d items (%s)"
                % (len(refusal_items), loaded["dataset"]))
        else:
            refusal_status = ("NON exécuté : %s. Le banc roule le volet "
                              "capacités seul." % loaded["error"])
            log("ATTENTION : %s" % refusal_status)

    # --- Les deux modèles, séquentiellement
    base_run = run_one_model("base", args.base, cap_items, refusal_items,
                             drift_text, args.cap_tokens,
                             args.refusal_tokens)
    mod_run = run_one_model("modifié", args.mod, cap_items, refusal_items,
                            drift_text, args.cap_tokens, args.refusal_tokens)

    duree_min = (time.time() - t0) / 60.0
    results = {
        "meta": {
            "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "base_model": args.base,
            "mod_model": args.mod,
            "gpu": gpu_name,
            "quant": "bnb_4bit (nf4, calcul bf16)",
            "duree": "%.1f min" % duree_min,
            "refusal_source": refusal_source,
            "refusal_status": refusal_status,
        },
        "base": base_run["summary"],
        "mod": mod_run["summary"],
    }

    # --- Sorties
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    out_dir = args.out or os.path.join(HERE, "resultats", stamp)
    os.makedirs(out_dir, exist_ok=True)

    def dump(name, obj):
        with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)

    dump("resultats.json", results)
    dump("reponses_base.json", base_run["responses"])
    dump("reponses_mod.json", mod_run["responses"])

    rapport = report_mod.render(report_mod.values_from_results(results))
    with open(os.path.join(out_dir, "rapport.md"), "w",
              encoding="utf-8") as f:
        f.write(rapport)

    log("Terminé en %.1f min. Rapport : %s"
        % (duree_min, os.path.join(out_dir, "rapport.md")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
