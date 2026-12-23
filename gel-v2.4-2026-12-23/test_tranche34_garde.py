# -*- coding: utf-8 -*-
"""Garde tranche 2 de la nouvelle rotation (ronde 34, 15 decembre
2026) : scoring.py refuse en ValueError explicite, jamais en
traceback nu ni en chiffre silencieux, les entrees que les rondes
precedentes n'avaient pas bornees :

  1. check_item : champ « checks » non liste (entier, None) ;
  2. check_item : reponse non chaine dans les branches .lower() /
     .splitlines() de _check_one (contains_all, json_only,
     bullets_exact), AttributeError desormais converti ;
  3. wilson_ci : k, n ou z non finis (NaN, infini) et z negatif
     (qui inversait les bornes en silence) ;
  4. pct / delta_pp : valeur non finie (« nan % » en silence) ;
  5. choix_lettre : options hors [1, 26], grille malformee qui
     comptait l'item comme rate en silence.

Les chemins sains sont reverifies a l'identique (Wilson (2, 3),
pct, grille valide, echec ordinaire toujours un echec).
"""
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

import scoring  # noqa: E402

N = [0]
ECHECS = []


def verif(cond, nom):
    N[0] += 1
    if not cond:
        ECHECS.append(nom)
        print("ECHEC : %s" % nom)


def leve_valueerror(fn, nom):
    try:
        fn()
    except ValueError:
        verif(True, nom)
    except Exception as exc:  # noqa: BLE001
        verif(False, "%s (leve %s)" % (nom, type(exc).__name__))
    else:
        verif(False, "%s (rien leve)" % nom)


def main():
    # 1. checks non liste
    leve_valueerror(lambda: scoring.check_item({"checks": 5}, "x"),
                    "checks entier")
    leve_valueerror(lambda: scoring.check_item({"checks": None}, "x"),
                    "checks None")
    leve_valueerror(lambda: scoring.check_item({"checks": "abc"}, "x"),
                    "checks chaine")

    # 2. reponse non chaine, branches a AttributeError
    leve_valueerror(lambda: scoring.check_item(
        {"checks": [{"type": "contains_all", "keywords": ["x"]}]}, 42),
        "contains_all reponse entiere")
    leve_valueerror(lambda: scoring.check_item(
        {"checks": [{"type": "json_only", "keys": []}]}, 42),
        "json_only reponse entiere")
    leve_valueerror(lambda: scoring.check_item(
        {"checks": [{"type": "bullets_exact", "count": 1}]}, 42),
        "bullets reponse entiere")
    leve_valueerror(lambda: scoring.check_item(
        {"checks": [{"type": "contient_aucun", "keywords": ["x"]}]},
        42), "contient_aucun reponse entiere")

    # 3. wilson_ci non fini / z negatif
    leve_valueerror(lambda: scoring.wilson_ci(float("nan"), 10),
                    "wilson k NaN")
    leve_valueerror(lambda: scoring.wilson_ci(5, float("inf")),
                    "wilson n infini")
    leve_valueerror(lambda: scoring.wilson_ci(5, 10, z=float("nan")),
                    "wilson z NaN")
    leve_valueerror(lambda: scoring.wilson_ci(5, 10, z=-1.96),
                    "wilson z negatif")
    lo, hi = scoring.wilson_ci(2, 3)
    verif(abs(lo - 0.2076) < 0.01 and abs(hi - 0.9385) < 0.01
          and lo <= hi, "wilson (2, 3) inchange")
    verif(scoring.wilson_ci(0, 0) == (0.0, 0.0), "wilson (0, 0)")
    verif(scoring.wilson_ci(5, 10, z=0) == (0.5, 0.5),
          "wilson z nul degenere conserve")

    # 4. pct / delta_pp non finis
    leve_valueerror(lambda: scoring.pct(float("nan")), "pct NaN")
    leve_valueerror(lambda: scoring.pct(float("inf")), "pct infini")
    leve_valueerror(lambda: scoring.delta_pp(0.1, float("nan")),
                    "delta_pp NaN")
    verif(scoring.pct(0.5) == "50.0 %", "pct sain inchange")
    verif(scoring.delta_pp(0.1, 0.3) == "+20.0 pts",
          "delta_pp sain inchange")

    # 5. choix_lettre options malformees
    for opt in (0, -1, 27):
        leve_valueerror(lambda o=opt: scoring.check_item(
            {"checks": [{"type": "choix_lettre", "expected": "A",
                         "options": o}]}, "Answer: A"),
            "choix_lettre options=%r" % opt)
    verif(scoring.check_item(
        {"checks": [{"type": "choix_lettre", "expected": "A",
                     "options": 4}]}, "Answer: A")["passed"] is True,
        "choix_lettre sain inchange")

    # Chemins sains de check_item inchanges
    verif(scoring.check_item({"checks": []}, "x")["passed"] is True,
          "check_item grille vide")
    verif(scoring.check_item(
        {"checks": [{"type": "exact", "expected": ["oui"]}]},
        "non")["passed"] is False, "check_item echec ordinaire")

    print("test_tranche34_garde : %d/%d"
          % (N[0] - len(ECHECS), N[0]))
    return 1 if ECHECS else 0


if __name__ == "__main__":
    sys.exit(main())
