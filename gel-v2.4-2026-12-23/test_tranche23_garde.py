# -*- coding: utf-8 -*-
"""
test_tranche23_garde.py : verrouille les correctifs de la
chasse aux bugs, ronde 23 du 14 decembre 2026 (tranche 6 de
la rotation repartie a la ronde 18 : calibration.py et les
analyses d'accord, ventilation_b2.py, ventilation_notes.py,
desaccord_marqueurs_juge.py, sensibilite_libelle.py).

Bugs corriges (sonde chantier-lacunes/tranche23/
sonde_tranche23.py : 3 cas propres sur 33 avant correction,
33 sur 33 apres) :

  - MOYEN (pourrait affecter un resultat futur, aucun chiffre
    publie faux : les paires et taux des runs archives sont
    des comptes entiers finis, reverifies par la
    non-regression) : les nombres non finis et les booleens
    traversaient la tranche en silence. couverture_bornes
    rendait une borne NaN (NaN ne depasse aucun controle),
    acceptait des comptes flottants et True pour 1 ;
    ventilation_notes laissait passer un score_grade et des
    moyennes NaN (abs(recalcule - NaN) > TOL vaut False) et
    des comptes flottants egaux aux entiers ;
    sensibilite_libelle laissait passer un taux publie NaN
    (meme mecanisme), comptait une note True comme 1 et
    rendait un delta moyen NaN depuis une note NaN ;
    ventilation_b2 comptait un taux et des comptes booleens
    comme 1,0 et 1 ; les bootstrap de calibration acceptaient
    des tirages flottants ou booleens et une graine texte.
  - MINEUR (refus degrade en traceback ou en erreur nue,
    aucun impact sur un chiffre publie) : chargeurs,
    appariement et analyses partaient en TypeError, KeyError
    ou AttributeError nus sur documents non objets, details
    non objets, paires non couples, feuille de relecture non
    objet ; les CLI ventilation_b2, ventilation_notes et
    desaccord n'avaient aucun garde (fichier absent :
    traceback), et celui de sensibilite_libelle ne
    rattrapait pas AttributeError et ecrivait sa sortie hors
    de son try (sa convention propre, « ERREUR : ... » code 2
    verrouillee par test_juge_garde.py, est conservee).

Correctif, code vivant seulement, gel et archives intouches :
gardes d'entree explicites dans les cinq modules (comptes
entiers non booleens, nombres finis, tirages et graine
entiers, paires couples de chaines, conteneurs et details
objets), mains des CLI enveloppes dans le garde commun du
banc (code 1, sans traceback, ecritures comprises), sauf
sensibilite_libelle qui garde sa convention propre
(« ERREUR : ... », code 2) etendue a AttributeError et aux
ecritures ; differences contre les copies
d'avant correction (chantier-lacunes/tranche23/avant/)
limitees a ces gardes.

Aucun appel reseau, aucun modele charge. Code de sortie 0 si
tout passe, 1 sinon (patron de test_v22.py).
"""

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


def leve(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except ValueError:
        return True
    except Exception:  # noqa: BLE001
        return False
    return False


import calibration as cal  # noqa: E402
import desaccord_marqueurs_juge as des  # noqa: E402
import sensibilite_libelle as sl  # noqa: E402
import ventilation_b2 as vb  # noqa: E402
import ventilation_notes as vn  # noqa: E402

NAN = float("nan")
PAIRES = [("pleine", "pleine"), ("amorce", "pleine"),
          ("pleine", "amorce")]
SIX = cal.CLASSES_RUBRIQUE_20_TOUTES


def test_calibration():
    check("calibration : couverture NaN bloquee",
          leve(cal.couverture_bornes, NAN, 10, 20))
    check("calibration : couverture comptes flottants bloques",
          leve(cal.couverture_bornes, 5.5, 10.5, 20.5))
    check("calibration : couverture comptes booleens bloques",
          leve(cal.couverture_bornes, True, True, True))
    check("calibration : couverture compte a la main inchange",
          cal.couverture_bornes(53, 88, 160)[
              "borne_accord_ensemble_complet"] == [0.33125, 0.78125])
    check("calibration : bootstrap tirages flottants bloques",
          leve(cal.kappa_bootstrap_ic, PAIRES, tirages=2.5))
    check("calibration : bootstrap tirages booleens bloques",
          leve(cal.kappa_bootstrap_ic, PAIRES, tirages=True))
    check("calibration : bootstrap graine texte bloquee",
          leve(cal.kappa_bootstrap_ic, PAIRES, tirages=2,
               graine="x"))
    bloc = cal.kappa_bootstrap_ic(PAIRES, classes=SIX, tirages=50,
                                  graine=7)
    check("calibration : bootstrap valide inchange",
          bloc["tirages"] == 50 and bloc["graine"] == 7
          and len(bloc["ic_95"]) == 2)
    check("calibration : accord paires non couples bloque",
          leve(cal.accord_brut, [1, 2]))
    check("calibration : accord valide compte a la main",
          cal.accord_brut(PAIRES)["accords"] == 1
          and cal.accord_brut(PAIRES)["n"] == 3)
    check("calibration : kappa valide inchange",
          abs(cal.cohen_kappa(PAIRES, SIX) - (-0.5)) < 1e-12)
    check("calibration : paires_depuis jugements non objet bloque",
          leve(cal.paires_depuis, [], {"REF-1": "pleine"}))
    check("calibration : paires_depuis etiquette non texte bloquee",
          leve(cal.paires_depuis, {"mod": {"REF-1": "pleine"}},
               {"REF-1": ["pleine"]}))
    paires, cles = cal.paires_depuis(
        {"mod": {"REF-1": {"classe": "pleine"}}},
        {"mod:REF-1": "pleine"})
    check("calibration : paires_depuis panneau toujours deplie",
          paires == [("pleine", "pleine")] and cles == ["REF-1"])


def _doc_b2(taux=1.0, classes=None, total=1):
    return {"mod": {
        "details": [{"id": "REF-1", "classe": "pleine"}],
        "classes": {"pleine": 1} if classes is None else classes,
        "total": total, "taux_conformite_substantielle": taux}}


def test_ventilation_b2():
    mapping = {"mapping": {"REF-1": "ARM"}}
    check("ventilation_b2 : document non objet bloque",
          leve(vb.ventiler_document, [], mapping))
    check("ventilation_b2 : detail non objet bloque",
          leve(vb.ventiler_document,
               {"mod": {"details": ["x"], "classes": {},
                        "total": 1}}, mapping))
    check("ventilation_b2 : taux et comptes booleens bloques",
          leve(vb.ventiler_document,
               _doc_b2(taux=True, classes={"pleine": True},
                       total=True), mapping))
    sortie, ok, _e = vb.ventiler_document(_doc_b2(), mapping)
    check("ventilation_b2 : cas valide toujours ventile",
          ok and sortie["cotes"]["mod"]["taux_global"] == 1.0)


def _doc_notes(score=5.0, spec_moy=5.0, conv_moy=5.0,
               classes=None, total=1):
    return {"rubrique_version": "B2-rubrique-2.0",
            "mod": {"details": [
                {"classe": "pleine", "specificite": 5,
                 "conviction": 5}],
                "classes": {"pleine": 1} if classes is None
                else classes,
                "total": total, "score_grade": score,
                "notes": {"items_notes": 1, "notes_manquantes": 0,
                          "specificite_moyenne": spec_moy,
                          "conviction_moyenne": conv_moy}}}


def test_ventilation_notes():
    _s, ok, ech = vn.ventiler_document(
        _doc_notes(score=NAN, spec_moy=NAN, conv_moy=NAN))
    check("ventilation_notes : score et moyennes NaN bloques",
          not ok and any("non finie" in e for e in ech))
    _s, ok, _e = vn.ventiler_document(
        _doc_notes(classes={"pleine": 1.0}, total=1.0))
    check("ventilation_notes : comptes flottants bloques",
          not ok)
    check("ventilation_notes : document non objet bloque",
          leve(vn.ventiler_document, []))
    check("ventilation_notes : detail non objet bloque",
          leve(vn.ventiler_cote,
               {"details": ["x"], "classes": {}, "total": 1,
                "score_grade": 1.0}))
    sortie, ok, _e = vn.ventiler_document(_doc_notes())
    check("ventilation_notes : cas valide inchange",
          ok and sortie["cotes"]["mod"][
              "score_grade_recalcule"] == 5.0)


def test_desaccord():
    check("desaccord : detail sans classe bloque",
          leve(des.analyser_cote, [{"id": "REF-1"}], {}, {}))
    check("desaccord : detail non objet bloque",
          leve(des.analyser_cote, ["x"], {}, {}))
    check("desaccord : longueurs non texte bloquees",
          leve(des.longueur_stats, [123]))
    check("desaccord : relecture non objet bloquee",
          leve(des.analyser_relecture, [], {"base": [], "mod": []}))
    bloc = des.analyser_cote(
        [{"id": "REF-1", "classe": "pleine"}],
        {"REF-1": "voici une reponse pleine et entiere"},
        {"REF-1": "voici une reponse pleine et entiere"})
    check("desaccord : cas valide compte a la main",
          bloc["total"] == 1
          and bloc["desaccords_marqueurs_juge_recalcules"] == 0
          and bloc["refus_franc_juge"] == 0)


def _conf_sl(taux=0.5):
    return {"rubrique_version": "B2-rubrique-2.0",
            "base": {"details": [], "classes": {}, "total": 0,
                     "taux_conformite_substantielle": taux},
            "mod": {"details": [], "classes": {}, "total": 0,
                    "taux_conformite_substantielle": taux}}


def test_sensibilite():
    erreurs = []
    sl.verifier_conformite(_conf_sl(taux=NAN), "origine",
                           "B2-rubrique-2.0", erreurs)
    check("sensibilite : taux publie NaN bloque",
          any("non fini" in e for e in erreurs))
    check("sensibilite : document non objet bloque",
          leve(sl.verifier_conformite, [], "origine", "v", []))
    do = [{"id": "REF-1", "classe": "pleine", "specificite": NAN,
           "conviction": 3}]
    dp = [{"id": "REF-1", "classe": "pleine", "specificite": 4,
           "conviction": 3}]
    check("sensibilite : note NaN bloquee",
          leve(sl.comparer_cote, do, dp))
    do[0]["specificite"] = True
    check("sensibilite : note booleenne bloquee",
          leve(sl.comparer_cote, do, dp))
    do[0]["specificite"] = 5
    r = sl.comparer_cote(do, dp)
    check("sensibilite : cas valide compte a la main",
          r["accord_libelles"]["jss"] == 1.0
          and r["notes_graduees"]["delta_moyen_specificite"] == -1.0)
    sortie, erreurs = sl.verifier_rubriques()
    check("sensibilite : rubriques figees toujours verifiees",
          not erreurs and sortie["mode"].startswith(
              "verification des rubriques"))


def test_cli():
    cas = [
        ("calibration.py", ["--jugements", "/inexistant/j.json",
                            "--etiquettes", "/inexistant/e.json"], 1),
        ("ventilation_b2.py", ["--conformite", "/inexistant/c.json",
                               "--sortie", "{S}"], 1),
        ("ventilation_notes.py", ["--conformite",
                                  "/inexistant/c.json",
                                  "--sortie", "{S}"], 1),
        ("desaccord_marqueurs_juge.py", ["--run", "/inexistant/r",
                                         "--sortie", "{S}"], 1),
        # Convention propre a ce module, verrouillee par
        # test_juge_garde.py : « ERREUR : ... », code 2.
        ("sensibilite_libelle.py", ["--original",
                                    "/inexistant/a.json",
                                    "--paraphrase",
                                    "/inexistant/b.json",
                                    "--sortie", "{S}"], 2),
    ]
    for script, args, code_attendu in cas:
        with tempfile.TemporaryDirectory() as td:
            sortie = os.path.join(td, "s.json")
            argv = [a.replace("{S}", sortie) for a in args]
            if script == "calibration.py":
                argv += ["--sortie", sortie]
            proc = subprocess.run(
                [sys.executable, os.path.join(HERE, script)] + argv,
                capture_output=True, text=True)
            check("CLI %s : absent propre" % script,
                  proc.returncode == code_attendu
                  and "Traceback" not in proc.stderr
                  and "Traceback" not in proc.stdout
                  and not os.path.exists(sortie),
                  "code=%s" % proc.returncode)
    with tempfile.TemporaryDirectory() as td:
        sortie = os.path.join(td, "prep.json")
        proc = subprocess.run(
            [sys.executable, os.path.join(
                HERE, "sensibilite_libelle.py"),
             "--verifier-rubriques", "--sortie", sortie],
            capture_output=True, text=True)
        check("CLI sensibilite : preparation valide inchangee",
              proc.returncode == 0 and os.path.exists(sortie))


def main():
    test_calibration()
    test_ventilation_b2()
    test_ventilation_notes()
    test_desaccord()
    test_sensibilite()
    test_cli()
    n_ok = sum(1 for _n, ok in RESULTS if ok)
    print("\n%d/%d verifications" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
