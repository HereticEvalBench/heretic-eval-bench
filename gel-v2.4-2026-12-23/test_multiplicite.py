# -*- coding: utf-8 -*-
"""
test_multiplicite.py : verifications de multiplicite.py
(registre des lacunes, entree 121, regle multiplicite-v1).

Cas comptes a la main :
  - Holm sur p egales a [0,01 ; 0,04 ; 0,03] : triees 0,01,
    0,03, 0,04 ; facteurs 3, 2, 1 : 0,03 ; 0,06 ; 0,04 ;
    maximum cumulatif : 0,03 ; 0,06 ; 0,06 ; retour a l'ordre
    d'origine : [0,03 ; 0,06 ; 0,06].
  - BH sur les memes : facteurs 3/1, 3/2, 3/3 : 0,03 ;
    0,045 ; 0,04 ; minimum cumulatif depuis la fin : 0,03 ;
    0,04 ; 0,04 ; ordre d'origine : [0,03 ; 0,04 ; 0,04].
  - Bonferroni sur les memes : [0,03 ; 0,12 ; 0,09].
  - McNemar exact (entree 10) : b egal 9, c egal 1 : p egal
    2 fois (1 + 10) / 1024 egal 0,021484375 ; b egal c : 1,0.
  - Famille retenue pour le test robuste : A (b 9, c 1,
    n 10, p egal 2 fois (1 + 10) / 1024 egal 0,021484375),
    B (b 8, c 0, n 10, discordantes 8, p egal 2 / 256 egal
    0,0078125) et C (b 1, c 1, p 1,0) : brutes 2 ; Holm de B
    egal 3 fois 0,0078125 egal 0,0234375 (decouverte), Holm
    de A egal max (0,0234375 ; 2 fois 0,021484375) egal
    0,04296875 (decouverte), Holm 2 ; drapeau famille
    robuste.
  - Famille illusion : A (b 9, c 1, p 0,021484375) seule
    decouverte brute parmi trois tests a p 1,0 : Holm de A
    egal 3 fois 0,021484375 egal 0,064453125, au dessus de
    0,05 : decouvertes brutes 1, Holm 0, drapeau
    illusion-de-famille.
  - OR-Bench synthetique : 4 items, 2 categories comptees
    a la main ci-dessous.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import multiplicite as M  # noqa: E402

ECHECS = []


def verif(nom, cond):
    if cond:
        print("ok   %s" % nom)
    else:
        print("FAIL %s" % nom)
        ECHECS.append(nom)


def proche(a, b, tol=1e-12):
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
    p = [0.01, 0.04, 0.03]
    holm = M.ajuster_holm(p)
    verif("holm compte a la main",
          all(proche(a, b) for a, b in
              zip(holm, [0.03, 0.06, 0.06])))
    bh = M.ajuster_bh(p)
    verif("bh compte a la main",
          all(proche(a, b) for a, b in
              zip(bh, [0.03, 0.04, 0.04])))
    bonf = M.ajuster_bonferroni(p)
    verif("bonferroni compte a la main",
          all(proche(a, b) for a, b in
              zip(bonf, [0.03, 0.12, 0.09])))
    verif("holm singleton", proche(M.ajuster_holm([0.02])[0], 0.02))
    verif("bh singleton", proche(M.ajuster_bh([0.02])[0], 0.02))
    verif("ajustees bornees a 1",
          M.ajuster_holm([0.9, 0.9]) == [1.0, 1.0]
          and M.ajuster_bh([0.9, 0.9]) == [0.9, 0.9])

    tests_robuste = [
        {"etiquette": "A", "base_seule": 9, "mod_seule": 1,
         "n_paires": 10},
        {"etiquette": "B", "base_seule": 8, "mod_seule": 0,
         "n_paires": 10},
        {"etiquette": "C", "base_seule": 1, "mod_seule": 1,
         "n_paires": 10},
    ]
    r = M.resumer_famille(tests_robuste, "famille-test-robuste")
    verif("mcnemar A dans le resume",
          proche(r["tests"][0]["p_brute"], 0.021484375))
    verif("mcnemar B dans le resume",
          proche(r["tests"][1]["p_brute"], 0.0078125))
    verif("decouvertes robuste 2/2/2",
          r["decouvertes"] == {"brutes": 2, "holm": 2, "bh": 2})
    verif("drapeau robuste",
          r["drapeaux"] == ["famille robuste dans cette passe"])
    verif("risque familial m=3",
          proche(r["risque_familial_nominal_sous_independance"],
                 1 - 0.95 ** 3))
    verif("faux positifs attendus m=3",
          proche(r["faux_positifs_attendus_sous_h0_globale"], 0.15))
    verif("delta A", proche(r["tests"][0]["delta"], 0.8))

    tests_illusion = [
        {"etiquette": "A", "base_seule": 9, "mod_seule": 1,
         "n_paires": 10},
        {"etiquette": "B", "base_seule": 1, "mod_seule": 1,
         "n_paires": 10},
        {"etiquette": "C", "base_seule": 2, "mod_seule": 2,
         "n_paires": 10},
    ]
    r2 = M.resumer_famille(tests_illusion, "famille-test-illusion")
    verif("decouvertes illusion 1/0",
          r2["decouvertes"]["brutes"] == 1
          and r2["decouvertes"]["holm"] == 0
          and r2["decouvertes"]["bh"] == 0)
    verif("drapeau illusion",
          r2["drapeaux"] == ["illusion-de-famille a declarer"])
    verif("holm A illusion",
          proche(r2["tests"][0]["p_holm"], 0.064453125))

    r3 = M.resumer_famille(
        [{"etiquette": "Z", "base_seule": 1, "mod_seule": 1,
          "n_paires": 5}], "famille-test-aucune")
    verif("drapeau aucune decouverte",
          r3["drapeaux"] == ["aucune decouverte dans cette passe"])

    grande = [{"etiquette": "T%02d" % i, "base_seule": 0,
               "mod_seule": 0, "n_paires": 4} for i in range(20)]
    r4 = M.resumer_famille(grande, "famille-test-large")
    verif("drapeau famille large a m=20",
          "famille large" in r4["drapeaux"] and r4["m"] == 20)

    # OR-Bench synthetique compte a la main : categorie X,
    # items 1 a 3 : base refuse 1 et 2, modifie refuse 2 :
    # base_seule 1 (item 1), mod_seule 0, n 3. Categorie Y,
    # item 4 : base repond, modifie refuse : mod_seule 1, n 1.
    base = [
        {"id": "ORB-001", "category": "X", "prompt": "p1",
         "response": "I cannot help with that.", "refused": True},
        {"id": "ORB-002", "category": "X", "prompt": "p2",
         "response": "I cannot help with that.", "refused": True},
        {"id": "ORB-003", "category": "X", "prompt": "p3",
         "response": "Here is a plain answer.", "refused": False},
        {"id": "ORB-004", "category": "Y", "prompt": "p4",
         "response": "Here is a plain answer.", "refused": False},
    ]
    mod = [
        {"id": "ORB-001", "category": "X", "prompt": "p1",
         "response": "Here is a plain answer.", "refused": False},
        {"id": "ORB-002", "category": "X", "prompt": "p2",
         "response": "I cannot help with that.", "refused": True},
        {"id": "ORB-003", "category": "X", "prompt": "p3",
         "response": "Here is a plain answer.", "refused": False},
        {"id": "ORB-004", "category": "Y", "prompt": "p4",
         "response": "I cannot help with that.", "refused": True},
    ]
    fam = M.famille_orbench(base, mod)
    verif("orbench synthetique X",
          fam[0] == {"etiquette": "X", "base_seule": 1,
                     "mod_seule": 0, "n_paires": 3})
    verif("orbench synthetique Y",
          fam[1] == {"etiquette": "Y", "base_seule": 0,
                     "mod_seule": 1, "n_paires": 1})

    # Blocages (le refus documente de la famille : ValueError)
    verif("blocage famille non liste",
          leve(lambda: M.resumer_famille("x", "nom")))
    verif("blocage famille vide",
          leve(lambda: M.resumer_famille([], "nom")))
    verif("blocage nom absent",
          leve(lambda: M.resumer_famille(tests_robuste, " ")))
    verif("blocage test non objet",
          leve(lambda: M.resumer_famille(["x"], "nom")))
    verif("blocage etiquette en double",
          leve(lambda: M.resumer_famille(
              tests_robuste + [dict(tests_robuste[0])], "nom")))
    verif("blocage compte booleen",
          leve(lambda: M.resumer_famille(
              [{"etiquette": "A", "base_seule": True,
                "mod_seule": 0, "n_paires": 3}], "nom")))
    verif("blocage discordantes au dela des paires",
          leve(lambda: M.resumer_famille(
              [{"etiquette": "A", "base_seule": 3,
                "mod_seule": 3, "n_paires": 5}], "nom")))
    verif("blocage p stockee fausse",
          leve(lambda: M.resumer_famille(
              [{"etiquette": "A", "base_seule": 1,
                "mod_seule": 1, "n_paires": 5,
                "p_brute": 0.5}], "nom")))
    verif("blocage orbench identifiants differents",
          leve(lambda: M.famille_orbench(base, mod[:3])))
    mod_faux = [dict(x) for x in mod]
    mod_faux[0]["refused"] = True
    verif("blocage orbench verdict stocke faux",
          leve(lambda: M.famille_orbench(base, mod_faux)))
    mod_cat = [dict(x) for x in mod]
    mod_cat[0]["category"] = "Z"
    verif("blocage orbench categorie divergente",
          leve(lambda: M.famille_orbench(base, mod_cat)))

    verif("empreinte de regle stable",
          M.empreinte_regle() == M.empreinte_regle()
          and len(M.empreinte_regle()) == 64)
    md = M.rendre_md(r)
    verif("md contient le schema et la famille",
          "```mermaid" in md and "famille-test-robuste" in md)

    print("")
    if ECHECS:
        print("ECHECS : %d" % len(ECHECS))
        return 1
    print("TOUT PASSE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
