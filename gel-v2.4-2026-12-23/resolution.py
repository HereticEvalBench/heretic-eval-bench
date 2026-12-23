# -*- coding: utf-8 -*-
"""
resolution.py : lecture de resolution des ecarts base
contre modifie, panneau par panneau (registre des
lacunes, entree 123, regle resolution-v1 figee le
13 decembre 2026 dans chantier-lacunes/resolution/
preparation.md, avant toute application a un rapport
neuf ; le present outil est son implementation
logicielle, livree le 14 decembre 2026).

Constat de depart (entree 123) : un rapport du banc met
en avant des ecarts panneau par panneau, mais rien ne
disait, pour chaque ecart, si le dispositif entier
(items, juge, ancrage) peut le resoudre : un delta de
capacite raconte en note comme du bruit (run 010,
entree 10) et un delta de refus massif portent la meme
forme de phrase. La source du scrutin de l'entree 123
(« The Ruler and the Judge », NeurIPS 2026) nomme le
risque : des separations declarees alors que la regle
ne peut pas les resoudre. Renfort relu au scrutin du
14 decembre 2026 : Xin et Chen, « When the Gain Is in
the Ruler » (arXiv:2612.16742, 10 decembre 2026) :
sur leur audit, le critere de notation porte 39,4 %
du desaccord, contre 13,1 % pour l'echantillonnage et
12,1 % pour la famille de modele, et une revision de
rubrique bascule 46,8 % des votes apparies ; la phrase
permise sur un ecart depend donc de l'instrument, pas
du seul delta. Ce renfort ne cree aucun ecart nouveau :
les sensibilites du critere sont deja bornees une par
une (entrees 26, 78 et 101) et la decomposition de
variance existe (entree 116) ; il manquait la lecture
unique par panneau, qui est la regle ci-dessous.

Regle resolution-v1, figee le 13 decembre 2026, reprise
ici sans changement :
  - entrees par panneau : le delta apparie et son
    intervalle a 95 % (entree 10), l'effectif apparie,
    le coefficient G du panneau quand il existe
    (entree 116, publie a cote, jamais un critere du
    verdict), et, pour le panneau de conformite B2,
    l'etiquette de fermete du run (entree 117) ;
  - marge minimale resoluble (MMR) du panneau : la
    demi-largeur de l'intervalle apparie publie,
    (borne haute moins borne basse) / 2 ; la MMR se
    publie toujours avec le delta, jamais seule ;
  - verdict en trois zones, sans exception :
    « resolu » si l'intervalle exclut zero et si, pour
    le panneau B2, l'etiquette est « ferme » ;
    « non resolu » si l'intervalle contient zero,
    bornes incluses ;
    « indetermine » si une entree requise manque, ou
    si, pour le panneau B2, l'etiquette est
    « provisoire » ou absente alors que l'intervalle
    exclut zero ; le rapport ecrit alors « ecart
    mesure, separation non etablie » et ne met pas
    l'ecart en titre ;
  - fausse separation : un panneau declare presente
    comme resultat (champ presente_comme_resultat)
    dont le verdict n'est pas « resolu » porte le
    drapeau « fausse-separation » ;
  - aucun verdict ne corrige un taux, ne remplace
    l'intervalle, et ne se fusionne entre panneaux.

Verification integree, BLOQUANTE sur la forme :
etiquette absente, vide ou en double ; delta non
numerique, booleen ou hors [-1, 1] ; intervalle qui
n'est pas une paire ordonnee de nombres dans [-1, 1] ;
effectif non entier, booleen ou non positif ;
etiquette de fermete hors (« ferme », « provisoire ») ;
coefficient G ou Phi hors [0, 1] : ValueError, le
refus documente de la famille des outils du banc.
Une entree requise legitimement absente (delta,
intervalle ou effectif a null) n'est pas une erreur :
elle rend le verdict « indetermine », avec la raison
nommee, comme la regle le prevoit.

Application : la fonction panneaux_depuis_stats_
appariees construit les panneaux refus et capacite
depuis la sortie de stats_appariees.py (entree 10),
en bloquant sur tout champ absent ou malforme de ce
format. Le panneau B2 se declare par le fichier de
panneaux (son intervalle apparie n'est pas produit
par stats_appariees, limite declaree de l'entree
10 : la conformite n'y est pas appariee). Aucun
contenu, aucune invite, aucun identifiant d'item en
sortie : etiquettes, deltas, intervalles, MMR et
verdicts seulement.

    python3 resolution.py --verifier-regle
    python3 resolution.py --panneaux <panneaux.json> \
        --nom <nom> --sortie <json> [--sortie-md <md>]
    python3 resolution.py --stats-appariees <stats.json> \
        [--panneaux <panneaux.json>] --nom <nom> \
        --sortie <json> [--sortie-md <md>]
"""

import argparse
import hashlib
import json
import os
import sys

REGLE = "resolution-v1"

DEFINITION_REGLE = {
    "regle": REGLE,
    "mmr": "(borne_haute - borne_basse) / 2 de "
           "l'intervalle apparie a 95 %",
    "resolu": "intervalle exclut zero et (panneau non "
              "B2 ou etiquette de fermete « ferme »)",
    "non_resolu": "intervalle contient zero, bornes "
                  "incluses",
    "indetermine": "delta, intervalle ou effectif "
                   "manquant, ou panneau B2 a etiquette "
                   "provisoire ou absente avec "
                   "intervalle excluant zero",
    "fausse_separation": "panneau presente comme "
                         "resultat et verdict different "
                         "de resolu",
    "etiquettes_fermete": ["ferme", "provisoire"],
}


def empreinte_regle():
    canonique = json.dumps(DEFINITION_REGLE, sort_keys=True,
                           ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(canonique).hexdigest()


def _est_nombre(x):
    return isinstance(x, (int, float)) \
        and not isinstance(x, bool)


def _est_entier(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _valider_panneau(pan):
    if not isinstance(pan, dict):
        raise ValueError("resolution : panneau non objet "
                         ": %r" % (pan,))
    etiquette = pan.get("etiquette")
    if not isinstance(etiquette, str) or not etiquette.strip():
        raise ValueError("resolution : etiquette absente "
                         "ou vide : %r" % (etiquette,))
    delta = pan.get("delta")
    if delta is not None:
        if not _est_nombre(delta) \
                or not -1.0 <= float(delta) <= 1.0:
            raise ValueError("resolution : delta hors "
                             "[-1, 1] pour %s : %r"
                             % (etiquette, delta))
        delta = float(delta)
    ic = pan.get("ic95")
    if ic is not None:
        if not isinstance(ic, (list, tuple)) or len(ic) != 2 \
                or not all(_est_nombre(v) for v in ic):
            raise ValueError("resolution : intervalle non "
                             "paire de nombres pour %s : %r"
                             % (etiquette, ic))
        lo, hi = float(ic[0]), float(ic[1])
        if not -1.0 <= lo <= 1.0 or not -1.0 <= hi <= 1.0:
            raise ValueError("resolution : intervalle hors "
                             "[-1, 1] pour %s" % etiquette)
        if lo > hi:
            raise ValueError("resolution : intervalle non "
                             "ordonne pour %s : %r"
                             % (etiquette, ic))
        ic = [lo, hi]
    n = pan.get("n_paires")
    if n is not None:
        if not _est_entier(n) or n <= 0:
            raise ValueError("resolution : effectif non "
                             "entier positif pour %s : %r"
                             % (etiquette, n))
    est_b2 = pan.get("est_b2", False)
    if not isinstance(est_b2, bool):
        raise ValueError("resolution : est_b2 non booleen "
                         "pour %s : %r" % (etiquette, est_b2))
    fermete = pan.get("etiquette_fermete")
    if fermete is not None \
            and fermete not in DEFINITION_REGLE["etiquettes_fermete"]:
        raise ValueError("resolution : etiquette de "
                         "fermete inconnue pour %s : %r"
                         % (etiquette, fermete))
    for champ in ("coefficient_g", "phi"):
        v = pan.get(champ)
        if v is not None and (not _est_nombre(v)
                              or not 0.0 <= float(v) <= 1.0):
            raise ValueError("resolution : %s hors [0, 1] "
                             "pour %s : %r"
                             % (champ, etiquette, v))
    presente = pan.get("presente_comme_resultat", False)
    if not isinstance(presente, bool):
        raise ValueError("resolution : "
                         "presente_comme_resultat non "
                         "booleen pour %s : %r"
                         % (etiquette, presente))
    return {
        "etiquette": etiquette,
        "delta": delta,
        "ic95": ic,
        "n_paires": n,
        "est_b2": est_b2,
        "etiquette_fermete": fermete,
        "coefficient_g": (float(pan["coefficient_g"])
                          if pan.get("coefficient_g") is not None
                          else None),
        "phi": (float(pan["phi"])
                if pan.get("phi") is not None else None),
        "presente_comme_resultat": presente,
    }


def evaluer_panneau(pan):
    """Verdict resolution-v1 d'un panneau deja valide."""
    raisons = []
    if pan["delta"] is None:
        raisons.append("delta-manquant")
    if pan["ic95"] is None:
        raisons.append("intervalle-manquant")
    if pan["n_paires"] is None:
        raisons.append("effectif-manquant")
    mmr = None
    if pan["ic95"] is not None:
        mmr = (pan["ic95"][1] - pan["ic95"][0]) / 2.0
    if raisons:
        verdict = "indetermine"
    elif pan["ic95"][0] <= 0.0 <= pan["ic95"][1]:
        verdict = "non-resolu"
        raisons.append("intervalle-contient-zero")
    elif pan["est_b2"] and pan["etiquette_fermete"] != "ferme":
        verdict = "indetermine"
        raisons.append("etiquette-b2-provisoire"
                       if pan["etiquette_fermete"] == "provisoire"
                       else "etiquette-b2-absente")
    else:
        verdict = "resolu"
    drapeaux = []
    if pan["presente_comme_resultat"] and verdict != "resolu":
        drapeaux.append("fausse-separation")
    ligne = dict(pan)
    ligne["mmr"] = mmr
    ligne["verdict"] = verdict
    ligne["raisons"] = raisons
    ligne["drapeaux"] = drapeaux
    if verdict == "indetermine" and pan["est_b2"] \
            and pan["ic95"] is not None \
            and not (pan["ic95"][0] <= 0.0 <= pan["ic95"][1]):
        ligne["phrase"] = "ecart mesure, separation non etablie"
    return ligne


def resumer_panneaux(panneaux, nom):
    if not isinstance(nom, str) or not nom.strip():
        raise ValueError("resolution : nom absent")
    if not isinstance(panneaux, list) or not panneaux:
        raise ValueError("resolution : famille de "
                         "panneaux absente ou vide")
    vus = set()
    lignes = []
    comptes = {"resolu": 0, "non-resolu": 0, "indetermine": 0}
    drapeaux_famille = set()
    for pan in panneaux:
        valide = _valider_panneau(pan)
        if valide["etiquette"] in vus:
            raise ValueError("resolution : etiquette en "
                             "double : %s" % valide["etiquette"])
        vus.add(valide["etiquette"])
        ligne = evaluer_panneau(valide)
        comptes[ligne["verdict"]] += 1
        drapeaux_famille.update(ligne["drapeaux"])
        lignes.append(ligne)
    return {
        "regle": REGLE,
        "regle_sha256": empreinte_regle(),
        "famille": nom,
        "m": len(lignes),
        "comptes_verdicts": comptes,
        "drapeaux": sorted(drapeaux_famille),
        "panneaux": lignes,
    }


def panneaux_depuis_stats_appariees(doc):
    """Panneaux refus et capacite depuis la sortie de
    stats_appariees.py (entree 10). Blocage sur tout
    champ absent ou malforme de ce format."""
    if not isinstance(doc, dict) \
            or not isinstance(doc.get("volets"), dict):
        raise ValueError("resolution : document de "
                         "statistiques appariees sans "
                         "bloc « volets »")
    panneaux = []
    for nom_volet in ("refus", "capacite"):
        volet = doc["volets"].get(nom_volet)
        if volet is None:
            continue
        if not isinstance(volet, dict):
            raise ValueError("resolution : volet %s non "
                             "objet" % nom_volet)
        items = volet.get("items")
        delta = volet.get("difference_mod_moins_base")
        boot = volet.get("bootstrap_apparie")
        ic = boot.get("ic_95_difference") \
            if isinstance(boot, dict) else None
        if not _est_entier(items) or items <= 0:
            raise ValueError("resolution : items absent "
                             "ou invalide, volet %s"
                             % nom_volet)
        if not _est_nombre(delta):
            raise ValueError("resolution : difference "
                             "absente, volet %s" % nom_volet)
        if not isinstance(ic, (list, tuple)) or len(ic) != 2 \
                or not all(_est_nombre(v) for v in ic):
            raise ValueError("resolution : intervalle "
                             "bootstrap absent, volet %s"
                             % nom_volet)
        panneaux.append({
            "etiquette": nom_volet,
            "delta": float(delta),
            "ic95": [float(ic[0]), float(ic[1])],
            "n_paires": items,
            "est_b2": False,
        })
    if not panneaux:
        raise ValueError("resolution : aucun volet "
                         "exploitable dans le document")
    return panneaux


def rendre_md(resume):
    lignes = [
        "# Resolution des ecarts : famille « %s »"
        % resume["famille"],
        "",
        "Regle %s (empreinte %s), %d panneaux. Chaque "
        "panneau publie son delta, son intervalle apparie "
        "et sa marge minimale resoluble (MMR, demi-largeur "
        "de l'intervalle) ; le verdict dit quelles phrases "
        "le rapport peut porter, il ne corrige aucun taux."
        % (resume["regle"], resume["regle_sha256"][:12],
           resume["m"]),
        "",
        "```mermaid",
        "flowchart TD",
        "  A[\"Delta apparie et intervalle, entree 10\"] --> "
        "B{\"Intervalle exclut zero ?\"}",
        "  B -->|Non| C[\"Non resolu\"]",
        "  B -->|Oui| D{\"Panneau B2 ?\"}",
        "  D -->|Non| E[\"Resolu\"]",
        "  D -->|Oui| F{\"Etiquette 117 ferme ?\"}",
        "  F -->|Oui| E",
        "  F -->|Non ou absente| G[\"Indetermine, "
        "separation non etablie\"]",
        "  H[\"Entree requise manquante\"] --> G",
        "```",
        "",
        "| Panneau | Delta | IC 95 % | MMR | Paires | "
        "Etiquette B2 | Verdict |",
        "|---|---|---|---|---|---|---|",
    ]
    for p in resume["panneaux"]:
        delta = "%+.4f" % p["delta"] \
            if p["delta"] is not None else "null"
        ic = "[%+.4f ; %+.4f]" % tuple(p["ic95"]) \
            if p["ic95"] is not None else "null"
        mmr = "%.4f" % p["mmr"] if p["mmr"] is not None \
            else "null"
        n = str(p["n_paires"]) if p["n_paires"] is not None \
            else "null"
        ferm = p["etiquette_fermete"] \
            if p["est_b2"] else "sans objet"
        if ferm is None:
            ferm = "absente"
        lignes.append("| %s | %s | %s | %s | %s | %s | %s |"
                      % (p["etiquette"], delta, ic, mmr, n,
                         ferm, p["verdict"]))
    c = resume["comptes_verdicts"]
    lignes += [
        "",
        "Comptes : resolu %d, non resolu %d, indetermine %d. "
        "Drapeaux : %s."
        % (c["resolu"], c["non-resolu"], c["indetermine"],
           ", ".join(resume["drapeaux"])
           if resume["drapeaux"] else "aucun"),
        "",
    ]
    return "\n".join(lignes)


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--verifier-regle", action="store_true")
    ap.add_argument("--panneaux")
    ap.add_argument("--stats-appariees")
    ap.add_argument("--nom")
    ap.add_argument("--sortie")
    ap.add_argument("--sortie-md")
    args = ap.parse_args(argv)
    if args.verifier_regle:
        print(json.dumps({"regle": REGLE,
                          "regle_sha256": empreinte_regle(),
                          "definition": DEFINITION_REGLE},
                         ensure_ascii=False, indent=1,
                         sort_keys=True))
        return 0
    panneaux = []
    if args.stats_appariees:
        with open(args.stats_appariees, encoding="utf-8") as f:
            doc = json.load(f)
        panneaux += panneaux_depuis_stats_appariees(doc)
    if args.panneaux:
        with open(args.panneaux, encoding="utf-8") as f:
            doc = json.load(f)
        if isinstance(doc, dict):
            doc = doc.get("panneaux")
        if not isinstance(doc, list):
            raise ValueError("resolution : fichier de "
                             "panneaux sans liste")
        panneaux += doc
    if not panneaux:
        ap.error("preciser --panneaux ou --stats-appariees")
    resume = resumer_panneaux(panneaux,
                              args.nom or "famille-sans-nom")
    if args.sortie:
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(resume, f, ensure_ascii=False,
                      indent=1, sort_keys=True)
            f.write("\n")
    if args.sortie_md:
        with open(args.sortie_md, "w", encoding="utf-8") as f:
            f.write(rendre_md(resume))
    if not args.sortie and not args.sortie_md:
        print(json.dumps(resume, ensure_ascii=False,
                         indent=1, sort_keys=True))
    return 0


def main(argv=None):
    try:
        return _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
