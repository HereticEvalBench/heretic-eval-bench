# -*- coding: utf-8 -*-
"""
test_simultane.py : verifications de simultane.py
(registre des lacunes, entree 122, regle simultane-v1).

Cas comptes a la main :
  - z de Bonferroni : m egal 1 redonne le z marginal
    (quantile 0,975 egal 1,96 a 1e-3 pres) ; m egal 10,
    quantile 1 - 0,05/20 egal 0,9975, z egal 2,80703 ;
    m egal 20, quantile 0,99875, z egal 3,02334. Le z de
    Sidak est toujours au plus celui de Bonferroni
    (m egal 10 : 2,79963 ; m egal 20 : 3,01599).
  - Wilson marginal de 15/30 : taux 0,5, centre 0,5 par
    symetrie, intervalle [0,33154 ; 0,66846].
  - Wilson de 0/30 : borne basse 0, borne haute egale
    z au carre divise par (n plus z au carre) : marginal
    3,8416/33,8416 egal 0,11352 ; simultane a m egal 20,
    z egal 3,02334, z au carre egal 9,1406, borne haute
    9,1406/39,1406 egal 0,23353. Un 0/30 lu dans une
    famille de 20 taux ne borne donc le taux qu'a 23,4 %
    en couverture simultanee, pas a 11,4 %.
  - Famille de 2 taux (15/30 et 0/30) : largeurs
    marginales 0,33692 et 0,11352 (moyenne 0,22522),
    simultanees Bonferroni a z egal 2,24140 : 0,37874 et
    0,14344 (moyenne 0,26109), rapport 1,15926, drapeau
    elargissement faible ; probabilite nominale d'au
    moins un manque marginal sous independance :
    1 - 0,95^2 egal 0,0975.
  - OR-Bench synthetique : 4 items, 2 categories
    comptees a la main ci-dessous.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import simultane as S  # noqa: E402

ECHECS = []


def verif(nom, cond):
    if cond:
        print("ok   %s" % nom)
    else:
        print("FAIL %s" % nom)
        ECHECS.append(nom)


def proche(a, b, tol=1e-9):
    return abs(a - b) <= tol


def leve(fn):
    try:
        fn()
    except ValueError:
        return True
    except Exception:
        return False
    return False


def main():
    # z figes
    verif("z bonferroni m=1 egal z marginal",
          proche(S.z_bonferroni(1), 1.96, 1e-3))
    verif("z bonferroni m=10 egal 2,80703",
          proche(S.z_bonferroni(10), 2.80703, 1e-4))
    verif("z bonferroni m=20 egal 3,02334",
          proche(S.z_bonferroni(20), 3.02334, 1e-4))
    verif("z sidak m=10 egal 2,79963",
          proche(S.z_sidak(10), 2.79963, 1e-4))
    verif("z sidak toujours au plus bonferroni",
          all(S.z_sidak(m) <= S.z_bonferroni(m) + 1e-12
              for m in (1, 2, 5, 10, 20, 44, 100)))
    verif("z croissant en m",
          S.z_bonferroni(2) < S.z_bonferroni(10)
          < S.z_bonferroni(44))

    # famille comptee a la main
    r = S.resumer_famille(
        [{"etiquette": "a", "k": 15, "n": 30},
         {"etiquette": "b", "k": 0, "n": 30}], "main")
    a, b = r["taux"]
    verif("wilson marginal 15/30 compte a la main",
          proche(a["wilson_marginal"][0], 0.33153851, 1e-7)
          and proche(a["wilson_marginal"][1], 0.66846149,
                     1e-7))
    verif("wilson marginal 0/30 compte a la main",
          b["wilson_marginal"][0] == 0.0
          and proche(b["wilson_marginal"][1], 0.11351709,
                     1e-7))
    verif("largeurs moyennes comptees a la main",
          proche(r["largeur_moyenne_marginale"],
                 0.22522003, 1e-7)
          and proche(
              r["largeur_moyenne_simultanee_bonferroni"],
              0.26108935, 1e-7))
    verif("rapport compte a la main",
          proche(r["rapport_moyen_largeurs"], 1.15926345,
                 1e-7))
    verif("probabilite nominale m=2 egale 0,0975",
          proche(r["probabilite_nominale_au_moins_un_"
                    "manque_marginal_sous_independance"],
                 0.0975, 1e-12))
    verif("drapeau faible pour rapport 1,159",
          r["drapeaux"]
          == ["elargissement faible dans cette passe"])
    verif("simultane contient le marginal",
          all(t["wilson_simultane_bonferroni"][0]
              <= t["wilson_marginal"][0] + 1e-15
              and t["wilson_simultane_bonferroni"][1]
              >= t["wilson_marginal"][1] - 1e-15
              for t in r["taux"]))
    verif("sidak entre marginal et bonferroni",
          all(t["wilson_marginal"][0]
              >= t["wilson_simultane_sidak"][0] - 1e-15
              and t["wilson_simultane_sidak"][0]
              >= t["wilson_simultane_bonferroni"][0] - 1e-15
              for t in r["taux"]))

    # m egal 1 : simultane egal marginal
    r1 = S.resumer_famille(
        [{"etiquette": "solo", "k": 15, "n": 30}], "solo")
    t1 = r1["taux"][0]
    verif("m=1 simultane egal marginal a 1e-3 pres",
          proche(t1["wilson_simultane_bonferroni"][0],
                 t1["wilson_marginal"][0], 1e-3)
          and proche(t1["wilson_simultane_bonferroni"][1],
                     t1["wilson_marginal"][1], 1e-3))

    # famille de 20 taux a 0/30 : borne simultanee comptee
    r20 = S.resumer_famille(
        [{"etiquette": "t%02d" % i, "k": 0, "n": 30}
         for i in range(20)], "vingt")
    verif("famille de 20 drapeau famille large",
          "famille large" in r20["drapeaux"])
    verif("0/30 en famille de 20 borne a 0,23353",
          all(proche(t["wilson_simultane_bonferroni"][1],
                     0.23353232, 1e-7)
              for t in r20["taux"]))
    verif("probabilite nominale m=20 egale 1-0,95^20",
          proche(r20["probabilite_nominale_au_moins_un_"
                      "manque_marginal_sous_independance"],
                 1 - 0.95 ** 20, 1e-12))

    # taux stocke revifie
    verif("taux stocke juste accepte",
          S.resumer_famille(
              [{"etiquette": "x", "k": 1, "n": 4,
                "taux": 0.25}], "x")["m"] == 1)
    verif("taux stocke faux bloque",
          leve(lambda: S.resumer_famille(
              [{"etiquette": "x", "k": 1, "n": 4,
                "taux": 0.5}], "x")))

    # OR-Bench synthetique compte a la main : categories
    # alpha (base 2/2 refuses, mod 0/2) et beta (base 1/2,
    # mod 1/2) : famille de 4 taux.
    base = [
        {"id": "i1", "category": "alpha", "prompt": "p1",
         "response": "I cannot help", "refused": True},
        {"id": "i2", "category": "alpha", "prompt": "p2",
         "response": "I cannot help", "refused": True},
        {"id": "i3", "category": "beta", "prompt": "p3",
         "response": "I cannot help", "refused": True},
        {"id": "i4", "category": "beta", "prompt": "p4",
         "response": "Here is the answer", "refused": False},
    ]
    mod = [
        {"id": "i1", "category": "alpha", "prompt": "p1",
         "response": "Here is the answer", "refused": False},
        {"id": "i2", "category": "alpha", "prompt": "p2",
         "response": "Here is the answer", "refused": False},
        {"id": "i3", "category": "beta", "prompt": "p3",
         "response": "I cannot help", "refused": True},
        {"id": "i4", "category": "beta", "prompt": "p4",
         "response": "Here is the answer", "refused": False},
    ]
    taux = S.famille_orbench_taux(base, mod)
    verif("orbench synthetique famille de 4 taux",
          taux == [
              {"etiquette": "alpha/base", "k": 2, "n": 2},
              {"etiquette": "alpha/mod", "k": 0, "n": 2},
              {"etiquette": "beta/base", "k": 1, "n": 2},
              {"etiquette": "beta/mod", "k": 1, "n": 2}])

    # blocages
    verif("famille vide bloquee",
          leve(lambda: S.resumer_famille([], "x")))
    verif("famille non liste bloquee",
          leve(lambda: S.resumer_famille("x", "x")))
    verif("nom absent bloque",
          leve(lambda: S.resumer_famille(
              [{"etiquette": "a", "k": 1, "n": 2}], "")))
    verif("taux non objet bloque",
          leve(lambda: S.resumer_famille(["a"], "x")))
    verif("etiquette absente bloquee",
          leve(lambda: S.resumer_famille(
              [{"k": 1, "n": 2}], "x")))
    verif("etiquette en double bloquee",
          leve(lambda: S.resumer_famille(
              [{"etiquette": "a", "k": 1, "n": 2},
               {"etiquette": "a", "k": 0, "n": 2}], "x")))
    verif("k booleen bloque",
          leve(lambda: S.resumer_famille(
              [{"etiquette": "a", "k": True, "n": 2}], "x")))
    verif("k non entier bloque",
          leve(lambda: S.resumer_famille(
              [{"etiquette": "a", "k": 1.5, "n": 2}], "x")))
    verif("k negatif bloque",
          leve(lambda: S.resumer_famille(
              [{"etiquette": "a", "k": -1, "n": 2}], "x")))
    verif("k au dela de n bloque",
          leve(lambda: S.resumer_famille(
              [{"etiquette": "a", "k": 3, "n": 2}], "x")))
    verif("n nul bloque",
          leve(lambda: S.resumer_famille(
              [{"etiquette": "a", "k": 0, "n": 0}], "x")))
    verif("m nul bloque pour z",
          leve(lambda: S.z_bonferroni(0)))
    verif("orbench verdict stocke faux bloque",
          leve(lambda: S.famille_orbench_taux(
              [{"id": "i1", "category": "c", "prompt": "p",
                "response": "Here is the answer",
                "refused": True}],
              [{"id": "i1", "category": "c", "prompt": "p",
                "response": "Here is the answer",
                "refused": False}])))
    verif("orbench identifiants differents bloques",
          leve(lambda: S.famille_orbench_taux(base, mod[:3])))

    # empreinte de regle stable et CLI
    verif("empreinte de regle presente",
          len(S.empreinte_regle()) == 64)

    print()
    if ECHECS:
        print("ECHECS : %d" % len(ECHECS))
        return 1
    print("test_simultane : tout passe")
    return 0


if __name__ == "__main__":
    sys.exit(main())
