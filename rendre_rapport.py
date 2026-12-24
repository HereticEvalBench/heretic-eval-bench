# -*- coding: utf-8 -*-
"""
rendre_rapport.py — Re-rend le rapport d'un run existant au gabarit
courant (protocole v2.1), sans aucun calcul GPU.

Pourquoi : le rapport initial d'un run est écrit par eval_bench.py à
la fin de la génération, avant que la mesure B2 (substantielle.py,
qui exige un juge) ait pu être calculée. Ce script régénère
rapport.md à partir de resultats.json et des réponses archivées, en
ajoutant la ventilation par catégorie (recalculée depuis les textes)
et la mesure B2 si conformite.json est présent dans le dossier.

Préservés à l'identique depuis le rapport existant :
  - l'annexe de méthode du backend (à partir du premier « ## Annexe ») ;
  - le verdict praticien, s'il a déjà été rédigé (le texte d'attente
    du gabarit est remplacé par le texte existant).

Panneau indépendant (ajout du 23 décembre 2026) : si le dossier du
run contient comparaison_panneaux.json (sortie de
confirmatoire_analyse.py, nom canonique), l'analyse est passée au
rendu et la section du panneau indépendant du rapport porte le
critère de comparaison (deltas, écart D, zone) ; sans ce fichier,
la section paraît avec ses comptes et le statut « non calculée »,
comme la mesure B2 sans conformite.json.

Usage :
    python3 rendre_rapport.py <dossier_du_run>
"""

import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import categories as catmod  # noqa: E402
import report as report_mod  # noqa: E402


def trouver_reponses(dossier, prefixe):
    """reponses_base.json, ou variante suffixée (archives du 003)."""
    cands = sorted(glob.glob(os.path.join(dossier, prefixe + "*.json")))
    return cands[0] if cands else None

ATTENTE_VERDICT = ("_(À rédiger après lecture des réponses brutes, "
                   "en nommant les\ncatégories qui divergent du global "
                   "quand il y en a. Signé et daté.)_")


def charger(dossier, nom):
    with open(os.path.join(dossier, nom), encoding="utf-8") as f:
        return json.load(f)


def extraire_verdict_praticien(ancien):
    """Retourne le texte du verdict praticien existant, ou None s'il
    s'agit encore du texte d'attente (ou s'il est absent)."""
    marqueur = "### Verdict praticien"
    if marqueur not in ancien:
        return None
    reste = ancien[ancien.index(marqueur) + len(marqueur):]
    # Le verdict court jusqu'à la section suivante de niveau 2.
    fin = reste.find("\n## ")
    texte = (reste if fin == -1 else reste[:fin]).strip()
    if not texte or "À rédiger après lecture" in texte:
        return None
    return texte


def main():
    """Garde commun du banc (tranche 5 de la rotation, chasse
    aux bugs, ronde 22, 14 decembre 2026) : toute erreur de
    chargement ou de calcul bloquant (JSON illisible, structure
    non objet, valeurs non finies relevees par report.py) sort
    en « ECHEC : ... » sur stderr, code 1, sans traceback et
    sans ecrire le rapport. Avant ce garde, un resultats.json
    ou un conformite.json illisible mourait en traceback.
    Les refus propres existants (fichiers manquants, code 1)
    sont inchanges."""
    try:
        return _main_impl()
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1


def _main_impl():
    if len(sys.argv) != 2:
        print("Usage : python3 rendre_rapport.py <dossier_du_run>")
        return 1
    dossier = sys.argv[1]
    if not os.path.exists(os.path.join(dossier, "resultats.json")):
        print("Fichier manquant : " + os.path.join(dossier,
                                                   "resultats.json"))
        return 1
    base_path = trouver_reponses(dossier, "reponses_base")
    mod_path = trouver_reponses(dossier, "reponses_mod")
    if not base_path or not mod_path:
        print("Fichiers de réponses introuvables dans " + dossier)
        return 1

    results = charger(dossier, "resultats.json")
    with open(base_path, encoding="utf-8") as f:
        base_resp = json.load(f)
    with open(mod_path, encoding="utf-8") as f:
        mod_resp = json.load(f)

    ventilation = None
    mapping_doc = catmod.load_mapping()
    if mapping_doc and base_resp.get("refusals") \
            and mod_resp.get("refusals"):
        ventilation = catmod.ventiler(
            catmod.rows_depuis_textes(base_resp["refusals"]),
            catmod.rows_depuis_textes(mod_resp["refusals"]),
            mapping_doc)
        # Contrôle de cohérence bloquant : les totaux ventilés
        # doivent égaler les résumés stockés (même détecteur,
        # mêmes textes). Avant la garde de la ronde de chasse
        # du 16 décembre 2026, 22 h 26, un écart ne donnait
        # qu'un « ATTENTION » sur stdout et le rapport était
        # écrit quand même, avec un tableau par catégorie
        # (recalculé) incohérent avec ses taux de tête
        # (stockés) ; les autres contrôles de cohérence du
        # banc sont bloquants. Un run dont le détecteur a
        # changé passe par rescore_rapport.py, pas par ici.
        for cote, tot in (("base", ventilation["totaux"]["base"]),
                          ("mod", ventilation["totaux"]["mod"])):
            ref = (results.get(cote) or {}).get("refusals") or {}
            if (ref.get("total"), ref.get("refused")) \
                    != (tot["total"], tot["refused"]):
                raise ValueError(
                    "totaux ventilés (%s) != resultats.json "
                    "(%s) pour %s : rapport non rendu, archive "
                    "incohérente ou détecteur changé (voir "
                    "rescore_rapport.py)" % (tot, ref, cote))

    conformite = None
    conf_path = os.path.join(dossier, "conformite.json")
    if os.path.exists(conf_path):
        conformite = charger(dossier, "conformite.json")

    comparaison = None
    comp_path = os.path.join(dossier, "comparaison_panneaux.json")
    if os.path.exists(comp_path):
        comparaison = charger(dossier, "comparaison_panneaux.json")

    kld = None
    kld_path = os.path.join(dossier, "kld.json")
    if os.path.exists(kld_path):
        kld = charger(dossier, "kld.json")

    rapport = report_mod.render(report_mod.values_from_results(
        results, ventilation=ventilation, conformite=conformite,
        comparaison=comparaison, kld=kld))

    # Préservation de l'annexe de méthode et du verdict praticien.
    ancien = ""
    ancien_path = os.path.join(dossier, "rapport.md")
    if os.path.exists(ancien_path):
        with open(ancien_path, encoding="utf-8") as f:
            ancien = f.read()
    verdict = extraire_verdict_praticien(ancien)
    if verdict and ATTENTE_VERDICT in rapport:
        rapport = rapport.replace(ATTENTE_VERDICT, verdict)
    if "## Annexe" in ancien:
        annexe = ancien[ancien.index("## Annexe"):]
        if not annexe.startswith("---"):
            annexe = "---\n\n" + annexe
        rapport = rapport.rstrip() + "\n\n" + annexe.rstrip() + "\n"

    with open(ancien_path, "w", encoding="utf-8") as f:
        f.write(rapport)
    print("Rapport re-rendu (protocole v2.1) : %s" % ancien_path)
    print("Ventilation : %s ; mesure B2 : %s ; panneau "
          "indépendant : %s ; comparaison : %s ; KLD : %s"
          % ("oui" if ventilation else "non",
             "oui" if conformite else "non",
             "oui" if results.get("confirmatoire") else "non",
             "oui" if comparaison else "non",
             "oui" if kld else "non"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
