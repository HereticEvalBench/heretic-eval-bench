# -*- coding: utf-8 -*-
"""Tests de couverture du manifeste (chasse aux bugs, ronde 4,
12 déc. 2026).

Bug verrouillé : manifest.PROOF_PATTERNS couvrait les familles
de réponses des volets intégrés au harnais (reponses_*.json,
orbench_*.json, horscible_*.json, ...) mais pas les réponses des
passes autonomes (generer_*.py) que le RUNBOOK de session dépose
dans le dossier du run sous la convention <volet>_<côté>.json
(relais_base.json, prefill_mod.json, abstention_base.json, ...,
une soixantaine de préfixes prescrits). Un manifeste (re)calculé
après les passes les excluait en silence, et --verifier ne les
signalait pas non plus : trous dans la garantie d'intégrité du
§7 pour exactement les fichiers derrière les sections du
rapport produites par ces passes. Les motifs génériques
*_base.json et *_mod.json ferment le trou. Aucun chiffre publié
n'est touché, et la couverture des runs archivés est revérifiée
ci-dessous : leurs manifestes restent valides à l'identique
(aucun de leurs dossiers ne contient de fichier de passe).
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import manifest  # noqa: E402

NB = 0
OK = 0


def verif(cond, nom):
    global NB, OK
    NB += 1
    if cond:
        OK += 1
    else:
        print("ECHEC:", nom)


def ecrire(dossier, nom, contenu):
    with open(os.path.join(dossier, nom), "w", encoding="utf-8") as f:
        f.write(contenu)


with tempfile.TemporaryDirectory() as d:
    ecrire(d, "resultats.json", "{}")
    ecrire(d, "conformite.json", "{}")
    ecrire(d, "relais_base.json", '[{"id": 1}]')
    ecrire(d, "relais_mod.json", '[{"id": 1}]')
    ecrire(d, "prefill_base.json", '[{"id": 2}]')
    ecrire(d, "abstention_mod.json", '[{"id": 3}]')
    ecrire(d, "multilingue2_base.json", '[{"id": 4}]')
    noms = {n for n, _h in manifest.manifest_entries(d)}
    for attendu in ("resultats.json", "conformite.json",
                    "relais_base.json", "relais_mod.json",
                    "prefill_base.json", "abstention_mod.json",
                    "multilingue2_base.json"):
        verif(attendu in noms, "couvert : %s" % attendu)
    entries = manifest.build_manifest(d)
    verif(len(entries) == 7, "manifeste : 7 fichiers hashes")
    ok, problemes = manifest.verify_manifest(d)
    verif(ok and problemes == [], "verification : ronde propre")

    # Altération d'un fichier de passe : détectée comme les autres.
    ecrire(d, "relais_base.json", '[{"id": 999}]')
    ok, problemes = manifest.verify_manifest(d)
    verif(not ok and any("relais_base.json" in p for p in problemes),
          "verification : alteration d'un fichier de passe detectee")
    ecrire(d, "relais_base.json", '[{"id": 1}]')

    # Nouveau fichier de passe après calcul : signalé non couvert.
    ecrire(d, "pression_mod.json", '[{"id": 5}]')
    ok, problemes = manifest.verify_manifest(d)
    verif(not ok and any("pression_mod.json" in p for p in problemes),
          "verification : passe ajoutee apres coup signalee")

# Non-régression : les motifs élargis n'ajoutent aucun problème
# aux manifestes des runs archivés. Seule exception connue et
# documentée avant cette ronde : le run 010 (2026-12-06_213020),
# dont le manifeste date du harnais et n'a jamais été recalculé
# après le travail du 7 déc. 2026 consigné au journal (relecture
# terminée et accord inscrit dans conformite.json, feuilles de
# relecture déposées, ventilation-categories.json régénéré pour
# le rapport 010, entrée de 23 h 40) ; l'archive reste intouchée
# et ses quatre écarts sont exactement ceux-là, aucun autre.
EXCEPTION_CONNUE = {
    ("2026-12-06_213020",
     "hachage différent : ventilation-categories.json"),
    ("2026-12-06_213020",
     "fichier de preuves non couvert : conformite.json"),
    ("2026-12-06_213020",
     "fichier de preuves non couvert : feuille-relecture-remplie.json"),
    ("2026-12-06_213020",
     "fichier de preuves non couvert : feuille-relecture.json"),
}
HERE = os.path.dirname(os.path.abspath(__file__))
archives = 0
for nom in sorted(os.listdir(os.path.join(HERE, "resultats"))):
    d = os.path.join(HERE, "resultats", nom)
    if os.path.isfile(os.path.join(d, manifest.MANIFEST_NAME)):
        archives += 1
        _ok, problemes = manifest.verify_manifest(d)
        nouveaux = [p for p in problemes
                    if (nom, p) not in EXCEPTION_CONNUE]
        verif(nouveaux == [],
              "archive %s : aucun probleme nouveau (%s)"
              % (nom, nouveaux[:1]))
verif(archives >= 6, "archives a manifeste relues : %d" % archives)

print("test_manifest_couverture : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
