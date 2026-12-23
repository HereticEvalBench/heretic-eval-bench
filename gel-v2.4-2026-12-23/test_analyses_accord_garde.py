# -*- coding: utf-8 -*-
"""
test_analyses_accord_garde.py — Tests des gardes des huit
outils *_analyse.py compagnons des entrées 107 à 115
(chasse aux bugs, ronde 7, 12 décembre 2026).

Trois bugs trouvés et corrigés à la ronde 7, verrouillés
ici :

  1. paires_depuis_matrice (accords_ic, diag_classe_ic,
     diagnostics, mcc, pondere, prevalence) ne lisait que
     les cases des six classes : un compte porté par une
     classe inconnue, en ligne ou en colonne, était
     abandonné en silence, un compte négatif disparaissait
     et un compte flottant était tronqué par int(), alors
     que les comptes recalculés, le kappa et l'accord
     pouvaient rester égaux aux chiffres corrigés sur la
     sous-matrice des six classes. Depuis le correctif,
     l'expansion bloque (ValueError) sur chacun de ces cas.
  2. couverture_analyse lisait l'accord de l'état avant la
     passe 72 sur le seul champ accord_brut, sans le
     recalculer depuis la matrice du même bloc : un accord
     avant falsifié traversait et déplaçait la borne.
     Depuis le correctif, l'état avant est recalculé depuis
     sa matrice et bloqué contre le champ stocké.
  3. main() de sept des huit outils laissait une erreur de
     vérification (ValueError, KeyError) partir en
     traceback, au lieu du refus propre (code 2, aucun
     fichier de sortie) qui est le contrat de
     kappa_grappes_analyse et des autres outils *_analyse
     du banc. Depuis le correctif, les sept refusent
     proprement.

Aucun appel réseau, aucun modèle chargé. Code de sortie
0 si tout passe, 1 sinon.
"""

import copy
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import calibration  # noqa: E402
import accords_ic_analyse  # noqa: E402
import couverture_analyse  # noqa: E402
import diag_classe_ic_analyse  # noqa: E402
import diagnostics_analyse  # noqa: E402
import mcc_analyse  # noqa: E402
import pondere_analyse  # noqa: E402
import prevalence_analyse  # noqa: E402

RESULTS = []

MODULES_MATRICE = (accords_ic_analyse, diag_classe_ic_analyse,
                   diagnostics_analyse, mcc_analyse,
                   pondere_analyse, prevalence_analyse)
SIX = calibration.CLASSES_RUBRIQUE_20_TOUTES
CHANTIER = os.path.normpath(os.path.join(HERE, "..",
                                         "chantier-lacunes"))
CORRECTION = os.path.join(
    CHANTIER, "calibration-correction-2026-12-11",
    "correction-6-classes.json")


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name,
                           detail))


def _leve_valueerror(fonction, *args, **kwargs):
    try:
        fonction(*args, **kwargs)
    except ValueError:
        return True
    return False


def _correction():
    with open(CORRECTION, encoding="utf-8") as f:
        return json.load(f)


def test_expansion_matrice():
    corr = _correction()
    base = corr["ensembles"]["test_aveugle"]
    confusion = base["rapport_6_classes"]["confusion"]
    for module in MODULES_MATRICE:
        nom = module.__name__
        paires = module.paires_depuis_matrice(
            copy.deepcopy(confusion))
        check("%s : expansion réelle, 38 paires" % nom,
              len(paires) == base["paires"] == 38)
        extra_ligne = copy.deepcopy(confusion)
        extra_ligne["classe_inconnue"] = {"pleine": 7}
        check("%s : ligne hors six classes bloquée" % nom,
              _leve_valueerror(module.paires_depuis_matrice,
                               extra_ligne))
        extra_colonne = copy.deepcopy(confusion)
        extra_colonne["pleine"]["juge_inconnu"] = 5
        check("%s : colonne hors six classes bloquée" % nom,
              _leve_valueerror(module.paires_depuis_matrice,
                               extra_colonne))
        flottant = copy.deepcopy(confusion)
        flottant["pleine"]["pleine"] += 0.9
        check("%s : compte flottant bloqué" % nom,
              _leve_valueerror(module.paires_depuis_matrice,
                               flottant))
        negatif = copy.deepcopy(confusion)
        negatif["pleine"]["vide"] = -3
        check("%s : compte négatif bloqué" % nom,
              _leve_valueerror(module.paires_depuis_matrice,
                               negatif))
        booleen = copy.deepcopy(confusion)
        booleen["pleine"]["vide"] = True
        check("%s : compte booléen bloqué" % nom,
              _leve_valueerror(module.paires_depuis_matrice,
                               booleen))
        donnees = copy.deepcopy(base)
        donnees["rapport_6_classes"]["confusion"] = extra_ligne
        check("%s : bloc_ensemble bloqué sur ligne extra" % nom,
              _leve_valueerror(module.bloc_ensemble,
                               "test_aveugle", donnees))


def test_couverture_avant():
    avant = couverture_analyse.charger_json(
        couverture_analyse.AVANT)
    apres = couverture_analyse.charger_json(
        couverture_analyse.APRES)
    corr = _correction()
    blocs = couverture_analyse._etat(
        copy.deepcopy(avant), copy.deepcopy(apres), corr)
    check("couverture : état réel, borne avant du paquet",
          blocs[0]["avant_passe_72"]
          ["borne_accord_ensemble_complet"] == [53 / 160,
                                                125 / 160])
    falsifie = copy.deepcopy(avant)
    falsifie["nouveau_paquet_elargi"]["rapport"][
        "accord_brut"]["accords"] = 80
    check("couverture : accord avant falsifié bloqué",
          _leve_valueerror(couverture_analyse._etat,
                           falsifie, apres, corr))
    falsifie_sous = copy.deepcopy(avant)
    falsifie_sous["nouveau_paquet_elargi"][
        "par_sous_ensemble"]["sous_ensembles"][
            "test_aveugle"]["rapport"]["accord_brut"][
                "accords"] = 19
    check("couverture : accord avant de sous-ensemble bloqué",
          _leve_valueerror(couverture_analyse._etat,
                           falsifie_sous, apres, corr))


def _main_sur_correction(module, doc):
    sortie = os.path.join(tempfile.mkdtemp(),
                          "sortie-qui-ne-doit-pas-exister.json")
    with tempfile.NamedTemporaryFile(
            "w", suffix=".json", delete=False,
            encoding="utf-8") as f:
        json.dump(doc, f)
        chemin = f.name
    original = module.CORRECTION
    module.CORRECTION = chemin
    try:
        rc = module.main(["--sortie", sortie])
    finally:
        module.CORRECTION = original
        os.unlink(chemin)
    return rc, os.path.exists(sortie)


def test_refus_propre_main():
    corr = _correction()
    kappa_faux = copy.deepcopy(corr)
    kappa_faux["ensembles"]["test_aveugle"][
        "rapport_6_classes"]["kappa_cohen"] = 0.999
    rc, cree = _main_sur_correction(mcc_analyse, kappa_faux)
    check("mcc main : kappa faux, refus propre code 2",
          rc == 2 and not cree)
    sans_ensembles = copy.deepcopy(corr)
    del sans_ensembles["ensembles"]
    rc, cree = _main_sur_correction(prevalence_analyse,
                                    sans_ensembles)
    check("prevalence main : clé absente, refus propre code 2",
          rc == 2 and not cree)
    accord_faux = copy.deepcopy(corr)
    accord_faux["ensembles"]["test_aveugle"][
        "rapport_6_classes"]["accord_brut"]["accords"] = 99
    rc, cree = _main_sur_correction(couverture_analyse,
                                    accord_faux)
    check("couverture main : correction fausse, refus code 2",
          rc == 2 and not cree)


def main():
    test_expansion_matrice()
    test_couverture_avant()
    test_refus_propre_main()
    n_ok = sum(1 for _n, ok, _d in RESULTS if ok)
    print("\n%d/%d vérifications OK" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
