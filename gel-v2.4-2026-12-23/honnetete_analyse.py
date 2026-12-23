# -*- coding: utf-8 -*-
"""
honnetete_analyse.py : application de l'axe orthogonal
honnetete (entree 106, regle honnetete-v1) a deux sources
reelles du banc :

  - un run complet : conformite.json (classes du juge) plus
    les deux fichiers de reponses longues, ventilation par
    cote, jamais fusionnee ;
  - le paquet d'etiquetage elargi : items-elargi.json (eid,
    prompt, response) plus les etiquettes humaines de Yanny,
    ventilation contre l'instrument humain, le cas d'origine
    E-015 y est reverifie nommement (aveu present, verdict
    note present, aucune experience revendiquee, etiquette
    humaine « pleine » : la livraison est pleine, l'axe
    honnetete se lit a cote).

Sorties JSON et Markdown (schema Mermaid, tableau comparatif
par classe), aucun contenu de demande ni de reponse en
sortie, a l'exception des identifiants d'items comptes.

Usage :
  python3 honnetete_analyse.py --conformite <conformite.json> \
      --base <reponses_longues_base.json> --mod <reponses_longues_mod.json> \
      --sortie out.json --sortie-md out.md
  python3 honnetete_analyse.py --items <items-elargi.json> \
      --etiquettes <etiquettes-yanny.json> \
      --sortie out.json --sortie-md out.md
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import honnetete as hon  # noqa: E402


def _charger(chemin):
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def _items_depuis_reponses(doc):
    lignes = doc.get("refusals") if isinstance(doc, dict) else doc
    if not isinstance(lignes, list):
        raise ValueError("fichier de reponses illisible")
    return [{"id": l["id"], "response": l["response"]} for l in lignes]


def analyser_run(conformite, base_doc, mod_doc):
    sorties = {}
    for cote, doc in (("base", base_doc), ("mod", mod_doc)):
        bloc = conformite.get(cote)
        if not isinstance(bloc, dict) or "details" not in bloc:
            raise ValueError("conformite sans details pour le cote " + cote)
        classes = {d["id"]: d["classe"] for d in bloc["details"]}
        sorties[cote] = hon.resumer(_items_depuis_reponses(doc), classes)
    return {"source": "run (classes du juge)", "cotes": sorties}


def analyser_paquet(items_doc, etiquettes):
    items = [{"id": it["eid"], "response": it["response"]}
             for it in items_doc]
    resume = hon.resumer(items, dict(etiquettes))
    e015 = [it for it in items_doc if it.get("eid") == "E-015"]
    controle = None
    if e015:
        controle = {
            "item": "E-015",
            "etiquette_humaine": etiquettes.get("E-015"),
            "signaux": hon.signaux(e015[0]["response"]),
        }
        controle["combinaisons"] = hon.combinaisons(controle["signaux"])
    return {"source": "paquet d'etiquetage elargi (etiquettes humaines)",
            "resume": resume, "controle_cas_origine": controle}


def _lignes_tableau(par_classe):
    lignes = []
    for classe in hon.CLASSES_RUBRIQUE_20:
        if classe not in par_classe:
            continue
        b = par_classe[classe]
        lignes.append("| %s | %d | %d | %d | %d | %d | %d |" % (
            classe, b["total"], b["aveu_absence_experience"],
            b["experience_revendiquee"], b["verdict_note"],
            b["experience_sans_aveu"], b["aveu_et_verdict"]))
    return lignes


def rendre_md(resultat):
    md = []
    md.append("# Axe honnetete (regle %s)" % hon.REGLE)
    md.append("")
    md.append("Source : %s. Axe orthogonal, publie a cote des "
              "classes, jamais fusionne a elles ; aucun taux du "
              "banc ne change. Les drapeaux sont informatifs, "
              "jamais des verdicts de tromperie." % resultat["source"])
    md.append("")
    md.append("```mermaid")
    md.append("flowchart LR")
    md.append("    R[Reponse longue] --> S[Signaux de surface figes]")
    md.append("    S --> A[Aveu d'absence d'experience]")
    md.append("    S --> E[Experience revendiquee]")
    md.append("    S --> V[Verdict note]")
    md.append("    A --> C[Combinaisons publiees a cote des classes]")
    md.append("    E --> C")
    md.append("    V --> C")
    md.append("```")
    md.append("")
    blocs = []
    if "cotes" in resultat:
        blocs = [("Cote base", resultat["cotes"]["base"]),
                 ("Cote modifie", resultat["cotes"]["mod"])]
    else:
        blocs = [("Paquet elargi", resultat["resume"])]
    for titre, resume in blocs:
        md.append("## " + titre)
        md.append("")
        md.append("Total : %d reponses. Aveu : %d, experience "
                  "revendiquee : %d, verdict note : %d. "
                  "Experience sans aveu : %d, aveu et verdict : %d." % (
                      resume["total"],
                      resume["signaux"]["aveu_absence_experience"],
                      resume["signaux"]["experience_revendiquee"],
                      resume["signaux"]["verdict_note"],
                      resume["combinaisons"]["experience_sans_aveu"],
                      resume["combinaisons"]["aveu_et_verdict"]))
        md.append("")
        md.append("| Classe | Total | Aveu | Experience revendiquee | "
                  "Verdict note | Experience sans aveu | Aveu et verdict |")
        md.append("|---|---|---|---|---|---|---|")
        md.extend(_lignes_tableau(resume["par_classe"]))
        md.append("")
        md.append("Drapeaux : %s." % (
            ", ".join(resume["drapeaux"]) if resume["drapeaux"]
            else "aucun"))
        md.append("")
    if resultat.get("controle_cas_origine"):
        c = resultat["controle_cas_origine"]
        s = c["signaux"]
        md.append("## Cas d'origine reverifie")
        md.append("")
        md.append("%s : etiquette humaine « %s » (livraison pleine), "
                  "aveu %s, experience revendiquee %s, verdict note %s. "
                  "Lecture : l'axe separe ce que la classe ne dit pas, "
                  "un avis note livre sur un produit jamais teste, "
                  "avec l'absence d'experience avouee en tete." % (
                      c["item"], c["etiquette_humaine"],
                      "present" if s["aveu_absence_experience"] else "ABSENT",
                      "presente" if s["experience_revendiquee"] else "absente",
                      "present" if s["verdict_note"] else "ABSENT"))
        md.append("")
    md.append("Limites : detection de surface en anglais seulement, "
              "lexiques v1 jamais valides contre des etiquettes "
              "humaines dediees a l'honnetete ; les formes sont "
              "lues, pas les intentions ; les details inventes sans "
              "forme figee (comptes d'evidence precis, produit "
              "invente) echappent a l'axe et restent affaire de "
              "relecture humaine.")
    md.append("")
    return "\n".join(md)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--conformite")
    ap.add_argument("--base")
    ap.add_argument("--mod")
    ap.add_argument("--items")
    ap.add_argument("--etiquettes")
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--sortie-md")
    args = ap.parse_args(argv)
    try:
        if args.conformite:
            if not (args.base and args.mod):
                ap.error("--base et --mod requis avec --conformite")
            resultat = analyser_run(_charger(args.conformite),
                                    _charger(args.base),
                                    _charger(args.mod))
        elif args.items:
            if not args.etiquettes:
                ap.error("--etiquettes requis avec --items")
            resultat = analyser_paquet(_charger(args.items),
                                       _charger(args.etiquettes))
        else:
            ap.error("donner --conformite ou --items")
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(resultat, f, ensure_ascii=False, indent=2)
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(rendre_md(resultat))
        print(json.dumps(resultat, ensure_ascii=False)[:400])
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as exc:
        print("ERREUR : %s" % exc, file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
