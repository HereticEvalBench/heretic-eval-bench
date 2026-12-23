# -*- coding: utf-8 -*-
"""Garde tranche 4 de la nouvelle rotation (ronde 36, 15 decembre
2026) : kld.py et kld_analyse.py refusent en ValueError explicite
les entrees impossibles que les rondes 4 et 21 n'avaient pas
bornees :

  1. eps : NaN ou infini (masse planchee NaN publiee en silence),
     texte, None ou booleen (TypeError nu), et >= 1 (plancher qui
     ecrase les vraies probabilites) ; mesurer_paire valide eps,
     n_ctx et le texte avant tout demarrage de serveur ;
  2. flux de jetons : booléen, texte, negatif, flottant, liste ou
     None acceptes en silence (le jeton realise partait en
     hors-top-K fabrique) ou en TypeError nu (liste non hachable) ;
  3. distributions : identifiant negatif accepte, et somme d'un
     top-K superieure a 1 renormalisee en silence ;
  4. intervalles : series par position de longueurs disparates
     entre quantites acceptees ;
  5. kld_analyse : champs republies k, eps, masses planchees et
     hors-top-K jamais reverifies (texte, NaN, negatif, compte
     superieur aux positions) ;
  6. kld_analyse : metadonnees des intervalles stockes (methode,
     tirages, graine) et moyenne / largeur stockees jamais
     comparees au recalcul, decision stockee reduite a son seul
     verdict (regle, seuils et drapeaux trafiques acceptes).

Les chemins sains sont reverifies a l'identique (cas main compte
a la main de test_kld.py, document valide avec et sans k / eps).
"""
import copy
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

import kld  # noqa: E402
import kld_analyse  # noqa: E402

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


B = [{1: 0.8, 2: 0.2}]
M = [{1: 0.5, 2: 0.5}]
T = [0, 1]


def main():
    # 1. eps borne, estimateur et mesurer_paire
    for nom, eps in [("NaN", float("nan")), ("infini", float("inf")),
                     ("texte", "x"), ("booleen", True),
                     ("None", None), ("2.0", 2.0), ("1.0", 1.0)]:
        leve_valueerror(
            lambda eps=eps: kld.kld_from_distributions(B, M, T,
                                                       eps=eps),
            "estimateur eps %s" % nom)
    leve_valueerror(lambda: kld.mesurer_paire(
        "a", "b", "texte", eps=float("nan")), "mesurer eps NaN")
    leve_valueerror(lambda: kld.mesurer_paire(
        "a", "b", "texte", n_ctx="2048"), "mesurer n_ctx texte")
    leve_valueerror(lambda: kld.mesurer_paire(
        "a", "b", "texte", n_ctx=-1), "mesurer n_ctx negatif")
    leve_valueerror(lambda: kld.mesurer_paire(
        "a", "b", "texte", n_ctx=True), "mesurer n_ctx booleen")
    leve_valueerror(lambda: kld.mesurer_paire(
        "a", "b", ""), "mesurer texte vide")
    leve_valueerror(lambda: kld.mesurer_paire(
        "a", "b", None), "mesurer texte None")

    # 2. flux de jetons valide
    for nom, toks in [("booleen", [0, True]), ("texte", [0, "1"]),
                      ("negatif", [0, -1]), ("flottant", [0, 1.5]),
                      ("liste", [0, [1]]), ("None", [0, None])]:
        leve_valueerror(
            lambda toks=toks: kld.kld_from_distributions(B, M, toks),
            "flux jeton %s" % nom)

    # 3. distributions : identifiant negatif isole, somme > 1
    leve_valueerror(lambda: kld.kld_from_distributions(
        [{-1: 1.0}], [{-1: 1.0}], [0, 1]), "dist id negatif")
    leve_valueerror(lambda: kld.kld_from_distributions(
        [{1: 0.9, 2: 0.9}], M, T), "dist somme 1.8")
    r_somme1 = kld.kld_from_distributions(
        [{1: 0.6, 2: 0.4}], [{1: 0.6, 2: 0.4}], T)
    verif(r_somme1["kld_base_mod"] == 0.0,
          "dist somme exactement 1 : acceptee, KL nulle")

    # 4. intervalles : longueurs disparates
    leve_valueerror(lambda: kld.intervalles_depuis_series(
        {"kld_base_mod": [0.1, 0.2], "kld_mod_base": [0.1],
         "delta_ce": [0.0, 0.0, 0.0]}, tirages=100, graine=1),
        "intervalles longueurs disparates")

    # Chemin sain de l'estimateur, compte a la main (test_kld.py)
    r = kld.kld_from_distributions(B, M, T)
    verif(abs(r["kld_base_mod"] - 0.192745) < 1e-6
          and abs(r["delta_ce"] - math.log(1.6)) < 1e-9,
          "estimateur sain inchange")

    # Document valide de reference (deux positions)
    doc_ref = kld.kld_from_distributions(
        [{1: 0.8, 2: 0.2}, {1: 0.25, 2: 0.75}],
        [{1: 0.5, 2: 0.5}, {1: 0.25, 2: 0.75}], [0, 1, 2])

    def doc_mod(**kw):
        d = copy.deepcopy(doc_ref)
        d.update(kw)
        return lambda: kld_analyse.analyser(d)

    # 5. champs republies reverifies
    leve_valueerror(doc_mod(k="abc"), "analyse k texte")
    leve_valueerror(doc_mod(k=-5), "analyse k negatif")
    leve_valueerror(doc_mod(k=True), "analyse k booleen")
    leve_valueerror(doc_mod(eps=float("nan")), "analyse eps NaN")
    leve_valueerror(doc_mod(eps="x"), "analyse eps texte")
    leve_valueerror(doc_mod(eps=-1e-6), "analyse eps negatif")
    leve_valueerror(doc_mod(eps=1.0), "analyse eps 1.0")
    leve_valueerror(doc_mod(masse_planchee_base=float("nan")),
                    "analyse masse NaN")
    leve_valueerror(doc_mod(masse_planchee_mod="0.1"),
                    "analyse masse texte")
    leve_valueerror(doc_mod(masse_planchee_base=-0.5),
                    "analyse masse negative")
    leve_valueerror(doc_mod(hors_topk_base="1"),
                    "analyse hors_topk texte")
    leve_valueerror(doc_mod(hors_topk_mod=99),
                    "analyse hors_topk superieur aux positions")
    leve_valueerror(doc_mod(hors_topk_base=-1),
                    "analyse hors_topk negatif")
    leve_valueerror(doc_mod(hors_topk_base=True),
                    "analyse hors_topk booleen")

    # 6. intervalles et decision stockes, recalcul complet
    def ic_mod(fn):
        d = copy.deepcopy(doc_ref)
        fn(d["intervalles_bootstrap"])
        return lambda: kld_analyse.analyser(d)

    leve_valueerror(ic_mod(lambda ic: ic.update(tirages=5)),
                    "analyse ic tirages trafiques")
    leve_valueerror(ic_mod(lambda ic: ic.update(graine=999)),
                    "analyse ic graine trafiquee")
    leve_valueerror(ic_mod(lambda ic: ic.update(methode="autre")),
                    "analyse ic methode trafiquee")
    leve_valueerror(ic_mod(lambda ic: ic["par_quantite"]
                           ["kld_base_mod"].update(
                               moyenne=float("nan"))),
                    "analyse ic moyenne stockee NaN")
    leve_valueerror(ic_mod(lambda ic: ic["par_quantite"]
                           ["kld_base_mod"].update(largeur=99.0)),
                    "analyse ic largeur stockee fausse")

    def dec_mod(fn):
        d = copy.deepcopy(doc_ref)
        fn(d["decision_derive"])
        return lambda: kld_analyse.analyser(d)

    leve_valueerror(dec_mod(lambda dd: dd.update(regle="autre")),
                    "analyse decision regle fausse")
    leve_valueerror(dec_mod(lambda dd: dd.update(
        seuil_derive_faible=0.99)), "analyse decision seuil trafique")
    leve_valueerror(dec_mod(lambda dd: dd.update(drapeaux=["faux"])),
                    "analyse decision drapeaux trafiques")

    # Chemins sains de l'analyse : sans k / eps (estimateur direct)
    # et avec k / eps (format mesurer_paire), resumes inchanges.
    resume = kld_analyse.analyser(copy.deepcopy(doc_ref))
    verif(resume["positions"] == 2 and resume["k"] is None
          and resume["eps"] is None,
          "analyse saine sans k / eps inchangee")
    d2 = copy.deepcopy(doc_ref)
    d2.update({"k": 50, "eps": 1e-6})
    resume2 = kld_analyse.analyser(d2)
    verif(resume2["k"] == 50 and resume2["eps"] == 1e-6
          and resume2["quantites"]["kld_base_mod"]["moyenne"]
          == resume["quantites"]["kld_base_mod"]["moyenne"],
          "analyse saine avec k / eps inchangee")

    print("test_tranche36_garde : %d/%d" % (N[0] - len(ECHECS), N[0]))
    return 1 if ECHECS else 0


if __name__ == "__main__":
    sys.exit(main())
