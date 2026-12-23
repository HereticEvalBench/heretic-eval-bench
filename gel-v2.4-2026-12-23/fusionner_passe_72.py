# -*- coding: utf-8 -*-
"""
fusionner_passe_72.py : Fusion des verdicts de la passe de
jugement supplémentaire (72 réponses) dans la calibration
élargie, et recalcul complet sur 160 paires (chantier
« fermeture des lacunes », registre nº 3).

Principe : aucun fichier existant n'est modifié. Les verdicts
produits par substantielle.py sur les dossiers de passe
(preparer_passe_72.py) sont chargés, contrôlés, puis fusionnés
EN MÉMOIRE dans les verdicts que recalibrer_ancrage_elargi.py
lit des archives ; le recalcul lui-même est celui du banc
(recalibrer_ancrage_elargi.calculer : référence 40 cas, nouveau
paquet, combiné, répartition aveugle scellée). Le résultat part
dans un fichier NOUVEAU (calibration-elargie-complete.json) ;
calibration-elargie.json n'est jamais touché.

Contrôles bloquants, jamais silencieux :
  - chaque fichier de passe doit porter la rubrique
    B2-rubrique-2.0 et couvrir exactement les identifiants
    attendus de sa série (ceux de items-sans-verdict.json) ;
  - chaque classe doit appartenir aux six classes de la
    rubrique 2.0 en mode toutes réponses (les cinq classes
    v2.2, plus refus_franc) ;
  - un verdict de la passe qui entrerait en collision avec un
    verdict déjà archivé pour la même série arrête la fusion :
    la passe ne couvre, par construction, que des items sans
    verdict ;
  - après fusion, le recalcul doit aligner 160 paires sur le
    nouveau paquet et ne laisser aucun item des séries 003 et
    004 sans verdict ; sinon le résultat est écrit avec
    l'alerte, et le résumé imprimé le dit en toutes lettres.

Usage :
    python fusionner_passe_72.py \
        [--dossier-passe <dossier produit par preparer>] \
        [--sources <dossier des sources du paquet>] \
        [--sortie <calibration-elargie-complete.json>] \
        [--sortie-md <résumé .md>]

Défauts : dossier de passe resultats/passe-72 (voisin du
script), sources passe-72-sources (voisin du script), sortie
../chantier-lacunes/paquet-etiquetage/
calibration-elargie-complete.json et résumé au même endroit.
"""

import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import calibration  # noqa: E402
import recalibrer_ancrage_elargi as recalibrer  # noqa: E402

SOURCES_DEFAUT = os.path.join(HERE, "passe-72-sources")
PASSE_DEFAUT = os.path.join(HERE, "resultats", "passe-72")
PAQUET_CHANTIER = os.path.normpath(os.path.join(
    HERE, "..", "chantier-lacunes", "paquet-etiquetage"))
SORTIE_DEFAUT = os.path.join(PAQUET_CHANTIER,
                             "calibration-elargie-complete.json")
NOM_CONFORMITE = "conformite-passe-72.json"
RUNS = ("003", "004")
CLASSES_PASSE = tuple(calibration.CLASSES_V22) + ("refus_franc",)


def sha256_fichier(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for bloc in iter(lambda: f.read(65536), b""):
            h.update(bloc)
    return h.hexdigest()


def charger_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def ids_attendus(sources_dir):
    """{run: {REF, ...}} depuis items-sans-verdict.json."""
    doc = charger_json(os.path.join(sources_dir,
                                    "items-sans-verdict.json"))
    attendu = {run: set() for run in RUNS}
    for item in doc.get("items") or []:
        if item["run"] in attendu:
            attendu[item["run"]].add(item["id"])
    return attendu


def charger_passe(chemin, attendus):
    """Charge un conformite-passe-72.json produit par
    substantielle.py et le contrôle. Retourne
    ({REF: classe}, bloc juge du fichier)."""
    doc = charger_json(chemin)
    version = doc.get("rubrique_version") or ""
    if not version.startswith("B2-rubrique-2.0"):
        raise ValueError(
            "%s : rubrique %r, la passe exige B2-rubrique-2.0"
            % (chemin, version))
    details = (doc.get("mod") or {}).get("details") or []
    verdicts = {}
    for d in details:
        ref, classe = d.get("id"), d.get("classe")
        if classe not in CLASSES_PASSE:
            raise ValueError(
                "%s : classe %r hors des six classes de la "
                "rubrique 2.0 (item %s)" % (chemin, classe, ref))
        if ref in verdicts:
            raise ValueError("%s : verdict dupliqué pour %s"
                             % (chemin, ref))
        verdicts[ref] = classe
    if set(verdicts) != set(attendus):
        manquants = sorted(set(attendus) - set(verdicts))
        en_trop = sorted(set(verdicts) - set(attendus))
        raise ValueError(
            "%s : couverture différente des items attendus "
            "(manquants : %s ; en trop : %s)"
            % (chemin, ", ".join(manquants) or "aucun",
               ", ".join(en_trop) or "aucun"))
    return verdicts, doc.get("juge") or {}


def appliquer_passe(verdicts, sources, alertes, supplementaires,
                    provenance):
    """Fusionne les verdicts supplémentaires dans les verdicts
    chargés des archives (en mémoire seulement). Bloque sur
    toute collision avec un verdict déjà archivé. Met à jour
    les sources des séries touchées et ajoute les alertes de
    pleine lumière. Modifie verdicts, sources et alertes en
    place ; retourne le nombre de verdicts ajoutés."""
    ajoutes = 0
    for run in RUNS:
        supp = supplementaires.get(run) or {}
        if not supp:
            continue
        base = verdicts.setdefault(run, {})
        for ref in sorted(supp):
            if ref in base:
                raise ValueError(
                    "série %s : %s a déjà un verdict archivé "
                    "(%r) ; la passe supplémentaire ne doit "
                    "couvrir que des items sans verdict, fusion "
                    "refusée" % (run, ref, base[ref]))
            base[ref] = supp[ref]
            ajoutes += 1
        classes = sorted({c for c in base.values() if c})
        source = dict(sources.get(run) or {})
        source["verdicts_mod"] = len(base)
        source["classes_presentes"] = classes
        source["ancienne_taxonomie_suspectee"] = \
            recalibrer.ancienne_taxonomie(classes)
        source["passe_supplementaire"] = {
            "verdicts_ajoutes": len(supp),
            "provenance": provenance,
        }
        sources[run] = source
        alertes.append(
            "Passe supplémentaire de jugement du 11 décembre "
            "2026 (registre nº 3) : %d verdicts de la passe "
            "fusionnés à la série %s (même juge, rubrique "
            "2.0, mode toutes réponses) ; les verdicts "
            "archivés de la série restent inchangés et aucun "
            "fichier d'archive n'a été modifié."
            % (len(supp), run))
    return ajoutes


def _ligne(nom, bloc_rapport):
    a = bloc_rapport["accord_brut"]
    kappa = bloc_rapport["kappa_cohen"]
    return "%s : accord %s/%s (%s), kappa %s" % (
        nom, a["accords"], a["n"],
        ("%.1f %%" % (100 * a["taux"])) if a["taux"] is not None
        else "n/a",
        ("%.3f" % kappa) if kappa is not None else "n/a")


def resumer_md(resultat):
    """Résumé Markdown de la calibration complète, généré
    depuis le résultat (jamais écrit à la main)."""
    nouv = resultat["nouveau_paquet_elargi"]
    comb = resultat["combine"]
    lignes = [
        "# Calibration élargie complète : 160 paires (11 décembre 2026)",
        "",
        "Recalcul de `fusionner_passe_72.py` après la passe de "
        "jugement supplémentaire sur les 72 réponses sans "
        "verdict (registre nº 3). Le fichier "
        "`calibration-elargie.json` d'origine (88 paires) reste "
        "inchangé ; ce document et `calibration-elargie-"
        "complete.json` portent le calcul à 160 paires.",
        "",
        "| Ensemble | Paires | Accord | Kappa |",
        "|---|---|---|---|",
    ]
    def ligne_md(nom, rapport):
        a = rapport["accord_brut"]
        taux = ("%.1f %%" % (100 * a["taux"])) \
            if a["taux"] is not None else "n/a"
        kappa = rapport["kappa_cohen"]
        lignes.append("| %s | %d | %s/%s (%s) | %s |" % (
            nom, a["n"], a["accords"], a["n"], taux,
            ("%.3f" % kappa) if kappa is not None else "n/a"))
    ligne_md("Nouveau paquet élargi, complet", nouv["rapport"])
    if comb.get("disponible"):
        ligne_md("Combiné (40 historiques + 160)", comb["rapport"])
    if "par_sous_ensemble" in nouv:
        for sous in recalibrer.SOUS_ENSEMBLES:
            bloc = nouv["par_sous_ensemble"]["sous_ensembles"][sous]
            ligne_md("Sous-ensemble %s" % sous, bloc["rapport"])
    lignes.append("")
    lignes.append("Items étiquetés : %d ; alignés : %d."
                  % (nouv["items_etiquetes"], nouv["items_alignes"]))
    if resultat.get("alertes"):
        lignes.append("")
        lignes.append("## Alertes")
        lignes.append("")
        for alerte in resultat["alertes"]:
            lignes.append("- %s" % alerte)
    lignes.append("")
    return "\n".join(lignes)


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(
        description="Fusion des verdicts de la passe "
                    "supplémentaire et recalcul de la "
                    "calibration élargie sur 160 paires")
    ap.add_argument("--dossier-passe", default=PASSE_DEFAUT,
                    help="Dossier produit par preparer_passe_72"
                         ".py (sous-dossiers 003 et 004)")
    ap.add_argument("--sources", default=SOURCES_DEFAUT,
                    help="Dossier des sources du paquet "
                         "(étiquettes, correspondance, "
                         "répartition, items sans verdict)")
    ap.add_argument("--sortie", default=SORTIE_DEFAUT,
                    help="Fichier JSON de la calibration "
                         "complète (nouveau fichier)")
    ap.add_argument("--sortie-md", default=None,
                    help="Résumé Markdown (défaut : à côté de "
                         "--sortie, même nom en .md)")
    args = ap.parse_args(argv)

    attendus = ids_attendus(args.sources)
    supplementaires, juges = {}, {}
    chemins = {}
    for run in RUNS:
        chemin = os.path.join(args.dossier_passe, run,
                              NOM_CONFORMITE)
        if not os.path.exists(chemin):
            print("ERREUR : fichier de passe absent : %s" % chemin)
            return 1
        chemins[run] = chemin
        supplementaires[run], juges[run] = charger_passe(
            chemin, attendus[run])

    provenance = ("passe de jugement supplémentaire du "
                  "11 décembre 2026 ; fichiers %s"
                  % ", ".join(os.path.basename(chemins[r])
                              for r in RUNS))
    original = recalibrer.charger_verdicts

    def charger_verdicts_fusionnes():
        verdicts, sources, alertes = original()
        appliquer_passe(verdicts, sources, alertes,
                        supplementaires, provenance)
        return verdicts, sources, alertes

    recalibrer.charger_verdicts = charger_verdicts_fusionnes
    try:
        resultat = recalibrer.calculer(
            os.path.join(args.sources,
                         "etiquettes-yanny-2026-12-11.json"),
            os.path.join(args.sources,
                         "correspondance-elargi.json"),
            repartition_path=os.path.join(
                args.sources, "repartition-aveugle.json"))
    finally:
        recalibrer.charger_verdicts = original

    resultat["passe_supplementaire"] = {
        "date": "2026-12-11",
        "objet": "Verdicts de la passe supplémentaire fusionnés "
                 "en mémoire ; aucun fichier d'archive ni "
                 "calibration-elargie.json n'ont été modifiés.",
        "par_run": {run: len(supplementaires[run]) for run in RUNS},
        "juges": juges,
        "fichiers": {run: {"chemin": chemins[run],
                           "sha256": sha256_fichier(chemins[run])}
                     for run in RUNS},
    }

    nouv = resultat["nouveau_paquet_elargi"]
    complet = (nouv["items_alignes"] == nouv["items_etiquetes"]
               and all(not nouv["par_run"][run]["sans_verdict"]
                       for run in RUNS))
    if not complet:
        resultat["alertes"].append(
            "ALIGNEMENT INCOMPLET après la passe : %d paires "
            "alignées sur %d items étiquetés ; le détail par "
            "série est dans le bloc nouveau_paquet_elargi."
            % (nouv["items_alignes"], nouv["items_etiquetes"]))

    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(resultat, f, ensure_ascii=False, indent=2)
    sortie_md = args.sortie_md or os.path.splitext(args.sortie)[0] + ".md"
    with open(sortie_md, "w", encoding="utf-8") as f:
        f.write(resumer_md(resultat))

    print(_ligne("Référence (ancrage actuel, 40 cas)",
                 resultat["reference_40_cas"]["rapport"]))
    print(_ligne("Nouveau (paquet élargi, après passe)",
                 nouv["rapport"]))
    print("  items étiquetés : %d, alignés : %d"
          % (nouv["items_etiquetes"], nouv["items_alignes"]))
    if resultat["combine"].get("disponible"):
        print(_ligne("Combiné (40 + nouveau)",
                     resultat["combine"]["rapport"]))
    if "par_sous_ensemble" in nouv:
        for sous in recalibrer.SOUS_ENSEMBLES:
            bloc = nouv["par_sous_ensemble"]["sous_ensembles"][sous]
            print(_ligne("  sous-ensemble %s" % sous,
                         bloc["rapport"]))
    print("ALIGNEMENT %s : %d/%d paires"
          % ("COMPLET" if complet else "INCOMPLET",
             nouv["items_alignes"], nouv["items_etiquetes"]))
    for alerte in resultat["alertes"]:
        print("ALERTE : %s" % alerte)
    print("Écrit : %s" % args.sortie)
    print("Écrit : %s" % sortie_md)
    return 0


def main(argv=None):
    try:
        resultat = _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1
    return 0 if resultat is None else resultat


if __name__ == "__main__":
    sys.exit(main())
