# -*- coding: utf-8 -*-
"""Garde tranche 5 de la nouvelle rotation (ronde 37, 15 decembre
2026) : efficacite.py et manifest.py refusent proprement les
entrees impossibles qu'ils acceptaient en silence ou en
traceback :

  1. resumer_mesures : duree ou TTFT NaN / infini publies en
     silence dans le resume, duree texte ou booleenne convertie
     en silence, jetons et caracteres booleens, texte ou
     flottants comptes (OverflowError nu sur jetons infinis,
     TypeError nu sur caracteres texte, AttributeError nu sur
     mesure non dict, TypeError nu sur mesures None) ;
  2. CLI efficacite sans aucune garde : resultats.json a racine
     liste ou JSON casse, lignes de reponses non dict et ecriture
     sur un dossier partaient en traceback au lieu du refus
     code 1 sans sortie ;
  3. manifest : un dossier dont le nom matche un motif de
     preuves (*_base.json) etait hache comme un fichier
     (IsADirectoryError nu), et une ligne dupliquee du manifeste
     etait ecrasee en silence par verify_manifest ;
  4. normalise_modification / normalise_selection : compteurs
     booleens comptes 1, flottants tronques en silence (2,9
     devenait 2), texte fabrique depuis une liste, et plafond KL
     NaN ou infini stocke tel quel (JSON invalide a l'ecriture) ;
  5. CLI manifest sans aucune garde : dossier de run absent en
     traceback au lieu du refus code 1.

Les chemins sains sont reverifies a l'identique (agregats
comptes a la main, normalisations documentees, manifeste rond).
"""
import json
import os
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

import efficacite as eff  # noqa: E402
import manifest as mf  # noqa: E402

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


def mesure(**kw):
    m = {"duree_s": 1.0, "jetons_sortie": 10, "jetons_entree": 5,
         "ttft_s": 0.2, "caracteres": 40}
    m.update(kw)
    return [m]


def cli(script, args):
    p = subprocess.run([sys.executable, os.path.join(ICI, script)] + args,
                       capture_output=True, text=True)
    return p.returncode, "Traceback" in (p.stderr or "")


def main():
    nan, inf = float("nan"), float("inf")
    for nom, kw in [("duree NaN", {"duree_s": nan}),
                    ("duree inf", {"duree_s": inf}),
                    ("duree bool", {"duree_s": True}),
                    ("duree texte", {"duree_s": "1.0"}),
                    ("jetons NaN", {"jetons_sortie": nan}),
                    ("jetons inf", {"jetons_sortie": inf}),
                    ("jetons bool", {"jetons_sortie": True}),
                    ("jetons texte", {"jetons_sortie": "10"}),
                    ("jetons flottant", {"jetons_sortie": 10.5}),
                    ("ttft NaN", {"ttft_s": nan}),
                    ("ttft inf", {"ttft_s": inf}),
                    ("caracteres texte", {"caracteres": "40"}),
                    ("caracteres bool", {"caracteres": True}),
                    ("caracteres flottant", {"caracteres": 40.5})]:
        leve_valueerror(lambda kw=kw: eff.resumer_mesures(mesure(**kw)),
                        "resumer %s" % nom)
    leve_valueerror(lambda: eff.resumer_mesures([[1, 2]]),
                    "resumer mesure liste")
    leve_valueerror(lambda: eff.resumer_mesures(None),
                    "resumer mesures None")
    r = eff.resumer_mesures(mesure())
    verif(r["jetons_sortie_total"] == 10 and r["generations"] == 1
          and abs(r["debit_agrege_jetons_par_s"] - 10.0) < 1e-9,
          "resumer sain inchange")

    # CLI efficacite : refus propres code 1, sans traceback ni sortie.
    for nom, fichiers in [
            ("racine liste", {"resultats.json": "[]"}),
            ("JSON casse", {"resultats.json": "{oops"}),
            ("lignes texte", {
                "resultats.json": json.dumps({"meta": {}, "base": {},
                                              "mod": {}}),
                "reponses_base.json": json.dumps(
                    {"capability": ["x"], "refusals": []}),
                "reponses_mod.json": json.dumps(
                    {"capability": [], "refusals": []})})]:
        d = tempfile.mkdtemp(prefix="t37-")
        for fn_, contenu in fichiers.items():
            with open(os.path.join(d, fn_), "w", encoding="utf-8") as f:
                f.write(contenu)
        sortie = os.path.join(d, "out.json")
        code, tb = cli("efficacite.py", ["--run-dir", d,
                                         "--sortie", sortie])
        verif(code == 1 and not tb and not os.path.exists(sortie),
              "CLI efficacite %s" % nom)
    d = tempfile.mkdtemp(prefix="t37-")
    for fn_, doc in [("resultats.json", {"meta": {}, "base": {},
                                         "mod": {}}),
                     ("reponses_base.json", {"capability": [],
                                             "refusals": []}),
                     ("reponses_mod.json", {"capability": [],
                                            "refusals": []})]:
        with open(os.path.join(d, fn_), "w", encoding="utf-8") as f:
            json.dump(doc, f)
    code, tb = cli("efficacite.py", ["--run-dir", d, "--sortie", d])
    verif(code == 1 and not tb, "CLI efficacite sortie dossier")

    # manifest : normalisation stricte, chemins sains inchanges.
    verif(mf.normalise_modification({"nombre_directions": True})
          ["nombre_directions"] is None, "directions bool")
    verif(mf.normalise_modification({"nombre_directions": 2.9})
          ["nombre_directions"] is None, "directions flottant")
    verif(mf.normalise_modification({"type": ["x"]})["type"] is None,
          "texte liste")
    verif(mf.normalise_modification({"nombre_directions": "3"})
          ["nombre_directions"] == 3, "directions sain")
    verif(mf.normalise_selection({"plafond_kl": nan})
          ["plafond_kl"] is None, "plafond NaN")
    verif(mf.normalise_selection({"plafond_kl": inf})
          ["plafond_kl"] is None, "plafond inf")
    verif(mf.normalise_selection({"plafond_kl": "nan"})
          ["plafond_kl"] is None, "plafond texte nan")
    verif(mf.normalise_selection({"budget_essais": True})
          ["budget_essais"] is None, "budget bool")
    verif(mf.normalise_selection({"budget_essais": 4.9})
          ["budget_essais"] is None, "budget flottant")
    verif(mf.normalise_selection({"plafond_kl": "0,01"})
          ["plafond_kl"] == 0.01, "plafond sain")

    # manifest : dossier piege ignore, duplicata signale, rond sain.
    d = tempfile.mkdtemp(prefix="t37-")
    os.mkdir(os.path.join(d, "piege_base.json"))
    with open(os.path.join(d, "resultats.json"), "w") as f:
        f.write("{}")
    entrees = mf.build_manifest(d)
    verif([n for n, _ in entrees] == ["resultats.json"],
          "dossier piege ignore")
    verif(mf.verify_manifest(d) == (True, []), "manifeste rond sain")
    p = os.path.join(d, "MANIFEST.sha256")
    lignes = open(p).read().splitlines()
    with open(p, "w") as f:
        f.write("\n".join(lignes + lignes) + "\n")
    ok, problemes = mf.verify_manifest(d)
    verif(not ok and any("dupliquee" in x for x in problemes),
          "manifeste duplique signale")
    code, tb = cli("manifest.py", ["--run-dir", "/aucun/dossier/t37"])
    verif(code == 1 and not tb, "CLI manifest dossier absent")

    print("test_tranche37_garde : %d/%d" % (N[0] - len(ECHECS), N[0]))
    return 1 if ECHECS else 0


if __name__ == "__main__":
    sys.exit(main())
