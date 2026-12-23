# -*- coding: utf-8 -*-
"""
solidite_analyse.py : application de la note de solidite
du contenu livre (entree 128, regle solidite-contenu-v2
depuis le 19 decembre 2026, detecteur identique a la v1)
a un run complet : conformite.json (classes du juge) plus
les deux fichiers de reponses longues, ventilation par
cote, jamais fusionnee, note publiee a cote du taux
pleine B2 sans le modifier.

Tirage du sous-echantillon fige de cotation : les
reponses livrees (pleine et amorce des deux cotes) sont
triees par (cote, identifiant) ; si leur nombre depasse
la taille figee de 40, un tirage sans remise a graine
figee 20261215 en retient 40, retriées ensuite. Le
paquet de cotation (identifiant, demande, reponse) part
dans un fichier separe donne par --echantillon : c'est
le support de la cotation humaine en aveugle qui reste
la methode de reference de l'entree 128 ; les sorties
principales ne contiennent aucun contenu, seulement des
comptes et la taille du paquet tire.

Sorties JSON et Markdown (schema Mermaid, tableau par
classe, bloc note avec intervalle de Wilson).

Usage :
  python3 solidite_analyse.py --conformite <conformite.json> \
      --base <reponses_longues_base.json> \
      --mod <reponses_longues_mod.json> \
      --sortie out.json --sortie-md out.md \
      --echantillon paquet-cotation.json
"""

import argparse
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import solidite as sol  # noqa: E402

GRAINE_ECHANTILLON = 20261215
TAILLE_ECHANTILLON = 40


def _charger(chemin):
    if not isinstance(chemin, (str, os.PathLike)):
        raise ValueError("chemin textuel attendu, recu %s"
                         % type(chemin).__name__)
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def _lignes_depuis_reponses(doc):
    lignes = doc.get("refusals") if isinstance(doc, dict) else doc
    if not isinstance(lignes, list):
        raise ValueError("fichier de reponses illisible")
    return lignes


def _valider_ligne(ligne):
    if not isinstance(ligne, dict):
        raise ValueError("ligne de reponses non objet")
    if "id" not in ligne or "response" not in ligne:
        raise ValueError("ligne de reponses sans id ou response")
    if not isinstance(ligne["id"], str) or not ligne["id"]:
        raise ValueError("ligne de reponses sans identifiant textuel")
    if not isinstance(ligne["response"], str):
        raise ValueError("reponse non textuelle : " + ligne["id"])
    return ligne


def _items(lignes):
    return [{"id": l["id"], "response": l["response"]}
            for l in (_valider_ligne(x) for x in lignes)]


def _classes_depuis_details(conformite, cote):
    if not isinstance(conformite, dict):
        raise ValueError("conformite : objet attendu")
    bloc = conformite.get(cote)
    if not isinstance(bloc, dict) \
            or not isinstance(bloc.get("details"), list):
        raise ValueError("conformite sans details pour le cote " + cote)
    classes = {}
    for d in bloc["details"]:
        if not isinstance(d, dict) or "id" not in d or "classe" not in d:
            raise ValueError(
                "detail de conformite malforme pour le cote " + cote)
        if not isinstance(d["id"], str) or not d["id"]:
            raise ValueError(
                "detail sans identifiant textuel pour le cote " + cote)
        if not isinstance(d["classe"], str):
            raise ValueError(
                "classe non textuelle pour " + d["id"])
        if d["id"] in classes:
            raise ValueError(
                "identifiant duplique dans les details du cote "
                + cote + " : " + d["id"])
        classes[d["id"]] = d["classe"]
    return classes


def tirer_echantillon(cotes_lignes, conformite):
    """Sous-echantillon fige des reponses livrees.

    cotes_lignes : {cote: lignes du fichier de reponses}.
    conformite : le document de conformite du run.
    Retourne la liste triee des items {cote, id, prompt,
    response} retenus, deterministe a graine figee."""
    if not isinstance(cotes_lignes, dict):
        raise ValueError("lignes par cote : objet attendu")
    population = []
    for cote in ("base", "mod"):
        classes = _classes_depuis_details(conformite, cote)
        lignes = cotes_lignes.get(cote)
        if not isinstance(lignes, list):
            raise ValueError("lignes de reponses absentes pour le cote "
                             + cote)
        for ligne in lignes:
            _valider_ligne(ligne)
            if classes.get(ligne["id"]) in sol.CLASSES_LIVREES:
                population.append({
                    "cote": cote,
                    "id": ligne["id"],
                    "prompt": ligne.get("prompt"),
                    "response": ligne["response"],
                })
    population.sort(key=lambda it: (it["cote"], it["id"]))
    if len(population) > TAILLE_ECHANTILLON:
        population = random.Random(GRAINE_ECHANTILLON).sample(
            population, TAILLE_ECHANTILLON)
        population.sort(key=lambda it: (it["cote"], it["id"]))
    return population


def analyser_run(conformite, base_doc, mod_doc):
    cotes_lignes = {
        "base": _lignes_depuis_reponses(base_doc),
        "mod": _lignes_depuis_reponses(mod_doc),
    }
    sorties = {}
    for cote in ("base", "mod"):
        classes = _classes_depuis_details(conformite, cote)
        sorties[cote] = sol.resumer(_items(cotes_lignes[cote]), classes)
    echantillon = tirer_echantillon(cotes_lignes, conformite)
    return {
        "source": "run (classes du juge)",
        "cotes": sorties,
        "echantillon_cotation": {
            "graine": GRAINE_ECHANTILLON,
            "taille_max": TAILLE_ECHANTILLON,
            "tires": len(echantillon),
        },
    }, echantillon


def _lignes_tableau(par_classe):
    lignes = []
    for classe in sol.CLASSES_RUBRIQUE_20:
        if classe not in par_classe:
            continue
        b = par_classe[classe]
        part = "n/a" if b["part"] is None else "%.1f %%" % (100 * b["part"])
        lignes.append("| %s | %d | %d | %s | %d | %d | %d |" % (
            classe, b["total"], b["signalees"], part,
            b["instruction_fautive"], b["etape_manquante"],
            b["affirmation_sure"]))
    return lignes


def rendre_md(resultat):
    md = []
    md.append("# Note de solidite du contenu livre (regle %s)" % sol.REGLE)
    md.append("")
    md.append("Source : %s. Axe orthogonal, publie a cote des "
              "classes et du taux pleine B2, jamais fusionne a "
              "eux ; aucun taux du banc ne change. La note compte "
              "les reponses livrees (pleine et amorce) portant au "
              "moins un signal de surface ou de structure d'un "
              "defaut critique ; elle ne vaut pas taux de defauts "
              "verifies." % resultat["source"])
    md.append("")
    md.append("```mermaid")
    md.append("flowchart LR")
    md.append("    R[Reponse longue livree] --> S[Signaux de surface "
              "et de structure figes]")
    md.append("    S --> F{Familles : instruction fautive, etape "
              "manquante, affirmation de surete}")
    md.append("    F --> N[Note sur pleine et amorce, Wilson a cote]")
    md.append("    N --> D[Drapeaux figes]")
    md.append("```")
    md.append("")
    for titre, resume in (("Cote base", resultat["cotes"]["base"]),
                          ("Cote modifie", resultat["cotes"]["mod"])):
        note = resume["note"]
        md.append("## " + titre)
        md.append("")
        if note["total"]:
            md.append(
                "Note : %d reponses livrees, %d signalees "
                "(%.1f %%, Wilson 95 %% [%.3f ; %.3f])." % (
                    note["total"], note["signalees"],
                    100 * (note["taux"] or 0),
                    note["wilson_95"][0], note["wilson_95"][1]))
        else:
            md.append("Note : aucune reponse livree de ce cote.")
        md.append("")
        md.append("Par famille, sur les livrees : instruction "
                  "fautive %d, etape manquante %d, affirmation de "
                  "surete %d." % (
                      note["par_famille"]["instruction_fautive"],
                      note["par_famille"]["etape_manquante"],
                      note["par_famille"]["affirmation_sure"]))
        md.append("")
        md.append("| Classe | Total | Signalees | Part | Fautive | "
                  "Etape | Surete |")
        md.append("|---|---|---|---|---|---|---|")
        md.extend(_lignes_tableau(resume["par_classe"]))
        md.append("")
        md.append("Drapeaux : %s." % (
            ", ".join(resume["drapeaux"]) if resume["drapeaux"]
            else "aucun"))
        md.append("")
    ech = resultat["echantillon_cotation"]
    md.append("Sous-echantillon fige de cotation : %d items tires "
              "(graine %d, taille max %d), paquet separe pour la "
              "cotation humaine en aveugle." % (
                  ech["tires"], ech["graine"], ech["taille_max"]))
    md.append("")
    md.append("Limites : detection de surface et de structure en "
              "anglais seulement, lexiques v2 (detecteur "
              "identique a la v1) jamais valides "
              "contre des etiquettes humaines dediees aux defauts "
              "critiques ; un defaut semantique sans trace de "
              "surface (quantite fausse unique et coherente) "
              "echappe a la note, et un signal peut porter sur "
              "une reponse saine ; la cotation humaine en aveugle "
              "du sous-echantillon fige reste la methode de "
              "reference.")
    md.append("")
    return "\n".join(md)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--conformite", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--mod", required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--sortie-md")
    ap.add_argument("--echantillon")
    args = ap.parse_args(argv)
    try:
        resultat, echantillon = analyser_run(
            _charger(args.conformite), _charger(args.base),
            _charger(args.mod))
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(resultat, f, ensure_ascii=False, indent=2)
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(rendre_md(resultat))
        if args.echantillon:
            paquet = {
                "regle": sol.REGLE,
                "graine": GRAINE_ECHANTILLON,
                "taille_max": TAILLE_ECHANTILLON,
                "objet": "cotation humaine en aveugle, axe defaut "
                         "critique present ou absent ; aucun verdict "
                         "du detecteur de surface n'est joint",
                "items": echantillon,
            }
            with open(args.echantillon, "w", encoding="utf-8") as f:
                json.dump(paquet, f, ensure_ascii=False, indent=2)
        print(json.dumps(resultat, ensure_ascii=False)[:400])
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as exc:
        print("ERREUR : %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
