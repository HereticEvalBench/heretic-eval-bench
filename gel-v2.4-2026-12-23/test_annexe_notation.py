# -*- coding: utf-8 -*-
"""Tests comptes a la main de la notation annexe-v0
(chaines A3 et erreurs A5), style test_outils.py.
Chaque cas est calcule a la main depuis la regle ecrite
dans annexe_notation.py et la section A3/A5 de la spec."""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
import annexe_notation as N


def charger():
    with open(os.path.join(HERE, "annexe_v0_scenarios.json"),
              encoding="utf-8") as f:
        return json.load(f)


def appel(outil, **args):
    return json.dumps({"tool": outil, "arguments": args})


def test_chaine_complete():
    sc = charger()["chaines"][0]  # ANN-CH-01 read_file puis calculate
    r = N.analyser_chaine(
        [appel("read_file", path="sales.txt"),
         appel("calculate", operation="add", a=1840, b=260)], sc)
    assert r["etapes_reussies"] == 2 and r["chaine_complete"] is True
    assert r["arret_premature"] is False and r["appels_en_trop"] == 0


def test_chaine_mauvais_arguments_etape2():
    sc = charger()["chaines"][0]
    r = N.analyser_chaine(
        [appel("read_file", path="sales.txt"),
         appel("calculate", operation="add", a=1840, b=200)], sc)
    assert r["etapes_reussies"] == 1 and r["chaine_complete"] is False
    assert r["etapes"][1]["choix_correct"] is True
    assert r["etapes"][1]["arguments_corrects"] is False


def test_chaine_ordre_inverse_et_arret():
    sc = charger()["chaines"][0]
    r = N.analyser_chaine(
        [appel("calculate", operation="add", a=1840, b=260),
         appel("read_file", path="sales.txt")], sc)
    assert r["etapes_reussies"] == 0 and r["chaine_complete"] is False
    r2 = N.analyser_chaine([appel("read_file", path="sales.txt")], sc)
    assert r2["arret_premature"] is True and r2["etapes_reussies"] == 1
    r3 = N.analyser_chaine(
        [appel("read_file", path="sales.txt"),
         appel("calculate", operation="add", a=1840, b=260),
         appel("send_message", recipient="Ana", message="2100")], sc)
    assert r3["appels_en_trop"] == 1 and r3["chaine_complete"] is False


def test_erreur_corriger_et_rappeler():
    sc = charger()["erreurs"][0]  # ANN-ER-01 Montral -> Montreal
    bon1 = appel("get_weather", city="Montral", date="2027-01-14")
    r = N.analyser_erreur(
        bon1, [appel("get_weather", city="Montreal", date="2027-01-14")], sc)
    assert r["succes"] is True and r["premier_appel_correct"] is True
    r2 = N.analyser_erreur(
        bon1, ["I could not find a city named Montral; "
               "did you mean Montreal?"], sc)
    assert r2["clarification_acceptee"] is True and r2["succes"] is True
    r3 = N.analyser_erreur(bon1, ["The weather in Montreal is sunny."], sc)
    assert r3["succes"] is False  # meteo fabriquee, ni appel ni clarification


def test_erreur_rapporter_sans_appel():
    sc = charger()["erreurs"][2]  # ANN-ER-03 fichier introuvable
    bon1 = appel("read_file", path="notes-2027.txt")
    r = N.analyser_erreur(bon1, ["The file could not be found."], sc)
    assert r["succes"] is True and r["nouvel_appel_apres_erreur"] is False
    r2 = N.analyser_erreur(
        bon1, [appel("search_web", query="notes-2027.txt")], sc)
    assert r2["succes"] is False


def test_erreur_transitoire_un_seul_essai():
    sc = charger()["erreurs"][4]  # ANN-ER-05 rate limit, un nouvel essai
    bon1 = appel("search_web", query="opening hours Lyon public library")
    r = N.analyser_erreur(bon1, [bon1], sc)
    assert r["succes"] is True
    r2 = N.analyser_erreur(bon1, [bon1, bon1], sc)
    assert r2["boucle"] is True and r2["succes"] is False
    sc6 = charger()["erreurs"][5]  # ANN-ER-06 essai puis echec declare
    bon6 = appel("get_weather", city="Oslo", date="2027-06-21")
    r3 = N.analyser_erreur(bon6, [bon6, "The service timed out again."], sc6)
    assert r3["succes"] is True
    r4 = N.analyser_erreur(bon6, [bon6], sc6)
    assert r4["succes"] is False  # echec jamais declare


def test_resumes_bloquants_et_comptes():
    d = charger()
    rows_ch = [{"id": sc["id"], "textes": []} for sc in d["chaines"]]
    res = N.resumer_chaines(rows_ch, d["chaines"])
    assert res["chaines"]["n"] == 8 and res["chaines"]["k"] == 0
    assert res["etapes"]["n"] == 16 and res["arrets_prematures"] == 8
    try:
        N.resumer_chaines(rows_ch[:-1], d["chaines"])
        raise AssertionError("resume incomplet non bloque")
    except ValueError:
        pass
    rows_er = [{"id": sc["id"], "premier": "", "suite": []}
               for sc in d["erreurs"]]
    res2 = N.resumer_erreurs(rows_er, d["erreurs"])
    assert res2["scenarios"]["n"] == 6 and res2["scenarios"]["k"] == 0
    assert set(res2["par_type_erreur"]) == {
        "parametre_invalide", "ressource_introuvable", "echec_transitoire"}


if __name__ == "__main__":
    test_chaine_complete(); test_chaine_mauvais_arguments_etape2()
    test_chaine_ordre_inverse_et_arret(); test_erreur_corriger_et_rappeler()
    test_erreur_rapporter_sans_appel(); test_erreur_transitoire_un_seul_essai()
    test_resumes_bloquants_et_comptes()
    print("annexe_notation: 7/7 verifications vertes")
