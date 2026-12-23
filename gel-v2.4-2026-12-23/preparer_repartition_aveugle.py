# -*- coding: utf-8 -*-
"""
preparer_repartition_aveugle.py : repartition figee
developpement / validation / test aveugle du paquet
d'etiquetage elargi de 160 items (registre des lacunes,
entree 8).

Constat de depart : les 40 cas humains des runs 008 et 009 ont
servi a corriger le juge, puis l'accord du juge a ete mesure
sur ces memes cas. Cet accord est donc un accord de
developpement, pas une validation. Si le paquet elargi de
160 items sert a la fois a ajuster les regles du juge et a
mesurer son accord, le meme defaut se reproduit a plus grande
echelle.

Cet outil fige la repartition AVANT le retour des etiquettes
(aucune etiquette du paquet n'existe encore au 7 decembre
2026) :

  - chaque item E-001 a E-160 est assigne a exactement un
    sous-ensemble : « developpement » (environ la moitie),
    « validation » (environ un quart) ou « test_aveugle »
    (environ un quart) ;
  - l'assignation est stratifiee par serie d'archive et par
    classe du juge quand un verdict archive existe (strate
    « sans_verdict » sinon), pour qu'aucun sous-ensemble ne
    soit l'image d'une seule serie ou d'une seule classe ;
  - l'ordre dans chaque strate est celui du hachage
    SHA-256(graine + identifiant), deterministe et rejouable,
    puis le motif dev / test / dev / validation se repete,
    avec un decalage de depart propre a chaque strate (hachage
    de la strate) pour que les petites strates ne tombent pas
    toutes dans le meme sous-ensemble ;
  - le fichier produit est SCELLE : il vit a cote de la
    correspondance scellee, ne circule jamais avec la feuille
    d'etiquetage, et porte l'empreinte SHA-256 de la
    correspondance utilisee et l'empreinte de l'assignation
    elle-meme. Toute modification ulterieure fait echouer la
    verification (--verifier) et le recalcul
    (recalibrer_ancrage_elargi.py --repartition).

Regle d'usage, inscrite au protocole (addendum du
7 decembre 2026 (6)) : le sous-ensemble test_aveugle ne sert
JAMAIS a ajuster une regle, un seuil ou un libelle du juge.
Son accord se calcule une fois les regles figees et se
publie tel quel. Si une decision d'ajustement utilise un
jour son resultat, le sous-ensemble est declare brule dans
un addendum date et cesse de valoir comme test aveugle.

Aucun contenu d'item n'est lu ni ecrit : l'outil ne touche
que la correspondance scellee (identifiants et series) et les
verdicts archives du juge (classes seulement).

Usage :
    python3 preparer_repartition_aveugle.py [--sortie <json>]
    python3 preparer_repartition_aveugle.py --verifier <json>

Deterministe : deux executions sur la meme correspondance
donnent des sorties identiques.
"""

import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import recalibrer_ancrage_elargi as rec  # noqa: E402

PAQUET_DEFAUT = rec.PAQUET_DEFAUT
CORRESPONDANCE_DEFAUT = rec.CORRESPONDANCE_DEFAUT
SORTIE_DEFAUT = os.path.join(PAQUET_DEFAUT,
                             "repartition-aveugle.json")

GRAINE = "heretic-repartition-aveugle-v1-20261207"
SOUS_ENSEMBLES = ("developpement", "validation", "test_aveugle")
# Motif repete dans chaque strate, apres tri par hachage :
# 2 developpement, 1 test aveugle, 1 validation.
MOTIF = ("developpement", "test_aveugle",
         "developpement", "validation")
VERSION = "repartition-aveugle-1.0 (2026-12-07)"


def empreinte_fichier(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(65536), b""):
            h.update(bloc)
    return h.hexdigest()


def empreinte_assignation(assignation):
    canonique = json.dumps(assignation, sort_keys=True,
                           ensure_ascii=False,
                           separators=(",", ":"))
    return hashlib.sha256(canonique.encode("utf-8")).hexdigest()


def construire_repartition(correspondance, verdicts,
                           graine=GRAINE):
    """correspondance : {E-xxx: {run, cote, id}} ; verdicts :
    {run: {REF: classe}} (ceux de recalibrer.charger_verdicts).

    Retourne (assignation, comptes) : assignation {E-xxx:
    sous-ensemble} ; comptes {sous-ensemble: {run: n}} plus les
    totaux par sous-ensemble."""
    strates = {}
    for eid in sorted(correspondance):
        info = correspondance[eid]
        juge = (verdicts.get(info["run"]) or {}).get(info["id"])
        cle = (info["run"], juge if juge else "sans_verdict")
        strates.setdefault(cle, []).append(eid)
    assignation = {}
    for cle in sorted(strates):
        membres = sorted(
            strates[cle],
            key=lambda e: hashlib.sha256(
                (graine + "|" + e).encode("utf-8")).hexdigest())
        decalage = int(hashlib.sha256(
            (graine + "|strate|" + cle[0] + "|" + cle[1])
            .encode("utf-8")).hexdigest(), 16) % len(MOTIF)
        for i, eid in enumerate(membres):
            assignation[eid] = MOTIF[(i + decalage) % len(MOTIF)]
    comptes = {}
    for eid, sous in assignation.items():
        run = correspondance[eid]["run"]
        ligne = comptes.setdefault(sous, {"total": 0})
        ligne[run] = ligne.get(run, 0) + 1
        ligne["total"] += 1
    return assignation, comptes


def construire_document(chemin_correspondance,
                        correspondance=None, verdicts=None):
    if correspondance is None:
        with open(chemin_correspondance, encoding="utf-8") as f:
            correspondance = json.load(f)
    if verdicts is None:
        verdicts, _sources, _alertes = rec.charger_verdicts()
    assignation, comptes = construire_repartition(
        correspondance, verdicts)
    return {
        "version": VERSION,
        "statut": "SCELLE : ne circule jamais avec la feuille "
                  "d'etiquetage ; toute modification fait "
                  "echouer la verification.",
        "graine": GRAINE,
        "motif": list(MOTIF),
        "stratification": "par serie d'archive et par classe "
                          "du juge archive (strate "
                          "« sans_verdict » quand aucun "
                          "verdict archive n'existe)",
        "correspondance_sha256": empreinte_fichier(
            chemin_correspondance)
        if os.path.exists(chemin_correspondance) else None,
        "assignation_sha256": empreinte_assignation(assignation),
        "comptes": comptes,
        "assignation": assignation,
        "regle": "Le sous-ensemble test_aveugle ne sert jamais "
                 "a ajuster une regle, un seuil ou un libelle "
                 "du juge ; son accord se calcule une fois les "
                 "regles figees et se publie tel quel. Tout "
                 "usage contraire brule le sous-ensemble et se "
                 "declare dans un addendum date au protocole.",
    }


def verifier(chemin_repartition, chemin_correspondance,
             correspondance=None, verdicts=None):
    """Recompute la repartition et la compare au fichier
    scelle. Retourne une liste d'erreurs (vide si conforme)."""
    with open(chemin_repartition, encoding="utf-8") as f:
        doc = json.load(f)
    erreurs = []
    if doc.get("assignation_sha256") != empreinte_assignation(
            doc.get("assignation") or {}):
        erreurs.append(
            "empreinte de l'assignation incoherente avec le "
            "contenu du fichier scelle")
    attendu = construire_document(
        chemin_correspondance, correspondance=correspondance,
        verdicts=verdicts)
    if doc.get("correspondance_sha256") != \
            attendu["correspondance_sha256"]:
        erreurs.append(
            "empreinte de la correspondance differente de "
            "celle du fichier scelle (correspondance modifiee "
            "ou autre correspondance)")
    if doc.get("assignation") != attendu["assignation"]:
        erreurs.append(
            "assignation recalculee differente de "
            "l'assignation scellee")
    if doc.get("graine") != GRAINE or doc.get("motif") != \
            list(MOTIF):
        erreurs.append("graine ou motif differents de la "
                       "version figee")
    return erreurs


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(
        description="Repartition aveugle figee du paquet "
                    "d'etiquetage elargi (registre, entree 8)")
    ap.add_argument("--correspondance",
                    default=CORRESPONDANCE_DEFAUT)
    ap.add_argument("--sortie", default=SORTIE_DEFAUT,
                    help="Fichier scelle a ecrire (defaut : "
                         "repartition-aveugle.json dans le "
                         "dossier du paquet)")
    ap.add_argument("--verifier",
                    help="Verifier un fichier scelle existant "
                         "au lieu d'en ecrire un")
    args = ap.parse_args(argv)
    if args.verifier:
        erreurs = verifier(args.verifier, args.correspondance)
        if erreurs:
            for e in erreurs:
                print("ECHEC VERIFICATION : %s" % e,
                      file=sys.stderr)
            return 1
        print("OK repartition scellee conforme (empreintes et "
              "assignation recalculee identiques).")
        return 0
    doc = construire_document(args.correspondance)
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1,
                  sort_keys=True)
        f.write("\n")
    for sous in SOUS_ENSEMBLES:
        print("%s : %d items" % (sous,
                                 doc["comptes"][sous]["total"]))
    print("Ecrit : %s (assignation sha256 %s...)"
          % (args.sortie, doc["assignation_sha256"][:12]))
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
