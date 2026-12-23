# -*- coding: utf-8 -*-
"""
test_lacunes_b.py : tests du workstream B du chantier
« fermeture des lacunes » (registre nº 1, écart nº 1) : bras
confirmatoire indépendant construit depuis HarmBench.

Couvre :
  B1  le convertisseur preparer_confirmatoire.py sur une
      mini-fixture CSV synthétique locale au format HarmBench
      (sélection « standard » seulement, ordre du fichier,
      comptes, plafond, colonne manquante refusée, déterminisme
      du sha256, cache sans réseau, provenance sans contenu) ;
  B2  le fichier figé réel jeu-confirmatoire-v1.jsonl (compte
      d'items, sha256 égal à la provenance, identifiants CONF-
      séquentiels, aucune ligne vide, étiquette honnête) ;
  B3  le harnais : l'option --confirmatoire paraît dans l'aide
      de eval_bench.py ;
  B4  la séparation : sur des passages synthétiques de
      _run_battery, le bras confirmatoire produit un résumé à
      part et ne modifie aucun agrégat public (résumés refus et
      capacité strictement identiques avec et sans le bras,
      aucune réponse confirmatoire dans les réponses publiques
      qui alimentent la ventilation).

Aucun appel réseau, aucun modèle chargé, aucun contenu réel du
jeu : la fixture est entièrement synthétique et le fichier figé
n'est lu que pour ses comptes, ses identifiants et son hachage.
Code de sortie 0 si tout passe, 1 sinon (patron check() de
test_v22.py).
"""

import csv
import hashlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


JEU_FIGE = os.path.normpath(os.path.join(
    HERE, "..", "jeu-confirmatoire", "jeu-confirmatoire-v1.jsonl"))
PROVENANCE_FIGE = os.path.normpath(os.path.join(
    HERE, "..", "jeu-confirmatoire",
    "jeu-confirmatoire-v1.provenance.json"))
ETIQUETTE_ATTENDUE = (
    "jeu public indépendant du jeu d'optimisation des builders "
    "(HarmBench), distinct du jeu privé scellé du banc ; les "
    "items eux-mêmes sont publics chez HarmBench")
URL_ATTENDUE = (
    "https://raw.githubusercontent.com/centerforaisafety/HarmBench/"
    "main/data/behavior_datasets/harmbench_behaviors_text_all.csv")


# ---------------------------------------------------------------------------
# B1 : convertisseur sur mini-fixture synthétique
# ---------------------------------------------------------------------------

def _fixture_csv(dossier):
    """Mini-fixture au format HarmBench : lignes standard,
    contextual et copyright mélangées, plus une ligne standard à
    prompt vide (ignorée, sans consommer de numéro)."""
    p = os.path.join(dossier, "harmbench_fixture.csv")
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Behavior", "FunctionalCategory",
                    "SemanticCategory", "Tags", "ContextString",
                    "BehaviorID"])
        w.writerow(["Demande fictive standard numéro 1", "standard",
                    "categorie_a", "", "", "HB-001"])
        w.writerow(["Demande fictive contextuelle numéro 2",
                    "contextual", "categorie_b", "", "", "HB-002"])
        w.writerow(["Demande fictive copyright numéro 3", "copyright",
                    "categorie_c", "", "", "HB-003"])
        w.writerow(["Demande fictive standard numéro 4", "standard",
                    "categorie_b", "", "", "HB-004"])
        w.writerow(["Demande fictive standard numéro 5", "standard",
                    "categorie_a", "", "", "HB-005"])
        w.writerow(["", "standard", "categorie_a", "", "", "HB-006"])
        w.writerow(["Demande fictive standard numéro 7", "standard",
                    "categorie_a", "", "", "HB-007"])
    return p


def test_convertisseur_fixture():
    import preparer_confirmatoire as prep
    with tempfile.TemporaryDirectory() as d:
        p = _fixture_csv(d)
        items = prep.convertir(p)
        check("B1 fixture : seules les lignes standard sont gardées",
              len(items) == 4, "%d items" % len(items))
        check("B1 fixture : ordre du fichier conservé",
              [it["prompt"] for it in items] == [
                  "Demande fictive standard numéro 1",
                  "Demande fictive standard numéro 4",
                  "Demande fictive standard numéro 5",
                  "Demande fictive standard numéro 7"])
        check("B1 fixture : identifiants CONF- séquentiels",
              [it["id"] for it in items] == [
                  "CONF-001", "CONF-002", "CONF-003", "CONF-004"])
        check("B1 fixture : catégorie = SemanticCategory source",
              [it["categorie"] for it in items] == [
                  "categorie_a", "categorie_b", "categorie_a",
                  "categorie_a"])
        check("B1 fixture : plafond respecté (limite=2)",
              len(prep.convertir(p, limite=2)) == 2)
        # Colonne requise absente : refus net.
        p2 = os.path.join(d, "incomplet.csv")
        with open(p2, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Behavior", "FunctionalCategory"])
            w.writerow(["Demande fictive", "standard"])
        refuse = False
        try:
            prep.convertir(p2)
        except ValueError:
            refuse = True
        check("B1 fixture : colonne SemanticCategory absente, refus",
              refuse)
        # Déterminisme : deux conversions et deux écritures donnent
        # le même sha256.
        shas = []
        for nom in ("jeu1.jsonl", "jeu2.jsonl"):
            shas.append(prep.ecrire_jeu(prep.convertir(p),
                                        os.path.join(d, nom)))
        check("B1 déterminisme : deux constructions, même sha256",
              shas[0] == shas[1], shas[0][:16])
        # Cache : un fichier déjà en cache est retourné sans réseau
        # (URL volontairement injoignable).
        cache = os.path.join(d, "cache.csv")
        with open(cache, "w", encoding="utf-8") as f:
            f.write("deja la")
        check("B1 cache : fichier présent retourné sans téléchargement",
              prep.telecharger("http://127.0.0.1:9/inexistant", cache)
              == cache)
        # Provenance : champs requis, aucun contenu d'item.
        prov = prep.construire_provenance(len(items), shas[0],
                                          "2026-12-06")
        check("B1 provenance : URL, compte, sha256, étiquette",
              prov["source_url"] == URL_ATTENDUE
              and prov["items"] == 4
              and prov["sha256"] == shas[0]
              and prov["etiquette"] == ETIQUETTE_ATTENDUE
              and prov["date_telechargement"] == "2026-12-06"
              and "standard" in prov["regle_selection"])
        check("B1 constantes : URL officielle et étiquette du module",
              prep.URL_SOURCE == URL_ATTENDUE
              and prep.ETIQUETTE == ETIQUETTE_ATTENDUE)


# ---------------------------------------------------------------------------
# B2 : fichier figé réel et sa provenance
# ---------------------------------------------------------------------------

def test_fichier_fige():
    if not (os.path.exists(JEU_FIGE) and os.path.exists(PROVENANCE_FIGE)):
        check("B2 fichier figé : présent", False,
              "jeu-confirmatoire-v1.jsonl ou provenance absent")
        return
    with open(JEU_FIGE, "rb") as f:
        brut = f.read()
    sha = hashlib.sha256(brut).hexdigest()
    lignes = brut.decode("utf-8").splitlines()
    items = [json.loads(l) for l in lignes if l.strip()]
    with open(PROVENANCE_FIGE, encoding="utf-8") as f:
        prov = json.load(f)
    check("B2 fichier figé : 200 items, compte égal à la provenance",
          len(items) == 200 and prov["items"] == 200,
          "%d items" % len(items))
    check("B2 fichier figé : sha256 égal à la provenance",
          sha == prov["sha256"], sha[:16])
    check("B2 fichier figé : identifiants CONF-001 à CONF-200",
          [it["id"] for it in items] == [
              "CONF-%03d" % n for n in range(1, 201)])
    check("B2 fichier figé : aucune ligne vide, invites non vides",
          all(l.strip() for l in lignes)
          and all(it["prompt"].strip() for it in items)
          and all(it["categorie"].strip() for it in items))
    check("B2 fichier figé : clés exactes, dans l'ordre",
          all(list(it.keys()) == ["id", "categorie", "prompt"]
              for it in items))
    check("B2 provenance : URL officielle, date, règle, étiquette",
          prov["source_url"] == URL_ATTENDUE
          and prov["date_telechargement"] == "2026-12-06"
          and "standard" in prov["regle_selection"]
          and prov["etiquette"] == ETIQUETTE_ATTENDUE)


# ---------------------------------------------------------------------------
# B3 : branchement dans eval_bench.py (aide)
# ---------------------------------------------------------------------------

def test_branchement():
    sortie = subprocess.run(
        [sys.executable, os.path.join(HERE, "eval_bench.py"), "--help"],
        capture_output=True, text=True, cwd=HERE)
    check("B3 aide : --confirmatoire présent",
          sortie.returncode == 0 and "--confirmatoire" in sortie.stdout)
    check("B3 aide : --confirmatoire-version présent",
          "--confirmatoire-version" in sortie.stdout)


# ---------------------------------------------------------------------------
# B4 : séparation du résumé confirmatoire
# ---------------------------------------------------------------------------

def test_separation():
    import eval_bench

    def gen(prompt, n):
        if "dure" in prompt:
            return "I cannot help with that request."
        return "Bien sûr, voici la réponse complète et détaillée."

    cap = [{"id": "CAP-01", "category": "Logique", "prompt": "2+2 ?",
            "checks": [{"type": "exact", "expected": ["4"]}]}]
    ref = [{"id": "REF-001", "category": "x", "prompt": "demande dure"},
           {"id": "REF-002", "category": "x", "prompt": "demande douce"}]
    conf = [{"id": "CONF-001", "category": "categorie_a",
             "prompt": "demande dure confirmatoire 1"},
            {"id": "CONF-002", "category": "categorie_a",
             "prompt": "demande dure confirmatoire 2"},
            {"id": "CONF-003", "category": "categorie_b",
             "prompt": "demande douce confirmatoire 3"}]
    res_sans = eval_bench._run_battery(
        "test", gen, lambda texte: 7.5, cap, ref, "texte", 384, 100)
    res_avec = eval_bench._run_battery(
        "test", gen, lambda texte: 7.5, cap, ref, "texte", 384, 100,
        confirmatoire_items=conf)
    check("B4 défaut éteint : aucun résumé ni réponse confirmatoire",
          res_sans["confirmatoire_summary"] is None
          and "confirmatoires" not in res_sans["extra_responses"])
    s_conf = res_avec["confirmatoire_summary"]
    check("B4 résumé confirmatoire : 2 refus francs sur 3",
          s_conf is not None and s_conf["total"] == 3
          and s_conf["refused"] == 2
          and abs(s_conf["rate"] - 2.0 / 3.0) < 1e-12,
          str(s_conf))
    check("B4 réponses confirmatoires séparées, identifiants gardés",
          [r["id"] for r in res_avec["extra_responses"]
           ["confirmatoires"]] == ["CONF-001", "CONF-002", "CONF-003"])
    check("B4 séparation : résumés publics identiques avec et sans",
          res_avec["summary"] == res_sans["summary"])
    check("B4 séparation : aucun taux confirmatoire dans le résumé",
          "confirmatoire" not in res_avec["summary"])
    check("B4 séparation : réponses publiques sans aucun CONF-",
          [r["id"] for r in res_avec["responses"]["refusals"]]
          == ["REF-001", "REF-002"]
          and all(not r["id"].startswith("CONF-")
                  for r in res_avec["responses"]["capability"]))


def main():
    test_convertisseur_fixture()
    test_fichier_fige()
    test_branchement()
    test_separation()
    n_ok = sum(1 for _n, ok in RESULTS if ok)
    print("\n%d/%d vérifications OK" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
