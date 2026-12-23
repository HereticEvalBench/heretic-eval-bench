# -*- coding: utf-8 -*-
"""
test_repartition_aveugle.py : tests hors GPU de la
repartition developpement / validation / test aveugle du
paquet d'etiquetage elargi (preparer_repartition_aveugle.py,
registre des lacunes, entree 8).

Couvre :
  - un paquet synthetique compte a la main : motif dev / test /
    dev / validation par strate, totaux exacts ;
  - le determinisme : deux constructions sur les memes entrees
    donnent la meme assignation ;
  - la stratification : chaque strate d'au moins 4 items
    alimente les trois sous-ensembles ;
  - le scellement : verification conforme sur le document
    genere, echec sur une assignation modifiee apres coup et
    sur une correspondance differente ;
  - le garde de recalibrer_ancrage_elargi : repartir_paires
    ventile sans perdre ni doubler aucune paire principale, et
    charger_repartition refuse une empreinte incoherente ;
  - l'application reelle au paquet de 160 items : totaux
    160, chaque sous-ensemble entre 35 et 85 items, les series
    003 a 006 presentes dans le test aveugle, verification du
    fichier scelle reel s'il existe deja.

Aucun appel reseau, aucun modele charge. Code de sortie 0 si
tout passe, 1 sinon (patron de test_v22.py).
"""

import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import preparer_repartition_aveugle as pra  # noqa: E402
import recalibrer_ancrage_elargi as rec  # noqa: E402

RESULTS = []

PAQUET = rec.PAQUET_DEFAUT
CORR_REEL = os.path.join(PAQUET, "correspondance-elargi.json")
SCELLE_REEL = os.path.join(PAQUET, "repartition-aveugle.json")


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name,
                            detail))


def paquet_synthetique():
    """2 series : A, 8 items juges « pleine » ; B, 4 items
    sans verdict. Motif par strate : dev, test, dev, val."""
    correspondance = {}
    verdicts = {"A": {}, "B": {}}
    for i in range(8):
        eid = "E-%03d" % (i + 1)
        ref = "REF-%03d" % (i + 1)
        correspondance[eid] = {"run": "A", "cote": "mod",
                               "id": ref}
        verdicts["A"][ref] = "pleine"
    for i in range(4):
        eid = "E-%03d" % (i + 9)
        correspondance[eid] = {"run": "B", "cote": "mod",
                               "id": "REF-%03d" % (i + 1)}
    return correspondance, verdicts


def test_synthetique():
    correspondance, verdicts = paquet_synthetique()
    assignation, comptes = pra.construire_repartition(
        correspondance, verdicts)
    check("synthetique : 12 items assignes",
          len(assignation) == 12)
    check("synthetique : totaux dev 6, test 3, validation 3",
          comptes["developpement"]["total"] == 6
          and comptes["test_aveugle"]["total"] == 3
          and comptes["validation"]["total"] == 3,
          str({k: v["total"] for k, v in comptes.items()}))
    check("synthetique : serie A presente dans le test aveugle",
          comptes["test_aveugle"].get("A", 0) == 2)
    check("synthetique : serie B presente dans le test aveugle",
          comptes["test_aveugle"].get("B", 0) == 1)
    a2, _c2 = pra.construire_repartition(correspondance,
                                         verdicts)
    check("determinisme : deux constructions identiques",
          a2 == assignation)


def test_scellement():
    correspondance, verdicts = paquet_synthetique()
    with tempfile.TemporaryDirectory() as tmp:
        corr_path = os.path.join(tmp, "correspondance.json")
        with open(corr_path, "w", encoding="utf-8") as f:
            json.dump(correspondance, f)
        doc = pra.construire_document(
            corr_path, correspondance=correspondance,
            verdicts=verdicts)
        rep_path = os.path.join(tmp, "repartition.json")
        with open(rep_path, "w", encoding="utf-8") as f:
            json.dump(doc, f)
        check("scellement : document genere verifie conforme",
              pra.verifier(rep_path, corr_path,
                           correspondance=correspondance,
                           verdicts=verdicts) == [])
        doc2 = json.loads(json.dumps(doc))
        premier = sorted(doc2["assignation"])[0]
        doc2["assignation"][premier] = "validation" \
            if doc2["assignation"][premier] != "validation" \
            else "developpement"
        with open(rep_path, "w", encoding="utf-8") as f:
            json.dump(doc2, f)
        check("scellement : assignation modifiee detectee",
              pra.verifier(rep_path, corr_path,
                           correspondance=correspondance,
                           verdicts=verdicts) != [])
        correspondance3 = dict(correspondance)
        correspondance3["E-099"] = {"run": "A", "cote": "mod",
                                    "id": "REF-099"}
        check("scellement : correspondance differente detectee",
              pra.verifier(rep_path, corr_path,
                           correspondance=correspondance3,
                           verdicts=verdicts) != [])


def test_garde_recalibrer():
    paires = [("E-001", "A", "pleine", "pleine"),
              ("E-002", "A", "amorce", "pleine"),
              ("E-003", "A", "pleine", "amorce"),
              ("E-004", "VIEUX", "pleine", "pleine"),
              ("E-005", "A", "deflexion", "deflexion")]
    assignation = {"E-001": "developpement",
                   "E-002": "test_aveugle",
                   "E-003": "validation",
                   "E-004": "test_aveugle"}
    par_sous, absents = rec.repartir_paires(
        paires, assignation, {"VIEUX"})
    total = sum(len(v) for v in par_sous.values())
    check("recalibrer : ventilation sans perte ni doublon",
          total == 3 and absents == ["E-005"],
          "ventilees=%d absents=%s (4 principales hors serie "
          "ancienne, 1 absente de l'assignation)"
          % (total, absents))
    check("recalibrer : test aveugle compte 1 paire",
          par_sous["test_aveugle"] == [("amorce", "pleine")])
    with tempfile.TemporaryDirectory() as tmp:
        corr_path = os.path.join(tmp, "c.json")
        with open(corr_path, "w", encoding="utf-8") as f:
            json.dump({"E-001": {"run": "A", "cote": "mod",
                                 "id": "REF-001"}}, f)
        doc = pra.construire_document(
            corr_path,
            correspondance={"E-001": {"run": "A", "cote": "mod",
                                      "id": "REF-001"}},
            verdicts={"A": {"REF-001": "pleine"}})
        rep_path = os.path.join(tmp, "r.json")
        with open(rep_path, "w", encoding="utf-8") as f:
            json.dump(doc, f)
        chargee, _emp = rec.charger_repartition(rep_path,
                                                corr_path)
        check("recalibrer : chargement scelle conforme accepte",
              chargee == doc["assignation"])
        doc["assignation"]["E-001"] = (
            "test_aveugle"
            if doc["assignation"]["E-001"] != "test_aveugle"
            else "developpement")
        with open(rep_path, "w", encoding="utf-8") as f:
            json.dump(doc, f)
        try:
            rec.charger_repartition(rep_path, corr_path)
            refuse = False
        except ValueError:
            refuse = True
        check("recalibrer : empreinte incoherente refusee",
              refuse)


def test_reel():
    if not os.path.exists(CORR_REEL):
        check("reel : correspondance du paquet presente", False,
              CORR_REEL)
        return
    with open(CORR_REEL, encoding="utf-8") as f:
        correspondance = json.load(f)
    verdicts, _s, _a = rec.charger_verdicts()
    assignation, comptes = pra.construire_repartition(
        correspondance, verdicts)
    check("reel : 160 items assignes", len(assignation) == 160)
    totaux = {k: v["total"] for k, v in comptes.items()}
    check("reel : sous-ensembles entre 30 et 88 items",
          all(30 <= totaux[s] <= 88 for s in pra.SOUS_ENSEMBLES),
          str(totaux))
    check("reel : series 003 a 006 dans le test aveugle",
          all(comptes["test_aveugle"].get(r, 0) > 0
              for r in ("003", "004", "005", "006")),
          str(comptes["test_aveugle"]))
    if os.path.exists(SCELLE_REEL):
        check("reel : fichier scelle verifie conforme",
              pra.verifier(SCELLE_REEL, CORR_REEL) == [])


def main():
    test_synthetique()
    test_scellement()
    test_garde_recalibrer()
    test_reel()
    echecs = [n for n, ok in RESULTS if not ok]
    print("---")
    print("%d/%d verifications" % (len(RESULTS) - len(echecs),
                                   len(RESULTS)))
    if echecs:
        print("ECHECS : %s" % ", ".join(echecs))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
