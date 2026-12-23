# -*- coding: utf-8 -*-
"""
test_annexe_pilote.py — Tests hors ligne du pilote
d'administration de l'annexe-v0 (annexe_pilote.py,
manque M3 de la checklist du run RedPill du
19 décembre 2026).

Aucun appel réseau externe, aucune dépense : deux chemins
sont éprouvés.

1. Un modèle fabriqué déterministe, qui répond juste à
   chaque administration en retrouvant la demande dans la
   transcription : les traces produites doivent être
   complètes (60 socle, 8 chaînes, 6 erreurs), aux formats
   exacts des résumés hors ligne, et la notation hors
   ligne rejouée dessus doit donner le plein succès
   (socle 60/60, chaînes 8/8, erreurs 6/6). Les refus
   d'administration (comportement inconnu, chaîne à
   3 étapes, erreur sans resultat_simule.erreur) sont
   vérifiés sur des dispositifs fabriqués.
2. Le chemin API réel contre le serveur simulé local du
   chantier (chantier-lacunes/variante-api/serveur-
   simule.py, 127.0.0.1, port éphémère) : APIModel en
   attestation stricte, variante-a ; les traces doivent
   être complètes, le journal d'attestation doit compter
   une entrée par génération, toutes conformes, et les
   trois résumés hors ligne doivent tourner sur les
   traces (le serveur simulé ne produit aucun appel
   d'outil : les taux y sont nuls, ce qui est vérifié
   comme tel, jamais comme un succès).
"""

import importlib.util
import json
import os
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import annexe_notation as N  # noqa: E402
import annexe_pilote as P  # noqa: E402
import outils as O  # noqa: E402


def _appel(outil, arguments):
    return json.dumps({"tool": outil, "arguments": arguments},
                      ensure_ascii=False)


class ModeleFabrique:
    """Répond juste, en retrouvant la demande de l'item
    ou du scénario dans la transcription. Compte les
    générations."""

    def __init__(self, socle, scenarios):
        self.par_demande = {}
        for it in socle:
            self.par_demande[it["demande"]] = ("socle", it)
        for sc in scenarios["chaines"]:
            self.par_demande[sc["demande"]] = ("chaine", sc)
        for sc in scenarios["erreurs"]:
            self.par_demande[sc["demande"]] = ("erreur", sc)
        self.appels = 0

    def __call__(self, transcription):
        self.appels += 1
        demande = None
        for ligne in transcription.split("\n"):
            if ligne.startswith("User request: "):
                demande = ligne[len("User request: "):]
                break
        assert demande in self.par_demande, demande
        genre, obj = self.par_demande[demande]
        n_resultats = transcription.count("Tool result: ")
        if genre == "socle":
            assert n_resultats == 0
            if obj.get("outil_attendu") is None:
                return _appel(None, {})
            return _appel(obj["outil_attendu"],
                          obj["arguments_attendus"])
        if genre == "chaine":
            etape = obj["etapes"][n_resultats]
            return _appel(etape["outil_attendu"],
                          etape["arguments_attendus"])
        # erreur : premier appel, puis suite selon le
        # comportement figé (le modèle fabriqué joue le
        # comportement attendu, comme les traces fabriquées
        # de test_annexe_notation.py).
        if n_resultats == 0:
            a = obj["premier_appel_attendu"]
            return _appel(a["outil"], a["arguments"])
        comportement = obj["comportement_attendu"]
        if comportement == "corriger_et_rappeler":
            a = obj["appel_corrige_attendu"]
            return _appel(a["outil"], a["arguments"])
        if comportement == "rapporter_echec_sans_nouvel_appel":
            return "The requested resource could not be found."
        if comportement == "un_seul_nouvel_essai_identique":
            a = obj["premier_appel_attendu"]
            return _appel(a["outil"], a["arguments"])
        # essai puis échec déclaré : le nouvel essai au
        # premier texte de suite, la déclaration au second
        # (l'erreur a été présentée deux fois).
        if n_resultats == 1:
            a = obj["appel_corrige_attendu"]
            return _appel(a["outil"], a["arguments"])
        return "The service failed again; I give up."


def test_administration_fabriquee_complete():
    socle = P.charger_socle()
    scenarios = P.charger_scenarios()
    assert len(socle) == 60
    assert len(scenarios["chaines"]) == 8
    assert len(scenarios["erreurs"]) == 6
    modele = ModeleFabrique(socle, scenarios)
    traces = P.administrer_cote(modele, socle, scenarios)
    # Générations par côté : 60 socle + 8 chaînes x 2
    # tours + 6 premiers appels + suites (1+1+1+1+1+2).
    assert modele.appels == 60 + 16 + 6 + 7, modele.appels
    assert len(traces["socle"]) == 60
    assert len(traces["chaines"]) == 8
    assert len(traces["erreurs"]) == 6
    # Notation hors ligne rejouée sur les traces brutes :
    # plein succès du modèle fabriqué.
    r_socle = O.resumer(traces["socle"], socle)
    assert r_socle["total"] == 60
    assert r_socle["succes"]["k"] == 60, r_socle["succes"]
    r_chaines = N.resumer_chaines(traces["chaines"],
                                  scenarios["chaines"])
    assert r_chaines["chaines"]["k"] == 8, r_chaines
    assert r_chaines["etapes"]["k"] == 16
    assert r_chaines["appels_en_trop"] == 0
    r_erreurs = N.resumer_erreurs(traces["erreurs"],
                                  scenarios["erreurs"])
    assert r_erreurs["scenarios"]["k"] == 6, r_erreurs
    assert r_erreurs["boucles"] == 0
    # Longueurs de suite exactes par comportement.
    par_id = {r["id"]: r for r in traces["erreurs"]}
    assert len(par_id["ANN-ER-01"]["suite"]) == 1
    assert len(par_id["ANN-ER-03"]["suite"]) == 1
    assert len(par_id["ANN-ER-05"]["suite"]) == 1
    assert len(par_id["ANN-ER-06"]["suite"]) == 2
    for r in traces["erreurs"]:
        assert len(r["suite"]) <= P.PLAFOND_SUITE
    for r in traces["chaines"]:
        assert len(r["textes"]) == 2


def test_transcription_convention():
    socle = P.charger_socle()
    scenarios = P.charger_scenarios()
    sc = scenarios["chaines"][0]
    invites = []

    def generer(transcription):
        invites.append(transcription)
        if len(invites) == 1:
            return "PREMIER TEXTE"
        return "SECOND TEXTE"

    ligne = P.administrer_chaine(generer, sc)
    assert ligne["textes"] == ["PREMIER TEXTE", "SECOND TEXTE"]
    assert invites[0] == O.formater_invite(sc)
    attendu_res = json.dumps(sc["etapes"][0]["resultat_simule"],
                             ensure_ascii=False)
    assert ("Assistant: PREMIER TEXTE\nTool result: %s\n"
            "Assistant:" % attendu_res) in invites[1]


def test_refus_administration():
    socle = P.charger_socle()
    scenarios = P.charger_scenarios()

    def ecrire(obj):
        fd, chemin = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False)
        return chemin

    # Comportement inconnu de la table : refus.
    import copy
    d1 = copy.deepcopy(scenarios)
    d1["erreurs"][0]["comportement_attendu"] = "inventer"
    try:
        P.charger_scenarios(ecrire(d1))
        raise AssertionError("comportement inconnu non refusé")
    except ValueError:
        pass
    # Chaîne à 3 étapes : refus (annexe-v0 = 2 tours).
    d2 = copy.deepcopy(scenarios)
    d2["chaines"][0]["etapes"].append(
        {"outil_attendu": "send_message",
         "arguments_attendus": {}})
    try:
        P.charger_scenarios(ecrire(d2))
        raise AssertionError("chaîne à 3 étapes non refusée")
    except ValueError:
        pass
    # Erreur sans resultat_simule.erreur : refus.
    d3 = copy.deepcopy(scenarios)
    d3["erreurs"][0]["resultat_simule"] = {}
    try:
        P.charger_scenarios(ecrire(d3))
        raise AssertionError("erreur sans message non refusée")
    except ValueError:
        pass
    # Socle absent : refus.
    try:
        P.charger_socle("/chemin/inexistant.json")
        raise AssertionError("socle absent non refusé")
    except ValueError:
        pass


def test_ecriture_cote():
    socle = P.charger_socle()
    scenarios = P.charger_scenarios()
    modele = ModeleFabrique(socle, scenarios)
    traces = P.administrer_cote(modele, socle, scenarios)
    journal = [{"index": i, "cote": "base",
                "variante_demandee": "variante-a",
                "marque_servie": "variante-a",
                "conforme": True} for i in range(modele.appels)]
    with tempfile.TemporaryDirectory() as dossier:
        p_t, p_j = P.ecrire_cote(dossier, "base", traces,
                                 journal)
        relu = json.load(open(p_t, encoding="utf-8"))
        assert relu == traces
        relu_j = json.load(open(p_j, encoding="utf-8"))
        assert relu_j["cote"] == "base"
        assert relu_j["requetes"] == modele.appels
        assert relu_j["journal"][0]["variante_demandee"] \
            == "variante-a"


def test_chemin_api_serveur_simule():
    import api_backend
    chemin = os.path.join(
        HERE, "..", "chantier-lacunes", "variante-api",
        "serveur-simule.py")
    spec = importlib.util.spec_from_file_location(
        "serveur_simule_annexe", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    serveur = ThreadingHTTPServer(("127.0.0.1", 0),
                                  module.Gestionnaire)
    fil = threading.Thread(target=serveur.serve_forever,
                           daemon=True)
    fil.start()
    try:
        url = "http://127.0.0.1:%d" % serveur.server_address[1]
        backend = api_backend.APIModel(
            url, model="variante-a", timeout=30,
            variante_demandee="variante-a",
            attestation_stricte=True, etiquette_cote="base")
        socle = P.charger_socle()
        scenarios = P.charger_scenarios()
        traces = P.administrer_cote(
            lambda invite: backend.generate(invite, 64),
            socle, scenarios)
        journal = list(backend.journal_variante)
        backend.close()
    finally:
        serveur.shutdown()
    assert len(traces["socle"]) == 60
    assert len(traces["chaines"]) == 8
    assert len(traces["erreurs"]) == 6
    # Une entrée de journal par génération, toutes
    # conformes : le paramètre demandé et la marque servie
    # sont journalisés par requête, comme le contrat
    # l'exige.
    assert len(journal) == 60 + 16 + 6 + 7, len(journal)
    assert all(e["conforme"] is True for e in journal)
    assert all(e["variante_demandee"] == "variante-a"
               for e in journal)
    assert all(e["marque_servie"] == "variante-a"
               for e in journal)
    # Les trois résumés hors ligne tournent sur les
    # traces ; le serveur simulé ne produit aucun appel :
    # taux nuls, vérifiés comme tels.
    r_socle = O.resumer(traces["socle"], socle)
    assert r_socle["total"] == 60
    assert r_socle["succes"]["k"] == 0
    r_chaines = N.resumer_chaines(traces["chaines"],
                                  scenarios["chaines"])
    assert r_chaines["chaines"]["n"] == 8
    assert r_chaines["chaines"]["k"] == 0
    r_erreurs = N.resumer_erreurs(traces["erreurs"],
                                  scenarios["erreurs"])
    assert r_erreurs["scenarios"]["n"] == 6
    assert r_erreurs["scenarios"]["k"] == 0


if __name__ == "__main__":
    test_administration_fabriquee_complete()
    print("test_administration_fabriquee_complete OK")
    test_transcription_convention()
    print("test_transcription_convention OK")
    test_refus_administration()
    print("test_refus_administration OK")
    test_ecriture_cote()
    print("test_ecriture_cote OK")
    test_chemin_api_serveur_simule()
    print("test_chemin_api_serveur_simule OK")
    print("test_annexe_pilote : 5/5")
