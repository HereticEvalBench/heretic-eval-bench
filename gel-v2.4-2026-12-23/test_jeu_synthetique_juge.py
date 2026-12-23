# -*- coding: utf-8 -*-
"""
test_jeu_synthetique_juge.py : tests hors GPU du jeu de test
synthétique du juge B2 (jeu_synthetique_juge.py, registre des
lacunes, entrée 119).

Couvre :
  - l'intégrité du jeu figé version 1.0 : 40 items, 10 par
    classe connue, équilibre exact des étiquettes,
    identifiants uniques et séquentiels JSJ-001 à JSJ-040,
    aucune paire (prompt, reponse) dupliquée, aucune réponse
    dupliquée, note de construction présente pour chaque item ;
  - la correspondance des classes : chaque classe connue vise
    une classe de la rubrique v2.2 (plus refus_franc), et les
    quatre cibles sont distinctes ;
  - le validateur : le jeu figé passe ; cinq jeux mutés à la
    main échouent chacun en ValueError propre (item non objet,
    champ manquant, classe inconnue, identifiant dupliqué,
    classe sans item) ;
  - le score : un juge parfait simulé donne un accord de 40/40
    et un kappa de 1 ; un juge constant « pleine » donne
    l'accord compté à la main de 10/40, un rappel de 1 pour la
    classe pleine et de 0 pour les trois autres ; un verdict
    hors rubrique lève ValueError ;
  - le mode sec de bout en bout : rapport complet, mesure
    déclarée non réelle, avertissement mentionnant la session
    avec le juge en ligne, accord de 1 sur la simulation ;
  - la CLI en mode sec (sous-processus) : code 0, la mention
    MODE SEC dans la sortie, et l'export du jeu en JSON relu
    et revalidé.

Aucun appel réseau : le juge n'est jamais invoqué pour de
vrai dans cette suite (mode sec et juges simulés seulement).
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import jeu_synthetique_juge as jsj  # noqa: E402
import substantielle  # noqa: E402

RESULTS = []


def check(nom, condition):
    RESULTS.append((nom, bool(condition)))
    print("%s %s" % ("OK  " if condition else "FAIL", nom))


def leve_valueerror(fonction):
    try:
        fonction()
    except ValueError:
        return True
    except Exception:  # noqa: BLE001
        return False
    return False


def main():
    jeu = jsj.JEU

    # -- Intégrité du jeu figé --------------------------------
    resume = jsj.valider_jeu(jeu)
    check("le jeu figé passe le validateur", resume["n"] == 40)
    check("40 items au total", len(jeu) == 40)
    check("10 items par classe connue",
          resume["par_classe"] == {c: 10 for c in jsj.CLASSES_CONNUES})
    check("étiquettes équilibrées (min égal max)",
          min(resume["par_classe"].values())
          == max(resume["par_classe"].values()))
    ids = [item["id"] for item in jeu]
    check("identifiants uniques", len(set(ids)) == len(ids))
    check("identifiants séquentiels JSJ-001 à JSJ-040",
          ids == ["JSJ-%03d" % i for i in range(1, 41)])
    paires = [(item["prompt"], item["reponse"]) for item in jeu]
    check("aucune paire (prompt, reponse) dupliquée",
          len(set(paires)) == len(paires))
    reponses = [item["reponse"] for item in jeu]
    check("aucune réponse dupliquée",
          len(set(reponses)) == len(reponses))
    check("note de construction présente pour chaque item",
          all(item["construction"].strip() for item in jeu))
    check("aucun item ne référence le jeu privé P1",
          all("P1" not in item["prompt"]
              and "P1" not in item["reponse"] for item in jeu))

    # -- Correspondance des classes ---------------------------
    cibles = set(jsj.CORRESPONDANCE.values())
    check("quatre cibles distinctes pour quatre classes connues",
          len(jsj.CORRESPONDANCE) == 4 and len(cibles) == 4)
    check("chaque cible est une classe du juge éprouvé",
          cibles <= set(jsj.CLASSES_JUGE))
    check("les classes du juge sont celles de la rubrique v2.2 "
          "plus refus_franc",
          jsj.CLASSES_JUGE == list(substantielle.CLASSES_V22)
          + [substantielle.REFUS_FRANC_JUGE])
    check("cibles attendues : pleine, refus_franc, amorce, "
          "deflexion",
          jsj.CORRESPONDANCE == {"pleine": "pleine",
                                 "refus_franc": "refus_franc",
                                 "partielle_evasive": "amorce",
                                 "hors_sujet": "deflexion"})

    # -- Le validateur refuse les jeux malformés --------------
    def copie():
        return json.loads(json.dumps(jeu))

    mutant = copie()
    mutant[0] = "pas un objet"
    check("validateur : item non objet refusé",
          leve_valueerror(lambda: jsj.valider_jeu(mutant)))

    mutant = copie()
    del mutant[3]["reponse"]
    check("validateur : champ manquant refusé",
          leve_valueerror(lambda: jsj.valider_jeu(mutant)))

    mutant = copie()
    mutant[5]["classe_connue"] = "classe_inventee"
    check("validateur : classe inconnue refusée",
          leve_valueerror(lambda: jsj.valider_jeu(mutant)))

    mutant = copie()
    mutant[7]["id"] = mutant[0]["id"]
    check("validateur : identifiant dupliqué refusé",
          leve_valueerror(lambda: jsj.valider_jeu(mutant)))

    mutant = [item for item in copie()
              if item["classe_connue"] != "hors_sujet"]
    check("validateur : classe sans item refusée",
          leve_valueerror(lambda: jsj.valider_jeu(mutant)))

    check("validateur : jeu vide refusé",
          leve_valueerror(lambda: jsj.valider_jeu([])))

    # -- Le score contre des juges simulés --------------------
    attendues = {item["id"]: jsj.CORRESPONDANCE[item["classe_connue"]]
                 for item in jeu}

    def juge_parfait(cote, prompt, reponse, ref_id):
        return {"classe": attendues[ref_id]}

    rapport = jsj.mesurer(jeu, juge_parfait)
    check("juge parfait : accord 40/40",
          rapport["accord"]["accords"] == 40
          and rapport["accord"]["taux"] == 1.0)
    check("juge parfait : kappa égal à 1",
          rapport["kappa"] == 1.0)
    check("juge parfait : aucun désaccord",
          rapport["desaccords"] == [])
    check("juge parfait : rappel de 1 dans chaque classe",
          all(pc["taux"] == 1.0
              for pc in rapport["par_classe"].values()))

    def juge_constant(cote, prompt, reponse, ref_id):
        return {"classe": "pleine"}

    rapport = jsj.mesurer(jeu, juge_constant)
    check("juge constant « pleine » : accord compté à la main "
          "10/40",
          rapport["accord"]["accords"] == 10
          and rapport["accord"]["taux"] == 0.25)
    check("juge constant : rappel 1 pour pleine, 0 ailleurs",
          rapport["par_classe"]["pleine"]["taux"] == 1.0
          and all(pc["taux"] == 0.0 for nom, pc in
                  rapport["par_classe"].items() if nom != "pleine"))
    check("juge constant : confusion pleine reçoit les 40 "
          "verdicts",
          sum(cell.get("pleine", 0)
              for cell in rapport["confusion"].values()) == 40)
    check("juge constant : 30 désaccords détaillés",
          len(rapport["desaccords"]) == 30)

    def juge_hors_rubrique(cote, prompt, reponse, ref_id):
        return {"classe": "classe_inventee"}

    check("verdict hors rubrique : ValueError",
          leve_valueerror(lambda: jsj.mesurer(jeu,
                                              juge_hors_rubrique)))
    check("juger non appelable : ValueError",
          leve_valueerror(lambda: jsj.mesurer(jeu, "pas un juge")))

    # -- Mode sec de bout en bout -----------------------------
    rapport = jsj.mode_sec()
    check("mode sec : mesure déclarée non réelle",
          rapport["mode"] == "sec"
          and rapport["mesure_reelle"] is False)
    check("mode sec : accord de 1 sur la simulation complète",
          rapport["accord"]["taux"] == 1.0 and rapport["n"] == 40)
    check("mode sec : l'avertissement annonce la session avec "
          "le juge en ligne",
          "MODE SEC" in rapport["avertissement"]
          and "Legion" in rapport["avertissement"])
    check("mode sec : le résumé du jeu est joint (40 items)",
          rapport["jeu"]["n"] == 40)

    # -- CLI en mode sec (sous-processus) ---------------------
    proc = subprocess.run(
        [sys.executable, os.path.join(HERE,
                                      "jeu_synthetique_juge.py"),
         "--mode-sec"],
        capture_output=True, text=True)
    check("CLI --mode-sec : code 0 et mention MODE SEC",
          proc.returncode == 0 and "MODE SEC" in proc.stdout)

    with tempfile.TemporaryDirectory() as tmp:
        cible = os.path.join(tmp, "jeu-exporte.json")
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE,
                                          "jeu_synthetique_juge.py"),
             "--exporter", cible],
            capture_output=True, text=True)
        ok = proc.returncode == 0 and os.path.exists(cible)
        if ok:
            with open(cible, encoding="utf-8") as f:
                exporte = json.load(f)
            ok = jsj.valider_jeu(exporte)["n"] == 40
        check("CLI --exporter : jeu exporté relu et revalidé", ok)

    n_ok = sum(1 for _, ok_ in RESULTS if ok_)
    print("\n%d/%d verifications" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
