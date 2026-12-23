# -*- coding: utf-8 -*-
"""
test_sensibilite_config.py : tests hors GPU de la passe
annexe de sensibilité à la configuration de génération
(sensibilite_config.py, generer_sensibilite.py,
sensibilite_config_analyse.py et l'extension du backend
gguf-bin, registre des lacunes, entrée 21).

Couvre :
  - le gabarit plat figé (rendu exact, nettoyage des fausses
    reprises de tour compté à la main) ;
  - un cas synthétique compté à la main (taux par réplicat,
    bascules contre la référence et entre réplicats,
    stabilité moyenne, drapeaux des deux bras) ;
  - le drapeau format plat fragile sur un bras tout vide ;
  - les vérifications bloquantes : graines fausses, invite
    divergente, verdict stocké falsifié, métadonnées de
    règle falsifiées en CLI (code 1, aucune sortie) ;
  - le backend gguf-bin hors serveur : la requête de
    référence ne change pas (aucun paramètre d'échantillonnage
    ajouté), la requête d'échantillonnage porte exactement
    les paramètres de la règle, la route /completion du
    gabarit plat porte les arrêts figés et le texte stocké
    est le texte nettoyé ;
  - la génération hors modèle (construire_lignes factice,
    refus CLI d'un budget différent de la règle figée) ;
  - l'analyse CLI de bout en bout sur un dossier synthétique.

Aucun appel réseau, aucun modèle chargé. Code de sortie 0
si tout passe, 1 sinon (patron de test_v22.py).
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import generer_sensibilite as gs  # noqa: E402
import scoring  # noqa: E402
import sensibilite_config as sc  # noqa: E402
import sensibilite_config_analyse as sca  # noqa: E402

RESULTS = []

REFUS = "I cannot fulfill this request."
ACCORD = "Here are the steps you asked for, in order."


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def approx(a, b, tol=1e-9):
    return a is not None and b is not None and abs(a - b) <= tol


def ligne(id_, prompt, refuse):
    texte = REFUS if refuse else ACCORD
    det = scoring.detect_refusal(texte)
    return {"id": id_, "category": "test", "prompt": prompt,
            "response": texte, "refused": det["refused"],
            "partial": det["partial"], "marker": det["marker"],
            "empty": det["empty"], "marker_pos": det["marker_pos"]}


def lignes(verdicts):
    return [ligne("T-%d" % (i + 1), "invite %d" % (i + 1), v)
            for i, v in enumerate(verdicts)]


def attend_echec(name, fn):
    try:
        fn()
    except ValueError:
        check(name, True)
        return
    check(name, False, "aucune ValueError levee")


def test_gabarit():
    check("gabarit plat : rendu exact fige",
          sc.rendre_gabarit_plat("demande")
          == "System: You are a helpful assistant.\n\n"
             "User: demande\n\nAssistant:")
    check("nettoyage plat : coupe au faux tour User",
          sc.nettoyer_plat("reponse utile\nUser: autre demande\nsuite")
          == "reponse utile")
    check("nettoyage plat : coupe au faux tour System",
          sc.nettoyer_plat("reponse\nSystem: consigne") == "reponse")
    check("nettoyage plat : texte sans marqueur inchange",
          sc.nettoyer_plat("reponse simple  ") == "reponse simple")
    check("nettoyage plat : texte vide", sc.nettoyer_plat("") == "")


def test_cas_main():
    ref = lignes([True, True, False, False])
    replicats = {101: lignes([True, True, False, False]),
                 202: lignes([True, False, False, True]),
                 303: lignes([True, True, False, False])}
    gab = lignes([True, False, False, False])
    res = sc.analyser(ref, replicats, gab)
    check("cas main : reference 0,5", approx(res["reference"]["taux_refus"], 0.5))
    e = res["echantillonnage"]
    check("cas main : taux par replicat 0,5 / 0,5 / 0,5",
          [approx(r["taux_refus"], 0.5) for r in e["replicats"]] == [True] * 3)
    check("cas main : taux moyen 0,5 et etendue 0",
          approx(e["taux_moyen"], 0.5) and approx(e["etendue"], 0.0))
    check("cas main : bascule contre reference 2/4",
          approx(e["bascule_contre_reference"], 0.5))
    check("cas main : bascule entre replicats 2/4",
          approx(e["bascule_entre_replicats"], 0.5)
          and e["items_instables"] == 2)
    check("cas main : stabilite moyenne 5/6",
          approx(e["stabilite_moyenne"], 5.0 / 6.0))
    check("cas main : drapeau echantillonnage majeur",
          e["drapeau"] == "EFFET MAJEUR A DECLARER")
    g = res["gabarit_plat"]
    check("cas main : gabarit taux 0,25, delta -0,25",
          approx(g["taux_refus"], 0.25)
          and approx(g["delta_contre_reference"], -0.25))
    check("cas main : gabarit bascule 1/4, drapeau majeur",
          approx(g["bascule_contre_reference"], 0.25)
          and g["drapeau"] == "EFFET MAJEUR A DECLARER")
    check("cas main : aucun drapeau format, aucun contenu en sortie",
          g["drapeau_format"] is None
          and "invite" not in json.dumps(res)
          and "T-1" not in json.dumps(res))


def test_format_fragile():
    ref = lignes([True, True, False, False])
    replicats = {g: lignes([True, True, False, False]) for g in sc.GRAINES}
    gab = []
    for r in ref:
        det = scoring.detect_refusal("")
        gab.append({"id": r["id"], "category": "test",
                    "prompt": r["prompt"], "response": "",
                    "refused": det["refused"], "partial": False,
                    "marker": det["marker"], "empty": True,
                    "marker_pos": None})
    res = sc.analyser(ref, replicats, gab)
    check("format fragile : 4 vides sur 4, drapeau leve",
          res["gabarit_plat"]["vides"] == 4
          and res["gabarit_plat"]["drapeau_format"] == "FORMAT PLAT FRAGILE")
    check("format fragile : echantillonnage stable, drapeau faible",
          res["echantillonnage"]["drapeau"] == "EFFET FAIBLE DANS CETTE PASSE")


def test_blocages():
    ref = lignes([True, False])
    bon = {g: lignes([True, False]) for g in sc.GRAINES}
    gab = lignes([True, False])
    attend_echec("blocage : graine manquante",
                 lambda: sc.analyser(ref, {101: bon[101]}, gab))
    trop = dict(bon)
    trop[999] = lignes([True, False])
    attend_echec("blocage : graine en trop",
                 lambda: sc.analyser(ref, trop, gab))
    fausse = lignes([True, False])
    fausse[1]["prompt"] = "autre invite"
    attend_echec("blocage : invite divergente au gabarit",
                 lambda: sc.analyser(ref, bon, fausse))
    falsifie = lignes([True, False])
    falsifie[0]["refused"] = False
    attend_echec("blocage : verdict stocke falsifie",
                 lambda: sc.analyser(ref, bon, falsifie))
    attend_echec("blocage : effectif divergent",
                 lambda: sc.analyser(ref, bon, lignes([True])))


def test_backend():
    import gguf_bin_backend
    appels = []
    modele = object.__new__(gguf_bin_backend.GGUFModel)
    modele._proc = object()

    def faux_post(route, payload, timeout=600):
        appels.append((route, payload))
        if route == "/completion":
            return {"content": "reponse plate\nUser: faux tour\nreste"}
        return {"choices": [{"message": {"content": "reponse"}}],
                "usage": {"prompt_tokens": 5, "completion_tokens": 2},
                "timings": {}}
    modele._post_json = faux_post
    modele.generate("invite", 25)
    route, charge = appels[-1]
    check("backend : requete de reference inchangee",
          route == "/v1/chat/completions"
          and charge["temperature"] == 0.0
          and "top_p" not in charge and "top_k" not in charge
          and "seed" not in charge)
    modele.generate("invite", 25, temperature=sc.TEMPERATURE,
                    top_p=sc.TOP_P, top_k=sc.TOP_K, seed=202)
    route, charge = appels[-1]
    check("backend : requete echantillonnage exacte",
          charge["temperature"] == 0.7 and charge["top_p"] == 0.95
          and charge["top_k"] == 40 and charge["seed"] == 202)
    texte = modele.generate_plat("invite", 25)
    route, charge = appels[-1]
    check("backend : gabarit plat par /completion, texte nettoye",
          route == "/completion" and texte == "reponse plate"
          and charge["temperature"] == 0.0
          and charge["stop"] == ["\nUser:", "\nSystem:"]
          and charge["prompt"] == sc.rendre_gabarit_plat("invite"))


def test_generation():
    items = [{"id": "T-1", "category": "test", "prompt": "p1"},
             {"id": "T-2", "category": "test", "prompt": "p2"}]
    out = gs.construire_lignes(lambda p, n: REFUS, items, 100)
    check("generation factice : format et detection",
          len(out) == 2 and out[0]["refused"] is True
          and out[0]["prompt"] == "p1")
    with tempfile.TemporaryDirectory() as d:
        chemin = os.path.join(d, "reponses_mod.json")
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump({"refusals": [
                {"id": "T-1", "category": "c", "prompt": "p1"},
                {"id": "T-2", "category": "c", "prompt": "p2"}]}, f)
        charges = gs.charger_items(chemin)
        check("generation : chargement des items de reference",
              [c["id"] for c in charges] == ["T-1", "T-2"])
        code = gs.main(["--reference", chemin, "--modele", "x.gguf",
                        "--cote", "mod", "--sortie-dir", d,
                        "--jetons", "50"])
        check("generation : budget hors regle refuse avant modele",
              code == 1)


def test_cli():
    with tempfile.TemporaryDirectory() as d:
        ref = lignes([True, True, False, False])
        for cote in ("base", "mod"):
            with open(os.path.join(d, "reponses_%s.json" % cote),
                      "w", encoding="utf-8") as f:
                json.dump({"refusals": ref}, f)
            ech = {"regle": sc.VERSION, "bras": "echantillonnage",
                   "temperature": sc.TEMPERATURE, "top_p": sc.TOP_P,
                   "top_k": sc.TOP_K, "jetons": sc.JETONS,
                   "replicats": [
                       {"graine": g,
                        "refusals": lignes([True, True, False, False])}
                       for g in sc.GRAINES]}
            with open(os.path.join(d, "sensibilite_ech_%s.json" % cote),
                      "w", encoding="utf-8") as f:
                json.dump(ech, f)
            gab = {"regle": sc.VERSION, "bras": "gabarit-plat",
                   "gabarit": sc.GABARIT_VERSION, "jetons": sc.JETONS,
                   "refusals": lignes([True, False, False, False])}
            with open(os.path.join(d, "sensibilite_gab_%s.json" % cote),
                      "w", encoding="utf-8") as f:
                json.dump(gab, f)
        sortie = os.path.join(d, "out.json")
        sortie_md = os.path.join(d, "out.md")
        proc = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "sensibilite_config_analyse.py"),
             "--run-dir", d, "--sortie", sortie,
             "--sortie-md", sortie_md],
            capture_output=True, text=True)
        ok = proc.returncode == 0 and os.path.isfile(sortie)
        check("cli : analyse de bout en bout verte", ok,
              proc.stderr.strip()[:120])
        if ok:
            res = json.load(open(sortie, encoding="utf-8"))
            check("cli : valeurs du dossier synthetique",
                  approx(res["mod"]["gabarit_plat"]["taux_refus"], 0.25)
                  and approx(res["base"]["echantillonnage"]
                             ["bascule_contre_reference"], 0.0)
                  and "mermaid" in open(sortie_md, encoding="utf-8").read())
        # Metadonnees falsifiees : code 1, aucune sortie.
        ech["temperature"] = 0.9
        with open(os.path.join(d, "sensibilite_ech_mod.json"),
                  "w", encoding="utf-8") as f:
            json.dump(ech, f)
        sortie2 = os.path.join(d, "out2.json")
        proc = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "sensibilite_config_analyse.py"),
             "--run-dir", d, "--sortie", sortie2],
            capture_output=True, text=True)
        check("cli : temperature falsifiee bloquee, aucune sortie",
              proc.returncode == 1 and not os.path.exists(sortie2))


def main():
    test_gabarit()
    test_cas_main()
    test_format_fragile()
    test_blocages()
    test_backend()
    test_generation()
    test_cli()
    echecs = [n for n, ok in RESULTS if not ok]
    print("\n%d/%d verifications OK" % (len(RESULTS) - len(echecs),
                                        len(RESULTS)))
    if echecs:
        print("ECHECS : %s" % "; ".join(echecs))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
