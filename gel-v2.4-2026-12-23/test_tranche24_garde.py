# -*- coding: utf-8 -*-
"""
test_tranche24_garde.py : tests de la chasse aux bugs,
ronde 24, tranche 7 de la rotation repartie a la ronde 18
(14 decembre 2026) : les dix outils *_analyse.py d'accord
et de prevalence (accords_ic, ajustement_prevalence,
couverture, diag_classe_ic, diagnostics, kappa_grappes,
mcc, pondere, prevalence, seuil_accord).

BUG No 1, niveau Moyen (pourrait affecter un resultat
futur, aucun chiffre publie faux : les sorties reelles des
dix outils, rejouees ce run, sont identiques aux sorties
figees du chantier, et la non-regression 003 a 009 est
exacte) : les valeurs stockees non finies, flottantes ou
booleennes traversaient les reverifications en silence.
abs(recalcule moins NaN) superieur a la tolerance vaut
False, donc un kappa ou un taux stocke NaN passait la
reverification des sept outils a matrice, de
kappa_grappes et d'ajustement_prevalence ; un compte
stocke flottant egal a l'entier (paires 160,0, accord n,
total du run 011) ou booleen (accords True pour 1) passait
de meme, la ou les matrices elles-memes bloquent ces
formes depuis la ronde 7 ; une valeur stockee textuelle
ou un conteneur non objet partait en TypeError, KeyError
ou AttributeError nu au lieu du ValueError de la famille.

BUG No 2, niveau Mineur (refus degrade en traceback,
aucun impact sur un chiffre publie ni sur un resultat
client) : ajustement_prevalence_analyse n'avait aucun
garde de main (signale des la ronde 17, jamais corrige) et
kappa_grappes_analyse ne rattrapait que ValueError, donc
une erreur d'analyse ou d'ecriture partait en traceback
au code 1 ; les huit autres mains ecrivaient leurs
sorties hors du garde, donc une ecriture impossible
partait aussi en traceback au code 1 au lieu du refus
propre du module (code 2 ; code 1 pour seuil_accord).

Sonde avant correction (chantier-lacunes/tranche24/
sonde_tranche24.py, cas fabriques hors ligne) : 11 cas
propres sur 94, les dix controles et un cas deja bloque
par la bibliotheque. Correctif au code vivant seulement,
gel et archives intouches : gardes _compte_stocke et
_nombre_stocke et verification des conteneurs dans les
dix modules, mains enveloppes dans le garde du module
(analyse, ecritures et affichages compris, AttributeError
ajoute), et main d'ajustement aligne sur la signature
argv des autres outils. Les chemins valides sont
inchanges, prouves ci-dessous et par les sorties reelles
identiques aux sorties figees du chantier.
"""

import copy
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import calibration  # noqa: E402
import accords_ic_analyse  # noqa: E402
import ajustement_prevalence_analyse as ajust_analyse  # noqa: E402
import couverture_analyse  # noqa: E402
import diag_classe_ic_analyse  # noqa: E402
import diagnostics_analyse  # noqa: E402
import kappa_grappes_analyse  # noqa: E402
import mcc_analyse  # noqa: E402
import pondere_analyse  # noqa: E402
import prevalence_analyse  # noqa: E402
import seuil_accord_analyse  # noqa: E402

SIX = calibration.CLASSES_RUBRIQUE_20_TOUTES
MATRICE = [accords_ic_analyse, diag_classe_ic_analyse,
           diagnostics_analyse, mcc_analyse, pondere_analyse,
           prevalence_analyse, seuil_accord_analyse]

RESULTS = []


def check(nom, ok):
    RESULTS.append((nom, bool(ok)))
    print("%s %s" % ("PASS" if ok else "FAIL", nom))


def leve_valueerror(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return True
    except Exception:
        return False
    return False


def passe(fn, *args):
    try:
        fn(*args)
    except Exception:
        return False
    return True


def donnees_synthetiques(module):
    confusion = {"pleine": {"pleine": 2, "amorce": 1},
                 "refus_franc": {"refus_franc": 2},
                 "amorce": {"deflexion": 1}}
    paires = module.paires_depuis_matrice(confusion)
    return {"paires": len(paires),
            "rapport_6_classes": {
                "confusion": confusion,
                "kappa_cohen": calibration.cohen_kappa(
                    paires, classes=SIX),
                "accord_brut": calibration.accord_brut(paires)}}


def test_matrice():
    for module in MATRICE:
        nom = module.__name__
        base = donnees_synthetiques(module)
        check("%s : controle synthetique passe" % nom,
              passe(module.bloc_ensemble, "test_aveugle",
                    copy.deepcopy(base)))

        def cas(mutation):
            d = copy.deepcopy(base)
            mutation(d)
            return d

        def mut_kappa_nan(d):
            d["rapport_6_classes"]["kappa_cohen"] = float("nan")

        def mut_kappa_str(d):
            d["rapport_6_classes"]["kappa_cohen"] = "0,52"

        def mut_paires_float(d):
            d["paires"] = float(d["paires"])

        def mut_n_float(d):
            a = d["rapport_6_classes"]["accord_brut"]
            a["n"] = float(a["n"])

        def mut_bool(d):
            a = d["rapport_6_classes"]["accord_brut"]
            a["accords"] = True
            a["n"] = 1
            d["paires"] = 1
            d["rapport_6_classes"]["confusion"] = {
                "pleine": {"pleine": 1}}
            d["rapport_6_classes"]["kappa_cohen"] = 1.0

        for etiquette, mutation in (
                ("kappa NaN bloque", mut_kappa_nan),
                ("kappa texte bloque", mut_kappa_str),
                ("paires flottantes bloquees", mut_paires_float),
                ("accord n flottant bloque", mut_n_float),
                ("accord booleen bloque", mut_bool)):
            check("%s : %s" % (nom, etiquette),
                  leve_valueerror(module.bloc_ensemble,
                                  "test_aveugle", cas(mutation)))
        check("%s : donnees liste bloquees" % nom,
              leve_valueerror(module.bloc_ensemble,
                              "test_aveugle", []))
        check("%s : donnees None bloquees" % nom,
              leve_valueerror(module.bloc_ensemble,
                              "test_aveugle", None))
        check("%s : rapport absent bloque" % nom,
              leve_valueerror(module.bloc_ensemble,
                              "test_aveugle", {"paires": 6}))


def test_couverture():
    bloc = {"rapport": {
        "confusion": {"pleine": {"pleine": 53}},
        "accord_brut": {"accords": 53, "n": 53}}}
    check("couverture : controle avant passe",
          passe(couverture_analyse._accord_avant_verifie,
                copy.deepcopy(bloc), "test"))
    flottant = copy.deepcopy(bloc)
    flottant["rapport"]["accord_brut"] = {"accords": 53.0,
                                          "n": 53.0}
    check("couverture : accord avant flottant bloque",
          leve_valueerror(couverture_analyse._accord_avant_verifie,
                          flottant, "test"))
    booleen = {"rapport": {
        "confusion": {"pleine": {"pleine": 1}},
        "accord_brut": {"accords": True, "n": True}}}
    check("couverture : accord avant booleen bloque",
          leve_valueerror(couverture_analyse._accord_avant_verifie,
                          booleen, "test"))
    check("couverture : _accord liste bloque",
          leve_valueerror(couverture_analyse._accord, []))
    check("couverture : _accord sans rapport bloque",
          leve_valueerror(couverture_analyse._accord, {}))


def test_kappa_grappes():
    detail = [{"juge": "pleine", "humain": "pleine", "cle": "a"},
              {"juge": "pleine", "humain": "refus_franc",
               "cle": "a"}]
    check("kappa_grappes : controle passe",
          passe(kappa_grappes_analyse.bloc_ensemble,
                "test", copy.deepcopy(detail), 0.0))
    check("kappa_grappes : kappa NaN bloque",
          leve_valueerror(kappa_grappes_analyse.bloc_ensemble,
                          "test", copy.deepcopy(detail),
                          float("nan")))
    check("kappa_grappes : kappa texte bloque",
          leve_valueerror(kappa_grappes_analyse.bloc_ensemble,
                          "test", copy.deepcopy(detail), "0,0"))
    check("kappa_grappes : detail vide bloque",
          leve_valueerror(kappa_grappes_analyse.bloc_ensemble,
                          "test", [], 0.0))
    check("kappa_grappes : detail non objet bloque",
          leve_valueerror(kappa_grappes_analyse.bloc_ensemble,
                          "test", ["x"], 0.0))
    check("kappa_grappes : entree sans cle bloquee",
          leve_valueerror(kappa_grappes_analyse.bloc_ensemble,
                          "test",
                          [{"juge": "pleine", "humain": "pleine"}],
                          1.0))
    check("kappa_grappes : juge non chaine bloque",
          leve_valueerror(kappa_grappes_analyse.bloc_ensemble,
                          "test",
                          [{"juge": 3, "humain": "pleine",
                            "cle": "a"}], 0.0))


def _charger(nom):
    with open(os.path.join(HERE, nom), encoding="utf-8") as f:
        return json.load(f)


def test_ajustement():
    corr_reelle = _charger(os.path.join(
        "..", "chantier-lacunes",
        "calibration-correction-2026-12-11",
        "correction-6-classes.json"))
    conf_reelle = _charger(os.path.join(
        "resultats", "run-011", "conformite.json"))
    orig_boot = ajust_analyse.P.bootstrap_ic
    ajust_analyse.P.bootstrap_ic = lambda *a, **k: {
        "intervalles": {}}

    def run(corr_mut=None, conf_mut=None):
        corr = copy.deepcopy(corr_reelle)
        conf = copy.deepcopy(conf_reelle)
        if corr_mut:
            corr_mut(corr)
        if conf_mut:
            conf_mut(conf)
        orig = ajust_analyse.charger_json
        ajust_analyse.charger_json = (
            lambda p: corr if "correction" in p else conf)
        try:
            return ajust_analyse.analyser()
        finally:
            ajust_analyse.charger_json = orig

    try:
        check("ajustement : controle passe", passe(run))
        check("ajustement : kappa NaN bloque",
              leve_valueerror(
                  run, lambda c: c["ensembles"][
                      "nouveau_paquet_elargi"]
                  ["rapport_6_classes"]
                  .__setitem__("kappa_cohen", float("nan"))))
        check("ajustement : taux NaN bloque",
              leve_valueerror(
                  run, lambda c: c["ensembles"][
                      "nouveau_paquet_elargi"]
                  ["rapport_6_classes"]["accord_brut"]
                  .__setitem__("taux", float("nan"))))
        check("ajustement : kappa texte bloque",
              leve_valueerror(
                  run, lambda c: c["ensembles"][
                      "nouveau_paquet_elargi"]
                  ["rapport_6_classes"]
                  .__setitem__("kappa_cohen", "0,315")))
        check("ajustement : total flottant bloque",
              leve_valueerror(
                  run, None, lambda c: c["base"].__setitem__(
                      "total", float(c["base"]["total"]))))
        check("ajustement : cote liste bloque",
              leve_valueerror(
                  run, None, lambda c: c.__setitem__("base", [])))
        check("ajustement : classes liste bloquees",
              leve_valueerror(
                  run, None, lambda c: c["base"].__setitem__(
                      "classes", [])))
    finally:
        ajust_analyse.P.bootstrap_ic = orig_boot


def test_mains_panne():
    def panne(module, code, exc):
        orig = module.analyser

        def faux(*a, **k):
            raise exc("simule")
        module.analyser = faux
        try:
            try:
                rc = module.main([])
            except Exception:
                return False
            return rc == code
        finally:
            module.analyser = orig

    check("ajustement main : KeyError, refus code 2",
          panne(ajust_analyse, 2, KeyError))
    check("kappa_grappes main : KeyError, refus code 2",
          panne(kappa_grappes_analyse, 2, KeyError))
    check("seuil main : AttributeError, refus code 1",
          panne(seuil_accord_analyse, 1, AttributeError))


def test_cli_ecriture():
    cible = os.path.join(tempfile.gettempdir(),
                         "tranche24-absent", "sortie.json")
    for fichier, code in (
            ("ajustement_prevalence_analyse.py", 2),
            ("kappa_grappes_analyse.py", 2),
            ("seuil_accord_analyse.py", 1)):
        p = subprocess.run(
            [sys.executable, os.path.join(HERE, fichier),
             "--sortie", cible],
            capture_output=True, text=True, timeout=600)
        check("CLI %s : ecriture impossible, refus propre"
              % fichier,
              p.returncode == code
              and "Traceback" not in p.stderr
              and "Traceback" not in p.stdout
              and not os.path.exists(cible))


def main():
    test_matrice()
    test_couverture()
    test_kappa_grappes()
    test_ajustement()
    test_mains_panne()
    test_cli_ecriture()
    n_ok = sum(1 for _n, ok in RESULTS if ok)
    print("\n%d/%d vérifications OK" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
