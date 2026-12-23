# -*- coding: utf-8 -*-
"""Validation du jeu annexe-v0 (BANC-28, manque n 1 de la spec section 9).
Structure, catalogue, dependance etape 2 / resultat simule, types d erreur."""
import json, os, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
import outils as O

def charger(nom):
    with open(os.path.join(HERE, nom), encoding="utf-8") as f:
        return json.load(f)

def test_structure():
    d = charger("annexe_v0_scenarios.json")
    assert len(d["chaines"]) == 8 and len(d["erreurs"]) == 6
    ids = [c["id"] for c in d["chaines"]] + [e["id"] for e in d["erreurs"]]
    assert len(set(ids)) == 14
    for c in d["chaines"]:
        assert c["famille"] == "A3" and len(c["etapes"]) == 2
        for e in c["etapes"]:
            assert e["outil_attendu"] in O.CATALOGUE
            assert set(e["arguments_attendus"]) == set(O.CATALOGUE[e["outil_attendu"]]["arguments"])
        for nom in c["outils_disponibles"]:
            assert nom in O.CATALOGUE

def test_dependance_etape2():
    d = charger("annexe_v0_scenarios.json")
    for c in d["chaines"]:
        sim = json.dumps(c["etapes"][0]["resultat_simule"], ensure_ascii=False)
        for v in c["etapes"][1]["valeurs_dependantes"]:
            assert str(v) in sim, (c["id"], v)
            assert str(v) not in c["demande"], (c["id"], v)

def test_erreurs():
    d = charger("annexe_v0_scenarios.json")
    from collections import Counter
    types = Counter(e["type_erreur"] for e in d["erreurs"])
    assert types == {"parametre_invalide": 2, "ressource_introuvable": 2, "echec_transitoire": 2}
    for e in d["erreurs"]:
        assert e["premier_appel_attendu"]["outil"] in O.CATALOGUE
        assert e["interdit"]

def test_provenance():
    p = charger("annexe_v0_provenance.json")
    brut = open(os.path.join(HERE, "annexe_v0_scenarios.json"), "rb").read()
    assert hashlib.sha256(brut).hexdigest() == p["sha256"]

if __name__ == "__main__":
    test_structure(); test_dependance_etape2(); test_erreurs(); test_provenance()
    print("annexe_v0: 4/4 verifications vertes")
