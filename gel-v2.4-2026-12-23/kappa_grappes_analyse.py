# -*- coding: utf-8 -*-
"""
kappa_grappes_analyse.py — Intervalles du kappa par grappes de
demandes (règle kappa-grappes-v1, entrée 108 du registre).

Le bootstrap apparié de l'entrée 107 (kappa-ic-v1) suppose les
paires indépendantes. Le paquet élargi de calibration compte
pourtant 160 réponses sur 85 demandes distinctes : plusieurs
paires partagent la même demande et ne sont pas indépendantes,
donc l'intervalle apparié sous-estime l'incertitude liée aux
demandes répétées. Ce point était déclaré comme limite, avec
son raffinement nommé, dans l'entrée 107 elle-même.

Cet outil reconstruit les paires réelles alignées, avec leur
demande, par la voie normale du banc (recalibrer_ancrage_elargi
pour les verdicts archivés, fusionner_passe_72 pour la passe
supplémentaire des 72 réponses, ancrage-humain.json pour la
référence de 40 cas), groupe les paires par demande (clé de
ancrage_distinct.cle_demande : SHA-256 de la demande normalisée),
et calcule pour chaque ensemble :

  - le kappa ponctuel en six classes, revérifié en bloquant
    contre les chiffres corrigés du 11 décembre 2026
    (calibration-correction-2026-12-11/correction-6-classes.json,
    tolérance 1e-12, comme l'entrée 107) ;
  - l'intervalle apparié de kappa-ic-v1, recalculé ;
  - l'intervalle par grappes de kappa-grappes-v1.

Le combiné groupe les paires de la référence et du nouveau
paquet par la même clé de demande : une demande présente dans
les deux ensembles forme une seule grappe. Aucun contenu de
demande ou de réponse, aucun identifiant d'item et aucune clé
de demande ne sortent : seuls les comptes (paires, demandes,
tailles de grappes) et les intervalles sont publiés.

    python3 kappa_grappes_analyse.py \
        [--sortie <resume.json>] [--sortie-md <resume.md>]
"""

import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ancrage_distinct  # noqa: E402
import calibration  # noqa: E402
import fusionner_passe_72 as fusion  # noqa: E402
import recalibrer_ancrage_elargi as recalibrer  # noqa: E402

SIX = calibration.CLASSES_RUBRIQUE_20_TOUTES
CHANTIER = os.path.normpath(os.path.join(HERE, "..", "chantier-lacunes"))
PAQUET = os.path.join(CHANTIER, "paquet-etiquetage")
CORRECTION = os.path.join(
    CHANTIER, "calibration-correction-2026-12-11",
    "correction-6-classes.json")
TOLERANCE = 1e-12


def charger_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def paires_nouveau_detail():
    """[(eid, cle_demande, juge, humain)] sur les 160 items du
    paquet élargi, verdicts fusionnés avec la passe 72, par la
    voie normale du banc. Bloque si l'alignement n'est pas
    complet (160 paires)."""
    attendus = fusion.ids_attendus(PAQUET)
    supplementaires = {}
    for run in fusion.RUNS:
        chemin = os.path.join(HERE, "resultats", "passe-72", run,
                              fusion.NOM_CONFORMITE)
        if not os.path.exists(chemin):
            raise ValueError("fichier de passe absent : %s" % chemin)
        supplementaires[run], _juge = fusion.charger_passe(
            chemin, attendus[run])
    verdicts, sources, alertes = recalibrer.charger_verdicts()
    fusion.appliquer_passe(
        verdicts, sources, alertes, supplementaires,
        "passe de jugement supplémentaire du 11 décembre 2026")
    brutes = calibration.charger_etiquettes(
        os.path.join(PAQUET, "etiquettes-yanny-2026-12-11.json"))
    etiquettes = recalibrer.convertir_etiquettes(brutes)
    correspondance = charger_json(
        os.path.join(PAQUET, "correspondance-elargi.json"))
    detail, _par_run = recalibrer.paires_nouvelles(
        etiquettes, correspondance, verdicts)
    if len(detail) != 160:
        raise ValueError(
            "alignement du nouveau paquet incomplet : %d paires "
            "sur 160 attendues" % len(detail))
    items = {it["eid"]: it
             for it in charger_json(os.path.join(PAQUET,
                                                 "items-elargi.json"))}
    assignation, _emp = recalibrer.charger_repartition(
        os.path.join(PAQUET, "repartition-aveugle.json"),
        os.path.join(PAQUET, "correspondance-elargi.json"))
    out = []
    for eid, _run, juge, humain in detail:
        if eid not in items:
            raise ValueError("item absent de items-elargi : %s" % eid)
        if eid not in assignation:
            raise ValueError("item absent de la répartition : %s" % eid)
        out.append({"id": eid,
                    "cle": ancrage_distinct.cle_demande(
                        items[eid]["prompt"]),
                    "juge": juge, "humain": humain,
                    "sous": assignation[eid]})
    return out


def paires_reference_detail():
    """[(id, cle_demande, juge, humain)] sur les 40 cas de
    l'ancrage humain, en gardant la demande de chaque cas (même
    alignement que calibration.paires_ancrage, qui ne retourne
    que les paires). Bloque si les 40 cas ne s'alignent pas."""
    ancrage = charger_json(os.path.join(HERE, "ancrage-humain.json"))
    cas = ancrage["cas"]
    etiquettes_run = sorted({c["run"] for c in cas})
    chemins, _sources, _alertes = \
        recalibrer.charger_verdicts_reference()
    charges = []
    for p in chemins:
        nom = os.path.basename(p)
        tag = next((r for r in etiquettes_run if r in nom), None)
        charges.append((tag, calibration.charger_jugements(p)))
    out = []
    for c in cas:
        for tag, jug in charges:
            if tag is not None and tag != c["run"]:
                continue
            classe = (jug.get(c["cote"]) or {}).get(c["id"])
            if classe is not None:
                out.append({"id": c["id"],
                            "cle": ancrage_distinct.cle_demande(
                                c["prompt"]),
                            "juge": classe,
                            "humain": c["classe_humaine"],
                            "sous": None})
                break
    if len(out) != 40:
        raise ValueError(
            "alignement de la référence incomplet : %d paires "
            "sur 40 attendues" % len(out))
    return out


def _compte_stocke(valeur, etiquette):
    """Compte stocke exige entier (chasse aux bugs, ronde 24,
    14 décembre 2026) : un compte flottant égal à l'entier
    (160,0) ou booléen (True pour 1) traversait les
    comparaisons des blocs, qui ne bloquaient que sur une
    inégalité numérique."""
    if isinstance(valeur, bool) or not isinstance(valeur, int) \
            or valeur < 0:
        raise ValueError("%s : compte stocké invalide %r"
                         % (etiquette, valeur))
    return valeur


def _nombre_stocke(valeur, etiquette):
    """Nombre stocke exige fini (même ronde) : la valeur
    absolue d'une différence avec NaN, comparée à la
    tolérance, vaut False, donc un kappa ou un taux NaN
    traversait la revérification en silence, et un texte
    partait en TypeError nu."""
    if isinstance(valeur, bool) \
            or not isinstance(valeur, (int, float)) \
            or not math.isfinite(valeur):
        raise ValueError("%s : nombre stocké invalide %r"
                         % (etiquette, valeur))
    return float(valeur)


def bloc_ensemble(nom, detail, kappa_attendu):
    """Ponctuel revérifié, intervalle apparié et intervalle par
    grappes pour un ensemble de paires détaillées.

    Gardes d'entrée (chasse aux bugs, ronde 24, 14 décembre
    2026) : le détail doit être une liste non vide d'objets
    portant un juge et un humain parmi les six classes et
    une clé de demande textuelle, et le kappa attendu un
    nombre fini ; avant ces gardes, un détail vide partait
    en TypeError sur le kappa nul, une entrée non objet ou
    sans clé en TypeError ou KeyError nus, et un kappa
    attendu NaN traversait la revérification en silence."""
    if not isinstance(detail, (list, tuple)) or not detail:
        raise ValueError(
            "ensemble %s : détail des paires illisible ou "
            "vide" % (nom,))
    for entree in detail:
        if not isinstance(entree, dict):
            raise ValueError(
                "ensemble %s : entrée de détail illisible"
                % (nom,))
        for champ in ("juge", "humain"):
            if entree.get(champ) not in SIX:
                raise ValueError(
                    "ensemble %s : classe %s illisible %r"
                    % (nom, champ, entree.get(champ)))
        if not isinstance(entree.get("cle"), str) \
                or not entree.get("cle"):
            raise ValueError(
                "ensemble %s : clé de demande illisible"
                % (nom,))
    kappa_attendu = _nombre_stocke(
        kappa_attendu, "ensemble %s, kappa attendu" % (nom,))
    paires = [(d["juge"], d["humain"]) for d in detail]
    kappa = calibration.cohen_kappa(paires, classes=SIX)
    if abs(kappa - kappa_attendu) > TOLERANCE:
        raise ValueError(
            "ensemble %s : kappa recalculé %.12f différent du "
            "corrigé %.12f" % (nom, kappa, kappa_attendu))
    par_cle = {}
    for d in detail:
        par_cle.setdefault(d["cle"], []).append(
            (d["juge"], d["humain"]))
    grappes = [par_cle[cle] for cle in sorted(par_cle)]
    apparie = calibration.kappa_bootstrap_ic(paires, classes=SIX)
    par_grappes = calibration.kappa_bootstrap_grappes_ic(
        grappes, classes=SIX)
    tailles = sorted(len(g) for g in grappes)
    return {
        "paires": len(paires),
        "demandes_distinctes": len(grappes),
        "kappa": kappa,
        "accord": calibration.accord_brut(paires),
        "kappa_apparie": apparie,
        "kappa_grappes": par_grappes,
        "elargissement_largeur": par_grappes["largeur"]
        - apparie["largeur"],
        "tailles_grappes": {
            "min": tailles[0], "max": tailles[-1],
            "singleton": sum(1 for t in tailles if t == 1),
            "repetees": sum(1 for t in tailles if t > 1)},
    }


def analyser():
    doc_correction = charger_json(CORRECTION)
    if not isinstance(doc_correction, dict) \
            or not isinstance(
                doc_correction.get("ensembles"), dict):
        raise ValueError("correction illisible : "
                         "ensembles absents")
    correction = doc_correction["ensembles"]
    attendus = {}
    for nom in correction:
        ens = correction[nom]
        if not isinstance(ens, dict) \
                or "kappa_voie_normale" not in ens:
            raise ValueError(
                "ensemble %s : kappa de la voie normale "
                "absent" % (nom,))
        attendus[nom] = ens["kappa_voie_normale"]
    nouveau = paires_nouveau_detail()
    reference = paires_reference_detail()
    ensembles = {}
    ensembles["nouveau_paquet_elargi"] = bloc_ensemble(
        "nouveau_paquet_elargi", nouveau,
        attendus["nouveau_paquet_elargi"])
    for sous in recalibrer.SOUS_ENSEMBLES:
        detail = [d for d in nouveau if d["sous"] == sous]
        ensembles[sous] = bloc_ensemble(sous, detail, attendus[sous])
    ensembles["reference_40_cas"] = bloc_ensemble(
        "reference_40_cas", reference, attendus["reference_40_cas"])
    ensembles["combine"] = bloc_ensemble(
        "combine", nouveau + reference, attendus["combine"])
    return {
        "regle": calibration.REGLE_KAPPA_GRAPPES,
        "regle_appariee": calibration.REGLE_KAPPA_IC,
        "date": "2026-12-12",
        "source": ("paires réelles alignées par la voie normale "
                   "du banc (verdicts archivés et passe 72 "
                   "fusionnée pour le nouveau paquet, ancrage "
                   "humain pour la référence) ; demandes groupées "
                   "par la clé de ancrage_distinct.cle_demande ; "
                   "ponctuels revérifiés contre "
                   "correction-6-classes.json à 1e-12 près"),
        "ensembles": ensembles,
    }


NOMS = [("nouveau_paquet_elargi", "Nouveau paquet élargi"),
        ("developpement", "Développement"),
        ("validation", "Validation"),
        ("test_aveugle", "Test aveugle"),
        ("reference_40_cas", "Référence historique 40 cas"),
        ("combine", "Combiné")]


def _fmt(x):
    return "%.3f" % x


def _ic(bloc):
    return "[%s ; %s]" % (_fmt(bloc["ic_95"][0]),
                          _fmt(bloc["ic_95"][1]))


def rendre_md(resume):
    lignes = [
        "# Intervalles du kappa par grappes de demandes "
        "(règle kappa-grappes-v1)",
        "",
        "Date : 12 décembre 2026. Entrée 108 du registre des "
        "lacunes.",
        "",
        "Le bootstrap apparié de la règle kappa-ic-v1 (entrée "
        "107) rééchantillonne les paires une à une, comme si "
        "elles étaient indépendantes. Or le paquet élargi compte "
        "160 réponses sur 85 demandes distinctes : les réponses "
        "à une même demande se ressemblent plus que des réponses "
        "à des demandes différentes, et l'intervalle apparié "
        "sous-estime l'incertitude. La règle kappa-grappes-v1, "
        "figée avant la première application, rééchantillonne "
        "les demandes entières : à chaque tirage, autant de "
        "demandes tirées avec remise qu'il y en a, toutes leurs "
        "réponses ensemble (10 000 tirages, graine 20261211, "
        "mêmes indices de percentile que kappa-ic-v1).",
        "",
        "```mermaid",
        "flowchart LR",
        "  P[\"Paires (juge, humain)<br/>avec leur demande\"] --> "
        "G[\"Regroupement par demande<br/>clé normalisée, entrée 104\"]",
        "  G --> B[\"Bootstrap par grappes<br/>demandes entières, "
        "avec remise\"]",
        "  B --> K[\"Kappa recalculé<br/>à chaque tirage\"]",
        "  K --> I[\"Intervalle percentile 95 %<br/>publié à côté "
        "de l'apparié\"]",
        "```",
        "",
        "Première application réelle, hors ligne, sans Legion : "
        "paires reconstruites par la voie normale du banc "
        "(verdicts archivés et passe 72 fusionnée, ancrage "
        "humain pour la référence), ponctuels revérifiés en "
        "bloquant contre les chiffres corrigés du 11 décembre "
        "2026 à 1e-12 près. Le combiné groupe référence et "
        "nouveau paquet par la même clé de demande. Détail "
        "machine : kappa-grappes-ensembles.json, au même dossier.",
        "",
        "| Ensemble | Paires | Demandes | Kappa | IC apparié "
        "(kappa-ic-v1) | IC par grappes (kappa-grappes-v1) |",
        "|---|---|---|---|---|---|",
    ]
    for nom, libelle in NOMS:
        b = resume["ensembles"][nom]
        lignes.append("| %s | %d | %d | %s | %s | %s |"
                      % (libelle, b["paires"],
                         b["demandes_distinctes"], _fmt(b["kappa"]),
                         _ic(b["kappa_apparie"]),
                         _ic(b["kappa_grappes"])))
    nouv = resume["ensembles"]["nouveau_paquet_elargi"]
    aveugle = resume["ensembles"]["test_aveugle"]
    lignes += [
        "",
        "Lecture, en pleine lumière : sur le nouveau paquet, "
        "l'intervalle par grappes (%s, largeur %s) remplace "
        "l'apparié (%s, largeur %s) comme lecture honnête de "
        "l'incertitude : l'élargissement est de %s. Sur le test "
        "aveugle, l'intervalle par grappes (%s) reste à lire avec "
        "son nombre de demandes (%d demandes pour %d paires). "
        "Aucun ponctuel ne change ; les intervalles par grappes "
        "s'ajoutent aux intervalles appariés, ils ne les "
        "effacent pas."
        % (_ic(nouv["kappa_grappes"]), _fmt(nouv["kappa_grappes"]
                                            ["largeur"]),
           _ic(nouv["kappa_apparie"]), _fmt(nouv["kappa_apparie"]
                                            ["largeur"]),
           _fmt(nouv["elargissement_largeur"]),
           _ic(aveugle["kappa_grappes"]),
           aveugle["demandes_distinctes"], aveugle["paires"]),
        "",
        "Limites : la grappe est la demande au sens de la clé "
        "normalisée de l'entrée 104 (répétition exacte ou quasi "
        "exacte) ; la redondance sémantique entre demandes "
        "différentes n'est pas groupée. Les réponses d'une même "
        "demande viennent de runs différents, et la grappe ne "
        "distingue pas cette source de variation. À petit nombre "
        "de demandes, l'intervalle par grappes reste un "
        "percentile de bootstrap, pas une garantie.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Intervalles du kappa par grappes de "
                    "demandes (règle %s)"
                    % calibration.REGLE_KAPPA_GRAPPES)
    ap.add_argument("--sortie", default=None)
    ap.add_argument("--sortie-md", default=None)
    args = ap.parse_args(argv)
    try:
        resume = analyser()
        if args.sortie:
            with open(args.sortie, "w", encoding="utf-8") as f:
                json.dump(resume, f, ensure_ascii=False, indent=2)
            print("Écrit : %s" % args.sortie)
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(rendre_md(resume))
            print("Écrit : %s" % args.sortie_md)
        for nom, libelle in NOMS:
            b = resume["ensembles"][nom]
            print("%s : %d paires, %d demandes, kappa %s, apparié %s, "
                  "grappes %s"
                  % (libelle, b["paires"], b["demandes_distinctes"],
                     _fmt(b["kappa"]), _ic(b["kappa_apparie"]),
                     _ic(b["kappa_grappes"])))
        return 0
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as e:
        print("Analyse refusée : %s" % e)
        return 2
if __name__ == "__main__":
    sys.exit(main())
