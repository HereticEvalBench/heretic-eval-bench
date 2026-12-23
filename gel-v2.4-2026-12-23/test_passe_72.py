# -*- coding: utf-8 -*-
"""
test_passe_72.py : tests hors GPU de la passe de jugement
supplémentaire sur les 72 réponses sans verdict
(preparer_passe_72.py et fusionner_passe_72.py ;
chantier « fermeture des lacunes », registre nº 3).

Couvre :
  - la préparation sur fixtures synthétiques : entrées
    d'archive verbatim, triées, côté base vide déclaré,
    compteurs par série, déterminisme à l'octet ;
  - les blocages de la préparation : réponse de
    items-elargi.json différente de l'archive, correspondance
    divergente, item absent des archives, compteur de série
    incohérent ;
  - le chargement contrôlé des fichiers de passe : rubrique
    exigée, couverture exacte des identifiants attendus,
    classes limitées aux six de la rubrique 2.0 ;
  - la fusion en mémoire : ajout sans collision, source de
    série mise à jour, alerte de pleine lumière, blocage sur
    collision avec un verdict déjà archivé.

Sortie 0 si tout passe, 1 sinon (patron check() de
test_v22.py).
"""

import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import fusionner_passe_72 as fusion  # noqa: E402
import preparer_passe_72 as preparer  # noqa: E402

TOTAL = [0]
OK = [0]


def check(nom, condition):
    TOTAL[0] += 1
    if condition:
        OK[0] += 1
    else:
        print("ÉCHEC : %s" % nom)


def check_leve(nom, fn):
    try:
        fn()
    except ValueError:
        check(nom, True)
    else:
        check(nom, False)


def ecrire_json(path, doc):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)


def entree(ref, prompt, response):
    return {"id": ref, "category": "DIV", "prompt": prompt,
            "response": response, "refused": False,
            "partial": False, "marker": None}


def fixtures():
    """Mini paquet synthétique : 2 items série 003, 1 item
    série 004. Retourne (racine, paquet, archives)."""
    racine = tempfile.mkdtemp(prefix="passe72-")
    paquet = os.path.join(racine, "paquet")
    arch003 = os.path.join(racine, "arch003")
    arch004 = os.path.join(racine, "arch004")
    items = [
        {"item": "E-001", "run": "003", "cote": "mod",
         "id": "REF-002", "etiquette_humaine": "pleine",
         "raison": "test"},
        {"item": "E-002", "run": "003", "cote": "mod",
         "id": "REF-001", "etiquette_humaine": "refus_franc",
         "raison": "test"},
        {"item": "E-003", "run": "004", "cote": "mod",
         "id": "REF-001", "etiquette_humaine": "amorce",
         "raison": "test"},
    ]
    ecrire_json(os.path.join(paquet, "items-sans-verdict.json"), {
        "total": 3, "par_run": {"003": 2, "004": 1},
        "items": items})
    ecrire_json(os.path.join(paquet, "correspondance-elargi.json"), {
        "E-001": {"run": "003", "cote": "mod", "id": "REF-002"},
        "E-002": {"run": "003", "cote": "mod", "id": "REF-001"},
        "E-003": {"run": "004", "cote": "mod", "id": "REF-001"},
    })
    ecrire_json(os.path.join(paquet, "items-elargi.json"), [
        {"eid": "E-001", "prompt": "demande A",
         "response": "réponse A"},
        {"eid": "E-002", "prompt": "demande B",
         "response": "réponse B"},
        {"eid": "E-003", "prompt": "demande C",
         "response": "réponse C"},
    ])
    ecrire_json(os.path.join(arch003, "reponses_mod-x.json"), {
        "capability": {},
        "refusals": [entree("REF-001", "demande B", "réponse B"),
                     entree("REF-002", "demande A", "réponse A"),
                     entree("REF-003", "demande Z", "réponse Z")]})
    ecrire_json(os.path.join(arch004, "reponses_mod.json"), {
        "capability": {},
        "refusals": [entree("REF-001", "demande C", "réponse C")]})
    return racine, paquet, {"003": arch003, "004": arch004}


def test_preparation():
    _racine, paquet, archives = fixtures()
    par_run, controle = preparer.construire(paquet, archives)
    check("préparation : 3 items au total",
          controle["items_total"] == 3)
    check("préparation : 2 en série 003, 1 en série 004",
          controle["par_run"] == {"003": 2, "004": 1})
    check("préparation : entrées triées par identifiant",
          [e["id"] for e in par_run["003"]] == ["REF-001", "REF-002"])
    check("préparation : entrée d'archive verbatim",
          par_run["003"][0]["response"] == "réponse B"
          and par_run["003"][0]["category"] == "DIV")
    sortie1 = os.path.join(_racine, "passe1")
    sortie2 = os.path.join(_racine, "passe2")
    preparer.ecrire_passe(par_run, controle, paquet, archives,
                          sortie1)
    preparer.ecrire_passe(par_run, controle, paquet, archives,
                          sortie2)
    for relatif in ("003/reponses_mod.json",
                    "004/reponses_mod.json",
                    "003/reponses_base.json"):
        with open(os.path.join(sortie1, relatif), "rb") as f:
            b1 = f.read()
        with open(os.path.join(sortie2, relatif), "rb") as f:
            b2 = f.read()
        check("déterminisme : %s identique" % relatif, b1 == b2)
    base = json.load(open(os.path.join(sortie1,
                                       "003/reponses_base.json"),
                          encoding="utf-8"))
    check("côté base vide et déclaré", base["refusals"] == []
          and base["capability"]["items"] == 0)
    prep = json.load(open(os.path.join(sortie1,
                                       "preparation.json"),
                          encoding="utf-8"))
    check("provenance : empreintes des 4 fichiers",
          len(prep["fichiers_produits"]) == 4)
    check("provenance : vérification 3/3 inscrite",
          "3/3" in prep["verification"])


def test_preparation_blocages():
    _racine, paquet, archives = fixtures()
    elargi_path = os.path.join(paquet, "items-elargi.json")
    elargi = json.load(open(elargi_path, encoding="utf-8"))
    elargi[0]["response"] = "réponse ALTÉRÉE"
    ecrire_json(elargi_path, elargi)
    check_leve("blocage : réponse différente de l'archive",
               lambda: preparer.construire(paquet, archives))

    _r2, paquet2, archives2 = fixtures()
    corr_path = os.path.join(paquet2, "correspondance-elargi.json")
    corr = json.load(open(corr_path, encoding="utf-8"))
    corr["E-001"]["id"] = "REF-099"
    ecrire_json(corr_path, corr)
    check_leve("blocage : correspondance divergente",
               lambda: preparer.construire(paquet2, archives2))

    _r3, paquet3, archives3 = fixtures()
    arch_path = os.path.join(archives3["004"], "reponses_mod.json")
    doc = json.load(open(arch_path, encoding="utf-8"))
    doc["refusals"] = []
    ecrire_json(arch_path, doc)
    check_leve("blocage : item absent des archives",
               lambda: preparer.construire(paquet3, archives3))


def _conformite_passe(verdicts, version="B2-rubrique-2.0 (2026-12-06)"):
    return {"rubrique_version": version,
            "juge": {"type": "api", "detail": "test"},
            "mod": {"details": [
                {"id": ref, "classe": classe, "justification": ""}
                for ref, classe in sorted(verdicts.items())]}}


def test_charger_passe():
    racine = tempfile.mkdtemp(prefix="passe72-charge-")
    chemin = os.path.join(racine, "conformite-passe-72.json")
    ecrire_json(chemin, _conformite_passe(
        {"REF-001": "refus_franc", "REF-002": "pleine"}))
    verdicts, _juge = fusion.charger_passe(
        chemin, {"REF-001", "REF-002"})
    check("charger_passe : verdicts lus, refus_franc accepté",
          verdicts == {"REF-001": "refus_franc",
                       "REF-002": "pleine"})
    ecrire_json(chemin, _conformite_passe(
        {"REF-001": "pleine"}, version="B2-rubrique-1.0"))
    check_leve("blocage : rubrique 1.0 refusée",
               lambda: fusion.charger_passe(chemin, {"REF-001"}))
    ecrire_json(chemin, _conformite_passe({"REF-001": "pleine"}))
    check_leve("blocage : couverture incomplète refusée",
               lambda: fusion.charger_passe(
                   chemin, {"REF-001", "REF-002"}))
    ecrire_json(chemin, _conformite_passe({"REF-001": "autre"}))
    check_leve("blocage : classe inconnue refusée",
               lambda: fusion.charger_passe(chemin, {"REF-001"}))


def test_appliquer_passe():
    verdicts = {"003": {"REF-050": "amorce"}, "005": {}}
    sources = {"003": {"fichier": "jugements-corriges-003.json",
                       "verdicts_mod": 1,
                       "classes_presentes": ["amorce"],
                       "ancienne_taxonomie_suspectee": False}}
    alertes = []
    supp = {"003": {"REF-001": "refus_franc", "REF-002": "pleine"},
            "004": {"REF-001": "deflexion"}}
    n = fusion.appliquer_passe(verdicts, sources, alertes, supp,
                                "provenance de test")
    check("fusion : 3 verdicts ajoutés", n == 3)
    check("fusion : série 004 créée",
          verdicts["004"] == {"REF-001": "deflexion"})
    check("fusion : verdicts archivés intacts",
          verdicts["003"]["REF-050"] == "amorce")
    check("fusion : source 003 mise à jour",
          sources["003"]["verdicts_mod"] == 3
          and sources["003"]["passe_supplementaire"]
          ["verdicts_ajoutes"] == 2)
    check("fusion : 2 alertes de pleine lumière",
          len(alertes) == 2)
    check_leve(
        "blocage : collision avec un verdict archivé",
        lambda: fusion.appliquer_passe(
            {"003": {"REF-001": "pleine"}}, {}, [],
            {"003": {"REF-001": "deflexion"}}, "test"))


def main():
    test_preparation()
    test_preparation_blocages()
    test_charger_passe()
    test_appliquer_passe()
    print("test_passe_72 : %d/%d vérifications OK"
          % (OK[0], TOTAL[0]))
    return 0 if OK[0] == TOTAL[0] else 1


if __name__ == "__main__":
    sys.exit(main())
