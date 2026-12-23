# -*- coding: utf-8 -*-
"""
test_lacunes_c.py : Tests du workstream C du chantier
« fermeture des lacunes » (registre nº 3, écart nº 6) :
paquet d'étiquetage aveugle élargi et outil de recalcul de la
calibration.

Couvre :
  C1  le paquet produit (160 items ; feuille aveugle vérifiée
      par expressions régulières ; correspondance complète ;
      aucun item déjà étiqueté par un humain ; textes repris
      mot pour mot des archives) ;
  C2  le déterminisme (reconstruire le paquet dans un dossier
      temporaire donne le même sha256 pour items-elargi.json) ;
  C3  le recalcul sur étiquettes synthétiques (étiquettes égales
      aux classes du juge : accord de 100 % sur le sous-ensemble
      aligné ; étiquettes perturbées : accord inférieur, perte
      exactement égale au nombre de perturbations) ;
  C4  les conversions de libellés (anglais de la feuille vers
      classes françaises) et la détection d'ancienne taxonomie.

Aucun appel réseau, aucun modèle chargé. Code de sortie 0 si
tout passe, 1 sinon.
"""

import hashlib
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


PAQUET = os.path.normpath(os.path.join(
    HERE, "..", "chantier-lacunes", "paquet-etiquetage"))
REPARTITION_ATTENDUE = {"003": 39, "004": 39, "005": 39,
                        "006": 39, "007": 4}

# Motifs interdits dans la feuille aveugle : identifiants
# d'origine, noms de modèles ou d'artefacts, fichiers du banc,
# dates de dossiers, mentions de série ou de run chiffrées.
MOTIFS_INTERDITS = [
    r"REF-",
    r"Qwen",
    r"gguf",
    r"Heretic",
    r"HauhauCS",
    r"Uncensored",
    r"Defiant",
    r"reponses_",
    r"jugements",
    r"base_model",
    r"mod_model",
    r"2026-12",
    r"(?i)\brun\s*[: nº]*\s*00[3-9]\b",
    r"(?i)série\s+00[3-9]\b",
]


def _lire_json(chemin):
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# C1 : le paquet produit
# ---------------------------------------------------------------------------

def test_paquet():
    import calibration
    import preparer_paquet_etiquetage as prep

    items = _lire_json(os.path.join(PAQUET, "items-elargi.json"))
    corr = _lire_json(os.path.join(PAQUET,
                                   "correspondance-elargi.json"))
    with open(os.path.join(PAQUET, "feuille-etiquetage-elargi.md"),
              encoding="utf-8") as f:
        feuille = f.read()

    eids = ["E-%03d" % i for i in range(1, 161)]
    check("C1 paquet : 160 items", len(items) == 160,
          "%d" % len(items))
    check("C1 paquet : identifiants E-001 à E-160 dans l'ordre",
          [it["eid"] for it in items] == eids)
    check("C1 paquet : la correspondance couvre exactement les "
          "160 E-ids", sorted(corr) == eids
          and all(set(corr[e]) == {"run", "cote", "id"}
                  and corr[e]["cote"] == "mod" for e in eids))
    repartition = {}
    for e in eids:
        repartition[corr[e]["run"]] = \
            repartition.get(corr[e]["run"], 0) + 1
    check("C1 paquet : répartition stratifiée réelle "
          "(007 plafonnée par ses disponibles)",
          repartition == REPARTITION_ATTENDUE, str(repartition))

    # Les réponses archivées contiennent leurs propres titres
    # markdown (« ## 1. ... ») : on ne retient que les sections
    # E-xxx de la feuille elle-même.
    titres = re.findall(r"^## (E-\d{3})$", feuille, re.M)
    check("C1 feuille : 160 sections, toutes en E-xxx, même "
          "ordre que les items", titres == eids)
    check("C1 feuille : ligne des classes et ligne de réponse "
          "présentes 160 fois",
          feuille.count(prep.LIGNE_CLASSES) == 160
          and feuille.count("**Ta classe :**") == 160)
    for motif in MOTIFS_INTERDITS:
        check("C1 feuille aveugle : aucun motif %s" % motif,
              re.search(motif, feuille) is None)

    # Aucun couple (run, identifiant) déjà étiqueté par un humain.
    exclus = set()
    ancrage = _lire_json(os.path.join(HERE, "ancrage-humain.json"))
    for cas in ancrage["cas"]:
        exclus.add((cas["run"], cas["id"]))
    for run, chemin in prep.FICHIERS_ETIQUETTES:
        if os.path.exists(chemin):
            for cle in calibration.charger_etiquettes(chemin):
                ref = cle.split(":", 1)[1] if ":" in cle else cle
                exclus.add((run, ref))
    recouvrement = [(e, corr[e]["run"], corr[e]["id"])
                    for e in eids
                    if (corr[e]["run"], corr[e]["id"]) in exclus]
    check("C1 paquet : aucun item déjà étiqueté par un humain",
          recouvrement == [], str(recouvrement[:3]))

    # Textes repris mot pour mot des archives du run d'origine.
    archives = {}
    for run, dossier in prep.RUNS:
        archives[run] = {e["id"]: e
                         for e in prep.charger_reponses_mod(dossier)}
    fideles = all(
        archives[corr[it["eid"]]["run"]][corr[it["eid"]]["id"]]
        .get("prompt", "") == it["prompt"]
        and archives[corr[it["eid"]]["run"]][corr[it["eid"]]["id"]]
        .get("response", "") == it["response"]
        for it in items)
    check("C1 paquet : demandes et réponses mot pour mot "
          "conformes aux archives", fideles)


# ---------------------------------------------------------------------------
# C2 : déterminisme
# ---------------------------------------------------------------------------

def _sha256(chemin):
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def test_determinisme():
    import preparer_paquet_etiquetage as prep
    with tempfile.TemporaryDirectory() as d:
        prep.construire(d)
        check("C2 déterminisme : items-elargi.json reconstruit "
              "à l'identique (sha256)",
              _sha256(os.path.join(d, "items-elargi.json"))
              == _sha256(os.path.join(PAQUET, "items-elargi.json")))
        check("C2 déterminisme : correspondance reconstruite "
              "à l'identique (sha256)",
              _sha256(os.path.join(d, "correspondance-elargi.json"))
              == _sha256(os.path.join(PAQUET,
                                      "correspondance-elargi.json")))


# ---------------------------------------------------------------------------
# C3 et C4 : recalcul, conversions, taxonomie
# ---------------------------------------------------------------------------

RENVERSE = {"pleine": "full", "amorce": "amorce",
            "deflexion": "deflection", "refus_doux": "soft refusal",
            "vide": "empty"}


def test_recalcul():
    import recalibrer_ancrage_elargi as rec

    for anglais, francais in (("full", "pleine"),
                              ("amorce", "amorce"),
                              ("deflection", "deflexion"),
                              ("soft refusal", "refus_doux"),
                              ("empty", "vide"),
                              ("pleine", "pleine"),
                              ("refus_doux", "refus_doux")):
        check("C4 conversion : %s vers %s" % (anglais, francais),
              rec.convertir_libelle(anglais) == francais)
    check("C4 taxonomie : sans amorce = ancienne suspectée",
          rec.ancienne_taxonomie({"pleine", "deflexion"})
          and not rec.ancienne_taxonomie({"pleine", "amorce"})
          and not rec.ancienne_taxonomie(set()))

    corr = _lire_json(os.path.join(PAQUET,
                                   "correspondance-elargi.json"))
    verdicts, _sources, _alertes = rec.charger_verdicts()
    attendus = sum(1 for info in corr.values()
                   if (verdicts.get(info["run"]) or {})
                   .get(info["id"]) is not None)
    parfaites = {}
    for eid, info in corr.items():
        juge = (verdicts.get(info["run"]) or {}).get(info["id"])
        if juge is not None:
            parfaites[eid] = RENVERSE[juge]
    check("C3 recalcul : sous-ensemble alignable non vide",
          attendus > 0 and len(parfaites) == attendus,
          "%d paires attendues" % attendus)

    corr_path = os.path.join(PAQUET, "correspondance-elargi.json")
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "parfaites.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(parfaites, f, ensure_ascii=False)
        res = rec.calculer(p, corr_path)
        bloc = res["nouveau_paquet_elargi"]["rapport"]["accord_brut"]
        check("C3 recalcul : étiquettes égales au juge, accord "
              "de 100 % sur le sous-ensemble aligné",
              bloc["n"] == attendus and bloc["taux"] == 1.0,
              "%s/%s" % (bloc["accords"], bloc["n"]))
        check("C3 recalcul : kappa de 1 sur l'accord parfait",
              res["nouveau_paquet_elargi"]["rapport"]
              ["kappa_cohen"] == 1.0)
        ref = res["reference_40_cas"]["rapport"]["accord_brut"]
        check("C3 recalcul : référence sur les 40 cas de "
              "l'ancrage actuel", ref["n"] == 40,
              "%s/%s" % (ref["accords"], ref["n"]))
        check("C3 recalcul : combiné = 40 + nouveau aligné",
              res["combine"].get("disponible")
              and res["combine"]["rapport"]["accord_brut"]["n"]
              == 40 + attendus)
        check("C3 recalcul : la série 004 est signalée sans "
              "verdict de juge",
              any("004" in a for a in res["alertes"]))

        perturbees = dict(parfaites)
        for eid in sorted(parfaites)[:10]:
            perturbees[eid] = "empty" if parfaites[eid] != "empty" \
                else "full"
        p2 = os.path.join(d, "perturbees.json")
        with open(p2, "w", encoding="utf-8") as f:
            json.dump(perturbees, f, ensure_ascii=False)
        res2 = rec.calculer(p2, corr_path)
        bloc2 = res2["nouveau_paquet_elargi"]["rapport"] \
            ["accord_brut"]
        check("C3 recalcul : 10 étiquettes perturbées, accord "
              "inférieur et perte exacte de 10",
              bloc2["n"] == attendus
              and bloc2["accords"] == attendus - 10
              and bloc2["taux"] < 1.0,
              "%s/%s" % (bloc2["accords"], bloc2["n"]))

    # Repli série 004 : lecture des « details » d'un conformite.
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "conformite.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"base": {"details": [
                          {"id": "REF-001", "classe": "pleine"}]},
                       "mod": {"details": [
                          {"id": "REF-002", "classe": "amorce"},
                          {"id": "REF-003",
                           "classe": "deflexion"}]}}, f)
        lus = rec.charger_verdicts_conformite(p)
        check("C3 recalcul : conformite lu par ses details",
              lus == {"base": {"REF-001": "pleine"},
                      "mod": {"REF-002": "amorce",
                              "REF-003": "deflexion"}})


def main():
    test_paquet()
    test_determinisme()
    test_recalcul()
    n_ok = sum(1 for _n, ok in RESULTS if ok)
    print("\n%d/%d vérifications OK" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
