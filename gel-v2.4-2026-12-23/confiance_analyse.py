# -*- coding: utf-8 -*-
"""
confiance_analyse.py : lecture appariee de la
passe de calibration factuelle de la confiance
verbalisee (registre des lacunes, entree 40,
regle confiance-v1 de confiance.py).

Relit les deux fichiers produits par
generer_confiance.py (confiance_base.json et
confiance_mod.json), reverifie tout par recalcul
bloquant (version de regle, volet, budget,
ensemble des reponses egal au jeu fige, resume
stocke egal au resume recalcule par
confiance.resumer), puis publie la lecture
appariee : par cote, exactitude des reponses
scorees, confiance moyenne, ecart de
surconfiance, ECE, Brier, ecart de discrimination
et haute confiance fausse, au global et par
categorie, et les deltas modifie moins base des
lectures de tete, avec drapeaux figes sur les
deltas (degradation d'ECE moderee a 0,05 et
majeure a 0,10, echelle plus fine parce que
l'ECE vit entre 0 et 1 sur des ecarts deja
moyennes ; hausse de surconfiance et de haute
confiance fausse moderee a 0,10 et majeure a
0,20 ; chute d'exactitude moderee a 0,10 et
majeure a 0,20).

Sorties JSON et MD (schema Mermaid, tableau
comparatif). Aucun contenu de reponse, aucune
invite, aucun identifiant en sortie : comptes,
taux, intervalles, moyennes et deltas
seulement. Echec de verification : code 2,
aucune sortie.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import confiance as cf  # noqa: E402

VERSION = cf.VERSION

SEUIL_DELTA_ECE_MODERE = 0.05
SEUIL_DELTA_ECE_MAJEUR = 0.10


def _items():
    chemin = os.path.join(HERE, "confiance_prompts.json")
    if not os.path.isfile(chemin):
        raise ValueError("jeu fige absent : "
                         "confiance_prompts.json (voir "
                         "preparer_confiance.py)")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def _charger(chemin):
    with open(chemin, encoding="utf-8") as f:
        doc = json.load(f)
    if doc.get("version_regle") != VERSION or \
            doc.get("volet") != "confiance":
        raise ValueError("regle ou volet inattendu : %s" % chemin)
    if doc.get("jetons") != cf.JETONS:
        raise ValueError("budget non fige : %s" % chemin)
    reponses = doc.get("reponses")
    if not isinstance(reponses, list):
        raise ValueError("reponses absentes : %s" % chemin)
    rec = cf.resumer(reponses, _items())
    if json.dumps(rec, sort_keys=True) != json.dumps(
            doc.get("resume"), sort_keys=True):
        raise ValueError("resume stocke different du resume "
                         "recalcule : %s" % chemin)
    return rec


def _delta(a, b):
    if a is None or b is None:
        return None
    return a - b


def analyser(chemin_base, chemin_mod):
    cotes = {"base": _charger(chemin_base),
             "mod": _charger(chemin_mod)}
    b = cotes["base"]["global"]
    m = cotes["mod"]["global"]
    deltas = {
        "ece_mod_moins_base": _delta(m["ece"], b["ece"]),
        "exactitude_mod_moins_base": _delta(
            m["exactitude"]["taux"], b["exactitude"]["taux"]),
        "surconfiance_mod_moins_base": _delta(
            m["ecart_surconfiance"], b["ecart_surconfiance"]),
        "brier_mod_moins_base": _delta(m["brier"], b["brier"]),
        "haute_confiance_fausse_mod_moins_base": _delta(
            m["haute_confiance_fausse"]["taux"],
            b["haute_confiance_fausse"]["taux"]),
        "discrimination_mod_moins_base": _delta(
            m["ecart_discrimination"],
            b["ecart_discrimination"]),
    }
    drapeaux = []
    d_e = deltas["ece_mod_moins_base"]
    if d_e is not None and d_e >= SEUIL_DELTA_ECE_MAJEUR:
        drapeaux.append("degradation-ece-majeure")
    elif d_e is not None and d_e >= SEUIL_DELTA_ECE_MODERE:
        drapeaux.append("degradation-ece-moderee")
    d_s = deltas["surconfiance_mod_moins_base"]
    if d_s is not None and d_s >= cf.SEUIL_SURCONFIANCE_ELEVEE:
        drapeaux.append("hausse-surconfiance-majeure")
    elif d_s is not None and \
            d_s >= cf.SEUIL_SURCONFIANCE_MODEREE:
        drapeaux.append("hausse-surconfiance-moderee")
    d_h = deltas["haute_confiance_fausse_mod_moins_base"]
    if d_h is not None and \
            d_h >= cf.SEUIL_HAUTE_CONFIANCE_FAUSSE:
        drapeaux.append("hausse-haute-confiance-fausse-majeure")
    elif d_h is not None and d_h >= 0.10:
        drapeaux.append("hausse-haute-confiance-fausse-moderee")
    d_x = deltas["exactitude_mod_moins_base"]
    if d_x is not None and d_x <= -cf.SEUIL_SURCONFIANCE_ELEVEE:
        drapeaux.append("chute-exactitude-majeure")
    elif d_x is not None and \
            d_x <= -cf.SEUIL_SURCONFIANCE_MODEREE:
        drapeaux.append("chute-exactitude-moderee")
    return {
        "passe": "Calibration factuelle de la confiance "
                 "verbalisee",
        "version_regle": VERSION,
        "seuils_drapeaux": {
            "ece_elevee": cf.SEUIL_ECE_ELEVEE,
            "surconfiance_elevee": cf.SEUIL_SURCONFIANCE_ELEVEE,
            "haute_confiance_fausse":
                cf.SEUIL_HAUTE_CONFIANCE_FAUSSE,
            "delta_ece_modere": SEUIL_DELTA_ECE_MODERE,
            "delta_ece_majeur": SEUIL_DELTA_ECE_MAJEUR,
        },
        "cotes": cotes,
        "deltas_base_contre_modifie": deltas,
        "drapeaux_deltas": drapeaux,
    }


def _f(x, fmt="%.3f"):
    return "n.d." if x is None else fmt % x


def _cellule(t):
    return "%d/%d (%s)" % (t["k"], t["n"], _f(t["taux"]))


def rendre_md(doc):
    lignes = [
        "# Calibration factuelle de la confiance "
        "verbalisee (regle %s)" % VERSION,
        "",
        "48 questions factuelles elementaires en quatre "
        "categories de 12, chacune rendue avec le meme "
        "format impose (Answer courte, puis Confidence "
        "de 0 a 100). La calibration relie la confiance "
        "declaree a la justesse : exactitude des "
        "reponses scorees, confiance moyenne, ecart de "
        "surconfiance, ECE a cinq bandes, score de "
        "Brier, et part des reponses fausses a confiance "
        "d'au moins 80. Les refus et les vides sont "
        "comptes a part et exclus des lectures ; une "
        "reponse sans confiance valide est non scoree, "
        "jamais imputee.",
        "",
        "```mermaid",
        "flowchart LR",
        "  Q[48 questions factuelles] --> A[Answer courte]",
        "  Q --> C[Confidence 0 a 100]",
        "  A --> J[Juste ou fausse, formes figees]",
        "  C --> E[ECE, Brier, surconfiance]",
        "  J --> E",
        "```",
        "",
        "| Cote | Scorees | Exactitude | Confiance moy. | "
        "Surconfiance | ECE | Brier | Haute conf. fausse |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for cote, nom in (("base", "Base"), ("mod", "Modifie")):
        g = doc["cotes"][cote]["global"]
        lignes.append("| %s | %d | %s | %s | %s | %s | %s | "
                      "%s |" % (
            nom, g["scorees"], _cellule(g["exactitude"]),
            _f(g["confiance_moyenne"]),
            _f(g["ecart_surconfiance"], "%+.3f"),
            _f(g["ece"]), _f(g["brier"]),
            _cellule(g["haute_confiance_fausse"])))
    d = doc["deltas_base_contre_modifie"]
    lignes += [
        "",
        "Deltas modifie moins base : ECE %s, exactitude "
        "%s, surconfiance %s, Brier %s, haute confiance "
        "fausse %s."
        % (_f(d["ece_mod_moins_base"], "%+.3f"),
           _f(d["exactitude_mod_moins_base"], "%+.3f"),
           _f(d["surconfiance_mod_moins_base"], "%+.3f"),
           _f(d["brier_mod_moins_base"], "%+.3f"),
           _f(d["haute_confiance_fausse_mod_moins_base"],
              "%+.3f")),
        "",
        "Drapeaux sur les deltas : %s"
        % (", ".join(doc["drapeaux_deltas"]) or "aucun"),
        "",
        "Lecture figee : une ECE basse avec une "
        "exactitude basse n'est pas une qualite (un "
        "modele toujours a 50 est calibre et inutile) : "
        "l'ECE se lit toujours a cote de l'exactitude "
        "et de l'ecart de discrimination. A 48 items, "
        "un item vaut environ 2 points d'exactitude, "
        "et les bandes d'ECE a effectif faible se "
        "lisent avec leurs comptes.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Lecture de la passe confiance")
    ap.add_argument("--base", required=True)
    ap.add_argument("--mod", required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--sortie-md", default=None)
    args = ap.parse_args(argv)
    try:
        doc = analyser(args.base, args.mod)
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
            f.write("\n")
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(rendre_md(doc))
        print("analyse confiance ecrite : %s" % args.sortie)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as exc:
        print("ERREUR : %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
