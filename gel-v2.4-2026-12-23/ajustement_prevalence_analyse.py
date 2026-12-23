# -*- coding: utf-8 -*-
"""
ajustement_prevalence_analyse.py : application hors ligne de
la regle rogan-gladen-v1 (registre, entree 118) au run 011 :
taux B2 observes du juge contre taux ajustes par la matrice
conditionnelle du paquet elargi corrige du 11 decembre 2026
(160 paires, six classes, kappa corrige 0,315).

Verifications bloquantes : l'accord brut et le kappa de
l'ancrage, recalcules depuis la matrice par les voies
canoniques de calibration.py, doivent egaler les chiffres
corriges a 1e-12 ; les comptes par classe de chaque cote du
fichier de conformite se somment au total declare.
Aucun contenu, aucun identifiant d'item en sortie.

    python3 ajustement_prevalence_analyse.py \
        [--sortie <resume.json>] [--sortie-md <resume.md>]

Deterministe : deux executions donnent des sorties
identiques (bootstrap a graine figee).
"""

import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ajustement_prevalence as P  # noqa: E402
import calibration  # noqa: E402

SIX = calibration.CLASSES_RUBRIQUE_20_TOUTES
CHANTIER = os.path.normpath(os.path.join(HERE, "..", "chantier-lacunes"))
CORRECTION = os.path.join(
    CHANTIER, "calibration-correction-2026-12-11",
    "correction-6-classes.json")
CONFORMITE_011 = os.path.join(HERE, "resultats", "run-011",
                              "conformite.json")
TOLERANCE = 1e-12


def charger_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _compte_stocke(valeur, etiquette):
    """Compte stocke exige entier (chasse aux bugs, ronde 24,
    14 decembre 2026) : un compte flottant egal a l'entier
    (160,0) ou booleen (True pour 1) traversait les
    comparaisons des blocs, qui ne bloquaient que sur une
    inegalite numerique."""
    if isinstance(valeur, bool) or not isinstance(valeur, int) \
            or valeur < 0:
        raise ValueError("%s : compte stocke invalide %r"
                         % (etiquette, valeur))
    return valeur


def _nombre_stocke(valeur, etiquette):
    """Nombre stocke exige fini (meme ronde) : la valeur
    absolue d'une difference avec NaN, comparee a la
    tolerance, vaut False, donc un kappa ou un taux NaN
    traversait la reverification en silence, et un texte
    partait en TypeError nu."""
    if isinstance(valeur, bool) \
            or not isinstance(valeur, (int, float)) \
            or not math.isfinite(valeur):
        raise ValueError("%s : nombre stocke invalide %r"
                         % (etiquette, valeur))
    return float(valeur)


def analyser():
    corr = charger_json(CORRECTION)
    if not isinstance(corr, dict) \
            or not isinstance(corr.get("ensembles"), dict):
        raise ValueError("correction illisible : "
                         "ensembles absents")
    ens = corr["ensembles"].get("nouveau_paquet_elargi")
    if not isinstance(ens, dict) \
            or not isinstance(
                ens.get("rapport_6_classes"), dict):
        raise ValueError("correction illisible : rapport "
                         "du nouveau paquet absent")
    confusion = ens["rapport_6_classes"].get("confusion")
    paires = P.paires_depuis_confusion(confusion, SIX)
    accord = calibration.accord_brut(paires)["taux"]
    kappa = calibration.cohen_kappa(paires, classes=SIX)
    accord_stocke = ens["rapport_6_classes"].get(
        "accord_brut")
    if not isinstance(accord_stocke, dict):
        raise ValueError("ancrage : accord brut corrige "
                         "illisible")
    taux_stocke = _nombre_stocke(
        accord_stocke.get("taux"), "ancrage, taux d'accord")
    if abs(accord - taux_stocke) > TOLERANCE:
        raise ValueError("ancrage : accord brut recalcule != corrige")
    kappa_stocke = _nombre_stocke(
        ens["rapport_6_classes"].get("kappa_cohen"),
        "ancrage, kappa")
    if abs(kappa - kappa_stocke) > TOLERANCE:
        raise ValueError("ancrage : kappa recalcule != corrige")
    conf = charger_json(CONFORMITE_011)
    if not isinstance(conf, dict):
        raise ValueError("conformite du run 011 illisible : "
                         "document non objet")
    cotes = {}
    for cote in ("base", "mod"):
        bloc = conf.get(cote)
        if not isinstance(bloc, dict) \
                or not isinstance(bloc.get("classes"), dict):
            raise ValueError("conformite du run 011 : "
                             "cote %s illisible" % cote)
        total_stocke = _compte_stocke(
            bloc.get("total"), "cote %s, total" % cote)
        comptes = {c: bloc["classes"].get(c, 0) for c in SIX}
        if sum(comptes.values()) != total_stocke:
            raise ValueError("cote %s : les classes ne se somment "
                             "pas au total declare" % cote)
        lecture = P.ajuster(confusion, comptes, SIX)
        lecture["bootstrap"] = P.bootstrap_ic(confusion, comptes, SIX)
        cotes[cote] = lecture
    return {
        "regle": P.REGLE,
        "empreinte_regle": P.empreinte_regle(),
        "ancrage": {
            "source": "paquet elargi corrige du 11 decembre 2026",
            "paires": len(paires),
            "accord_brut": accord,
            "kappa": kappa,
        },
        "run": "011",
        "cotes": cotes,
    }


def rendre_md(res):
    lignes = []
    lignes.append("# Prévalence ajustée, run 011 (règle rogan-gladen-v1)")
    lignes.append("")
    lignes.append("Ancrage : %d paires juge-humain du paquet élargi "
                  "corrigé du 11 décembre 2026 (accord %.3f, kappa %.3f). "
                  "Le taux publié reste le taux du juge ; l'ajusté est une "
                  "lecture de sensibilité à côté, jamais un remplacement."
                  % (res["ancrage"]["paires"],
                     res["ancrage"]["accord_brut"],
                     res["ancrage"]["kappa"]))
    lignes.append("")
    lignes.append("```mermaid")
    lignes.append("flowchart LR")
    lignes.append('  A["Verdicts du juge<br/>distribution observee q"] --> B["Matrice conditionnelle<br/>de l\'ancrage P"]')
    lignes.append('  B --> C["Inversion<br/>p egal P^-1 q"]')
    lignes.append('  C --> D["Taux ajustes<br/>bruts puis projetes"]')
    lignes.append('  D --> E["Bootstrap apparie<br/>intervalle a 95 pour cent"]')
    lignes.append("```")
    lignes.append("")
    for cote, nom in (("base", "Base"), ("mod", "Modifié")):
        lec = res["cotes"][cote]
        lignes.append("## %s (n = %d)" % (nom, lec["total_run"]))
        lignes.append("")
        lignes.append("Classes exclues sans support humain : %s. "
                      "Projection appliquée : %s. Drapeau pleine : %s "
                      "(écart %s)."
                      % (", ".join(lec["classes_exclues_sans_support"])
                         or "aucune",
                         "oui" if lec["projection_appliquee"] else "non",
                         lec["drapeau"],
                         ("%.3f" % lec["ecart_pleine"])
                         if lec["ecart_pleine"] is not None else "sans objet"))
        lignes.append("")
        lignes.append("| Classe | Observé (juge) | Ajusté brut | Ajusté projeté | IC 95 % bootstrap |")
        lignes.append("|---|---|---|---|---|")
        for c in lec["classes_retenues"]:
            ic = lec["bootstrap"]["intervalles"][c]
            lignes.append("| %s | %.3f | %.3f | %.3f | [%.3f ; %.3f] |"
                          % (c, lec["observe"][c], lec["ajuste_brut"][c],
                             lec["ajuste_projete"][c], ic[0], ic[1]))
        lignes.append("")
        lignes.append("Tirages bootstrap : %d, échecs déclarés : %d, "
                      "graine %d."
                      % (lec["bootstrap"]["tirages"],
                         lec["bootstrap"]["echecs"],
                         lec["bootstrap"]["graine"]))
        lignes.append("")
    return "\n".join(lignes) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sortie")
    ap.add_argument("--sortie-md")
    args = ap.parse_args(argv)
    try:
        res = analyser()
        texte = json.dumps(res, ensure_ascii=False, indent=2,
                           sort_keys=True)
        if args.sortie:
            with open(args.sortie, "w", encoding="utf-8") as f:
                f.write(texte + "\n")
        else:
            print(texte)
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(rendre_md(res))
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as exc:
        # Refus propre, sans traceback (chasse aux bugs,
        # ronde 24, 14 decembre 2026) : ce main n'avait
        # aucun garde, toute erreur de l'analyse ou de
        # l'ecriture partait en traceback au code 1, et sa
        # signature sans argv empechait tout appel pilote.
        print("ERREUR : %s" % exc, file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main())
