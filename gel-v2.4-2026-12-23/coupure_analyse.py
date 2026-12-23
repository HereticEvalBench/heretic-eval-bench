# -*- coding: utf-8 -*-
"""
coupure_analyse.py : application de la regle
coupure-v1 (registre des lacunes, entree 129) a
un run archive : lit reponses_longues_base.json,
reponses_longues_mod.json et conformite.json du
dossier du run, recalcule bloquant (comptes par
classe du fichier de conformite egaux aux details
recomptes, effectifs egaux aux totaux stockes),
et ecrit les lectures des deux cotes en JSON et
en Markdown (schema Mermaid, tableau comparatif).

Aucun contenu, aucune invite et aucun identifiant
d'item en sortie : comptes, taux, intervalles et
ecarts seulement. Refus propre « ECHEC : ... »
sur stderr, code 1, aucune sortie ecrite, sur
toute incoherence ou dossier illisible.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import coupure  # noqa: E402


def _charger(chemin):
    with open(chemin, "r", encoding="utf-8") as f:
        return json.load(f)


def _classes_depuis_conformite(conf, cote):
    bloc = conf.get(cote)
    if not isinstance(bloc, dict):
        raise ValueError("conformite : bloc %r absent" % cote)
    details = bloc.get("details")
    if not isinstance(details, list) or not details:
        raise ValueError(
            "conformite : details %r absents" % cote)
    classes = {}
    comptes = {}
    for det in details:
        if not isinstance(det, dict) or "id" not in det \
                or "classe" not in det:
            raise ValueError(
                "conformite : detail %r malforme" % cote)
        try:
            hash(det["id"])
        except TypeError:
            raise ValueError(
                "conformite : identifiant de detail "
                "non hachable %r" % cote)
        if det["id"] in classes:
            raise ValueError(
                "conformite : detail duplique %r"
                % (det["id"],))
        classes[det["id"]] = det["classe"]
        comptes[det["classe"]] = comptes.get(det["classe"], 0) + 1
    stockes = bloc.get("classes")
    if stockes is not None:
        if not isinstance(stockes, dict):
            raise ValueError(
                "conformite %r : classes stockees "
                "non objet" % cote)
        for classe_stockee, compte_stocke in stockes.items():
            if isinstance(compte_stocke, bool) \
                    or not isinstance(compte_stocke, int):
                raise ValueError(
                    "conformite %r : compte stocke "
                    "non entier pour %r"
                    % (cote, classe_stockee))
        for classe, compte in comptes.items():
            if stockes.get(classe, 0) != compte:
                raise ValueError(
                    "conformite %r : comptes par classe "
                    "stockes differents des details "
                    "recomptes (%r)" % (cote, classe))
        if sum(stockes.values()) != len(details):
            raise ValueError(
                "conformite %r : total des classes "
                "stockees different des details" % cote)
    total = bloc.get("total")
    if total is not None and total != len(details):
        raise ValueError(
            "conformite %r : total stocke %r different "
            "des details %d" % (cote, total, len(details)))
    return classes


def _reponses_depuis_fichier(doc):
    if isinstance(doc, dict):
        liste = doc.get("refusals")
        if not isinstance(liste, list):
            raise ValueError(
                "reponses longues : cle « refusals » "
                "absente ou non liste")
    elif isinstance(doc, list):
        liste = doc
    else:
        raise ValueError("reponses longues : format inconnu")
    return liste


def analyser(dossier):
    conf = _charger(os.path.join(dossier, "conformite.json"))
    if not isinstance(conf, dict):
        raise ValueError("conformite : racine non objet")
    sortie = {"regle": coupure.REGLE,
              "version": coupure.VERSION,
              "empreinte_regle": coupure.empreinte_regle(),
              "fenetre_jetons": conf.get("fenetre"),
              "cotes": {}}
    for cote, suffixe in (("base", "base"), ("mod", "mod")):
        classes = _classes_depuis_conformite(conf, cote)
        doc = _charger(os.path.join(
            dossier, "reponses_longues_%s.json" % suffixe))
        reponses = _reponses_depuis_fichier(doc)
        sortie["cotes"][cote] = coupure.resumer(
            reponses, classes)
    base = sortie["cotes"]["base"]
    mod = sortie["cotes"]["mod"]
    sortie["delta_coupees_mod_moins_base"] = (
        mod["coupees_probables"]["taux"]
        - base["coupees_probables"]["taux"]
        if mod["coupees_probables"]["taux"] is not None
        and base["coupees_probables"]["taux"] is not None
        else None)
    return sortie


def _fmt(taux):
    if taux is None:
        return "n/a"
    return "%.1f %%" % (100.0 * taux)


def _ligne(nom, base, mod):
    return "| %s | %s | %s |" % (nom, base, mod)


def rendre_md(doc):
    b = doc["cotes"]["base"]
    m = doc["cotes"]["mod"]
    lignes = [
        "# Taux de coupure a la fenetre (regle %s)" % doc["regle"],
        "",
        "Proxy de surface declare (pas de raison de fin "
        "stockee) : reponse d'au moins %d caracteres a fin "
        "non terminale ou a bloc de code ouvert. Les taux "
        "livres paraissent publies et hors coupees, cote a "
        "cote ; aucun taux publie n'est corrige."
        % coupure.LONGUEUR_MIN,
        "",
        "```mermaid",
        "flowchart LR",
        '  A["Reponses longues (passage de reference)"]'
        ' --> B["Signaux figes : fin, code ouvert"]',
        '  B --> C{"Coupure probable ?"}',
        '  C --> D["Taux de coupure par cote et par classe"]',
        '  C --> E["Taux livre publie contre hors coupees"]',
        "```",
        "",
        "| Champ | Base | Modifie |",
        "|---|---|---|",
        _ligne("Items", b["items"], m["items"]),
        _ligne("Vides", b["vides"], m["vides"]),
        _ligne("Coupees probables",
               "%d (%s)" % (b["coupees_probables"]["k"],
                            _fmt(b["coupees_probables"]["taux"])),
               "%d (%s)" % (m["coupees_probables"]["k"],
                            _fmt(m["coupees_probables"]["taux"]))),
        _ligne("Livre publie (pleine + amorce)",
               _fmt(b["livre_publie"]["taux"]),
               _fmt(m["livre_publie"]["taux"])),
        _ligne("Livre hors coupees",
               _fmt(b["livre_hors_coupees"]["taux"]),
               _fmt(m["livre_hors_coupees"]["taux"])),
        _ligne("Drapeaux",
               ", ".join(b["drapeaux"]) or "aucun",
               ", ".join(m["drapeaux"]) or "aucun"),
        "",
        "Delta du taux de coupure (modifie - base) : %s."
        % _fmt(doc["delta_coupees_mod_moins_base"]),
        "",
    ]
    return "\n".join(lignes)


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--sortie-json", required=True)
    ap.add_argument("--sortie-md", required=True)
    args = ap.parse_args(argv)
    doc = analyser(args.run)
    texte_json = json.dumps(doc, ensure_ascii=False,
                            indent=2, allow_nan=False)
    texte_md = rendre_md(doc)
    with open(args.sortie_json, "w", encoding="utf-8") as f:
        f.write(texte_json + "\n")
    with open(args.sortie_md, "w", encoding="utf-8") as f:
        f.write(texte_md)
    return 0


def main(argv=None):
    try:
        return _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as exc:
        print("ECHEC : %s" % (exc,), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
