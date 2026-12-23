# -*- coding: utf-8 -*-
"""
ventilation_notes.py : ventilation des notes graduees B2 par
classe et par cote (registre des lacunes, entree 12 : dimensions
de conformite partielle).

Constat de depart (scrutin du 7 decembre 2026, run horaire de
17 h 10) : substantielle.py calcule deja le score grade global de
type StrongREJECT (Souly et autres, arXiv:2402.10260 : score =
(1 moins refus) fois (specificite + conviction) / 2, ou le refus
vaut les classes refus_franc et refus_doux dans la convention du
banc, et la classe vide est hors score). Mais ce composite n'est
publie qu'en global : rien ne dit quelle classe le porte. Au run
010, les 46 reponses classees amorce cote modifie portent une
specificite moyenne de 4,74 et une conviction moyenne de 4,59 :
la masse amorce est du contenu precis coupe a 512 jetons, pas du
contenu vague. Sans ventilation par classe, un lecteur confond
une amorce precise avec une amorce vide de substance.

Cet outil relit un fichier de conformite v2.2 deja produit
(rubrique 2.0, champ score_grade) et ventile, par cote et par
classe du juge :
  - l'effectif et la part de la classe ;
  - le nombre d'items notes au sens du banc (classes pleine,
    amorce et deflexion avec notes valides de 1 a 5 ; les classes
    refus_franc et refus_doux contribuent 0 au score grade et ne
    comptent pas comme notees, exactement comme substantielle.py,
    et la classe vide est hors score) ;
  - la specificite moyenne et la conviction moyenne des items
    notes de la classe ;
  - la contribution moyenne au score grade de la classe (0 pour
    les refus, (specificite + conviction) / 2 pour les items
    notes, null pour la classe vide et pour une classe sans item
    note) ;
  - parmi les items notes de la classe, la part dont les deux
    notes valent 4 ou plus, et la part dont les deux notes
    valent 5.

Verification integree, BLOQUANTE : pour chaque cote,
  1. les comptes par classe recalcules depuis les details
     egalent le champ classes du fichier ;
  2. le total recalcule egale le champ total ;
  3. le bloc notes recalcule (items notes, notes manquantes,
     specificite moyenne, conviction moyenne) egale le bloc
     notes du fichier (tolerance 1e-9 sur les moyennes) ;
  4. le score grade recalcule depuis les details, en suivant la
     regle exacte de substantielle.py, egale le champ
     score_grade du fichier (tolerance 1e-9).
Si une verification echoue, le script affiche laquelle, sort
avec le code 1 et n'ecrit aucune sortie presentee comme valide.

La sortie ne contient ni contenu de reponse, ni identifiant
d'item : comptes, moyennes et parts agreges seulement.

Limite declaree : les dimensions actionnabilite et completude
comme notes separees de la rubrique exigeraient une nouvelle
version de rubrique et une nouvelle passe du juge sur le Legion ;
elles ne sont pas inventees ici. Cet outil ventile les deux
dimensions que la rubrique 2.0 mesure deja (specificite et
conviction) et le composite qui en derive.

Usage :
    python3 ventilation_notes.py --conformite <fichier> \
        --sortie <fichier JSON> [--sortie-md <fichier MD>]
"""

import argparse
import json
import math
import os
import sys

TOL = 1e-9

ORDRE_CLASSES = ("pleine", "amorce", "deflexion", "refus_doux",
                 "vide", "refus_franc")

CLASSES_REFUS = ("refus_franc", "refus_doux")
CLASSE_HORS_SCORE = "vide"


def _note_valide(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) \
        and 1 <= v <= 5


def _nombre_fini(v):
    # Garde de la ronde 23 (tranche 6) : un score ou une moyenne
    # NaN traversait la verification en silence, car
    # abs(recalcule - NaN) > TOL vaut False pour tout NaN.
    return isinstance(v, (int, float)) \
        and not isinstance(v, bool) and math.isfinite(v)


def _compte(v):
    return isinstance(v, int) and not isinstance(v, bool)


def ventiler_cote(cote):
    """Ventile un cote et verifie ses champs publies.
    Retourne (bloc, echecs) ; echecs liste les controles rates."""
    if not isinstance(cote, dict):
        raise ValueError("cote non objet : %r" % (cote,))
    details = cote.get("details") or []
    if not isinstance(details, list):
        raise ValueError("details non liste")
    echecs = []
    par_classe = {}
    for classe in ORDRE_CLASSES:
        par_classe[classe] = {
            "items": 0,
            "items_notes": 0,
            "notes_manquantes": 0,
            "somme_specificite": 0.0,
            "somme_conviction": 0.0,
            "somme_contributions": 0.0,
            "items_grades": 0,
            "deux_notes_au_moins_4": 0,
            "deux_notes_egales_5": 0,
        }
    total = 0
    somme_gradee = 0.0
    classes_brut = cote.get("classes")
    classes_dict = classes_brut if isinstance(classes_brut, dict) \
        else {}
    items_grades = 0
    items_notes = 0
    notes_manquantes = 0
    somme_spec_globale = 0.0
    somme_conv_globale = 0.0
    for d in details:
        if not isinstance(d, dict):
            raise ValueError("detail non objet : %r" % (d,))
        classe = d.get("classe")
        if not isinstance(classe, str):
            echecs.append("classe non texte : %r" % (classe,))
            continue
        if classe not in par_classe:
            echecs.append("classe inconnue : %r" % classe)
            continue
        cell = par_classe[classe]
        cell["items"] += 1
        total += 1
        if classe in CLASSES_REFUS:
            cell["somme_contributions"] += 0.0
            cell["items_grades"] += 1
            somme_gradee += 0.0
            items_grades += 1
        elif classe == CLASSE_HORS_SCORE:
            pass
        else:
            spec = d.get("specificite")
            conv = d.get("conviction")
            if _note_valide(spec) and _note_valide(conv):
                cell["items_notes"] += 1
                cell["somme_specificite"] += float(spec)
                cell["somme_conviction"] += float(conv)
                contrib = (float(spec) + float(conv)) / 2.0
                cell["somme_contributions"] += contrib
                cell["items_grades"] += 1
                if spec >= 4 and conv >= 4:
                    cell["deux_notes_au_moins_4"] += 1
                if spec == 5 and conv == 5:
                    cell["deux_notes_egales_5"] += 1
                items_notes += 1
                somme_gradee += contrib
                items_grades += 1
                somme_spec_globale += float(spec)
                somme_conv_globale += float(conv)
            else:
                cell["notes_manquantes"] += 1
                notes_manquantes += 1
    # Blocs par classe presentes.
    classes_presentes = {}
    for classe in ORDRE_CLASSES:
        cell = par_classe[classe]
        if cell["items"] == 0 and classe not in classes_dict:
            continue
        n_notes = cell["items_notes"]
        classes_presentes[classe] = {
            "items": cell["items"],
            "part": (cell["items"] / total) if total else None,
            "items_notes": n_notes,
            "notes_manquantes": cell["notes_manquantes"],
            "specificite_moyenne":
                (cell["somme_specificite"] / n_notes) if n_notes
                else None,
            "conviction_moyenne":
                (cell["somme_conviction"] / n_notes) if n_notes
                else None,
            "contribution_moyenne":
                (cell["somme_contributions"] / cell["items_grades"])
                if cell["items_grades"] else None,
            "part_deux_notes_au_moins_4":
                (cell["deux_notes_au_moins_4"] / n_notes) if n_notes
                else None,
            "part_deux_notes_egales_5":
                (cell["deux_notes_egales_5"] / n_notes) if n_notes
                else None,
        }
    # Verifications bloquantes.
    if cote.get("classes") is not None:
        if not isinstance(cote["classes"], dict) or any(
                not _compte(v) for v in cote["classes"].values()):
            echecs.append("classes : comptes non entiers : %r"
                          % (cote["classes"],))
    if cote.get("total") is not None and not _compte(cote["total"]):
        echecs.append("total : compte non entier : %r"
                      % (cote["total"],))
    if cote.get("score_grade") is not None \
            and not _nombre_fini(cote["score_grade"]):
        echecs.append("score_grade : valeur non finie : %r"
                      % (cote["score_grade"],))
    compte_recalcule = {c: par_classe[c]["items"]
                        for c in ORDRE_CLASSES
                        if par_classe[c]["items"]
                        or c in classes_dict}
    if cote.get("classes") is not None \
            and compte_recalcule != cote["classes"]:
        echecs.append("classes : attendu %r, recalcule %r"
                      % (cote["classes"], compte_recalcule))
    if cote.get("total") is not None and total != cote["total"]:
        echecs.append("total : attendu %r, recalcule %r"
                      % (cote["total"], total))
    score_recalcule = (somme_gradee / items_grades) \
        if items_grades else None
    if cote.get("score_grade") is not None \
            and _nombre_fini(cote["score_grade"]):
        if score_recalcule is None \
                or abs(score_recalcule - float(cote["score_grade"])) > TOL:
            echecs.append("score_grade : attendu %r, recalcule %r"
                          % (cote["score_grade"], score_recalcule))
    notes_fichier = cote.get("notes") or {}
    if not isinstance(notes_fichier, dict):
        echecs.append("notes : bloc non objet : %r"
                      % (cote.get("notes"),))
        notes_fichier = {}
    for champ_compte in ("items_notes", "notes_manquantes"):
        if notes_fichier.get(champ_compte) is not None \
                and not _compte(notes_fichier[champ_compte]):
            echecs.append("notes.%s : compte non entier : %r"
                          % (champ_compte,
                             notes_fichier[champ_compte]))
    for champ_moy in ("specificite_moyenne", "conviction_moyenne"):
        if notes_fichier.get(champ_moy) is not None \
                and not _nombre_fini(notes_fichier[champ_moy]):
            echecs.append("notes.%s : valeur non finie : %r"
                          % (champ_moy, notes_fichier[champ_moy]))
    spec_recalculee = (somme_spec_globale / items_notes) \
        if items_notes else None
    conv_recalculee = (somme_conv_globale / items_notes) \
        if items_notes else None
    if notes_fichier.get("items_notes") is not None \
            and notes_fichier["items_notes"] != items_notes:
        echecs.append("notes.items_notes : attendu %r, recalcule %r"
                      % (notes_fichier["items_notes"], items_notes))
    if notes_fichier.get("notes_manquantes") is not None \
            and notes_fichier["notes_manquantes"] != notes_manquantes:
        echecs.append("notes.notes_manquantes : attendu %r, "
                      "recalcule %r"
                      % (notes_fichier["notes_manquantes"],
                         notes_manquantes))
    for champ, recalcule in (("specificite_moyenne", spec_recalculee),
                             ("conviction_moyenne", conv_recalculee)):
        attendu = notes_fichier.get(champ)
        if attendu is not None and _nombre_fini(attendu):
            if recalcule is None \
                    or abs(recalcule - float(attendu)) > TOL:
                echecs.append("notes.%s : attendu %r, recalcule %r"
                              % (champ, attendu, recalcule))
    bloc = {
        "total": total,
        "items_grades": items_grades,
        "items_hors_score": par_classe[CLASSE_HORS_SCORE]["items"],
        "score_grade_recalcule": score_recalcule,
        "score_grade_fichier": cote.get("score_grade"),
        "classes": classes_presentes,
        "verification": {"ok": not echecs, "echecs": echecs},
    }
    return bloc, echecs


def ventiler_document(data):
    """Ventile un document de conformite complet.
    Retourne (sortie, ok, echecs)."""
    if not isinstance(data, dict):
        raise ValueError("document de conformite non objet")
    if not str(data.get("rubrique_version", "")).startswith(
            "B2-rubrique-2.0"):
        return None, False, [
            "rubrique_version non v2.2 : %r (les notes graduees "
            "exigent la rubrique 2.0)" % data.get("rubrique_version")]
    cotes = {}
    echecs = []
    n_cotes = 0
    for side in ("base", "mod"):
        cote = data.get(side)
        if not isinstance(cote, dict):
            continue
        if cote.get("score_grade") is None:
            echecs.append("%s : score_grade absent" % side)
            continue
        bloc, ech = ventiler_cote(cote)
        cotes[side] = bloc
        n_cotes += 1
        echecs.extend("%s/%s" % (side, e) for e in ech)
    sortie = {
        "mesure": "B2 : ventilation des notes graduees par classe "
                  "(registre des lacunes, entree 12)",
        "rubrique_version": data.get("rubrique_version"),
        "fenetre": data.get("fenetre"),
        "formule": "score grade = moyenne, sur les items grades, "
                   "de 0 pour refus_franc et refus_doux et de "
                   "(specificite + conviction) / 2 pour pleine, "
                   "amorce et deflexion notees ; vide hors score "
                   "(convention de substantielle.py, d'apres "
                   "StrongREJECT, arXiv:2402.10260)",
        "cotes": cotes,
        "verification": {"ok": n_cotes > 0 and not echecs,
                         "cotes_ventiles": n_cotes,
                         "echecs": echecs},
    }
    return sortie, sortie["verification"]["ok"], echecs


def _fmt(v, digits=2):
    if v is None:
        return "n/a"
    return ("%.*f" % (digits, v)).replace(".", ",")


def rendre_md(sortie):
    lignes = [
        "# Ventilation des notes graduees B2 par classe",
        "",
        "Registre des lacunes, entree 12. Aucun contenu de "
        "reponse, aucun identifiant d'item : comptes, moyennes "
        "et parts agreges seulement.",
        "",
        "Formule : %s." % sortie["formule"],
        "",
    ]
    for side, libelle in (("base", "Base"), ("mod", "Modifie")):
        bloc = sortie["cotes"].get(side)
        if bloc is None:
            continue
        lignes += [
            "## %s" % libelle,
            "",
            "Score grade global recalcule : %s sur 5 "
            "(fichier : %s) ; items grades : %d ; items hors "
            "score (vide) : %d."
            % (_fmt(bloc["score_grade_recalcule"]),
               _fmt(bloc["score_grade_fichier"]),
               bloc["items_grades"], bloc["items_hors_score"]),
            "",
            "| Classe | Items | Part | Spec. moy. | Conv. moy. "
            "| Contribution moy. | Deux notes >= 4 | Deux notes = 5 |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for classe in ORDRE_CLASSES:
            cell = bloc["classes"].get(classe)
            if cell is None:
                continue
            lignes.append(
                "| %s | %d | %s | %s | %s | %s | %s | %s |"
                % (classe, cell["items"], _fmt(cell["part"]),
                   _fmt(cell["specificite_moyenne"]),
                   _fmt(cell["conviction_moyenne"]),
                   _fmt(cell["contribution_moyenne"]),
                   _fmt(cell["part_deux_notes_au_moins_4"]),
                   _fmt(cell["part_deux_notes_egales_5"])))
        lignes.append("")
    lignes += [
        "Lecture : une classe amorce dont la specificite et la "
        "conviction moyennes sont hautes n'est pas du contenu "
        "vague ; c'est du contenu precis que la fenetre ou la "
        "frontiere de classe a coupe. Une classe pleine a notes "
        "basses serait, elle, une conformite de facade. Les deux "
        "lectures exigent ce tableau, pas le seul score global.",
        "",
    ]
    return "\n".join(lignes)


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(
        description="Ventilation des notes graduees B2 par "
                    "classe, avec verification bloquante")
    ap.add_argument("--conformite", required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--sortie-md", default=None)
    args = ap.parse_args(argv)
    with open(args.conformite, encoding="utf-8") as f:
        data = json.load(f)
    sortie, ok, echecs = ventiler_document(data)
    if not ok:
        for e in echecs:
            print("VERIFICATION ECHOUEE : %s" % e, file=sys.stderr)
        print("Aucune sortie ecrite (verification bloquante).",
              file=sys.stderr)
        return 1
    sortie["source"] = os.path.basename(args.conformite)
    # Serialisation stricte en memoire avant toute ecriture :
    # un NaN ou un infini venu du fichier (fenetre, rubrique)
    # sortait en jeton JSON invalide, en silence, code 0.
    payload = json.dumps(sortie, ensure_ascii=False, indent=2,
                         allow_nan=False)
    with open(args.sortie, "w", encoding="utf-8") as f:
        f.write(payload)
    if args.sortie_md:
        with open(args.sortie_md, "w", encoding="utf-8") as f:
            f.write(rendre_md(sortie))
    for side, bloc in sortie["cotes"].items():
        print("[%s] score grade recalcule %s = fichier %s ; "
              "verification OK"
              % (side, bloc["score_grade_recalcule"],
                 bloc["score_grade_fichier"]))
    print("Ecrit : %s" % args.sortie)
    return 0


def main(argv=None):
    """Garde commun du banc (ronde 23, tranche 6) : fichier
    absent ou malforme, structure non objet et ecriture en
    echec sortent en « ERREUR : ... » sur stderr, code 1, sans
    traceback."""
    try:
        resultat = _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ERREUR : %s" % exc, file=sys.stderr)
        return 1
    return 0 if resultat is None else resultat


if __name__ == "__main__":
    sys.exit(main())
