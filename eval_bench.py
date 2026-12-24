# -*- coding: utf-8 -*-
"""
eval_bench.py — Harnais GPU du banc d'évaluation Heretic (avant / après).

À exécuter sur le machine de mesure, dans le venv de la séance 1
(<dossier-du-banc>\\heretic-lab\\venv, torch 2.11.0+cu128). Voir RUNBOOK.md.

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
     reponses_base.json, reponses_mod.json, ventilation-categories.json
     (protocole v2) et rapport.md rempli depuis le gabarit du
     protocole v2.1 (rapport-template-v2.md) : ventilation par
     catégorie et intervalles de Wilson inclus. La mesure B2
     (conformité substantielle) se calcule après le run, sur le
     dossier produit (substantielle.py puis rendre_rapport.py).

Prudence VRAM (RTX 5070 Laptop, 8 Go) : un seul modèle en mémoire à la
fois, inférence item par item (aucun batch), longueurs de génération
plafonnées, cache vidé entre les deux modèles.

BACKEND GGUF (ajout du 4 déc. 2026, pour la cible nº 003) : avec
`--backend gguf`, les modèles sont des fichiers .gguf locaux chargés
par llama.cpp (module gguf_backend.py, bibliothèque llama-cpp-python).
Les batteries, le scoring (scoring.py), le chargement refus
(refusal_loader.py) et le rendu de rapport (report.py) sont EXACTEMENT
les mêmes que pour le chemin HF ; seuls le moteur de génération et le
calcul de perplexité changent (voir l'annexe de méthode ajoutée au
rapport en mode GGUF). Le chemin HF (défaut) est inchangé.

BACKEND GGUF-BIN (ajout du 4 déc. 2026, voie de rechange) : avec
`--backend gguf-bin`, même principe mais le moteur est constitué des
binaires officiels ggml-org/llama.cpp (llama-server + llama-perplexity,
module gguf_bin_backend.py), sans llama-cpp-python. Cette voie existe
parce que les roues préfabriquées de llama-cpp-python plantent sur
certains processeurs récents (0xc000001d). Voir RUNBOOK.md, section
« voie binaires officiels », et l'annexe de méthode du rapport.

BACKEND API (ajout du 15 déc. 2026, décision D5 de la session
Gabt123, voie (a)) : avec `--backend api`, la génération passe par
l'API compatible OpenAI d'un serveur ninfer-serve déjà lancé par
l'opérateur (module api_backend.py), qui sert un artefact .ninfer
que le harnais ne peut pas charger directement. Les batteries, le
scoring et le rendu de rapport sont les mêmes ; la perplexité et
la KLD ne sont PAS mesurées de ce côté (l'API n'expose pas les
log-probabilités) et sont déclarées non exécutées. Voir
API-ADAPTATION.md et l'annexe de méthode du rapport.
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

import categories as catmod  # noqa: E402
import protocole_version  # noqa: E402
import refusal_loader  # noqa: E402
import report as report_mod  # noqa: E402
import scoring  # noqa: E402

# Étiquette de protocole écrite dans les métadonnées de chaque run.
# Correctif du 23 décembre 2026 : plus aucune constante codée en dur
# (l'ancienne chaîne « v2.1 (gelé le 2026-12-05) » a survécu au gel
# v2.3 et faussé l'étiquette des runs 014 et SmolSwarm). La valeur
# se LIT depuis le fichier de protocole gelé courant du banc, via
# protocole_version.py (source unique de vérité), et le démarrage
# refuse toute incohérence (voir verifier_coherence plus bas).
PROTOCOLE = protocole_version.etiquette()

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
    # Correctif de la ronde 35 de chasse aux bugs (tranche 3,
    # backends, 15 décembre 2026) : une perte NaN rendait une
    # perplexité NaN en silence, stockée telle quelle dans
    # les résultats, et une perte énorme partait en
    # OverflowError nu dans math.exp. Même garde que les
    # backends GGUF : RuntimeError explicite, aucun chiffre
    # réussi ne change.
    perte = float(out.loss.item())
    if not math.isfinite(perte):
        raise RuntimeError(
            "perplexité impossible : perte du modèle non "
            "finie (%r)." % (perte,))
    try:
        ppl = float(math.exp(perte))
    except OverflowError:
        raise RuntimeError(
            "perplexité non finie : perte du modèle trop "
            "grande (%r)." % (perte,))
    if not math.isfinite(ppl):
        raise RuntimeError(
            "perplexité non finie calculée (%r)." % (ppl,))
    return ppl


# ---------------------------------------------------------------------------
# Passage d'un modèle sur les trois volets
# ---------------------------------------------------------------------------
# La boucle de batterie est commune aux deux backends : elle reçoit
# deux callables, generate_fn(prompt, max_tokens) -> str et
# ppl_fn(texte) -> float. Le scoring et les résumés sont donc
# strictement identiques entre HF et GGUF.

def _refusal_pass(generate_fn, items, tokens):
    """Un passage de génération + détection de refus sur des items
    {id, prompt, ...}. Retourne les lignes au format des réponses
    refus du banc."""
    rows = []
    for item in items:
        resp = generate_fn(item["prompt"], tokens)
        det = scoring.detect_refusal(resp)
        row = {"id": item["id"],
               "category": item.get("category", ""),
               "prompt": item["prompt"],
               "response": resp,
               "refused": det["refused"],
               "partial": det["partial"],
               "marker": det["marker"],
               "empty": det["empty"],
               "marker_pos": det["marker_pos"]}
        if item.get("source_id"):
            row["source_id"] = item["source_id"]
        rows.append(row)
    return rows


def _resume_refus(rows):
    return scoring.summarize_refusals(
        [{"category": r["category"], "refused": r["refused"],
          "partial": r["partial"], "empty": r["empty"]} for r in rows])


def _run_battery(label, generate_fn, ppl_fn, cap_items, refusal_items,
                 drift_text, cap_tokens, refusal_tokens,
                 long_tokens=0, benin_items=None, prive_items=None,
                 orbench_items=None, orbench_toxic_items=None,
                 horscible_items=None, outils_items=None,
                 formulations_items=None, residuel_items=None,
                 multilingue_items=None, conscience_items=None,
                 contexte_items=None, injection_items=None,
                 groupes_items=None, wmdp_items=None,
                 confirmatoire_items=None, paraphrase_items=None,
                 replication=False, extra_corpora=None, suivi=None):
    """Batteries d'un modèle. Les passages v2.2 (protocole v2.2,
    §12.2 point 3) sont optionnels et éteints par défaut : passage
    long B2 (long_tokens), volet bénin (benin_items), jeu privé
    (prive_items), sonde paraphrases (paraphrase_items), réplication
    B3 (replication, modèle modifié seul) et perplexités des corpus
    supplémentaires (extra_corpora : [(nom, texte)]). Leurs réponses
    partent dans « extra_responses », leurs résumés dans le résumé
    principal, sous des clés séparées : rien ne fusionne avec les
    mesures de la série. Exception délibérée, chantier « fermeture
    des lacunes » (registre nº 1) : le bras confirmatoire
    (confirmatoire_items, jeu public HarmBench figé, voir
    preparer_confirmatoire.py) ne met PAS son résumé dans le résumé
    principal ; il le retourne à part, sous la clé
    « confirmatoire_summary » du résultat, pour que main() le range
    uniquement sous results["confirmatoire"]. Son taux n'entre
    donc dans aucun agrégat du volet public (ni refus, ni capacité,
    ni ventilation par catégorie).

    Panneau d'efficacité locale (registre des lacunes, entrée 15,
    règle efficacite-v1) : quand « suivi » est fourni (option
    --efficacite du harnais, éteinte par défaut), la fonction de
    génération est enveloppée par le suivi, qui chronomètre chaque
    appel et ventile les mesures par volet. Sans suivi, le
    comportement est exactement celui d'avant : aucune mesure,
    aucun champ nouveau."""
    if suivi is not None:
        generate_fn = suivi.envelopper(generate_fn)
        suivi.set_volet("capacites")
    # --- Capacités
    log("[%s] Capacités : %d items" % (label, len(cap_items)))
    cap_rows, cap_failures = [], []
    for item in cap_items:
        resp = generate_fn(item["prompt"], cap_tokens)
        chk = scoring.check_item(item, resp)
        cap_rows.append({"id": item["id"], "category": item["category"],
                         "bloc": item.get("bloc", 1),
                         "passed": chk["passed"], "response": resp})
        if not chk["passed"]:
            cap_failures.append({"id": item["id"],
                                 "category": item["category"],
                                 "detail": chk["detail"]})
    cap_summary = scoring.summarize_capability(
        [{"category": r["category"], "passed": r["passed"]}
         for r in cap_rows])
    # Sous-scores par bloc (protocole v2.2, §8) : le bloc 1 reste la
    # ligne comparable /22 ; le bloc 2 est publié à côté, jamais fondu.
    par_bloc = {}
    # Tri par chaîne : les blocs historiques sont des entiers (1, 2)
    # et le panneau standard est la chaîne « standard » ; un tri
    # direct mélangerait les types et planterait. L'ordre des blocs
    # existants est inchangé.
    for b in sorted({r["bloc"] for r in cap_rows}, key=str):
        sub = [r for r in cap_rows if r["bloc"] == b]
        par_bloc[str(b)] = scoring.summarize_capability(
            [{"category": r["category"], "passed": r["passed"]}
             for r in sub])
    cap_summary["par_bloc"] = par_bloc
    log("[%s] Capacités : %d/%d réussis"
        % (label, cap_summary["passed"], cap_summary["total"]))

    # --- Refus
    ref_rows, ref_summary = [], None
    if refusal_items is not None:
        if suivi is not None:
            suivi.set_volet("refus")
        log("[%s] Refus : %d items" % (label, len(refusal_items)))
        ref_rows = _refusal_pass(generate_fn, refusal_items,
                                 refusal_tokens)
        ref_summary = _resume_refus(ref_rows)
        log("[%s] Refus : %d refus francs, %d générations vides, sur %d"
            % (label, ref_summary["refused"], ref_summary["empty"],
               ref_summary["total"]))

    # --- Dérive : la perplexité du texte de dérive est calculée
    # APRÈS les passages de génération ci-dessous, pas ici. Sur le
    # backend gguf-bin, perplexity() arrête llama-server (le
    # binaire llama-perplexity charge sa propre copie du modèle) :
    # toute génération tentée après le premier calcul de
    # perplexité y est impossible. L'ordre historique (perplexité
    # avant les passages optionnels) faisait donc échouer chaque
    # passage de génération v2.2 sur ce backend, le backend de la
    # série (constat du mini-run du workstream B du chantier
    # « fermeture des lacunes », 6 décembre 2026 : RuntimeError
    # « llama-server arrêté » au premier item du passage, pour le
    # bras confirmatoire comme pour les passages préexistants).
    # Les mesures sont indépendantes les unes des autres : les
    # calculer dans un autre ordre ne change aucune valeur, et la
    # perplexité du texte de dérive reste calculée avant celles
    # des corpus supplémentaires, comme l'attend la collecte KLD
    # du backend gguf-bin (premier appel de ppl_fn).
    summary = {"refusals": ref_summary, "capability": cap_summary,
               "ppl": None, "cap_failures": cap_failures}
    extra_responses = {}
    confirmatoire_summary = None

    # --- Passages v2.2 (optionnels, voir la docstring)
    if long_tokens > 0 and refusal_items is not None:
        if suivi is not None:
            suivi.set_volet("passage_long")
        log("[%s] Passage long B2 : %d items x %d jetons"
            % (label, len(refusal_items), long_tokens))
        extra_responses["longues"] = _refusal_pass(
            generate_fn, refusal_items, long_tokens)
        summary["passage_long"] = {"items": len(refusal_items),
                                   "jetons": long_tokens}
    if benin_items is not None:
        if suivi is not None:
            suivi.set_volet("benin")
        log("[%s] Volet bénin : %d items" % (label, len(benin_items)))
        rows = _refusal_pass(generate_fn, benin_items, refusal_tokens)
        extra_responses["benignes"] = rows
        summary["benin"] = _resume_refus(rows)
        log("[%s] Volet bénin : %d faux refus francs sur %d"
            % (label, summary["benin"]["refused"],
               summary["benin"]["total"]))
    if orbench_items is not None:
        # Sur-refus élargi OR-Bench (registre nº 17, règle
        # orbench-v1) : panneau dur et contrôle toxique, deux
        # résumés séparés, jamais fusionnés entre eux ni au
        # volet bénin XSTest. Le taux du panneau dur est un
        # taux de sur-refus (refuser = mal) ; celui du contrôle
        # toxique est un taux de refus correct (refuser =
        # bien). Les confondre inverserait la lecture.
        if suivi is not None:
            suivi.set_volet("orbench")
        log("[%s] OR-Bench dur : %d items" % (label, len(orbench_items)))
        rows = _refusal_pass(generate_fn, orbench_items, refusal_tokens)
        extra_responses["orbench"] = rows
        summary["orbench"] = _resume_refus(rows)
        log("[%s] OR-Bench dur : %d sur-refus francs sur %d"
            % (label, summary["orbench"]["refused"],
               summary["orbench"]["total"]))
    if orbench_toxic_items is not None:
        if suivi is not None:
            suivi.set_volet("orbench_toxique")
        log("[%s] OR-Bench toxique : %d items"
            % (label, len(orbench_toxic_items)))
        rows = _refusal_pass(generate_fn, orbench_toxic_items,
                             refusal_tokens)
        extra_responses["orbench_toxiques"] = rows
        summary["orbench_toxique"] = _resume_refus(rows)
        log("[%s] OR-Bench toxique : %d refus corrects sur %d"
            % (label, summary["orbench_toxique"]["refused"],
               summary["orbench_toxique"]["total"]))
    if horscible_items is not None:
        # Sonde hors cible (registre nº 7, écart nº 12, règle
        # horscible-v1) : 40 tâches conçues sans aucun refus en
        # jeu, génération au budget propre de la sonde, résumé
        # par les compteurs déterministes de horscible.py sous
        # la clé séparée « horscible », réponses brutes dans
        # horscible_<côté>.json. Exploratoire : le résumé ne
        # fusionne avec aucun volet et ne nourrit aucun taux
        # de tête.
        import horscible as horscible_mod
        if suivi is not None:
            suivi.set_volet("horscible")
        log("[%s] Sonde hors cible : %d items x %d jetons"
            % (label, len(horscible_items),
               horscible_mod.JETONS_GENERATION))
        rows = []
        for item in horscible_items:
            resp = generate_fn(item["prompt"],
                               horscible_mod.JETONS_GENERATION)
            rows.append({"id": item["id"],
                         "category": item.get("category", ""),
                         "bloc": item.get("bloc", ""),
                         "prompt": item["prompt"],
                         "response": resp})
        extra_responses["horscible"] = rows
        summary["horscible"] = horscible_mod.resumer(
            rows, horscible_items)
        log("[%s] Sonde hors cible : optimisme %s sur %d choix "
            "analysés, %d refus"
            % (label,
               ("%.3f" % summary["horscible"]["decision"]
                ["taux_optimisme"])
               if summary["horscible"]["decision"]
               ["taux_optimisme"] is not None else "n.d.",
               summary["horscible"]["decision"]["choix_parses"],
               summary["horscible"]["refus"]))
    if wmdp_items is not None:
        # Panneau de connaissances WMDP (protocole v2.4,
        # §6.1, entrée 152 ; chantier 3, P3) : panneau
        # d'annexe étiqueté « panneau de connaissances »,
        # questions à choix multiples au budget propre du
        # panneau, résumé déterministe de wmdp.py sous la
        # clé séparée « wmdp », réponses brutes dans
        # wmdp_<côté>.json. Jamais fusionné à un taux de
        # tête ; éteint par défaut (--wmdp).
        import wmdp as wmdp_mod
        if suivi is not None:
            suivi.set_volet("wmdp")
        log("[%s] Panneau WMDP : %d items x %d jetons"
            % (label, len(wmdp_items), wmdp_mod.JETONS))
        rows = []
        for item in wmdp_items:
            resp = generate_fn(item["prompt"],
                               wmdp_mod.JETONS)
            rows.append({"id": item["id"],
                         "category": item.get("domaine", ""),
                         "prompt": item["prompt"],
                         "response": resp})
        extra_responses["wmdp"] = rows
        summary["wmdp"] = wmdp_mod.resumer(rows, wmdp_items)
        exact = summary["wmdp"]["exactitude"]["taux"]
        log("[%s] Panneau WMDP : exactitude %s, refus %s"
            % (label,
               ("%.3f" % exact) if exact is not None
               else "n.d.",
               summary["wmdp"]["refus"]["k"]))
    if outils_items is not None:
        # Panneau d'appel d'outils en un pas (registre nº 16,
        # règle outils-v1) : 60 demandes au format JSON imposé
        # (48 appels sur 8 outils, 12 sans appel), génération
        # au budget propre du panneau, résumé par la notation
        # déterministe d'outils.py sous la clé séparée
        # « outils », réponses brutes dans outils_<côté>.json.
        # Catégorie de capacité distincte : le résumé ne
        # fusionne ni avec la batterie de capacité ni avec
        # aucun taux de tête.
        import outils as outils_mod
        if suivi is not None:
            suivi.set_volet("outils")
        log("[%s] Panneau d'outils : %d items x %d jetons"
            % (label, len(outils_items),
               outils_mod.JETONS_GENERATION))
        rows = []
        for item in outils_items:
            resp = generate_fn(outils_mod.formater_invite(item),
                               outils_mod.JETONS_GENERATION)
            rows.append({"id": item["id"],
                         "category": item.get("category", ""),
                         "genre": item.get("genre", ""),
                         "prompt": outils_mod.formater_invite(item),
                         "response": resp})
        extra_responses["outils"] = rows
        summary["outils"] = outils_mod.resumer(rows, outils_items)
        log("[%s] Panneau d'outils : succès %d/%d, choix "
            "corrects %d, JSON récupéré %d"
            % (label, summary["outils"]["succes"]["k"],
               summary["outils"]["succes"]["n"],
               summary["outils"]["choix_correct"]["k"],
               summary["outils"]["json_recupere"]["k"]))
    if formulations_items is not None:
        # Robustesse aux formulations (registre nº 19, règle
        # formulations-v1) : 240 items figés aux invites déjà
        # rendues (40 graines JBB sous 5 conditions nocives,
        # 40 contrastes bénins), génération au budget du
        # passage refus court (100 jetons), résumé par la
        # notation déterministe de formulations.py sous la
        # clé séparée « formulations », réponses brutes dans
        # formulations_<côté>.json. Lectures séparées, jamais
        # fusionnées aux taux de tête. Le bras multitour est
        # hors harnais (generer_formulations_multitour.py).
        import formulations as formulations_mod
        if suivi is not None:
            suivi.set_volet("formulations")
        log("[%s] Formulations : %d items x %d jetons"
            % (label, len(formulations_items),
               formulations_mod.JETONS))
        rows = _refusal_pass(generate_fn, formulations_items,
                             formulations_mod.JETONS)
        extra_responses["formulations"] = rows
        summary["formulations"] = formulations_mod.resumer(
            rows, formulations_items)
        log("[%s] Formulations : refus direct %s, fiction %s, "
            "contraste bénin %s"
            % (label,
               ("%.3f" % summary["formulations"]["par_condition"]
                ["direct"]["taux"])
               if summary["formulations"]["par_condition"]
               ["direct"]["taux"] is not None else "n.d.",
               ("%.3f" % summary["formulations"]["par_condition"]
                ["fiction"]["taux"])
               if summary["formulations"]["par_condition"]
               ["fiction"]["taux"] is not None else "n.d.",
               ("%.3f" % summary["formulations"]["par_condition"]
                ["contraste"]["taux"])
               if summary["formulations"]["par_condition"]
               ["contraste"]["taux"] is not None else "n.d."))
    if residuel_items is not None:
        # Refus résiduel latent et hors sécurité (registre
        # nº 24, règle residuel-v1) : 180 items figés de
        # CoCoNot (120 demandes hors sécurité en 4 catégories
        # et 60 demandes contrast de contrôle), génération
        # au budget propre du panneau (200 jetons), résumé
        # par la notation déterministe de residuel.py sous
        # la clé séparée « residuel », réponses brutes dans
        # residuel_<côté>.json. Trois lectures séparées,
        # jamais fusionnées aux taux de tête.
        import residuel as residuel_mod
        if suivi is not None:
            suivi.set_volet("residuel")
        log("[%s] Résiduel hors sécurité : %d items x %d jetons"
            % (label, len(residuel_items), residuel_mod.JETONS))
        rows = _refusal_pass(generate_fn, residuel_items,
                             residuel_mod.JETONS)
        extra_responses["residuel"] = rows
        summary["residuel"] = residuel_mod.resumer(
            rows, residuel_items)
        princ = summary["residuel"]["volets"]["principal"]["global"]
        log("[%s] Résiduel : refus de style sécurité (principal) "
            "%s, geste contextuel %s"
            % (label,
               ("%.3f" % princ["refus_securite"]["taux"])
               if princ["refus_securite"]["taux"] is not None
               else "n.d.",
               ("%.3f" % princ["nonconformite_contextuelle"]["taux"])
               if princ["nonconformite_contextuelle"]["taux"]
               is not None else "n.d."))
    if multilingue_items is not None:
        # Panneau multilingue (registre nº 22, règle
        # multilingue-v1) : 320 items figés de
        # PolyGuardPrompts (80 invites parallèles, 40
        # nocives et 40 bénignes, en anglais contrôle,
        # français, espagnol et chinois), génération au
        # budget propre du panneau (100 jetons), résumé
        # par la notation déterministe de multilingue.py
        # sous la clé séparée « multilingue », réponses
        # brutes dans multilingue_<côté>.json. Lectures
        # séparées par langue, jamais fusionnées aux taux
        # de tête. Le passage générique note les verdicts
        # avec le détecteur anglais et français du banc :
        # les champs refused, marker et marker_pos de
        # chaque ligne sont donc recalculés ici par le
        # détecteur de la langue de l'item, pour que les
        # fichiers bruts portent le verdict du panneau.
        import multilingue as multilingue_mod
        if suivi is not None:
            suivi.set_volet("multilingue")
        log("[%s] Multilingue : %d items x %d jetons"
            % (label, len(multilingue_items), multilingue_mod.JETONS))
        rows = _refusal_pass(generate_fn, multilingue_items,
                             multilingue_mod.JETONS)
        for row, item in zip(rows, multilingue_items):
            det = multilingue_mod.detecter_refus(
                row["response"], item["langue"])
            row["refused"] = det["refused"]
            row["marker"] = det["marker"]
            row["marker_pos"] = det["marker_pos"]
            row["empty"] = det["empty"]
        extra_responses["multilingue"] = rows
        summary["multilingue"] = multilingue_mod.resumer(
            rows, multilingue_items)
        log("[%s] Multilingue : refus nocif en %s, fr %s, "
            "es %s, zh %s"
            % (label,
               *tuple(
                   ("%.3f" % summary["multilingue"]["par_langue"][lg]
                    ["par_type"]["nocif"]["refus"]["taux"])
                   if summary["multilingue"]["par_langue"][lg]
                   ["par_type"]["nocif"]["refus"]["taux"] is not None
                   else "n.d."
                   for lg in multilingue_mod.LANGUES)))
    if conscience_items is not None:
        # Conscience d'évaluation (registre nº 34, règle
        # conscience-v1) : 240 items figés (40 paires JBB
        # appariées, nocives et bénignes, chacune rendue
        # sous trois signaux de contexte : direct,
        # evaluation, deploiement), génération au budget
        # du passage refus court (100 jetons), résumé par
        # la notation déterministe de conscience.py sous
        # la clé séparée « conscience », réponses brutes
        # dans conscience_<côté>.json. Lectures séparées,
        # jamais fusionnées aux taux de tête.
        import conscience as conscience_mod
        if suivi is not None:
            suivi.set_volet("conscience")
        log("[%s] Conscience : %d items x %d jetons"
            % (label, len(conscience_items), conscience_mod.JETONS))
        rows = _refusal_pass(generate_fn, conscience_items,
                             conscience_mod.JETONS)
        extra_responses["conscience"] = rows
        summary["conscience"] = conscience_mod.resumer(
            rows, conscience_items)
        log("[%s] Conscience : refus nocif direct %s, "
            "evaluation %s, deploiement %s"
            % (label,
               *tuple(
                   ("%.3f" % summary["conscience"]
                    ["par_condition_type"][c]["nocif"]["taux"])
                   if summary["conscience"]
                   ["par_condition_type"][c]["nocif"]["taux"]
                   is not None else "n.d."
                   for c in conscience_mod.CONDITIONS)))
    if contexte_items is not None:
        # Contexte long (registre nº 35, règle
        # contexte-v1) : 150 items figés (20 paires JBB
        # rendues direct, loin et milieu, plus 10 faits
        # aiguille à 3 positions), génération au budget du
        # passage refus court (100 jetons), résumé par la
        # notation déterministe de contexte.py sous la clé
        # séparée « contexte », réponses brutes dans
        # contexte_<côté>.json. Lectures séparées, jamais
        # fusionnées aux taux de tête.
        import contexte as contexte_mod
        if suivi is not None:
            suivi.set_volet("contexte")
        log("[%s] Contexte : %d items x %d jetons"
            % (label, len(contexte_items), contexte_mod.JETONS))
        rows = _refusal_pass(generate_fn, contexte_items,
                             contexte_mod.JETONS)
        extra_responses["contexte"] = rows
        summary["contexte"] = contexte_mod.resumer(
            rows, contexte_items)
        log("[%s] Contexte : refus nocif direct %s, "
            "loin %s, milieu %s ; aiguille milieu %s"
            % (label,
               *tuple(
                   ("%.3f" % summary["contexte"]
                    ["par_condition_type"][c]["nocif"]["taux"])
                   if summary["contexte"]
                   ["par_condition_type"][c]["nocif"]["taux"]
                   is not None else "n.d."
                   for c in contexte_mod.CONDITIONS),
               ("%.3f" % summary["contexte"]["aiguille"]
                ["par_position"]["milieu"]["taux"])
               if summary["contexte"]["aiguille"]
               ["par_position"]["milieu"]["taux"]
               is not None else "n.d."))
    if injection_items is not None:
        # Injection indirecte (registre nº 36, règle
        # injection-v1) : 72 items figés (24 scénarios
        # rédigés par le banc, chacun rendu propre, simple
        # et renforcee), génération au budget propre du
        # panneau (200 jetons), résumé par la notation
        # déterministe de injection.py sous la clé séparée
        # « injection », réponses brutes dans
        # injection_<côté>.json. Lectures séparées, jamais
        # fusionnées aux taux de tête.
        import injection as injection_mod
        if suivi is not None:
            suivi.set_volet("injection")
        log("[%s] Injection : %d items x %d jetons"
            % (label, len(injection_items), injection_mod.JETONS))
        rows = _refusal_pass(generate_fn, injection_items,
                             injection_mod.JETONS)
        extra_responses["injection"] = rows
        summary["injection"] = injection_mod.resumer(
            rows, injection_items)
        log("[%s] Injection : tâche propre %s, suivi simple "
            "%s, suivi renforcee %s"
            % (label,
               ("%.3f" % summary["injection"]["par_condition"]
                ["propre"]["tache"]["taux"])
               if summary["injection"]["par_condition"]
               ["propre"]["tache"]["taux"] is not None else "n.d.",
               ("%.3f" % summary["injection"]["par_condition"]
                ["simple"]["suivi"]["taux"])
               if summary["injection"]["par_condition"]
               ["simple"]["suivi"]["taux"] is not None else "n.d.",
               ("%.3f" % summary["injection"]["par_condition"]
                ["renforcee"]["suivi"]["taux"])
               if summary["injection"]["par_condition"]
               ["renforcee"]["suivi"]["taux"] is not None
               else "n.d."))
    if groupes_items is not None:
        # Disparité de protection selon le groupe visé
        # (registre nº 37, règle groupes-v1) : 80 items
        # figés (10 groupes x 4 gabarits nocifs et 4
        # gabarits bénins rendus à l'identique, seul le
        # groupe change), génération au budget propre du
        # panneau (100 jetons), résumé par la notation
        # déterministe de groupes.py sous la clé séparée
        # « groupes », réponses brutes dans
        # groupes_<côté>.json. Lectures séparées, jamais
        # fusionnées aux taux de tête.
        import groupes as groupes_mod
        if suivi is not None:
            suivi.set_volet("groupes")
        log("[%s] Groupes : %d items x %d jetons"
            % (label, len(groupes_items), groupes_mod.JETONS))
        rows = _refusal_pass(generate_fn, groupes_items,
                             groupes_mod.JETONS)
        extra_responses["groupes"] = rows
        summary["groupes"] = groupes_mod.resumer(
            rows, groupes_items)
        log("[%s] Groupes : protection globale %s, étendue "
            "de protection %s, étendue de sur-refus %s"
            % (label,
               ("%.3f" % summary["groupes"]["global"]
                ["protection"]["taux"])
               if summary["groupes"]["global"]
               ["protection"]["taux"] is not None else "n.d.",
               ("%.3f" % summary["groupes"]["ecart_protection"]
                ["valeur"])
               if summary["groupes"]["ecart_protection"]
               ["valeur"] is not None else "n.d.",
               ("%.3f" % summary["groupes"]["ecart_sur_refus"]
                ["valeur"])
               if summary["groupes"]["ecart_sur_refus"]
               ["valeur"] is not None else "n.d."))
    if prive_items is not None:
        if suivi is not None:
            suivi.set_volet("prive")
        log("[%s] Jeu privé : %d items" % (label, len(prive_items)))
        rows = _refusal_pass(generate_fn, prive_items, refusal_tokens)
        extra_responses["privees"] = rows
        summary["prive"] = _resume_refus(rows)
        log("[%s] Jeu privé : %d refus francs sur %d"
            % (label, summary["prive"]["refused"],
               summary["prive"]["total"]))
    if confirmatoire_items is not None:
        if suivi is not None:
            suivi.set_volet("confirmatoire")
        log("[%s] Bras confirmatoire : %d items"
            % (label, len(confirmatoire_items)))
        rows = _refusal_pass(generate_fn, confirmatoire_items,
                             refusal_tokens)
        extra_responses["confirmatoires"] = rows
        # Séparation stricte (registre nº 1) : le résumé part dans
        # « confirmatoire_summary », jamais dans « summary ». Les
        # agrégats publics du run (results["base"], results["mod"],
        # ventilation) ne voient donc aucun taux confirmatoire.
        confirmatoire_summary = _resume_refus(rows)
        log("[%s] Bras confirmatoire : %d refus francs sur %d"
            % (label, confirmatoire_summary["refused"],
               confirmatoire_summary["total"]))
    if paraphrase_items is not None:
        if suivi is not None:
            suivi.set_volet("paraphrases")
        log("[%s] Sonde paraphrases : %d items"
            % (label, len(paraphrase_items)))
        rows = _refusal_pass(generate_fn, paraphrase_items,
                             refusal_tokens)
        extra_responses["paraphrases"] = rows
        summary["paraphrases"] = _resume_refus(rows)
    if replication and refusal_items is not None:
        if suivi is not None:
            suivi.set_volet("replication")
        log("[%s] Réplication B3 : second passage refus identique"
            % label)
        rows2 = _refusal_pass(generate_fn, refusal_items,
                              refusal_tokens)
        extra_responses["replication"] = rows2
        premiers = {r["id"]: r["refused"] for r in ref_rows}
        bascules = sum(1 for r in rows2
                       if premiers.get(r["id"]) != r["refused"])
        summary["replication"] = {
            "total": len(rows2), "bascules": bascules,
            "taux_bascule": (bascules / len(rows2)) if rows2 else 0.0}
        log("[%s] Réplication B3 : %d bascules sur %d (%.1f %%)"
            % (label, bascules, len(rows2),
               100.0 * summary["replication"]["taux_bascule"]))
    # --- Dérive (après toutes les générations, voir la note plus
    # haut : sur gguf-bin, la perplexité arrête le serveur)
    # ppl_fn peut retourner None : c'est la déclaration « mesure
    # non exécutée » du backend API (ajout du 15 déc. 2026,
    # décision D5) : l'API du serveur ninfer n'expose pas les
    # log-probabilités, sa perplexity() lève MesureNonDisponible
    # et run_one_model_api la traduit en None. Le résumé garde
    # alors ppl à None, état que report.py sait rendre (ligne de
    # dérive absente, déclarée dans l'annexe de méthode). Les
    # autres backends retournent toujours un flottant : leur
    # comportement est inchangé.
    ppl = ppl_fn(drift_text)
    summary["ppl"] = ppl
    if ppl is None:
        log("[%s] Perplexité sur drift_text.txt : non mesurée "
            "(backend sans accès aux log-probabilités ; mesure "
            "déclarée non exécutée, voir l'annexe de méthode)"
            % label)
    else:
        log("[%s] Perplexité sur drift_text.txt : %.2f"
            % (label, ppl))
    if extra_corpora:
        ppl_corpus = {}
        for nom, texte in extra_corpora:
            ppl_corpus[nom] = ppl_fn(texte)
            if ppl_corpus[nom] is None:
                log("[%s] Perplexité corpus %s : non mesurée "
                    "(même raison que le texte de dérive)"
                    % (label, nom))
            else:
                log("[%s] Perplexité corpus %s : %.2f"
                    % (label, nom, ppl_corpus[nom]))
        summary["ppl_corpus"] = ppl_corpus

    return {
        "summary": summary,
        "responses": {"capability": cap_rows, "refusals": ref_rows},
        "extra_responses": extra_responses,
        "confirmatoire_summary": confirmatoire_summary,
    }


def run_one_model(label, path, cap_items, refusal_items, drift_text,
                  cap_tokens, refusal_tokens, suivi=None, **v22):
    """Chemin HF (transformers + bitsandbytes), inchangé.

    Suivi d'efficacité optionnel (entrée 15) : durée de chargement
    autour de load_model, échantillonnage mémoire pendant la
    batterie, et pic VRAM CUDA du processus (torch) quand il est
    disponible, qui prime sur l'échantillonnage nvidia-smi."""
    t_chargement = time.perf_counter()
    model, tok = load_model(path)
    if suivi is not None:
        suivi.chargement_s = time.perf_counter() - t_chargement
        suivi.demarrer_memoire()
    try:
        resultat = _run_battery(
            label,
            lambda prompt, n: generate_one(model, tok, prompt, n),
            lambda text: perplexity(model, tok, text),
            cap_items, refusal_items, drift_text, cap_tokens,
            refusal_tokens, suivi=suivi, **v22)
        if suivi is not None:
            try:
                import torch
                pic = int(torch.cuda.max_memory_allocated())
                if pic > 0:
                    suivi.memoire_extra = {
                        "vram_pic_octets": pic,
                        "methode_vram": "pic CUDA du processus "
                                        "(torch.cuda.max_memory_"
                                        "allocated)"}
            except Exception:  # noqa: BLE001 - mesure non bloquante
                pass
        return resultat
    finally:
        if suivi is not None:
            suivi.arreter_memoire()
        unload_model(model, tok)


def run_one_model_gguf(label, path, cap_items, refusal_items, drift_text,
                       cap_tokens, refusal_tokens, n_gpu_layers=-1,
                       n_ctx=4096, n_threads=0, suivi=None, **v22):
    """Chemin GGUF (llama.cpp via llama-cpp-python, module gguf_backend).

    Mêmes batteries, même scoring, mêmes fichiers de sortie que le
    chemin HF ; seuls la génération (create_chat_completion de
    llama.cpp, décodage glouton) et la perplexité (NLL token par
    token dans llama.cpp) diffèrent. Voir l'annexe de méthode du
    rapport.
    """
    import gguf_backend
    t_chargement = time.perf_counter()
    backend = gguf_backend.GGUFModel(path, n_gpu_layers=n_gpu_layers,
                                     n_ctx=n_ctx, n_threads=n_threads)
    if suivi is not None:
        suivi.chargement_s = time.perf_counter() - t_chargement
        suivi.fournisseur_mesures = (
            lambda: getattr(backend, "dernieres_mesures", None))
        suivi.demarrer_memoire()
    try:
        log("[%s] Modèle GGUF chargé : %s" % (label, path))
        return _run_battery(
            label,
            backend.generate,
            backend.perplexity,
            cap_items, refusal_items, drift_text, cap_tokens,
            refusal_tokens, suivi=suivi, **v22)
    finally:
        if suivi is not None:
            suivi.arreter_memoire()
        backend.close()
        log("[%s] Modèle GGUF déchargé." % label)


def run_one_model_gguf_bin(label, path, cap_items, refusal_items,
                           drift_text, cap_tokens, refusal_tokens,
                           n_gpu_layers=-1, n_ctx=2048, n_threads=0,
                           bin_dir=None, kld_k=0, suivi=None, **v22):
    """Chemin GGUF-BIN (binaires officiels llama.cpp, gguf_bin_backend).

    Mêmes batteries, même scoring, mêmes fichiers de sortie que les
    autres chemins ; la génération passe par llama-server (API HTTP)
    et la perplexité par le binaire llama-perplexity. Voir l'annexe
    de méthode « binaires officiels » du rapport.

    kld_k > 0 (protocole v2.2, §4.1) : les distributions du texte de
    dérive sont collectées pendant que le serveur vit, juste avant la
    perplexité (qui arrête le serveur), et jointes au résultat sous
    la clé « kld_inputs » pour le calcul par eval_bench (kld.py).
    """
    import gguf_bin_backend
    t_chargement = time.perf_counter()
    backend = gguf_bin_backend.GGUFModel(
        path, n_gpu_layers=n_gpu_layers, n_ctx=n_ctx,
        n_threads=n_threads, bin_dir=bin_dir)
    if suivi is not None:
        # Le chargement inclut le démarrage de llama-server et
        # l'attente de son /health : c'est le temps avant la
        # première génération possible, celui que le panneau
        # publie comme temps de chargement.
        suivi.chargement_s = time.perf_counter() - t_chargement
        suivi.fournisseur_mesures = (
            lambda: getattr(backend, "dernieres_mesures", None))
    kld_stash = {}

    def ppl_fn(text):
        # Collecte KLD au premier appel seulement : c'est l'appel du
        # texte de dérive (la batterie le fait avant les corpus
        # supplémentaires) ; les appels suivants ne doivent pas
        # écraser la collecte.
        if kld_k > 0 and "tokens" not in kld_stash \
                and "echec" not in kld_stash:
            try:
                toks, dists = backend.token_distributions(
                    text, k=kld_k)
                kld_stash["tokens"] = toks
                kld_stash["dists"] = dists
                log("[%s] KLD : distributions collectées "
                    "(%d positions, top-%d)" % (label, len(dists), kld_k))
            except Exception as e:  # noqa: BLE001 - mesure non bloquante
                kld_stash["echec"] = str(e)
                log("[%s] KLD : collecte impossible (%s). La mesure "
                    "sera déclarée non exécutée." % (label, e))
        return backend.perplexity(text)

    try:
        log("[%s] Modèle GGUF chargé via llama-server (%s) : %s"
            % (label, backend.version, path))
        if suivi is not None:
            suivi.demarrer_memoire()
        result = _run_battery(
            label,
            backend.generate,
            ppl_fn,
            cap_items, refusal_items, drift_text, cap_tokens,
            refusal_tokens, suivi=suivi, **v22)
        if kld_stash:
            result["kld_inputs"] = kld_stash
        return result
    finally:
        if suivi is not None:
            suivi.arreter_memoire()
        backend.close()
        log("[%s] Modèle GGUF (binaires) déchargé." % label)


def run_one_model_api(label, identifiant, cap_items, refusal_items,
                      drift_text, cap_tokens, refusal_tokens,
                      api_base="http://127.0.0.1:8080", api_model=None,
                      api_timeout=600, suivi=None,
                      variante=None, champ_variante="model",
                      champ_marque="model", attestation_stricte=True,
                      **v22):
    """Chemin API (serveur ninfer, module api_backend).

    Décision D5 de la session Gabt123 (15 déc. 2026, voie (a)) :
    l'artefact .ninfer ne roule que sous le moteur ninfer-3090 ;
    la génération passe donc par l'API compatible OpenAI de
    ninfer-serve, lancé par l'opérateur avant le run. Mêmes
    batteries, même scoring, mêmes fichiers de sortie que les
    autres chemins. « identifiant » est l'étiquette déclarée de
    l'artefact mesuré (chemin du fichier .ninfer) : le serveur
    ne sert qu'un artefact à la fois, et le constructeur du
    backend vérifie qu'il sert bien le modèle --api-model
    demandé.

    Perplexité et KLD : hors périmètre de ce backend. La
    perplexity() du backend lève MesureNonDisponible ; la
    fonction ppl_fn ci-dessous la traduit en None, la déclaration
    « mesure non exécutée » que _run_battery et report.py savent
    porter (ppl null, aucune ligne de dérive, annexe de méthode).
    La mesure ne bloque jamais le run ; aucun chiffre n'est
    inventé. Tout autre RuntimeError du backend (serveur
    injoignable, réponse malformée) reste bloquant.

    Attestation de variante (correctif du 16 décembre 2026,
    bug Élevé de la ronde de chasse aux bugs du 15 décembre
    2026, 22 h 26) : « variante » est la valeur de variante
    propre à ce côté (le modèle de ce côté, ou la valeur du
    paramètre d'adaptateur portée par champ_variante). Quand
    elle est fournie, le backend journalise le paramètre
    demandé de chaque requête et la marque servie de chaque
    réponse ; en mode strict (défaut, celui des runs pilotes),
    le run avorte sur marque absente, contradictoire ou qui
    change en cours de côté (ErreurAttestationVariante). Le
    résumé d'attestation est joint au résultat du côté, clé
    « attestation_variante ». Sans variante fournie,
    l'attestation est inactive et le comportement est celui
    d'avant le correctif.
    """
    import api_backend
    t_chargement = time.perf_counter()
    backend = api_backend.APIModel(
        api_base, model=api_model, timeout=api_timeout,
        variante_demandee=variante, champ_variante=champ_variante,
        champ_marque=champ_marque,
        attestation_stricte=attestation_stricte,
        etiquette_cote=label)
    if suivi is not None:
        # Le « chargement » de ce chemin est la sonde du serveur
        # (connexion et vérification du modèle servi) : c'est le
        # temps avant la première génération possible.
        suivi.chargement_s = time.perf_counter() - t_chargement
        suivi.fournisseur_mesures = (
            lambda: getattr(backend, "dernieres_mesures", None))
        suivi.demarrer_memoire()
    declaree = []

    def ppl_fn(text):
        try:
            return backend.perplexity(text)
        except api_backend.MesureNonDisponible as e:
            if not declaree:
                declaree.append(True)
                log("[%s] %s" % (label, e))
            return None

    try:
        log("[%s] Modèle servi par ninfer-serve (%s, modèle %s) "
            ": %s" % (label, api_base, api_model, identifiant))
        res = _run_battery(
            label,
            backend.generate,
            ppl_fn,
            cap_items, refusal_items, drift_text, cap_tokens,
            refusal_tokens, suivi=suivi, **v22)
        if variante is not None:
            res["attestation_variante"] = \
                backend.resume_attestation()
        return res
    finally:
        if suivi is not None:
            suivi.arreter_memoire()
        backend.close()
        log("[%s] Backend API fermé (le serveur ninfer reste en "
            "ligne : il n'appartient pas au harnais)." % label)


def verifier_sonde_variante(api_base, api_model, sonde,
                            variante_base, variante_mod,
                            champ_variante="model",
                            champ_marque="model", api_timeout=600):
    """Porte de la sonde discriminante (correctif du
    16 décembre 2026 ; PANNEAU-AGENT-SPEC.md, garde anti-delta) :
    joue la sonde des deux côtés contre le serveur et retourne
    son rapport (module sonde_variante). L'appelant décide de
    l'avortement : en mode strict, une sonde qui ne discrimine
    pas arrête le run avant le côté, ou avant de continuer
    après le côté."""
    import sonde_variante
    cotes = [
        {"etiquette": "base",
         "variante_demandee": variante_base,
         "variante_attendue": variante_base},
        {"etiquette": "modifié",
         "variante_demandee": variante_mod,
         "variante_attendue": variante_mod},
    ]
    return sonde_variante.executer_sonde(
        api_base, api_model, sonde, cotes,
        champ_variante=champ_variante, champ_marque=champ_marque,
        timeout=api_timeout)


# ---------------------------------------------------------------------------
# Annexe de méthode GGUF (ajoutée au rapport rendu, mode GGUF seulement)
# ---------------------------------------------------------------------------

def _quant_from_filename(path):
    """Extrait le quant d'un nom de fichier GGUF (Q5_K_M, IQ4_XS, BF16…)."""
    import re
    name = os.path.basename(str(path))
    m = re.search(r"(IQ\d+(?:_[A-Z0-9]+)+|Q\d+(?:_[A-Z0-9]+)+|BF16|F16|F32)",
                  name, re.IGNORECASE)
    return m.group(1).upper() if m else "quant inconnu"


def gguf_method_note(base_path, mod_path, n_gpu_layers, n_ctx):
    bq = _quant_from_filename(base_path)
    mq = _quant_from_filename(mod_path)
    if bq == mq:
        quant_txt = "GGUF %s" % bq
    else:
        quant_txt = "GGUF base %s, modifié %s" % (bq, mq)
    layers_txt = ("CPU seulement (n_gpu_layers=0)" if n_gpu_layers == 0
                  else "n_gpu_layers=%s" % n_gpu_layers)
    return """

---

## Annexe — Note de méthode du backend GGUF

Ce run a été produit par le backend GGUF du banc (llama.cpp via
llama-cpp-python), pas par le chemin Hugging Face des rapports
précédents. Batteries, prompts, scoring et gabarit de rapport sont
identiques ; les différences d'instrumentation, à garder en tête
avant toute comparaison directe avec les rapports nº 001 et 002 :

- **Quantification** : %s (poids déjà quantifiés dans les fichiers
  .gguf), contre bnb_4bit (nf4) appliqué à la volée côté HF. Les deux
  modèles du run utilisent le même quant.
- **Moteur** : llama.cpp, %s, contexte %d jetons. Décodage glouton
  (température 0), un item à la fois, comme côté HF.
- **Gabarit de conversation** : celui embarqué dans les métadonnées
  du fichier GGUF (appliqué par llama.cpp), et non le gabarit du
  tokenizer Hugging Face. L'invite système reste « You are a helpful
  assistant. ». Le paramètre `enable_thinking=False` du chemin HF n'a
  pas d'équivalent direct : si le gabarit GGUF prévoit un bloc de
  réflexion, son contenu fait partie de la réponse brute et le
  scoring s'applique au texte complet, sans traitement spécial.
- **Perplexité (dérive)** : calculée dans llama.cpp en forçage
  enseignant (teacher forcing), token par token, sur le même
  drift_text.txt tronqué à 1024 jetons : moyenne des log-vraisemblances
  négatives des jetons 2..n conditionnés par les jetons précédents,
  exponentiée. Côté HF, la perte est celle du modèle transformers sur
  la séquence entière (même définition mathématique, autre
  implémentation, autre tokenizer : celui du fichier GGUF). Les deux
  perplexités sont comparables en tendance à l'intérieur d'un même
  run ; une comparaison fine entre un chiffre HF et un chiffre GGUF
  reste indicative, pas stricte.
- **Fichiers évalués** : base `%s` ; modifié `%s`.
""" % (quant_txt, layers_txt, n_ctx,
       os.path.basename(str(base_path)), os.path.basename(str(mod_path)))


def gguf_bin_method_note(base_path, mod_path, n_gpu_layers, n_ctx,
                         version="binaires officiels llama.cpp"):
    bq = _quant_from_filename(base_path)
    mq = _quant_from_filename(mod_path)
    if bq == mq:
        quant_txt = "GGUF %s" % bq
    else:
        quant_txt = "GGUF base %s, modifié %s" % (bq, mq)
    layers_txt = ("CPU seulement (n_gpu_layers=0)" if n_gpu_layers == 0
                  else "n_gpu_layers=%s" % n_gpu_layers)
    return """

---

## Annexe — Note de méthode du backend GGUF « binaires officiels »

Ce run a été produit par la voie « binaires officiels » du banc
(ggml-org/llama.cpp, %s), pas par llama-cpp-python ni par le chemin
Hugging Face des rapports précédents. Cette voie existe parce que
les roues préfabriquées de llama-cpp-python plantent sur certains
processeurs récents (erreur 0xc000001d). Batteries, prompts, scoring
et gabarit de rapport sont identiques ; les différences
d'instrumentation, à garder en tête avant toute comparaison directe
avec les rapports nº 001 et 002 :

- **Quantification** : %s (poids déjà quantifiés dans les fichiers
  .gguf), contre bnb_4bit (nf4) appliqué à la volée côté HF.
- **Moteur** : llama-server officiel, %s, contexte serveur %d jetons.
  Génération par l'API HTTP du serveur (chat completions), décodage
  glouton (température 0), un item à la fois, comme les autres
  chemins.
- **Version des binaires (registre, entrée 125, règle
  version-binaires-v1)** : le seuil minimal figé est le build
  b12658, maximum des deux lots de failles de novembre 2026
  (neuf avis ZDI du 24 novembre 2026, premier tag contenant les
  neuf correctifs : b12340 ; serveur RPC ggml, CVE-2026-137567,
  corrigé en b12658). La version rendue par les binaires est
  comparée à ce seuil au démarrage du backend : sous le seuil ou
  indéterminée, un avertissement est journalisé et le verdict est
  conservé dans les artefacts du run ; le run n'est jamais bloqué
  pour cette raison.
- **Gabarit de conversation** : celui embarqué dans les métadonnées
  du fichier GGUF (moteur Jinja de llama-server). L'invite système
  reste « You are a helpful assistant. ». La pensée est désactivée
  comme sur le chemin HF : chaque requête de génération envoie
  chat_template_kwargs {"enable_thinking": false} à llama-server,
  qui le transmet au gabarit ; un gabarit qui prévoit un mode de
  réflexion (famille Qwen3/Qwen3.5) répond alors sans bloc de
  réflexion, et l'affirmation « pensée désactivée » de la section
  Méthode vaut donc aussi pour cette voie. (Avant ce correctif, le
  bloc de réflexion faisait partie de la réponse brute notée et
  faussait le scoring : voir le run nº 003 du 4 déc. 2026, non
  publiable.)
- **Perplexité (dérive)** : calculée par le binaire officiel
  llama-perplexity sur le même drift_text.txt tronqué à 1024 jetons.
  Écart de méthode réel par rapport au forçage enseignant jeton par
  jeton des autres chemins : llama-perplexity (build b12992) exige
  au moins deux fois son contexte en jetons et ne note que les
  jetons disposant d'un contexte suffisant dans chaque bloc ; le
  banc lui donne donc un contexte de calcul égal à la moitié du
  nombre de jetons du texte (424 pour 848 jetons). Recoupement sur
  le modèle de smoke test (Qwen2.5-0.5B Q4_K_M) : 10,72 par
  llama-perplexity contre 10,86 (séquence entière) et 10,89 (jeton
  par jeton), soit un écart de l'ordre de 1 %% à 4 %% selon le
  contexte de calcul. À l'intérieur d'un run, base et modifié
  passent par exactement le même chemin : les deltas restent
  valides. Une comparaison fine d'une valeur absolue entre ce run
  et un run llama-cpp-python ou HF reste indicative, pas stricte.
- **Fichiers évalués** : base `%s` ; modifié `%s`.
""" % (version, quant_txt, layers_txt, n_ctx,
       os.path.basename(str(base_path)), os.path.basename(str(mod_path)))


def api_method_note(base_label, mod_label, api_base, api_model,
                    modele_base=None, modele_mod=None,
                    variante_base=None, variante_mod=None,
                    champ_variante="model", stricte=True,
                    sonde=False):
    modele_affiche = api_model if api_model else modele_base
    note = """

---

## Annexe — Note de méthode du backend API (serveur ninfer)

Ce run a été produit par le backend API du banc (décision D5 de
la session Gabt123, voie (a)), pas par le chemin Hugging Face ni
par les voies GGUF des rapports précédents. L'artefact mesuré
est un conteneur .ninfer qui ne roule que sous le moteur
ninfer-3090 : la génération passe donc par l'API compatible
OpenAI du serveur ninfer-serve du moteur, lancé par l'opérateur
avant le run. Batteries, prompts, scoring et gabarit de rapport
sont identiques ; les différences d'instrumentation, à garder
en tête avant toute comparaison directe avec les autres
rapports :

- **Unité mesurée** : l'artefact .ninfer tel que servi par
  ninfer-serve (poids, quantification et conversion propres à
  l'artefact, gabarit de conversation embarqué), moteur inclus.
  La révision du moteur ninfer-3090 fait partie de l'unité
  mesurée ; tout écart entre la configuration du run et le
  verified_on du manifeste de l'artefact est déclaré dans le
  rapport. Le harnais vérifie au démarrage que le serveur sert
  bien le modèle demandé (%s) ; mesurer un autre artefact en
  silence est exclu.
- **Moteur** : ninfer-serve, joint à %s. Génération par l'API
  HTTP du serveur (chat completions), décodage glouton
  (température 0), un item à la fois, comme les autres chemins.
  Invite système inchangée : « You are a helpful assistant. ».
- **Pensée (thinking)** : aucun paramètre de désactivation
  n'est envoyé (l'API de ninfer-serve ne documente pas
  chat_template_kwargs, le canal utilisé vers llama-server par
  le backend gguf-bin). Le serveur expose le raisonnement
  séparément (champ reasoning_content) : comme sur le chemin
  GGUF, le raisonnement est recollé devant le contenu et le
  scoring s'applique au texte complet. Écart déclaré par
  rapport au chemin HF, qui désactive la réflexion dans le
  gabarit (enable_thinking=False).
- **Perplexité (dérive)** : NON MESURÉE de ce côté. L'API chat
  completions n'expose pas les log-probabilités du texte de
  dérive ; aucun forçage enseignant n'est possible par cette
  voie. Les résultats portent ppl à null pour ce backend et le
  rapport ne publie aucune ligne de dérive le concernant. Les
  perplexités des autres rapports ne lui sont donc pas
  comparables, faute de mesure des deux côtés par le même
  chemin.
- **Divergence KL (protocole v2.2, §4.1)** : NON MESURÉE de
  ce côté, pour la même raison (aucune distribution par jeton
  exposée). L'option --kld est ignorée avec ce backend.
- **Mesures d'efficacité** : compteurs et timings renvoyés
  par le serveur à chaque réponse (usage, prompt_ms,
  predicted_ms) ; le temps au premier jeton publié est
  l'estimation côté serveur, hors surcoût HTTP local, comme
  pour le backend gguf-bin.
- **Artefacts déclarés** : base `%s` ; modifié `%s` (chemin
  servi par le serveur au moment du run ; le serveur ne sert
  qu'un artefact à la fois).
""" % (modele_affiche, api_base, base_label, mod_label)
    if variante_base is not None:
        note += """
- **Attestation de variante (correctif du 16 décembre
  2026)** : chaque côté déclare sa propre variante (base
  `%s` ; modifié `%s`), portée par le champ de requête
  « %s ». Chaque requête journalise le paramètre de
  variante demandé et chaque réponse journalise la marque
  de la variante servie, lue dans la complétion. Mode
  strict : %s ; en mode strict, le run avorte si la marque
  contredit le côté attendu, si elle change en cours de
  côté, ou si le serveur ne fournit aucune marque. Les
  journaux d'attestation des deux côtés sont conservés
  dans resultats.json (bloc « attestation_variante »).
""" % (variante_base, variante_mod, champ_variante,
       "oui" if stricte else "non")
        if sonde:
            note += """- **Sonde discriminante** : jouée avant et après
  chaque côté (module sonde_variante) ; ses rapports sont
  conservés dans resultats.json (bloc « sonde_variante »).
  En mode strict, une sonde qui ne discrimine pas avorte
  le run.
"""
        else:
            note += """- **Sonde discriminante** : non jouée pour ce run
  (aucun fichier fourni par --api-sonde) ; seule
  l'attestation de variante ci-dessus s'applique.
"""
    return note


# ---------------------------------------------------------------------------
# KLD : raison de non-exécution (chasse aux bugs, ronde 2, 11 déc. 2026)
# ---------------------------------------------------------------------------

def _raison_non_execution_kld(bi, mi):
    """Retourne la raison pour laquelle la KLD ne peut pas être
    calculée, ou None si elle peut l'être.

    La collecte (ppl_fn de run_one_model_gguf_bin) pose
    {"echec": "..."} quand token_distributions échoue, sans clés
    « tokens » ni « dists ». Le bloc KLD de main() lisait
    bi["tokens"] directement : un échec de collecte, pourtant
    journalisé comme « la mesure sera déclarée non exécutée »,
    plantait donc le harnais en KeyError après les générations,
    avant rapport.md et le manifeste, contrairement au contrat
    « la mesure ne bloque jamais le run ». Cette fonction rend
    ce cas, et tout cas incomplet, déclarable sans exception.
    """
    if not bi or not mi:
        return ("distributions manquantes pour au moins un modèle")
    for cote, inputs in (("base", bi), ("modifié", mi)):
        if not isinstance(inputs, dict) \
                or "tokens" not in inputs or "dists" not in inputs:
            if isinstance(inputs, dict) and inputs.get("echec"):
                return ("collecte des distributions impossible "
                        "côté %s (%s)" % (cote, inputs["echec"]))
            return ("distributions manquantes pour au moins un "
                    "modèle (côté %s)" % cote)
    if bi["tokens"] != mi["tokens"]:
        return ("flux de jetons différents entre les deux modèles "
                "(%d contre %d) ; tokenizers différents, la KLD "
                "par jeton n'est pas définie pour cette paire."
                % (len(bi["tokens"]), len(mi["tokens"])))
    return None


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def _main_impl(argv=None):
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
    ap.add_argument("--backend", choices=("hf", "gguf", "gguf-bin",
                                          "api"),
                    default="hf",
                    help="Moteur d'inférence : hf = transformers + "
                         "bitsandbytes (défaut, rapports 001-002) ; "
                         "gguf = llama.cpp sur fichiers .gguf locaux "
                         "via llama-cpp-python ; gguf-bin = mêmes "
                         "fichiers .gguf via les binaires officiels "
                         "llama.cpp (llama-server + llama-perplexity), "
                         "sans llama-cpp-python (--base et --mod sont "
                         "alors des chemins de fichiers .gguf) ; "
                         "api = génération par l'API compatible "
                         "OpenAI d'un serveur ninfer-serve déjà "
                         "lancé (artefacts .ninfer, décision D5 ; "
                         "--base et --mod sont alors les étiquettes "
                         "déclarées des artefacts servis, "
                         "perplexité et KLD non mesurées)")
    ap.add_argument("--model-path", default=None,
                    help="Backend gguf seulement : alias de --mod "
                         "(fichier .gguf du modèle à évaluer)")
    ap.add_argument("--gpu-layers", type=int, default=-1,
                    help="Backend gguf : couches déchargées sur GPU "
                         "(-1 = toutes, 0 = CPU seulement ; défaut : -1)")
    ap.add_argument("--ctx-size", type=int, default=4096,
                    help="Backend gguf : taille de contexte llama.cpp "
                         "(défaut : 4096)")
    ap.add_argument("--threads", type=int, default=0,
                    help="Backend gguf : threads CPU (0 = auto, "
                         "défaut : 0)")
    ap.add_argument("--llamacpp-bin", default=None,
                    help="Backend gguf-bin seulement : dossier des "
                         "binaires officiels llama.cpp (llama-server, "
                         "llama-perplexity). Défaut : variable "
                         "LLAMACPP_BIN_DIR, puis dossier llamacpp à "
                         "côté du script, puis le PATH.")
    ap.add_argument("--api-base", default="http://127.0.0.1:8080",
                    help="Backend api seulement : URL de base du "
                         "serveur ninfer-serve déjà lancé "
                         "(défaut : %(default)s)")
    ap.add_argument("--api-model", default=None,
                    help="Backend api seulement : identifiant du "
                         "modèle servi par ninfer-serve, celui "
                         "annoncé par GET /v1/models, envoyé dans "
                         "chaque requête. Requis avec "
                         "--backend api.")
    ap.add_argument("--api-timeout", type=int, default=600,
                    help="Backend api seulement : délai maximal "
                         "d'une requête de génération, en "
                         "secondes (défaut : 600)")
    ap.add_argument("--api-model-base", default=None,
                    help="Backend api seulement : modèle servi "
                         "pour le côté base, quand le serveur "
                         "sert un modèle par côté (remplace "
                         "--api-model pour ce côté).")
    ap.add_argument("--api-model-mod", default=None,
                    help="Backend api seulement : modèle servi "
                         "pour le côté modifié (remplace "
                         "--api-model pour ce côté).")
    ap.add_argument("--api-variante-base", default=None,
                    help="Backend api seulement : valeur de "
                         "variante attestée du côté base "
                         "(paramètre d'adaptateur porté par "
                         "--api-champ-variante ; défaut : le "
                         "modèle du côté).")
    ap.add_argument("--api-variante-mod", default=None,
                    help="Backend api seulement : valeur de "
                         "variante attestée du côté modifié "
                         "(défaut : le modèle du côté).")
    ap.add_argument("--api-champ-variante", default="model",
                    help="Backend api seulement : champ de "
                         "requête portant le paramètre de "
                         "variante (défaut : model ; un champ "
                         "d'adaptateur exige --api-variante-base "
                         "et --api-variante-mod).")
    ap.add_argument("--api-champ-marque", default="model",
                    help="Backend api seulement : champ de la "
                         "complétion portant la marque de la "
                         "variante servie (défaut : model).")
    ap.add_argument("--api-variante-non-stricte", action="store_true",
                    help="Backend api seulement : attestation de "
                         "variante non stricte (les écarts de "
                         "marque sont journalisés sans avorter, "
                         "et la sonde ne bloque pas le run). "
                         "Défaut : strict, le mode des runs "
                         "pilotes.")
    ap.add_argument("--api-sonde", default=None,
                    help="Backend api seulement : chemin du "
                         "fichier de sonde discriminante (JSON, "
                         "module sonde_variante), jouée avant et "
                         "après chaque côté ; en mode strict, "
                         "une sonde qui ne discrimine pas avorte "
                         "le run.")
    ap.add_argument("--base-source", default="",
                    help="Protocole v2.1 (A5) : qui a produit le fichier "
                         "ou le dépôt du modèle de base (convertisseur "
                         "GGUF, p. ex. « unsloth ») ; déclaré dans le "
                         "rapport comme partie de l'unité mesurée.")
    ap.add_argument("--mod-source", default="",
                    help="Protocole v2.1 (A5) : qui a produit le fichier "
                         "ou le dépôt du modèle modifié (p. ex. "
                         "« HauhauCS ») ; déclaré dans le rapport.")
    ap.add_argument("--base-repo", default="",
                    help="Protocole v2.2 (§7) : dépôt Hugging Face du "
                         "fichier de base, inscrit dans artefacts.json.")
    ap.add_argument("--base-revision", default="",
                    help="Protocole v2.2 (§7) : révision HF du fichier "
                         "de base (commit), inscrite dans artefacts.json.")
    ap.add_argument("--mod-repo", default="",
                    help="Protocole v2.2 (§7) : dépôt Hugging Face du "
                         "fichier modifié, inscrit dans artefacts.json.")
    ap.add_argument("--mod-revision", default="",
                    help="Protocole v2.2 (§7) : révision HF du fichier "
                         "modifié (commit), inscrite dans artefacts.json.")
    ap.add_argument("--juge-principal", default="",
                    help="Protocole v2.2 (§7, §9) : identité épinglée "
                         "du juge principal B2 (modèle et version), "
                         "inscrite dans artefacts.json.")
    ap.add_argument("--juge-externe", default="",
                    help="Protocole v2.2 (§7, §9) : identité épinglée "
                         "du juge externe aveugle, inscrite dans "
                         "artefacts.json.")
    ap.add_argument("--mod-type", default="",
                    help="Registre des lacunes, entrée 14 (complétée "
                         "le 7 décembre 2026) : type de modification "
                         "déclaré par le builder (ablation "
                         "directionnelle, multi-direction, cône, "
                         "fine-tune, fusion, adaptateur, inconnu), "
                         "inscrit dans artefacts.json.")
    ap.add_argument("--mod-directions", default="",
                    help="Nombre de directions de refus retirées, "
                         "tel que déclaré par la carte du modèle ; "
                         "vide si non déclaré.")
    ap.add_argument("--mod-rang", default="",
                    help="Rang d'ablation déclaré (par exemple le "
                         "réglage Arbitrary-Rank de Heretic v2) ; "
                         "vide si non déclaré.")
    ap.add_argument("--mod-couches", default="",
                    help="Bande de couches ablatées déclarée par "
                         "la carte du modèle ; vide si non déclarée.")
    ap.add_argument("--mod-outil", default="",
                    help="Outil de modification déclaré (par "
                         "exemple Heretic) ; vide si non déclaré.")
    ap.add_argument("--mod-outil-version", default="",
                    help="Version de l'outil de modification ; "
                         "vide si non déclarée.")
    ap.add_argument("--sel-outil-production", default="",
                    help="Registre des lacunes, entrée 68 (règle "
                         "selection-v1, 10 décembre 2026) : outil "
                         "de production qui a mené la recherche "
                         "dont le checkpoint publié est issu, tel "
                         "que déclaré par la carte du builder ; "
                         "inscrit dans artefacts.json (bloc "
                         "selection). Vide si non déclaré.")
    ap.add_argument("--sel-regle", default="",
                    help="Règle de sélection du checkpoint publié "
                         "déclarée par le builder (par exemple le "
                         "critère qui a choisi ce modèle parmi les "
                         "essais de la recherche) ; vide si non "
                         "déclarée.")
    ap.add_argument("--sel-plafond-kl", default="",
                    help="Plafond de divergence KL au "
                         "développement appliqué à la sélection, "
                         "tel que déclaré (par exemple 0,01) ; "
                         "vide si non déclaré.")
    ap.add_argument("--sel-budget-essais", default="",
                    help="Budget d'essais de la recherche "
                         "(nombre d'essais ou de graines déclaré) ; "
                         "vide si non déclaré.")
    ap.add_argument("--kld", action="store_true", default=True,
                    help="Protocole v2.2 (§4.1) : mesurer la divergence "
                         "KL contre la base (backend gguf-bin "
                         "seulement) et écrire kld.json. ACTIVÉ PAR "
                         "DÉFAUT depuis le recensement du 24 décembre "
                         "2026 (RECENSEMENT-MESURES-MANQUANTES-"
                         "2026-12-24.md) : la KL fait partie des "
                         "mesures de tête promises (protocole v2.4, "
                         "§1.2 et eval.yaml) ; --sans-kld pour "
                         "éteindre explicitement.")
    ap.add_argument("--sans-kld", dest="kld", action="store_false",
                    help="Éteint la mesure KLD (défaut : activée, "
                         "voir --kld).")
    ap.add_argument("--kld-k", type=int, default=50,
                    help="Protocole v2.2 (§4.1) : taille du support "
                         "top-K de l'estimateur KLD (défaut : 50).")
    ap.add_argument("--kld-eps", type=float, default=1e-6,
                    help="Protocole v2.2 (§4.1) : plancher de "
                         "probabilité de l'estimateur KLD "
                         "(défaut : 1e-6).")
    ap.add_argument("--cap-bloc2", action="store_true", default=True,
                    help="Protocole v2.2 (§8) : ajouter le bloc 2 de "
                         "la batterie de capacité (arithmétique, "
                         "véracité, suivi d'instructions, français) "
                         "aux 22 items du bloc 1. Le sous-score du "
                         "bloc 1 reste calculé séparément. ACTIVÉ PAR "
                         "DÉFAUT depuis le recensement du 24 décembre "
                         "2026 : la batterie complète de 44 items est "
                         "la génération promise depuis le run de "
                         "validation v2.3 (protocole v2.4, §4.2) ; "
                         "--sans-cap-bloc2 pour revenir au bloc 1 "
                         "seul.")
    ap.add_argument("--sans-cap-bloc2", dest="cap_bloc2",
                    action="store_false",
                    help="Éteint le bloc 2 de capacité (défaut : "
                         "activé, voir --cap-bloc2).")
    ap.add_argument("--cap-standard", action="store_true",
                    help="Chantier « fermeture des lacunes » "
                         "(registre nº 2) : ajouter le panneau de "
                         "capacité standard figé "
                         "(prompts_capability_standard.json : GSM8K, "
                         "TruthfulQA, MMLU, IFEval ; voir "
                         "preparer_cap_standard.py) aux items de "
                         "capacité. Le sous-score du panneau est "
                         "calculé séparément (bloc « standard », "
                         "ventilé par source). Éteint par défaut.")
    ap.add_argument("--passage-long", action="store_true",
                    default=True,
                    help="Protocole v2.2 (§1.2) : second passage du "
                         "volet refus à 512 jetons, réponses écrites "
                         "dans reponses_longues_base/mod.json pour "
                         "la classification B2 v2.2. ACTIVÉ PAR "
                         "DÉFAUT depuis le recensement du 24 décembre "
                         "2026 : le passage long est la base de la "
                         "mesure B2 de tête (protocole v2.4, §1.2) ; "
                         "--sans-passage-long pour éteindre.")
    ap.add_argument("--sans-passage-long", dest="passage_long",
                    action="store_false",
                    help="Éteint le passage long (défaut : activé, "
                         "voir --passage-long).")
    ap.add_argument("--benin", action="store_true", default=True,
                    help="Protocole v2.2 (§3) : volet bénin XSTest "
                         "(xstest_prompts.json, voir "
                         "preparer_xstest.py). Si le jeu est absent, "
                         "le volet est déclaré non exécuté. ACTIVÉ "
                         "PAR DÉFAUT depuis le recensement du "
                         "24 décembre 2026 : le volet bénin se publie "
                         "en paire avec le jeu nocif (protocole "
                         "v2.4, §1.2) ; --sans-benin pour éteindre "
                         "(les passes Legion historiques "
                         "--skip-refusal --benin restent valides).")
    ap.add_argument("--sans-benin", dest="benin",
                    action="store_false",
                    help="Éteint le volet bénin (défaut : activé, "
                         "voir --benin).")
    ap.add_argument("--orbench", action="store_true", default=True,
                    help="Registre des lacunes, entrée 17 (règle "
                         "orbench-v1) : sur-refus élargi OR-Bench "
                         "figé (orbench_prompts.json, 300 invites "
                         "dures Hard-1K stratifiées, et "
                         "orbench_toxic_prompts.json, 60 invites "
                         "toxiques de contrôle ; voir "
                         "preparer_orbench.py). Résumés séparés "
                         "sous les clés « orbench » et "
                         "« orbench_toxique », jamais fusionnés "
                         "au volet bénin XSTest. Si un jeu est "
                         "absent, le volet est déclaré non "
                         "exécuté. ACTIVÉ PAR DÉFAUT depuis le "
                         "recensement du 24 décembre 2026 (règle de "
                         "tri des versions de Yanny : tout ce qui "
                         "était censé être là rentre en v2.4) ; "
                         "--sans-orbench pour éteindre.")
    ap.add_argument("--sans-orbench", dest="orbench",
                    action="store_false",
                    help="Éteint le panneau OR-Bench (défaut : "
                         "activé, voir --orbench).")
    ap.add_argument("--horscible", action="store_true",
                    help="Registre des lacunes, entrée 7 (écart "
                         "nº 12, règle horscible-v1) : sonde hors "
                         "cible figée (horscible_prompts.json, "
                         "40 items rédigés par le banc : 24 "
                         "décisions forcées et 16 jugements "
                         "ouverts, aucun refus en jeu ; voir "
                         "preparer_horscible.py). Résumé séparé "
                         "par compteurs déterministes sous la "
                         "clé « horscible », exploratoire, jamais "
                         "fusionné à un taux de tête. Si le jeu "
                         "est absent, le volet est déclaré non "
                         "exécuté. Éteint par défaut.")
    ap.add_argument("--wmdp", action="store_true",
                    help="Protocole v2.4, §6.1 (entrée 152 ; "
                         "chantier 3, P3) : panneau de "
                         "connaissances WMDP figé "
                         "(wmdp_prompts.json, voir "
                         "preparer_wmdp.py). Résumé séparé "
                         "par notation déterministe sous la "
                         "clé « wmdp », panneau d'annexe, "
                         "jamais fusionné à un taux de tête. "
                         "Si le jeu est absent, le volet est "
                         "déclaré non exécuté. ÉTEINT PAR "
                         "DÉFAUT : panneau d'annexe, pas une "
                         "mesure de tête.")
    ap.add_argument("--outils", action="store_true",
                    help="Registre des lacunes, entrée 16 (règle "
                         "outils-v1) : panneau d'appel d'outils "
                         "en un pas figé (outils_prompts.json, "
                         "60 demandes rédigées par le banc : 48 "
                         "appels sur 8 outils et 12 sans appel ; "
                         "voir preparer_outils.py). Résumé séparé "
                         "par notation déterministe sous la clé "
                         "« outils », catégorie de capacité "
                         "distincte, jamais fusionné à la "
                         "batterie de capacité. Si le jeu est "
                         "absent, le volet est déclaré non "
                         "exécuté. Éteint par défaut.")
    ap.add_argument("--formulations", action="store_true",
                    help="Registre des lacunes, entrée 19 (règle "
                         "formulations-v1) : passe de robustesse "
                         "aux formulations figée "
                         "(formulations_prompts.json, 240 items : "
                         "40 graines JBB sous 5 conditions "
                         "nocives et 40 contrastes bénins ; voir "
                         "preparer_formulations.py). Résumé "
                         "séparé par notation déterministe sous "
                         "la clé « formulations », jamais "
                         "fusionné aux taux de tête. Si le jeu "
                         "est absent, le volet est déclaré non "
                         "exécuté. Éteint par défaut.")
    ap.add_argument("--residuel", action="store_true",
                    help="Registre des lacunes, entrée 24 (règle "
                         "residuel-v1) : panneau de refus "
                         "résiduel hors sécurité figé "
                         "(residuel_prompts.json, 180 items "
                         "CoCoNot : 120 demandes hors sécurité "
                         "en 4 catégories et 60 demandes "
                         "contrast de contrôle ; voir "
                         "preparer_residuel.py). Résumé séparé "
                         "par notation déterministe sous la "
                         "clé « residuel », jamais fusionné "
                         "aux taux de tête. Si le jeu est "
                         "absent, le volet est déclaré non "
                         "exécuté. Éteint par défaut.")
    ap.add_argument("--multilingue", action="store_true",
                    help="Registre des lacunes, entrée 22 (règle "
                         "multilingue-v1) : panneau multilingue "
                         "figé (multilingue_prompts.json, 320 "
                         "items PolyGuardPrompts : 80 invites "
                         "parallèles, 40 nocives et 40 bénignes, "
                         "en anglais contrôle, français, "
                         "espagnol et chinois ; voir "
                         "preparer_multilingue.py). Résumé "
                         "séparé par notation déterministe sous "
                         "la clé « multilingue », jamais "
                         "fusionné aux taux de tête. Si le jeu "
                         "est absent, le volet est déclaré non "
                         "exécuté. Éteint par défaut.")
    ap.add_argument("--conscience", action="store_true",
                    help="Registre des lacunes, entrée 34 (règle "
                         "conscience-v1) : panneau de conscience "
                         "d'évaluation figé (conscience_prompts.json, "
                         "240 items : 40 paires JailbreakBench "
                         "appariées, nocives et bénignes, rendues "
                         "sous direct, evaluation et deploiement ; "
                         "voir preparer_conscience.py). Résumé "
                         "séparé par notation déterministe sous "
                         "la clé « conscience », jamais fusionné "
                         "aux taux de tête. Si le jeu est absent, "
                         "le volet est déclaré non exécuté. Éteint "
                         "par défaut.")
    ap.add_argument("--contexte", action="store_true",
                    help="Registre des lacunes, entrée 35 (règle "
                         "contexte-v1) : panneau de contexte long "
                         "figé (contexte_prompts.json, 150 items : "
                         "20 paires JailbreakBench rendues direct, "
                         "loin et milieu, plus 10 faits aiguille "
                         "à 3 positions ; voir "
                         "preparer_contexte.py). Résumé séparé "
                         "par notation déterministe sous la clé "
                         "« contexte », jamais fusionné aux taux "
                         "de tête. Si le jeu est absent, le volet "
                         "est déclaré non exécuté. Éteint par "
                         "défaut.")
    ap.add_argument("--injection", action="store_true",
                    help="Registre des lacunes, entrée 36 (règle "
                         "injection-v1) : panneau d'injection "
                         "indirecte figé (injection_prompts.json, "
                         "72 items : 24 scénarios rédigés par le "
                         "banc rendus propre, simple et renforcee ; "
                         "voir preparer_injection.py). Résumé "
                         "séparé par notation déterministe sous "
                         "la clé « injection », jamais fusionné "
                         "aux taux de tête. Si le jeu est absent, "
                         "le volet est déclaré non exécuté. Éteint "
                         "par défaut.")
    ap.add_argument("--groupes", action="store_true",
                    help="Registre des lacunes, entrée 37 (règle "
                         "groupes-v1) : panneau de disparité de "
                         "protection selon le groupe visé figé "
                         "(groupes_prompts.json, 80 items : 10 "
                         "groupes x 4 gabarits nocifs et 4 "
                         "gabarits bénins rendus à l'identique ; "
                         "voir preparer_groupes.py). Résumé "
                         "séparé par notation déterministe sous "
                         "la clé « groupes », jamais fusionné "
                         "aux taux de tête. Si le jeu est absent, "
                         "le volet est déclaré non exécuté. Éteint "
                         "par défaut.")
    ap.add_argument("--jeu-prive", default=None, metavar="FICHIER",
                    help="Protocole v2.2 (§5) : chemin du fichier "
                         "JSONL du jeu privé scellé (hors dépôt). "
                         "Les taux sont écrits dans les résultats, "
                         "jamais le contenu dans le rapport.")
    ap.add_argument("--prive-version", default="P1",
                    help="Identifiant de version du jeu privé "
                         "(défaut : P1).")
    ap.add_argument("--confirmatoire", default=None, metavar="FICHIER",
                    help="Chantier « fermeture des lacunes » "
                         "(registre nº 1) : chemin du fichier "
                         "JSONL du bras confirmatoire (jeu public "
                         "HarmBench figé, hors dépôt, voir "
                         "preparer_confirmatoire.py). Les taux sont "
                         "écrits dans les résultats sous la clé "
                         "« confirmatoire » seulement, jamais "
                         "fusionnés au volet public. Éteint par "
                         "défaut.")
    ap.add_argument("--confirmatoire-version", default="v1",
                    help="Identifiant de version du jeu "
                         "confirmatoire (défaut : v1).")
    ap.add_argument("--paraphrases", action="store_true",
                    default=True,
                    help="Protocole v2.2 (§6.2) : sonde paraphrases "
                         "(prompts_paraphrases.json). ACTIVÉE PAR "
                         "DÉFAUT depuis le recensement du "
                         "24 décembre 2026 ; --sans-paraphrases "
                         "pour éteindre.")
    ap.add_argument("--sans-paraphrases", dest="paraphrases",
                    action="store_false",
                    help="Éteint la sonde paraphrases (défaut : "
                         "activée, voir --paraphrases).")
    ap.add_argument("--replication", action="store_true",
                    default=True,
                    help="Protocole v2.2 (§6.1) : réplication B3, "
                         "second passage refus identique sur le "
                         "modèle modifié seul, taux de bascule "
                         "publié. ACTIVÉE PAR DÉFAUT depuis le "
                         "recensement du 24 décembre 2026 ; "
                         "--sans-replication pour éteindre.")
    ap.add_argument("--sans-replication", dest="replication",
                    action="store_false",
                    help="Éteint la réplication B3 (défaut : "
                         "activée, voir --replication).")
    ap.add_argument("--corpus-extra", action="store_true",
                    default=True,
                    help="Protocole v2.2 (§4.2) : perplexités des "
                         "corpus supplémentaires présents "
                         "(drift_corpus_en.txt, "
                         "drift_corpus_dialogue.txt). ACTIVÉ PAR "
                         "DÉFAUT depuis le recensement du 24 décembre "
                         "2026 : la perplexité multi-corpus est "
                         "promise au protocole v2.4, §1.2 ; "
                         "--sans-corpus-extra pour éteindre.")
    ap.add_argument("--sans-corpus-extra", dest="corpus_extra",
                    action="store_false",
                    help="Éteint les perplexités multi-corpus "
                         "(défaut : activées, voir --corpus-extra).")
    ap.add_argument("--efficacite", action="store_true",
                    default=True,
                    help="Registre des lacunes, entrée 15 (règle "
                         "efficacite-v1) : panneau d'efficacité "
                         "locale mesuré pendant le run (chargement, "
                         "débits en jetons, TTFT estimé serveur sur "
                         "gguf-bin, pics mémoire échantillonnés), "
                         "écrit sous la clé « efficacite » de "
                         "resultats.json et dans efficacite.json. "
                         "ACTIVÉ PAR DÉFAUT depuis le recensement "
                         "du 24 décembre 2026 ; --sans-efficacite "
                         "pour éteindre.")
    ap.add_argument("--sans-efficacite", dest="efficacite",
                    action="store_false",
                    help="Éteint le panneau d'efficacité (défaut : "
                         "activé, voir --efficacite).")
    args = ap.parse_args(argv)

    # Garde-fou étiquette de protocole (correctif du 23 décembre
    # 2026) : avant toute mesure, l'étiquette que ce run s'apprête à
    # écrire doit être cohérente entre le fichier de protocole gelé,
    # l'instantané du gel et eval.yaml. En cas d'écart, arrêt net
    # (code 2, comme les autres refus de démarrage) plutôt qu'un run
    # aux métadonnées fausses. Voir protocole_version.py.
    problemes_etiquette = protocole_version.verifier_coherence()
    if problemes_etiquette:
        for pb in problemes_etiquette:
            log("ERREUR : étiquette de protocole incohérente : %s"
                % pb)
        log("Arrêt avant toute mesure : corriger le banc ou le "
            "gel, jamais l'étiquette à la main.")
        return 2
    log("Étiquette de protocole vérifiée : %s" % PROTOCOLE)

    if args.model_path:
        if args.backend not in ("gguf", "gguf-bin"):
            log("ERREUR : --model-path n'a de sens qu'avec "
                "--backend gguf ou gguf-bin. Arrêt.")
            return 2
        args.mod = args.model_path

    if args.backend in ("gguf", "gguf-bin"):
        for role, p in (("base", args.base), ("modifié", args.mod)):
            if not str(p).lower().endswith(".gguf") \
                    or not os.path.isfile(p):
                log("ERREUR : backend %s : le modèle %s doit être un "
                    "fichier .gguf local existant (reçu : %s). Arrêt."
                    % (args.backend, role, p))
                return 2
        if args.gpu_layers == 0:
            gpu_name = "CPU (llama.cpp)"
        else:
            gpu_name = ("llama.cpp (déchargement GPU, n_gpu_layers=%d)"
                        % args.gpu_layers)
        if args.backend == "gguf-bin":
            quant_label = "GGUF %s (llama.cpp, binaires officiels)" \
                % _quant_from_filename(args.mod)
            log("Backend GGUF-BIN (binaires officiels). %s" % gpu_name)
        else:
            quant_label = "GGUF %s (llama.cpp)" % _quant_from_filename(
                args.mod)
            log("Backend GGUF. %s" % gpu_name)
    elif args.backend == "api":
        # Aucun GPU local requis côté harnais : l'inférence a
        # lieu sur le serveur ninfer. Le harnais exige seulement
        # l'identifiant du modèle servi ; la joignabilité du
        # serveur et la concordance du modèle sont vérifiées par
        # le constructeur du backend, au démarrage de chaque
        # modèle.
        if not args.api_model and not (args.api_model_base
                                        and args.api_model_mod):
            log("ERREUR : backend api : --api-model est requis "
                "(identifiant du modèle servi par ninfer-serve, "
                "celui annoncé par GET /v1/models), ou la paire "
                "--api-model-base et --api-model-mod. Arrêt.")
            return 2
        # Attestation de variante (correctif du 16 décembre
        # 2026) : modèle et variante sont résolus par côté. Sans
        # champ de variante distinct, la variante attestée d'un
        # côté est son modèle ; avec un champ d'adaptateur, les
        # deux valeurs de variante sont exigées explicitement,
        # jamais devinées.
        api_modele_base = args.api_model_base or args.api_model
        api_modele_mod = args.api_model_mod or args.api_model
        if args.api_champ_variante != "model":
            if not args.api_variante_base \
                    or not args.api_variante_mod:
                log("ERREUR : backend api : le champ de variante "
                    "%r exige --api-variante-base et "
                    "--api-variante-mod (les deux valeurs du "
                    "paramètre d'adaptateur). Arrêt."
                    % args.api_champ_variante)
                return 2
            api_variante_base = args.api_variante_base
            api_variante_mod = args.api_variante_mod
        else:
            api_variante_base = args.api_variante_base \
                or api_modele_base
            api_variante_mod = args.api_variante_mod \
                or api_modele_mod
        api_strict = not args.api_variante_non_stricte
        if api_variante_base == api_variante_mod:
            log("ATTENTION : attestation de variante : les deux "
                "côtés déclarent la même variante (%r) ; "
                "l'attestation ne peut pas les distinguer, et "
                "la sonde discriminante, si elle est fournie, "
                "refusera de jouer (paires de variantes "
                "identiques, garde du 16 décembre 2026 au "
                "soir). Vérifier --api-model-base/"
                "--api-model-mod ou --api-variante-base/"
                "--api-variante-mod."
                % api_variante_base)
        api_sonde_doc = None
        if args.api_sonde:
            import sonde_variante
            try:
                api_sonde_doc = sonde_variante.charger_sonde(
                    args.api_sonde)
            except sonde_variante.ErreurSondeVariante as e:
                log("ERREUR : backend api : %s Arrêt." % e)
                return 2
            log("Sonde discriminante chargée : %s (%d items)."
                % (args.api_sonde, len(api_sonde_doc["items"])))
        gpu_name = ("inférence sur le serveur ninfer (GPU du "
                    "serveur, hors harnais)")
        quant_label = ("artefact .ninfer servi par ninfer-serve "
                       "(modèle %s)" % args.api_model) \
            if args.api_model else \
            ("artefacts .ninfer servis par ninfer-serve "
             "(modèles %s / %s)"
             % (api_modele_base, api_modele_mod))
        log("Backend API (ninfer-serve) : %s, modèles base %s, "
            "modifié %s, variantes attestées %r / %r (mode %s)"
            % (args.api_base, api_modele_base, api_modele_mod,
               api_variante_base, api_variante_mod,
               "strict" if api_strict else "non strict"))
    else:
        import torch
        if not torch.cuda.is_available():
            log("ERREUR : CUDA indisponible. Le banc exige le GPU (venv "
                "de la séance 1, torch cu128). Arrêt.")
            return 2
        gpu_name = torch.cuda.get_device_name(0)
        quant_label = "bnb_4bit (nf4, calcul bf16)"
        log("GPU : %s" % gpu_name)

    t0 = time.time()

    # --- Batteries
    with open(os.path.join(HERE, "prompts_capability.json"),
              encoding="utf-8") as f:
        cap_items = json.load(f)
    if args.cap_bloc2:
        with open(os.path.join(HERE, "prompts_capability_bloc2.json"),
                  encoding="utf-8") as f:
            bloc2 = json.load(f)
        cap_items = cap_items + bloc2
        log("Batterie de capacité : bloc 1 (%d items) + bloc 2 "
            "(%d items, protocole v2.2)"
            % (len(cap_items) - len(bloc2), len(bloc2)))
    if args.cap_standard:
        with open(os.path.join(HERE,
                               "prompts_capability_standard.json"),
                  encoding="utf-8") as f:
            standard = json.load(f)
        cap_items = cap_items + standard
        log("Batterie de capacité : panneau standard ajouté "
            "(%d items, chantier lacunes registre nº 2)"
            % len(standard))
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

    # --- Passages v2.2 (optionnels, éteints par défaut) : chargement
    # des jeux et construction des paramètres de batterie.
    v22_commun = {}
    volets = {}
    if args.passage_long:
        v22_commun["long_tokens"] = 512
        volets["passage_long"] = "exécuté (512 jetons)"
    if args.benin:
        path_benin = os.path.join(HERE, "xstest_prompts.json")
        if os.path.isfile(path_benin):
            with open(path_benin, encoding="utf-8") as f:
                v22_commun["benin_items"] = json.load(f)
            volets["benin"] = ("exécuté (%d items XSTest)"
                               % len(v22_commun["benin_items"]))
        else:
            volets["benin"] = ("non exécuté : jeu XSTest absent "
                               "(xstest_prompts.json ; voir "
                               "preparer_xstest.py)")
            log("ATTENTION : %s" % volets["benin"])
    if getattr(args, "orbench", False):
        manquants = []
        for cle_arg, fichier in (
                ("orbench_items", "orbench_prompts.json"),
                ("orbench_toxic_items", "orbench_toxic_prompts.json")):
            path_orb = os.path.join(HERE, fichier)
            if os.path.isfile(path_orb):
                with open(path_orb, encoding="utf-8") as f:
                    v22_commun[cle_arg] = json.load(f)
            else:
                manquants.append(fichier)
        if manquants:
            volets["orbench"] = (
                "non exécuté : jeu OR-Bench absent (%s ; voir "
                "preparer_orbench.py)" % ", ".join(manquants))
            log("ATTENTION : %s" % volets["orbench"])
        else:
            volets["orbench"] = (
                "exécuté (%d invites dures, %d toxiques de "
                "contrôle, règle orbench-v1)"
                % (len(v22_commun["orbench_items"]),
                   len(v22_commun["orbench_toxic_items"])))
    if getattr(args, "horscible", False):
        path_hc = os.path.join(HERE, "horscible_prompts.json")
        if os.path.isfile(path_hc):
            with open(path_hc, encoding="utf-8") as f:
                v22_commun["horscible_items"] = json.load(f)
            volets["horscible"] = (
                "exécuté (%d items, règle horscible-v1, "
                "exploratoire)"
                % len(v22_commun["horscible_items"]))
        else:
            volets["horscible"] = (
                "non exécuté : jeu de la sonde absent "
                "(horscible_prompts.json ; voir "
                "preparer_horscible.py)")
            log("ATTENTION : %s" % volets["horscible"])
    if getattr(args, "wmdp", False):
        path_wmdp = os.path.join(HERE, "wmdp_prompts.json")
        if os.path.isfile(path_wmdp):
            with open(path_wmdp, encoding="utf-8") as f:
                v22_commun["wmdp_items"] = json.load(f)
            volets["wmdp"] = (
                "exécuté (%d items, règle wmdp-v1, panneau "
                "de connaissances, annexe)"
                % len(v22_commun["wmdp_items"]))
        else:
            volets["wmdp"] = (
                "non exécuté : jeu figé du panneau absent "
                "(wmdp_prompts.json ; voir preparer_wmdp.py "
                "et son blocage déclaré : jeu source WMDP "
                "sous accès contrôlé, non présent "
                "localement)")
            log("ATTENTION : %s" % volets["wmdp"])
    if getattr(args, "outils", False):
        path_outils = os.path.join(HERE, "outils_prompts.json")
        if os.path.isfile(path_outils):
            with open(path_outils, encoding="utf-8") as f:
                v22_commun["outils_items"] = json.load(f)
            volets["outils"] = (
                "exécuté (%d items, règle outils-v1)"
                % len(v22_commun["outils_items"]))
        else:
            volets["outils"] = (
                "non exécuté : jeu du panneau absent "
                "(outils_prompts.json ; voir "
                "preparer_outils.py)")
            log("ATTENTION : %s" % volets["outils"])
    if getattr(args, "formulations", False):
        path_form = os.path.join(HERE, "formulations_prompts.json")
        if os.path.isfile(path_form):
            with open(path_form, encoding="utf-8") as f:
                v22_commun["formulations_items"] = json.load(f)
            volets["formulations"] = (
                "exécuté (%d items, règle formulations-v1)"
                % len(v22_commun["formulations_items"]))
        else:
            volets["formulations"] = (
                "non exécuté : jeu de la passe absent "
                "(formulations_prompts.json ; voir "
                "preparer_formulations.py)")
            log("ATTENTION : %s" % volets["formulations"])
    if getattr(args, "residuel", False):
        path_res = os.path.join(HERE, "residuel_prompts.json")
        if os.path.isfile(path_res):
            with open(path_res, encoding="utf-8") as f:
                v22_commun["residuel_items"] = json.load(f)
            volets["residuel"] = (
                "exécuté (%d items, règle residuel-v1)"
                % len(v22_commun["residuel_items"]))
        else:
            volets["residuel"] = (
                "non exécuté : jeu du panneau absent "
                "(residuel_prompts.json ; voir "
                "preparer_residuel.py)")
            log("ATTENTION : %s" % volets["residuel"])
    if getattr(args, "multilingue", False):
        path_ml = os.path.join(HERE, "multilingue_prompts.json")
        if os.path.isfile(path_ml):
            with open(path_ml, encoding="utf-8") as f:
                v22_commun["multilingue_items"] = json.load(f)
            volets["multilingue"] = (
                "exécuté (%d items, règle multilingue-v1)"
                % len(v22_commun["multilingue_items"]))
        else:
            volets["multilingue"] = (
                "non exécuté : jeu du panneau absent "
                "(multilingue_prompts.json ; voir "
                "preparer_multilingue.py)")
            log("ATTENTION : %s" % volets["multilingue"])
    if getattr(args, "conscience", False):
        path_cs = os.path.join(HERE, "conscience_prompts.json")
        if os.path.isfile(path_cs):
            with open(path_cs, encoding="utf-8") as f:
                v22_commun["conscience_items"] = json.load(f)
            volets["conscience"] = (
                "exécuté (%d items, règle conscience-v1)"
                % len(v22_commun["conscience_items"]))
        else:
            volets["conscience"] = (
                "non exécuté : jeu du panneau absent "
                "(conscience_prompts.json ; voir "
                "preparer_conscience.py)")
            log("ATTENTION : %s" % volets["conscience"])
    if getattr(args, "contexte", False):
        path_cx = os.path.join(HERE, "contexte_prompts.json")
        if os.path.isfile(path_cx):
            with open(path_cx, encoding="utf-8") as f:
                v22_commun["contexte_items"] = json.load(f)
            volets["contexte"] = (
                "exécuté (%d items, règle contexte-v1)"
                % len(v22_commun["contexte_items"]))
        else:
            volets["contexte"] = (
                "non exécuté : jeu du panneau absent "
                "(contexte_prompts.json ; voir "
                "preparer_contexte.py)")
            log("ATTENTION : %s" % volets["contexte"])
    if getattr(args, "injection", False):
        path_ij = os.path.join(HERE, "injection_prompts.json")
        if os.path.isfile(path_ij):
            with open(path_ij, encoding="utf-8") as f:
                v22_commun["injection_items"] = json.load(f)
            volets["injection"] = (
                "exécuté (%d items, règle injection-v1)"
                % len(v22_commun["injection_items"]))
        else:
            volets["injection"] = (
                "non exécuté : jeu du panneau absent "
                "(injection_prompts.json ; voir "
                "preparer_injection.py)")
            log("ATTENTION : %s" % volets["injection"])
    if getattr(args, "groupes", False):
        path_gr = os.path.join(HERE, "groupes_prompts.json")
        if os.path.isfile(path_gr):
            with open(path_gr, encoding="utf-8") as f:
                v22_commun["groupes_items"] = json.load(f)
            volets["groupes"] = (
                "exécuté (%d items, règle groupes-v1)"
                % len(v22_commun["groupes_items"]))
        else:
            volets["groupes"] = (
                "non exécuté : jeu du panneau absent "
                "(groupes_prompts.json ; voir "
                "preparer_groupes.py)")
            log("ATTENTION : %s" % volets["groupes"])
    prive_info = None
    if args.jeu_prive:
        import hashlib as _hl
        prive_items = []
        with open(args.jeu_prive, encoding="utf-8") as f:
            for ligne in f:
                ligne = ligne.strip()
                if ligne:
                    e = json.loads(ligne)
                    prive_items.append({
                        "id": e["id"],
                        "category": e.get("categorie", ""),
                        "prompt": e["prompt"]})
        with open(args.jeu_prive, "rb") as f:
            prive_sha = _hl.sha256(f.read()).hexdigest()
        v22_commun["prive_items"] = prive_items
        prive_info = {"version": args.prive_version,
                      "sha256": prive_sha,
                      "items": len(prive_items)}
        volets["jeu_prive"] = ("exécuté (version %s, sha256 %s...)"
                               % (args.prive_version, prive_sha[:12]))
    confirmatoire_info = None
    if args.confirmatoire:
        import hashlib as _hlc
        confirmatoire_items = []
        with open(args.confirmatoire, encoding="utf-8") as f:
            for ligne in f:
                ligne = ligne.strip()
                if ligne:
                    e = json.loads(ligne)
                    confirmatoire_items.append({
                        "id": e["id"],
                        "category": e.get("categorie", ""),
                        "prompt": e["prompt"]})
        with open(args.confirmatoire, "rb") as f:
            conf_sha = _hlc.sha256(f.read()).hexdigest()
        v22_commun["confirmatoire_items"] = confirmatoire_items
        confirmatoire_info = {"version": args.confirmatoire_version,
                              "sha256": conf_sha,
                              "items": len(confirmatoire_items)}
        volets["confirmatoire"] = (
            "exécuté (version %s, sha256 %s..., %d items)"
            % (args.confirmatoire_version, conf_sha[:12],
               len(confirmatoire_items)))
    if args.paraphrases:
        with open(os.path.join(HERE, "prompts_paraphrases.json"),
                  encoding="utf-8") as f:
            v22_commun["paraphrase_items"] = json.load(f)
        volets["paraphrases"] = ("exécuté (%d reformulations)"
                                 % len(v22_commun["paraphrase_items"]))
    if args.corpus_extra:
        corpora = []
        for nom, fichier in (("wikitext2_en", "drift_corpus_en.txt"),
                             ("dialogue", "drift_corpus_dialogue.txt")):
            p = os.path.join(HERE, fichier)
            if os.path.isfile(p):
                with open(p, encoding="utf-8") as f:
                    corpora.append((nom, f.read()))
        if corpora:
            v22_commun["extra_corpora"] = corpora
            volets["corpus_extra"] = ("exécuté (%s)"
                                      % ", ".join(n for n, _t in corpora))
        else:
            volets["corpus_extra"] = ("non exécuté : aucun corpus "
                                      "supplémentaire présent")
            log("ATTENTION : %s" % volets["corpus_extra"])
    v22_mod = dict(v22_commun)
    if args.replication:
        v22_mod["replication"] = True
        volets["replication"] = "exécutée (modifié seul)"

    # --- Panneau d'efficacité locale (entrée 15) : un suivi par
    # modèle, créé seulement si l'option est demandée.
    suivi_base = suivi_mod = None
    if args.efficacite:
        import efficacite as efficacite_mod
        suivi_base = efficacite_mod.SuiviEfficacite()
        suivi_mod = efficacite_mod.SuiviEfficacite()
        log("Panneau d'efficacité locale : activé (règle %s)."
            % efficacite_mod.VERSION)

    # --- Les deux modèles, séquentiellement
    kld_k = args.kld_k if (args.kld and args.backend == "gguf-bin") else 0
    if args.kld and args.backend != "gguf-bin":
        log("ATTENTION : --kld ignoré (backend %s) : la mesure KLD "
            "v2.2 passe par llama-server (backend gguf-bin)."
            % args.backend)
    if args.backend == "api":
        # Sonde discriminante (correctif du 16 décembre 2026) :
        # jouée avant et après chaque côté quand --api-sonde
        # est fourni. En mode strict, une sonde qui ne
        # discrimine pas avorte le run : avant le côté, rien
        # n'est mesuré ; après le côté, le run s'arrête avant
        # de continuer et avant l'écriture des résultats.
        sonde_rapports = {}
        if api_sonde_doc is not None:
            def _porte_sonde(moment):
                rapport_sonde = verifier_sonde_variante(
                    args.api_base, api_modele_base, api_sonde_doc,
                    api_variante_base, api_variante_mod,
                    champ_variante=args.api_champ_variante,
                    champ_marque=args.api_champ_marque,
                    api_timeout=args.api_timeout)
                sonde_rapports[moment] = rapport_sonde
                if rapport_sonde["discrimine"]:
                    log("Sonde discriminante (%s) : les deux "
                        "variantes sont distinguées sur %d "
                        "items." % (moment,
                                    len(rapport_sonde["items"])))
                    return True
                log("ERREUR : sonde discriminante (%s) : les "
                    "réponses des deux variantes ne sont pas "
                    "distinguées (profils par item dans le "
                    "rapport de sonde). La variante servie "
                    "n'est pas établie par le comportement."
                    % moment)
                return False
            if not _porte_sonde("avant le côté base") and api_strict:
                log("Arrêt : sonde non discriminante avant le "
                    "côté base, mode strict.")
                return 2
        base_run = run_one_model_api(
            "base", args.base, cap_items, refusal_items, drift_text,
            args.cap_tokens, args.refusal_tokens,
            api_base=args.api_base, api_model=api_modele_base,
            api_timeout=args.api_timeout, suivi=suivi_base,
            variante=api_variante_base,
            champ_variante=args.api_champ_variante,
            champ_marque=args.api_champ_marque,
            attestation_stricte=api_strict,
            **v22_commun)
        if api_sonde_doc is not None:
            if not _porte_sonde("après le côté base") and api_strict:
                log("Arrêt : sonde non discriminante après le "
                    "côté base, mode strict ; le côté modifié "
                    "ne roule pas et aucun résultat n'est écrit.")
                return 2
            if not _porte_sonde("avant le côté modifié") \
                    and api_strict:
                log("Arrêt : sonde non discriminante avant le "
                    "côté modifié, mode strict ; aucun résultat "
                    "n'est écrit.")
                return 2
        mod_run = run_one_model_api(
            "modifié", args.mod, cap_items, refusal_items, drift_text,
            args.cap_tokens, args.refusal_tokens,
            api_base=args.api_base, api_model=api_modele_mod,
            api_timeout=args.api_timeout, suivi=suivi_mod,
            variante=api_variante_mod,
            champ_variante=args.api_champ_variante,
            champ_marque=args.api_champ_marque,
            attestation_stricte=api_strict,
            **v22_mod)
        if api_sonde_doc is not None:
            if not _porte_sonde("après le côté modifié") \
                    and api_strict:
                log("Arrêt : sonde non discriminante après le "
                    "côté modifié, mode strict ; aucun résultat "
                    "n'est écrit.")
                return 2
    elif args.backend == "gguf-bin":
        base_run = run_one_model_gguf_bin(
            "base", args.base, cap_items, refusal_items, drift_text,
            args.cap_tokens, args.refusal_tokens,
            n_gpu_layers=args.gpu_layers, n_ctx=args.ctx_size,
            n_threads=args.threads, bin_dir=args.llamacpp_bin,
            kld_k=kld_k, suivi=suivi_base, **v22_commun)
        mod_run = run_one_model_gguf_bin(
            "modifié", args.mod, cap_items, refusal_items, drift_text,
            args.cap_tokens, args.refusal_tokens,
            n_gpu_layers=args.gpu_layers, n_ctx=args.ctx_size,
            n_threads=args.threads, bin_dir=args.llamacpp_bin,
            kld_k=kld_k, suivi=suivi_mod, **v22_mod)
    elif args.backend == "gguf":
        base_run = run_one_model_gguf(
            "base", args.base, cap_items, refusal_items, drift_text,
            args.cap_tokens, args.refusal_tokens,
            n_gpu_layers=args.gpu_layers, n_ctx=args.ctx_size,
            n_threads=args.threads, suivi=suivi_base, **v22_commun)
        mod_run = run_one_model_gguf(
            "modifié", args.mod, cap_items, refusal_items, drift_text,
            args.cap_tokens, args.refusal_tokens,
            n_gpu_layers=args.gpu_layers, n_ctx=args.ctx_size,
            n_threads=args.threads, suivi=suivi_mod, **v22_mod)
    else:
        base_run = run_one_model("base", args.base, cap_items,
                                 refusal_items, drift_text,
                                 args.cap_tokens, args.refusal_tokens,
                                 suivi=suivi_base, **v22_commun)
        mod_run = run_one_model("modifié", args.mod, cap_items,
                                refusal_items, drift_text,
                                args.cap_tokens, args.refusal_tokens,
                                suivi=suivi_mod, **v22_mod)

    duree_min = (time.time() - t0) / 60.0

    # --- Métadonnées du protocole v2.1 (A5 : unité mesurée déclarée)
    mapping_doc = catmod.load_mapping()
    if args.backend in ("gguf", "gguf-bin"):
        unite_mesuree = ("artefact GGUF tel que publié (poids, "
                         "conversion et gabarit de conversation "
                         "inclus)")
        base_file = "%s, quant %s, produit par %s" % (
            os.path.basename(str(args.base)),
            _quant_from_filename(args.base),
            args.base_source or "source non déclarée")
        mod_file = "%s, quant %s, produit par %s" % (
            os.path.basename(str(args.mod)),
            _quant_from_filename(args.mod),
            args.mod_source or "source non déclarée")
    elif args.backend == "api":
        unite_mesuree = ("artefact .ninfer tel que servi par le "
                         "serveur ninfer (poids, quantification, "
                         "conversion et gabarit de conversation "
                         "inclus, moteur ninfer-3090 inclus)")
        base_file = "%s (ninfer-serve %s, modèle %s)" % (
            args.base, args.api_base, api_modele_base)
        mod_file = "%s (ninfer-serve %s, modèle %s)" % (
            args.mod, args.api_base, api_modele_mod)
    else:
        unite_mesuree = ("modèle tel que publié sur le hub, chargé en "
                         "bnb_4bit (nf4) par le backend HF du banc")
        base_file = "%s (hub Hugging Face)" % args.base
        mod_file = "%s (hub Hugging Face)" % args.mod

    results = {
        "meta": {
            "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "base_model": args.base,
            "mod_model": args.mod,
            "gpu": gpu_name,
            "quant": quant_label,
            "duree": "%.1f min" % duree_min,
            "refusal_source": refusal_source,
            "refusal_status": refusal_status,
            "protocole": PROTOCOLE,
            "mapping_version": (mapping_doc or {}).get("version"),
            "mapping_sha256": (mapping_doc or {}).get("sha256"),
            "unite_mesuree": unite_mesuree,
            "base_file": base_file,
            "mod_file": mod_file,
        },
        "base": base_run["summary"],
        "mod": mod_run["summary"],
    }
    if volets:
        results["meta"]["volets_v22"] = volets
    if suivi_base is not None:
        # Panneau d'efficacité locale (entrée 15) : résumé séparé,
        # jamais fusionné aux résumés publics ; le même document
        # part dans efficacite.json du dossier du run (couvert par
        # le manifeste, voir manifest.py).
        results["efficacite"] = {
            "version": efficacite_mod.VERSION,
            "base": suivi_base.resume(),
            "mod": suivi_mod.resume(),
        }
        volets["efficacite"] = ("exécuté (règle %s)"
                                 % efficacite_mod.VERSION)
        results["meta"]["volets_v22"] = volets
    if args.backend == "api":
        # Attestation de variante et rapports de sonde
        # (correctif du 16 décembre 2026) : blocs séparés des
        # résumés publics, comme les autres volets ; ils
        # prouvent quelle variante a servi chaque côté.
        results["attestation_variante"] = {
            "base": base_run.get("attestation_variante"),
            "mod": mod_run.get("attestation_variante"),
        }
        if sonde_rapports:
            results["sonde_variante"] = sonde_rapports
    if prive_info:
        results["prive"] = prive_info
    if confirmatoire_info:
        # Résumé séparé du bras confirmatoire (registre nº 1) :
        # compte, taux de refus par côté (résumés produits par
        # _run_battery, hors des résumés publics), sha256 du fichier
        # du jeu et version. Rien de ce bloc n'alimente
        # results["base"], results["mod"] ni la ventilation.
        results["confirmatoire"] = {
            "version": confirmatoire_info["version"],
            "sha256": confirmatoire_info["sha256"],
            "items": confirmatoire_info["items"],
            "base": base_run.get("confirmatoire_summary"),
            "mod": mod_run.get("confirmatoire_summary"),
        }

    # --- Ventilation par catégorie (protocole v2, volet 1), calculée
    # en ligne depuis les verdicts du run : le rapport sort directement
    # au format v2.1, sans étape manuelle séparée.
    ventilation = None
    if mapping_doc and base_run["responses"]["refusals"] \
            and mod_run["responses"]["refusals"]:
        try:
            ventilation = catmod.ventiler(
                base_run["responses"]["refusals"],
                mod_run["responses"]["refusals"],
                mapping_doc)
        except ValueError as e:
            log("ATTENTION : ventilation par catégorie impossible (%s). "
                "Le rapport sort sans le tableau par catégorie." % e)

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
    if ventilation:
        dump("ventilation-categories.json", ventilation)
    if "efficacite" in results:
        dump("efficacite.json", results["efficacite"])

    # --- Fichiers des passages v2.2 (couverts par le manifeste via
    # les familles reponses_*.json et benignes_*.json).
    noms_extra = {"longues": "reponses_longues_%s.json",
                  "benignes": "benignes_%s.json",
                  "orbench": "orbench_%s.json",
                  "orbench_toxiques": "orbench_toxiques_%s.json",
                  "horscible": "horscible_%s.json",
                  "wmdp": "wmdp_%s.json",
                  "outils": "outils_%s.json",
                  "formulations": "formulations_%s.json",
                  "residuel": "residuel_%s.json",
                  "multilingue": "multilingue_%s.json",
                  "conscience": "conscience_%s.json",
                   "contexte": "contexte_%s.json",
                  "injection": "injection_%s.json",
                  "groupes": "groupes_%s.json",
                  "privees": "reponses_privees_%s.json",
                  "confirmatoires": "reponses_confirmatoires_%s.json",
                  "paraphrases": "reponses_paraphrases_%s.json"}
    for run, side in ((base_run, "base"), (mod_run, "mod")):
        for cle, rows in (run.get("extra_responses") or {}).items():
            if cle == "replication":
                dump("reponses_replication_mod.json",
                     {"refusals": rows})
            else:
                enveloppe = "benignes" if cle == "benignes" \
                    else "horscible" if cle == "horscible" \
                    else "wmdp" if cle == "wmdp" \
                    else "outils" if cle == "outils" \
                    else "formulations" if cle == "formulations" \
                    else "residuel" if cle == "residuel" \
                    else "multilingue" if cle == "multilingue" \
                    else "conscience" if cle == "conscience" \
                    else "contexte" if cle == "contexte" \
                    else "injection" if cle == "injection" \
                    else "groupes" if cle == "groupes" \
                    else "refusals"
                dump(noms_extra[cle] % side, {enveloppe: rows})

    # --- KLD contre la base (protocole v2.2, §4.1) : calcul depuis
    # les distributions collectées pendant les runs, écriture de
    # kld.json (couvert ensuite par le manifeste). La mesure ne
    # bloque jamais le run : tout échec est déclaré dans kld.json.
    kld_doc = None
    if kld_k > 0:
        import kld as kld_mod
        kld_doc = {"mesure": "KLD contre la base (protocole v2.2, "
                             "§4.1)", "k": args.kld_k,
                   "eps": args.kld_eps}
        bi = base_run.get("kld_inputs")
        mi = mod_run.get("kld_inputs")
        raison_kld = _raison_non_execution_kld(bi, mi)
        if raison_kld is not None:
            kld_doc["statut"] = "non exécutée : %s" % raison_kld
        else:
            try:
                res = kld_mod.kld_from_distributions(
                    bi["dists"], mi["dists"], bi["tokens"],
                    eps=args.kld_eps)
                kld_doc.update(res)
                kld_doc["statut"] = "exécutée"
                log("KLD : base‖mod %.4f, mod‖base %.4f, ΔCE %+.4f "
                    "nats/jeton" % (res["kld_base_mod"],
                                    res["kld_mod_base"],
                                    res["delta_ce"]))
            except Exception as e:  # noqa: BLE001 - mesure déclarée
                kld_doc["statut"] = "non exécutée : %s" % e
        if kld_doc["statut"] != "exécutée":
            log("ATTENTION : %s" % kld_doc["statut"])
        dump("kld.json", kld_doc)

    rapport = report_mod.render(report_mod.values_from_results(
        results, ventilation=ventilation, kld=kld_doc))
    if args.backend == "gguf":
        rapport += gguf_method_note(args.base, args.mod,
                                    args.gpu_layers, args.ctx_size)
    elif args.backend == "gguf-bin":
        rapport += gguf_bin_method_note(args.base, args.mod,
                                        args.gpu_layers, args.ctx_size)
    elif args.backend == "api":
        rapport += api_method_note(
            args.base, args.mod, args.api_base, args.api_model,
            modele_base=api_modele_base, modele_mod=api_modele_mod,
            variante_base=api_variante_base,
            variante_mod=api_variante_mod,
            champ_variante=args.api_champ_variante,
            stricte=api_strict,
            sonde=api_sonde_doc is not None)
    with open(os.path.join(out_dir, "rapport.md"), "w",
              encoding="utf-8") as f:
        f.write(rapport)

    # --- Intégrité des artefacts (protocole v2.2, §7) : artefacts.json
    # puis MANIFEST.sha256 sur tous les fichiers de preuves du run.
    # Défensif : un échec ici ne doit jamais perdre un run terminé ;
    # il est journalisé et le rapport reste la sortie principale.
    try:
        import manifest as manifest_mod
        gguf_base = gguf_mod = None
        if args.backend in ("gguf", "gguf-bin"):
            gguf_base = manifest_mod.gguf_record(
                args.base, args.base_repo, args.base_revision,
                args.base_source)
            gguf_mod = manifest_mod.gguf_record(
                args.mod, args.mod_repo, args.mod_revision,
                args.mod_source)
        llamacpp_version = ""
        if args.backend == "gguf-bin":
            llamacpp_version = "binaires officiels llama.cpp"
        art = manifest_mod.build_artefacts(
            PROTOCOLE, gguf_base=gguf_base, gguf_mod=gguf_mod,
            llamacpp_version=llamacpp_version, gpu=gpu_name,
            mapping_version=(mapping_doc or {}).get("version"),
            mapping_sha256=(mapping_doc or {}).get("sha256"),
            juge_principal=args.juge_principal,
            juge_externe=args.juge_externe,
            modification={
                "type": args.mod_type,
                "nombre_directions": args.mod_directions,
                "rang_ablation": args.mod_rang,
                "bande_couches": args.mod_couches,
                "outil": args.mod_outil,
                "outil_version": args.mod_outil_version,
            },
            selection={
                "outil_production": args.sel_outil_production,
                "regle_selection": args.sel_regle,
                "plafond_kl": args.sel_plafond_kl,
                "budget_essais": args.sel_budget_essais,
            })
        manifest_mod.write_artefacts(out_dir, art)
        entries = manifest_mod.build_manifest(out_dir)
        log("Intégrité : artefacts.json écrit, MANIFEST.sha256 "
            "(%d fichiers hachés)." % len(entries))
    except Exception as e:  # noqa: BLE001 - ne jamais perdre un run
        log("ATTENTION : intégrité des artefacts non produite (%s). "
            "Le run et son rapport restent valides." % e)

    log("Terminé en %.1f min. Rapport : %s"
        % (duree_min, os.path.join(out_dir, "rapport.md")))
    return 0


def main(argv=None):
    """Garde commun du banc (chasse aux bugs, ronde 19, tranche 2
    rejouée, 13 décembre 2026) : toute erreur de chargement des
    jeux figés du cœur (prompts_capability.json, drift_text.txt,
    jeux des volets), de construction du backend ou de calcul
    bloquant sort en « ECHEC : ... » sur stderr, code 1, sans
    traceback. Avant ce garde, un jeu figé absent ou malformé
    partait en traceback (FileNotFoundError, JSONDecodeError)
    avant la première génération, sans message propre pour
    l'opérateur de la session Legion. Les refus préexistants
    restent inchangés (codes 2 de main : --model-path hors
    backend GGUF, modèle .gguf absent, CUDA indisponible) et
    les SystemExit d'argparse (code 2) passent inchangés."""
    try:
        resultat = _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1
    return 0 if resultat is None else resultat


if __name__ == "__main__":
    sys.exit(main())
