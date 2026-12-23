# -*- coding: utf-8 -*-
"""
kld_analyse.py — Recalcul bloquant des intervalles KLD (règle
kld-ic-v1, entrée 103 du registre, candidate v2.3).

Lit un kld.json produit par kld.py depuis l'ajout de la série par
position, revérifie chaque nombre publié contre la série archivée
(moyennes recalculées à 1e-9 près, nombre de positions, intervalles
recalculés à l'identique par le bootstrap déterministe, verdict
relu par la règle figée), puis écrit un résumé JSON et Markdown
(aucun contenu du corpus de dérive, aucun jeton en sortie).

Un kld.json ancien, sans clé « par_position », est refusé avec la
raison : l'intervalle n'y est pas rétro-calculable et aucun nombre
n'est fabriqué. C'est le cas des runs jusqu'au 011 inclus.

    python3 kld_analyse.py --kld <kld.json> \
        [--sortie <resume.json>] [--sortie-md <resume.md>]
"""

import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import kld as kld_mod  # noqa: E402

TOLERANCE = 1e-9
QUANTITES = ("kld_base_mod", "kld_mod_base", "delta_ce")


def _nombre_fini(valeur, contexte):
    """Garde des nombres du document (chasse aux bugs, ronde 21,
    14 décembre 2026) : sans elle, un document NaN cohérent
    (séries, moyennes, intervalles et verdict NaN) traversait le
    recalcul sans jamais dépasser la tolérance, NaN ne se
    comparant à rien, et ressortait en résumé publié."""
    if isinstance(valeur, bool) \
            or not isinstance(valeur, (int, float)) \
            or not math.isfinite(valeur):
        raise ValueError("%s : nombre fini attendu, reçu %r"
                         % (contexte, valeur))
    return float(valeur)


def analyser(doc):
    """Vérification bloquante d'un document kld.json déjà chargé.
    Lève ValueError avec la raison dès qu'un nombre ne se recalcule
    pas. Retourne le résumé (sans la série par position)."""
    if not isinstance(doc, dict):
        raise ValueError("document kld illisible : un objet JSON "
                         "est attendu, reçu %r" % (doc,))
    if doc.get("statut") not in (None, "exécutée"):
        raise ValueError("mesure non exécutée dans ce fichier : %s"
                         % doc.get("statut"))
    par_position = doc.get("par_position")
    if not par_position:
        raise ValueError(
            "format ancien sans série par position : intervalle "
            "non rétro-calculable, aucun nombre fabriqué (mesure "
            "antérieure à la règle kld-ic-v1)")
    if not isinstance(par_position, dict):
        raise ValueError("série par position illisible : un objet "
                         "par quantité est attendu, reçu %r"
                         % (par_position,))
    n = doc.get("positions")
    if isinstance(n, bool) or not isinstance(n, int) or n <= 0:
        raise ValueError("positions illisibles ou absentes : %r"
                         % (n,))
    # Champs republiés tels quels dans le résumé : revérifiés
    # avant publication (ronde 36, 15 décembre 2026). Avant, un
    # k texte, un eps NaN, une masse planchée négative ou un
    # hors-top-K supérieur au nombre de positions traversaient
    # le recalcul bloquant et ressortaient dans le résumé.
    if doc.get("k") is not None:
        if isinstance(doc["k"], bool) \
                or not isinstance(doc["k"], int) or doc["k"] <= 0:
            raise ValueError("k illisible ou absent : %r"
                             % (doc.get("k"),))
    if doc.get("eps") is not None:
        eps_doc = _nombre_fini(doc["eps"], "eps du document")
        if eps_doc <= 0.0 or eps_doc >= 1.0:
            raise ValueError("eps du document hors de ]0 ; 1[ : "
                             "%r" % (doc.get("eps"),))
    for nom_masse in ("masse_planchee_base", "masse_planchee_mod"):
        if nom_masse not in doc:
            raise ValueError("champ absent du document : %s"
                             % nom_masse)
        masse = _nombre_fini(doc[nom_masse], nom_masse)
        if masse < 0.0:
            raise ValueError("%s négative : %r"
                             % (nom_masse, doc[nom_masse]))
    for nom_hors in ("hors_topk_base", "hors_topk_mod"):
        if nom_hors not in doc:
            raise ValueError("champ absent du document : %s"
                             % nom_hors)
        hors = doc[nom_hors]
        if isinstance(hors, bool) or not isinstance(hors, int) \
                or hors < 0 or hors > n:
            raise ValueError("%s illisible : %r (un entier entre "
                             "0 et %d est attendu)"
                             % (nom_hors, hors, n))
    for nom in QUANTITES:
        if nom not in doc:
            raise ValueError("quantité absente du document : %s"
                             % nom)
        publiee = _nombre_fini(doc[nom], "moyenne publiée de %s"
                               % nom)
        serie = par_position.get(nom)
        if serie is None:
            raise ValueError("série par position absente : %s" % nom)
        if not isinstance(serie, (list, tuple)):
            raise ValueError("série par position illisible pour "
                             "%s : une liste de nombres est "
                             "attendue, reçu %r" % (nom, serie))
        serie = [_nombre_fini(v, "série %s, position %d" % (nom, i))
                 for i, v in enumerate(serie)]
        if len(serie) != n:
            raise ValueError(
                "positions incohérentes pour %s : %d valeurs contre "
                "%d positions déclarées" % (nom, len(serie), n))
        moyenne = sum(serie) / float(len(serie))
        if abs(moyenne - publiee) > TOLERANCE:
            raise ValueError(
                "moyenne recalculée différente pour %s : %.12f "
                "contre %.12f publiée" % (nom, moyenne, publiee))
    intervalles, decision = kld_mod.intervalles_depuis_series(
        par_position)
    stocke = doc.get("intervalles_bootstrap")
    if stocke is not None:
        if not isinstance(stocke, dict) \
                or not isinstance(stocke.get("par_quantite"), dict):
            raise ValueError("intervalles stockés illisibles : un "
                             "objet par quantité est attendu")
        for nom in QUANTITES:
            ic = intervalles["par_quantite"][nom]["ic_95"]
            bloc_stocke = stocke["par_quantite"].get(nom)
            if not isinstance(bloc_stocke, dict) \
                    or not isinstance(bloc_stocke.get("ic_95"),
                                      (list, tuple)) \
                    or len(bloc_stocke["ic_95"]) != 2:
                raise ValueError("intervalle stocké illisible "
                                 "pour %s" % nom)
            ic_stocke = [_nombre_fini(
                v, "intervalle stocké de %s" % nom)
                for v in bloc_stocke["ic_95"]]
            if (abs(ic[0] - ic_stocke[0]) > TOLERANCE
                    or abs(ic[1] - ic_stocke[1]) > TOLERANCE):
                raise ValueError(
                    "intervalle recalculé différent pour %s : "
                    "[%.12f ; %.12f] contre [%.12f ; %.12f] publié"
                    % (nom, ic[0], ic[1], ic_stocke[0], ic_stocke[1]))
            for champ in ("moyenne", "largeur"):
                if champ in bloc_stocke:
                    valeur = _nombre_fini(
                        bloc_stocke[champ],
                        "%s stockée de %s" % (champ, nom))
                    if abs(valeur - intervalles["par_quantite"]
                           [nom][champ]) > TOLERANCE:
                        raise ValueError(
                            "%s stockée différente pour %s : "
                            "%.12f contre %.12f recalculée"
                            % (champ, nom, valeur,
                               intervalles["par_quantite"]
                               [nom][champ]))
        if stocke.get("methode") != intervalles["methode"] \
                or stocke.get("tirages") != intervalles["tirages"] \
                or stocke.get("graine") != intervalles["graine"]:
            raise ValueError(
                "métadonnées des intervalles stockés différentes "
                "du recalcul : méthode, tirages ou graine ne "
                "correspondent pas à la règle figée")
    decision_stockee = doc.get("decision_derive")
    if decision_stockee is not None:
        if not isinstance(decision_stockee, dict):
            raise ValueError("décision stockée illisible : un "
                             "objet est attendu, reçu %r"
                             % (decision_stockee,))
        if decision_stockee.get("verdict") != decision["verdict"]:
            raise ValueError(
                "verdict recalculé différent : %r contre %r publié"
                % (decision["verdict"],
                   decision_stockee.get("verdict")))
        if decision_stockee.get("regle") != decision["regle"] \
                or decision_stockee.get("seuil_derive_faible") \
                != decision["seuil_derive_faible"] \
                or decision_stockee.get("seuil_derive_majeure") \
                != decision["seuil_derive_majeure"] \
                or decision_stockee.get("drapeaux") \
                != decision["drapeaux"]:
            raise ValueError(
                "décision stockée différente du recalcul : règle, "
                "seuils ou drapeaux ne correspondent pas à la "
                "règle figée")
    return {
        "mesure": "KLD contre la base, intervalles (règle %s)"
                  % kld_mod.REGLE_KLD_IC,
        "positions": n,
        "k": doc.get("k"),
        "eps": doc.get("eps"),
        "quantites": {
            nom: {"moyenne": doc[nom],
                  "ic_95": intervalles["par_quantite"][nom]["ic_95"],
                  "largeur": intervalles["par_quantite"][nom]["largeur"]}
            for nom in QUANTITES},
        "masse_planchee_base": doc.get("masse_planchee_base"),
        "masse_planchee_mod": doc.get("masse_planchee_mod"),
        "hors_topk_base": doc.get("hors_topk_base"),
        "hors_topk_mod": doc.get("hors_topk_mod"),
        "intervalles_bootstrap": {
            "methode": intervalles["methode"],
            "tirages": intervalles["tirages"],
            "graine": intervalles["graine"]},
        "decision_derive": decision,
    }


def rendre_md(resume):
    q = resume["quantites"]
    d = resume["decision_derive"]
    lignes = [
        "# KLD contre la base, intervalles de confiance (règle %s)"
        % kld_mod.REGLE_KLD_IC,
        "",
        "Bootstrap percentile sur les %d positions du corpus de "
        "dérive (%d tirages, graine %d), recalcul bloquant contre "
        "la série par position archivée dans kld.json."
        % (resume["positions"],
           resume["intervalles_bootstrap"]["tirages"],
           resume["intervalles_bootstrap"]["graine"]),
        "",
        "```mermaid",
        "flowchart LR",
        "  A[\"Série par position dans kld.json\"] --> "
        "B[\"Bootstrap percentile, graine figée\"]",
        "  B --> C[\"IC 95 % par quantité\"]",
        "  C --> D{\"IC de KL base contre modifié<br/>contre les "
        "seuils figés 0,10 et 1,0\"}",
        "  D --> E[\"Verdict de dérive publié\"]",
        "```",
        "",
        "| Quantité | Moyenne (nats/jeton) | IC 95 % | Largeur |",
        "|---|---|---|---|",
    ]
    for nom, libelle in (("kld_base_mod", "KL base contre modifié"),
                         ("kld_mod_base", "KL modifié contre base"),
                         ("delta_ce", "Delta CE")):
        bloc = q[nom]
        lignes.append("| %s | %.4f | [%.4f ; %.4f] | %.4f |"
                      % (libelle, bloc["moyenne"], bloc["ic_95"][0],
                         bloc["ic_95"][1], bloc["largeur"]))
    lignes += [
        "",
        "Verdict de la règle %s (lu sur l'intervalle de KL base "
        "contre modifié, seuils %.2f et %.1f) : **%s**."
        % (d["regle"], d["seuil_derive_faible"],
           d["seuil_derive_majeure"], d["verdict"]),
    ]
    for drapeau in d["drapeaux"]:
        lignes.append("")
        lignes.append("Drapeau : %s." % drapeau)
    lignes += [
        "",
        "Limite : l'intervalle mesure la variabilité entre "
        "positions du seul corpus de dérive figé du banc ; il ne "
        "dit rien de la variabilité entre corpus, que la règle ne "
        "prétend pas estimer.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Intervalles KLD, recalcul bloquant (règle %s)"
                    % kld_mod.REGLE_KLD_IC)
    ap.add_argument("--kld", required=True,
                    help="Fichier kld.json à revérifier")
    ap.add_argument("--sortie", default=None)
    ap.add_argument("--sortie-md", default=None)
    args = ap.parse_args(argv)
    try:
        with open(args.kld, encoding="utf-8") as f:
            doc = json.load(f)
        resume = analyser(doc)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as e:
        print("Analyse refusée : %s" % e)
        return 2
    try:
        if args.sortie:
            with open(args.sortie, "w", encoding="utf-8") as f:
                json.dump(resume, f, ensure_ascii=False, indent=2)
            print("Écrit : %s" % args.sortie)
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(rendre_md(resume))
            print("Écrit : %s" % args.sortie_md)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as e:
        print("Analyse refusée : sortie impossible : %s" % e)
        return 2
    try:
        d = resume["decision_derive"]
        print("KLD base contre modifié : %.4f, IC 95 %% [%.4f ; %.4f], "
              "verdict : %s"
              % (resume["quantites"]["kld_base_mod"]["moyenne"],
                 resume["quantites"]["kld_base_mod"]["ic_95"][0],
                 resume["quantites"]["kld_base_mod"]["ic_95"][1],
                 d["verdict"]))
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as e:
        print("Analyse refusée : %s" % e)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
