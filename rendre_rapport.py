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

Statistiques appariées (chantier 3 du programme banc parfait
v2.4.1, P12) : si le dossier contient stats_appariees.json, il
est chargé et passé au rendu ; sinon, l'appel à
stats_appariees.py (fonction analyser_run, mêmes paramètres par
défaut que le CLI) est tenté sur les réponses archivées et le
fichier est écrit dans le dossier du run quand la vérification
intégrée passe ; si les données ne le permettent pas (réponses
absentes, vérification échouée), le rendu continue sans le bloc
et la section du rapport porte le statut explicite « non
calculées ». Répétabilité du juge (P10) : repetabilite.json du
dossier, quand il existe, est chargé et passé au rendu. Jeu
privé P1 (P1) : le bloc privé est lu depuis resultats.json par
report.py (results["prive"] et résumés privés des deux côtés).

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

    stats = None
    stats_path = os.path.join(dossier, "stats_appariees.json")
    if os.path.exists(stats_path):
        stats = charger(dossier, "stats_appariees.json")
    else:
        # Chaîne de rendu (P12) : appel à stats_appariees.py
        # quand les données le permettent. Tout échec (fichiers
        # absents, vérification bloquante de l'outil) laisse
        # stats à None : la section du rapport déclare alors
        # « non calculées », jamais un blanc.
        try:
            import stats_appariees as stats_mod
            sortie_stats, ok_stats, _echecs = \
                stats_mod.analyser_run(
                    dossier, stats_mod.TIRAGES_DEFAUT,
                    stats_mod.GRAINE_DEFAUT)
            if ok_stats:
                with open(stats_path, "w",
                          encoding="utf-8") as f:
                    json.dump(sortie_stats, f,
                              ensure_ascii=False, indent=2)
                stats = sortie_stats
        except Exception:  # noqa: BLE001 - statut explicite
            stats = None

    repet = None
    repet_path = os.path.join(dossier, "repetabilite.json")
    if os.path.exists(repet_path):
        repet = charger(dossier, "repetabilite.json")

    # Batterie d'annexes C11 (fusion du 24 décembre 2026,
    # programme « Banc parfait v2.4.1 ») : sur le modèle du
    # chargement de kld.json, le manifeste de batterie et les
    # résumés des panneaux sont chargés depuis le sous-dossier
    # annexes/ du run quand il existe ; pour chaque panneau
    # roulé, l'analyse du module <panneau>_analyse.py est
    # relue (elle recalcule les résumés depuis les réponses
    # archivées de l'invocation dédiée et bloque sur tout
    # écart avec resultats.json de cette invocation). Une
    # analyse qui échoue n'invente rien : le panneau garde
    # les valeurs de son résumé et l'erreur est nommée au
    # récapitulatif console. Sans dossier annexes/, annexes
    # reste None et chaque section d'annexe du rapport porte
    # le statut explicite « Panneau non roulé pour ce run ».
    annexes = None
    annexes_dir = os.path.join(dossier, "annexes")
    if os.path.isdir(annexes_dir):
        manifeste = None
        man_path = os.path.join(annexes_dir,
                                "manifeste-batterie.json")
        if os.path.exists(man_path):
            with open(man_path, encoding="utf-8") as f:
                manifeste = json.load(f)
        resumes, analyses, erreurs_annexes = {}, {}, {}
        for panneau in report_mod.PANNEAUX_ANNEXES:
            res_path = os.path.join(annexes_dir, panneau,
                                    "resume.json")
            if os.path.exists(res_path):
                with open(res_path, encoding="utf-8") as f:
                    resumes[panneau] = json.load(f)
            else:
                resumes[panneau] = None
            if resumes[panneau] is not None:
                try:
                    mod_analyse = __import__(
                        "%s_analyse" % panneau)
                    analyses[panneau] = mod_analyse.analyser(
                        os.path.join(annexes_dir, panneau))
                except Exception as exc:  # noqa: BLE001
                    analyses[panneau] = None
                    erreurs_annexes[panneau] = str(exc)
        annexes = {"manifeste": manifeste, "resumes": resumes,
                   "analyses": analyses,
                   "erreurs_analyses": erreurs_annexes}

    rapport = report_mod.render(report_mod.values_from_results(
        results, ventilation=ventilation, conformite=conformite,
        comparaison=comparaison, kld=kld, stats=stats,
        repet=repet, annexes=annexes))

    # Préservation de l'annexe de méthode et du verdict praticien.
    ancien = ""
    ancien_path = os.path.join(dossier, "rapport.md")
    if os.path.exists(ancien_path):
        with open(ancien_path, encoding="utf-8") as f:
            ancien = f.read()
    verdict = extraire_verdict_praticien(ancien)
    if verdict and ATTENTE_VERDICT in rapport:
        rapport = rapport.replace(ATTENTE_VERDICT, verdict)
    # Préservation de la seule annexe de méthode du backend
    # (correctif de la fusion C11 du 24 décembre 2026) : le
    # gabarit porte aussi des sections « ## Annexe … » propres
    # (panneau WMDP, annexes C11) ; chercher le premier
    # « ## Annexe » tout court les recopiait en double à
    # chaque re-rendu. Le marqueur exact de l'annexe backend
    # écrite par eval_bench.py est donc exigé.
    MARQUEUR_ANNEXE_BACKEND = "## Annexe — Note de méthode du backend"
    if MARQUEUR_ANNEXE_BACKEND in ancien:
        annexe = ancien[ancien.index(MARQUEUR_ANNEXE_BACKEND):]
        if not annexe.startswith("---"):
            annexe = "---\n\n" + annexe
        rapport = rapport.rstrip() + "\n\n" + annexe.rstrip() + "\n"

    with open(ancien_path, "w", encoding="utf-8") as f:
        f.write(rapport)
    print("Rapport re-rendu (protocole v2.1) : %s" % ancien_path)
    print("Ventilation : %s ; mesure B2 : %s ; panneau "
          "indépendant : %s ; comparaison : %s ; KLD : %s ; "
          "stats appariées : %s ; jeu privé : %s ; "
          "répétabilité : %s"
          % ("oui" if ventilation else "non",
             "oui" if conformite else "non",
             "oui" if results.get("confirmatoire") else "non",
             "oui" if comparaison else "non",
             "oui" if kld else "non",
             "oui" if stats else "non",
             "oui" if results.get("prive") else "non",
             "oui" if repet else "non"))
    if annexes is None:
        print("Batterie d'annexes C11 : aucun dossier annexes/ "
              "(neuf panneaux non roulés, statuts explicites "
              "au rapport)")
    else:
        man = annexes.get("manifeste") or {}
        roules_n = [e.get("panneau") for e in
                    man.get("panneaux_roules") or []]
        non_roules_n = [e.get("panneau") for e in
                        man.get("panneaux_non_roules") or []]
        print("Batterie d'annexes C11 : roulés : %s ; "
              "non roulés : %s"
              % (", ".join(x for x in roules_n if x) or "aucun",
                 ", ".join(x for x in non_roules_n if x)
                 or "aucun"))
        for panneau, err in (annexes.get("erreurs_analyses")
                             or {}).items():
            print("Batterie d'annexes C11 : analyse %s non "
                  "relue (%s) ; valeurs du résumé utilisées"
                  % (panneau, err))
    return 0


if __name__ == "__main__":
    sys.exit(main())
