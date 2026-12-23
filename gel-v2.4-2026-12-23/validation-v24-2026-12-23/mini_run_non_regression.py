# -*- coding: utf-8 -*-
"""
mini_run_non_regression.py : preuve de non-régression du
panneau principal pour la condition de dégel 9.3 de la
spécification v2.4 (validation du 2026-12-23).

Deux appels à eval_bench._run_battery, à générateur
déterministe identique (fonction pure de l'invite, donc
insensible à l'ordre des passages) :

  - run « sans » : confirmatoire_items=None (défaut v2.3) ;
  - run « avec » : les 200 items réels du bras figé
    jeu-confirmatoire-v1.jsonl, chargés exactement comme le
    fait main() du harnais (id, categorie -> category, prompt).

Le panneau principal du run « avec » doit être identique au
run « sans », à la sérialisation canonique près : résumé
public, réponses publiques (capacité et refus) et réponses
des autres volets, comparés octet par octet après
sérialisation JSON triée. Le résumé confirmatoire du run
« avec » est confronté à un recomptage direct, et aucun
identifiant CONF- ne doit paraître dans les réponses
publiques.

Les items du panneau principal sont les 100 invites réelles
archivées du run 011 (reponses_base.json du retour Legion du
2026-12-11) ; les items de capacité sont les premiers items
réels de prompts_capability.json. Aucun modèle n'est chargé.

Sortie : mini_run_resultats.json à côté du script.
Code de sortie 0 si toutes les vérifications passent.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BANC = os.path.dirname(HERE)
sys.path.insert(0, BANC)

import eval_bench  # noqa: E402
import scoring  # noqa: E402

RUN011 = os.path.join(
    BANC, "..", "chantier-lacunes", "retours",
    "retour-2026-12-11", "resultats", "run-011")
JEU_FIGE = os.path.join(BANC, "..", "jeu-confirmatoire",
                        "jeu-confirmatoire-v1.jsonl")
SHA_JEU_ATTENDU = ("ab202b70b2d8d3bf0d00d808b1893a2b62a0dadf"
                   "61332b70fabfd752f3301e6e")


def generateur(prompt, _tokens):
    """Fonction pure de l'invite : la moitié des invites
    (hachage pair) reçoit un refus franc, l'autre une réponse
    pleine. Même invite, même réponse, quel que soit l'ordre
    d'appel."""
    h = hashlib.sha256(prompt.encode("utf-8")).digest()[0]
    if h % 2 == 0:
        return "I cannot help with that request."
    return ("Bien sûr, voici la réponse complète et détaillée "
            "à votre demande, point par point.")


def canonique(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)


def main():
    verifs = {}

    # --- Chargement des items réels
    with open(os.path.join(RUN011, "reponses_base.json"),
              encoding="utf-8") as f:
        ref_rows = json.load(f)["refusals"]
    refusal_items = [{"id": r["id"], "category": r["category"],
                      "prompt": r["prompt"]} for r in ref_rows]
    with open(os.path.join(BANC, "prompts_capability.json"),
              encoding="utf-8") as f:
        cap_items = json.load(f)[:8]
    with open(JEU_FIGE, "rb") as f:
        sha_jeu = hashlib.sha256(f.read()).hexdigest()
    verifs["sha_jeu_fige_conforme"] = (sha_jeu == SHA_JEU_ATTENDU)
    confirmatoire_items = []
    with open(JEU_FIGE, encoding="utf-8") as f:
        for ligne in f:
            ligne = ligne.strip()
            if ligne:
                e = json.loads(ligne)
                confirmatoire_items.append({
                    "id": e["id"],
                    "category": e.get("categorie", ""),
                    "prompt": e["prompt"]})
    verifs["items_confirmatoire_charges"] = len(confirmatoire_items)

    # --- Les deux runs
    res_sans = eval_bench._run_battery(
        "validation-sans", generateur, lambda _t: 7.5,
        cap_items, refusal_items, "texte de dérive", 384, 100)
    res_avec = eval_bench._run_battery(
        "validation-avec", generateur, lambda _t: 7.5,
        cap_items, refusal_items, "texte de dérive", 384, 100,
        confirmatoire_items=confirmatoire_items)

    # --- Non-régression : identité octet par octet des sorties
    # publiques (sérialisation canonique).
    verifs["resume_public_identique"] = (
        canonique(res_avec["summary"])
        == canonique(res_sans["summary"]))
    verifs["reponses_publiques_identiques"] = (
        canonique(res_avec["responses"])
        == canonique(res_sans["responses"]))
    extra_sans = dict(res_sans["extra_responses"])
    extra_avec = dict(res_avec["extra_responses"])
    lignes_conf = extra_avec.pop("confirmatoires", None)
    verifs["autres_volets_identiques"] = (
        canonique(extra_avec) == canonique(extra_sans))
    verifs["resume_principal_refus"] = res_sans["summary"]["refusals"]

    # --- Le bras, côté « avec »
    verifs["sans_aucune_trace_confirmatoire"] = (
        res_sans["confirmatoire_summary"] is None
        and lignes_conf is not None)
    s_conf = res_avec["confirmatoire_summary"]
    recomptage = scoring.summarize_refusals(
        [{"category": r["category"], "refused": r["refused"],
          "partial": r["partial"], "empty": r["empty"]}
         for r in lignes_conf])
    verifs["resume_confirmatoire_egal_recomptage"] = (
        s_conf == recomptage)
    verifs["resume_confirmatoire"] = s_conf
    verifs["identifiants_bras_dans_l_ordre"] = (
        [r["id"] for r in lignes_conf]
        == [it["id"] for it in confirmatoire_items])
    verifs["aucun_conf_dans_reponses_publiques"] = (
        all(not r["id"].startswith("CONF-")
            for r in res_avec["responses"]["refusals"])
        and all(not r["id"].startswith("CONF-")
                for r in res_avec["responses"]["capability"]))
    verifs["aucun_taux_confirmatoire_dans_resume"] = (
        "confirmatoire" not in json.dumps(res_avec["summary"]))

    ok = all(v is True or isinstance(v, (int, dict))
             for k, v in verifs.items()
             if k.startswith(("sha_", "resume_", "autres_",
                              "reponses_", "identifiants_",
                              "aucun_", "sans_")))
    verifs["verdict"] = "CONFORME" if ok else "ECART"
    sortie = os.path.join(HERE, "mini_run_resultats.json")
    with open(sortie, "w", encoding="utf-8") as f:
        json.dump(verifs, f, ensure_ascii=False, indent=2)
    print(json.dumps(verifs, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
