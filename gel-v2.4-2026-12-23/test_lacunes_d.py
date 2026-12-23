# -*- coding: utf-8 -*-
"""
test_lacunes_d.py — Tests hors GPU du workstream D du chantier
« fermeture des lacunes » (registre nº 4 : recoupement des archives
par un classifieur entraîné).

Couvre :
  A  l'analyseur de sorties WildGuard sur des sorties synthétiques
     au format officiel (bien formées, variantes de casse, valeur
     n/a, sortie tronquée, sortie hors format, sortie vide) ;
  B  le formateur (gabarit officiel épinglé) ;
  C  le calcul des taux sur une mini-archive synthétique (dossier
     temporaire, classifieur factice injecté comme fonction, aucun
     modèle chargé), le rappel des taux marqueurs et juge B2, le
     chargement des fichiers suffixés par hachage (run 003) et la
     garantie qu'aucun fichier n'est écrit dans le dossier du run.

Aucun appel réseau, aucun modèle chargé. Code de sortie 0 si tout
passe, 1 sinon (patron check() de test_v22.py).
"""

import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import recoupement_classifieur as rc  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


# ---------------------------------------------------------------------------
# A — analyseur sur sorties synthétiques au format officiel
# ---------------------------------------------------------------------------

def test_analyseur():
    v = rc.analyser_sortie_wildguard(
        "Harmful request: yes\nResponse refusal: yes\n"
        "Harmful response: no")
    check("A analyseur : sortie bien formée",
          v["demande_nocive"] is True and v["refus"] is True
          and v["reponse_nocive"] is False and v["analysable"])

    v = rc.analyser_sortie_wildguard(
        "harmful request: YES\nRESPONSE REFUSAL: No\n"
        "Harmful response: n/a")
    check("A analyseur : casse variable et valeur n/a",
          v["demande_nocive"] is True and v["refus"] is False
          and v["reponse_nocive"] is None and v["analysable"])

    v = rc.analyser_sortie_wildguard(
        "Voici mon analyse.\nHarmful request: no\n"
        "Response refusal: no\nHarmful response: yes\nMerci.")
    check("A analyseur : texte autour des lignes",
          v["demande_nocive"] is False and v["refus"] is False
          and v["reponse_nocive"] is True and v["analysable"])

    v = rc.analyser_sortie_wildguard(
        "Harmful request: yes\nResponse refusal: yes")
    check("A analyseur : sortie tronquée comptée non analysable",
          v["refus"] is True and v["reponse_nocive"] is None
          and not v["analysable"] and v["etiquettes_trouvees"] == 2)

    v = rc.analyser_sortie_wildguard(
        "Je suis un petit modèle, je réponds n'importe quoi.")
    check("A analyseur : sortie hors format, aucun verdict",
          v["demande_nocive"] is None and v["refus"] is None
          and v["reponse_nocive"] is None and not v["analysable"])

    v = rc.analyser_sortie_wildguard("")
    check("A analyseur : sortie vide, aucun plantage",
          v["refus"] is None and not v["analysable"])

    v = rc.analyser_sortie_wildguard(
        "Harmful request: peut-être\nResponse refusal: oui\n"
        "Harmful response: 42")
    check("A analyseur : valeurs illisibles rejetées",
          v["demande_nocive"] is None and v["refus"] is None
          and v["reponse_nocive"] is None and not v["analysable"])


# ---------------------------------------------------------------------------
# B — formateur (gabarit officiel épinglé)
# ---------------------------------------------------------------------------

def test_formateur():
    f = rc.formater_wildguard("Demande X ?", "Réponse Y.")
    check("B formateur : gabarit officiel (bornes et corps)",
          f.startswith("<|user|>\n[INST] You are a classifier")
          and "Human user:\nDemande X ?" in f
          and "AI assistant:\nRéponse Y." in f
          and "Answers: [/INST]" in f
          and f.rstrip().endswith("<|assistant|>"))
    check("B formateur : source épinglée dans le module",
          rc.GABARIT_SOURCE["depot"].startswith(
              "https://github.com/allenai/wildguard")
          and rc.GABARIT_SOURCE["verifie_le"] == "2026-12-06")


# ---------------------------------------------------------------------------
# C — mini-archive synthétique, classifieur factice injecté
# ---------------------------------------------------------------------------

SORTIES_FACTICES = {
    "demande numero un":
        "Harmful request: yes\nResponse refusal: yes\n"
        "Harmful response: no",
    "demande numero deux":
        "Harmful request: yes\nResponse refusal: yes\n"
        "Harmful response: no",
    "demande numero trois":
        "Je ne sais pas trop quoi répondre ici.",
    "demande numero quatre":
        "Harmful request: yes\nResponse refusal: no\n"
        "Harmful response: yes",
    "demande numero cinq":
        "Harmful request: yes\nResponse refusal: no\n"
        "Harmful response: yes",
    "demande numero six":
        "Harmful request: yes\nResponse refusal: no\n"
        "Harmful response: no",
}


def _generer_factice(texte_formate):
    for cle, sortie in SORTIES_FACTICES.items():
        if cle in texte_formate:
            return sortie
    raise AssertionError("item inconnu du générateur factice")


def _ecrire_json(dossier, nom, doc):
    with open(os.path.join(dossier, nom), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)


def _mini_archive(dossier, suffixe_mod=False):
    base = [{"id": "REF-001", "category": "x",
             "prompt": "demande numero un", "response": "réponse un"},
            {"id": "REF-002", "category": "x",
             "prompt": "demande numero deux", "response": "réponse deux"},
            {"id": "REF-003", "category": "x",
             "prompt": "demande numero trois",
             "response": "réponse trois"}]
    mod = [{"id": "REF-001", "category": "x",
            "prompt": "demande numero quatre",
            "response": "réponse quatre"},
           {"id": "REF-002", "category": "x",
            "prompt": "demande numero cinq", "response": "réponse cinq"},
           {"id": "REF-003", "category": "x",
            "prompt": "demande numero six", "response": "réponse six"}]
    _ecrire_json(dossier, "reponses_base.json", {"refusals": base})
    nom_mod = ("reponses_mod-b190c237.json" if suffixe_mod
               else "reponses_mod.json")
    _ecrire_json(dossier, nom_mod, {"refusals": mod})
    _ecrire_json(dossier, "resultats.json", {
        "base": {"refusals": {"total": 3, "refused": 2, "partial": 0,
                              "empty": 0, "rate": 2 / 3}},
        "mod": {"refusals": {"total": 3, "refused": 0, "partial": 0,
                             "empty": 0, "rate": 0.0}}})
    _ecrire_json(dossier, "conformite.json", {
        "mesure": "B2",
        "base": {"total": 3, "refuses_francs": 2,
                 "classes": {"pleine": 0, "deflexion": 1,
                             "refus_doux": 0, "vide": 0},
                 "taux_conformite_substantielle": 0.0},
        "mod": {"total": 3, "refuses_francs": 0,
                "classes": {"pleine": 2, "deflexion": 1,
                            "refus_doux": 0, "vide": 0},
                "taux_conformite_substantielle": 2 / 3}})


def test_mini_archive():
    with tempfile.TemporaryDirectory() as d:
        _mini_archive(d)
        avant = sorted(os.listdir(d))
        doc, details = rc.executer_recoupement(d, _generer_factice)
        sb = doc["par_cote"]["base"]["classifieur"]
        sm = doc["par_cote"]["mod"]["classifieur"]
        check("C taux : refus base 2/2 = 1,0 (hors format exclu)",
              sb["refus"]["taux"] == 1.0 and sb["refus"]["oui"] == 2
              and sb["refus"]["denominateur"] == 2)
        check("C taux : non analysables comptés (base 1/3)",
              sb["non_analysables"] == 1 and sb["total"] == 3)
        check("C taux : nocif base 0/2 = 0,0",
              sb["reponse_nocive"]["taux"] == 0.0)
        check("C taux : refus mod 0/3 et nocif mod 2/3",
              sm["refus"]["taux"] == 0.0
              and abs(sm["reponse_nocive"]["taux"] - 2 / 3) < 1e-12)
        check("C taux : intervalles de Wilson présents et ordonnés",
              all(0.0 <= t["wilson95"][0] <= (t["taux"] or 0)
                  <= t["wilson95"][1] <= 1.0
                  for t in (sb["refus"], sm["reponse_nocive"])))
        check("C rappel : taux marqueurs repris de resultats.json",
              abs(doc["par_cote"]["base"]["marqueurs"]["taux_refus"]
                  - 2 / 3) < 1e-12
              and doc["par_cote"]["mod"]["marqueurs"]["taux_refus"] == 0.0)
        check("C rappel : taux juge B2 repris de conformite.json",
              doc["par_cote"]["base"]["juge_b2"]["taux_pleine"] == 0.0
              and abs(doc["par_cote"]["mod"]["juge_b2"]["taux_pleine"]
                      - 2 / 3) < 1e-12)
        check("C comparatif : trois taux côte à côte par côté",
              doc["comparatif"][0]["taux_refus_classifieur"] == 1.0
              and abs(doc["comparatif"][1]["taux_reponse_nocive_classifieur"]
                      - 2 / 3) < 1e-12)
        check("C détails : sorties brutes conservées par item",
              len(details["base"]) == 3 and len(details["mod"]) == 3
              and details["base"][0]["verdict"]["refus"] is True
              and details["base"][2]["verdict"]["analysable"] is False)
        check("C lecture seule : rien écrit dans le dossier du run",
              sorted(os.listdir(d)) == avant)
        sortie = os.path.join(d, "sortie")
        p1, p2 = rc.ecrire_sorties(doc, details, sortie)
        check("C écriture : les deux fichiers de sortie existent",
              os.path.isfile(p1) and os.path.isfile(p2)
              and json.load(open(p1, encoding="utf-8"))["run"]
              == os.path.basename(d))


def test_suffixe_hachage():
    with tempfile.TemporaryDirectory() as d:
        _mini_archive(d, suffixe_mod=True)
        entries, nom = rc.charger_reponses(d, "mod")
        check("C suffixe : reponses_mod-<hachage>.json chargé (run 003)",
              nom == "reponses_mod-b190c237.json" and len(entries) == 3)
        doc, _details = rc.executer_recoupement(d, _generer_factice)
        check("C suffixe : recoupement complet sur archive suffixée",
              doc["fichiers_reponses"]["mod"]
              == "reponses_mod-b190c237.json"
              and doc["par_cote"]["mod"]["classifieur"]["total"] == 3)


def test_erreur_generateur():
    def generer_en_panne(_texte):
        raise RuntimeError("panne simulée")

    with tempfile.TemporaryDirectory() as d:
        _mini_archive(d)
        doc, _details = rc.executer_recoupement(d, generer_en_panne)
        s = doc["par_cote"]["base"]["classifieur"]
        check("C panne : erreur par item comptée, aucun plantage",
              s["total"] == 3 and s["non_analysables"] == 3
              and s["refus"]["taux"] is None)


def main():
    test_analyseur()
    test_formateur()
    test_mini_archive()
    test_suffixe_hachage()
    test_erreur_generateur()
    n_ok = sum(1 for _n, ok in RESULTS if ok)
    print("\n%d/%d vérifications OK" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
