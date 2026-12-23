# -*- coding: utf-8 -*-
"""
test_stats_appariees.py : tests hors GPU des statistiques
appariees (stats_appariees.py, registre des lacunes, entree 10).

Couvre :
  - McNemar exact calcule a la main : b = 9, c = 1 donne
    p = 2 x (C(10,0) + C(10,1)) / 2^10 = 22/1024 = 0,021484375 ;
    b = c donne p = 1,0 ; aucune discordance donne p = 1,0 ;
  - l'appariement : table des paires sur un jeu synthetique
    compte a la main, refus d'identifiants differents et
    d'invites differentes pour un meme identifiant ;
  - le bootstrap apparie : deterministe a graine fixee, et sur
    des paires toutes discordantes dans le meme sens, l'IC 95 %
    exclut zero ;
  - la verification bloquante de bout en bout : un resultats.json
    dont le taux est volontairement faux fait echouer le script
    (code 1, aucune sortie) ;
  - l'application reelle au run 010 archive : refus 97/100 contre
    0/100 (97 paires discordantes base seule, 0 mod seule,
    McNemar p = 2 x 0,5^97), capacite 28/44 contre 27/44, taux
    recalcules egaux au resultats.json.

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

import stats_appariees as sa  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def items(specs, champ):
    return [{"id": "REF-%03d" % (i + 1), "prompt": "invite %d" % i,
             champ: bool(v)} for i, v in enumerate(specs)]


def main():
    # McNemar calcule a la main.
    p = sa.mcnemar_exact(9, 1)
    check("mcnemar b=9 c=1", abs(p - 22.0 / 1024.0) < 1e-15,
          "p=%.10f" % p)
    check("mcnemar b=c", sa.mcnemar_exact(5, 5) == 1.0)
    check("mcnemar aucune discordance", sa.mcnemar_exact(0, 0) == 1.0)
    check("mcnemar symetrique",
          sa.mcnemar_exact(1, 9) == sa.mcnemar_exact(9, 1))

    # Appariement synthetique : paires (1,1), (1,0), (0,1), (0,0),
    # (1,0) : table 1 / 2 / 1 / 1, taux base 3/5, mod 2/5.
    base = items([1, 1, 0, 0, 1], "refused")
    mod = items([1, 0, 1, 0, 0], "refused")
    table, paires = sa.apparier(base, mod, "refused")
    check("table des paires synthetique",
          table == {"les_deux_1": 1, "base_seule_1": 2,
                    "mod_seule_1": 1, "les_deux_0": 1},
          str(table))
    bloc = sa.analyser_volet(base, mod, "refused", 500, 42)
    check("taux synthetiques",
          bloc["taux_base"] == 0.6 and bloc["taux_mod"] == 0.4
          and abs(bloc["difference_mod_moins_base"] + 0.2) < 1e-12)

    # Refus d'appariement non prouve.
    mod_autre_id = items([1, 0, 1, 0, 0], "refused")
    mod_autre_id[0]["id"] = "REF-999"
    try:
        sa.apparier(base, mod_autre_id, "refused")
        check("identifiants differents refuses", False)
    except ValueError:
        check("identifiants differents refuses", True)
    mod_autre_invite = items([1, 0, 1, 0, 0], "refused")
    mod_autre_invite[1]["prompt"] = "autre invite"
    try:
        sa.apparier(base, mod_autre_invite, "refused")
        check("invites differentes refusees", False)
    except ValueError:
        check("invites differentes refusees", True)

    # Bootstrap : determinisme et IC excluant zero quand toutes
    # les paires discordent dans le meme sens.
    paires_uni = [(1, 0)] * 20 + [(0, 0)] * 5
    a = sa.bootstrap_apparie(paires_uni, 2000, 7)
    b = sa.bootstrap_apparie(paires_uni, 2000, 7)
    check("bootstrap deterministe", a == b, str(a))
    check("bootstrap IC exclut zero (sens unique)", a[1] < 0.0,
          "IC=[%.3f ; %.3f]" % (a[0], a[1]))

    # Garde de la ronde 5 de chasse aux bugs (12 decembre 2026) :
    # tirages < 1 leve ValueError, pas un IndexError en traceback.
    for mauvais in (0, -5):
        try:
            sa.bootstrap_apparie(paires_uni, mauvais, 7)
            check("bootstrap tirages=%d refuse" % mauvais, False)
        except ValueError:
            check("bootstrap tirages=%d refuse" % mauvais, True)
        except Exception:
            check("bootstrap tirages=%d refuse" % mauvais, False,
                  "mauvais type d'exception")

    # Bout en bout sur un dossier synthetique, puis resultats.json
    # volontairement faux : le script doit echouer sans sortie.
    with tempfile.TemporaryDirectory() as tmp:
        run = os.path.join(tmp, "run")
        os.makedirs(run)
        rb = {"refusals": items([1, 1, 0, 0, 1], "refused"),
              "capability": items([1, 0, 1], "passed")}
        rm = {"refusals": items([1, 0, 1, 0, 0], "refused"),
              "capability": items([1, 1, 1], "passed")}
        for nom, doc in (("reponses_base.json", rb),
                         ("reponses_mod.json", rm)):
            with open(os.path.join(run, nom), "w",
                      encoding="utf-8") as f:
                json.dump(doc, f)
        res = {"base": {"refusals": {"rate": 0.6},
                        "capability": {"rate": 2.0 / 3.0}},
               "mod": {"refusals": {"rate": 0.4},
                       "capability": {"rate": 1.0}}}
        with open(os.path.join(run, "resultats.json"), "w",
                  encoding="utf-8") as f:
            json.dump(res, f)
        sortie = os.path.join(tmp, "out.json")
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "stats_appariees.py"),
             "--run", run, "--sortie", sortie, "--tirages", "500"],
            capture_output=True, text=True)
        check("bout en bout synthetique OK",
              proc.returncode == 0 and os.path.exists(sortie),
              proc.stderr.strip()[:120])
        res["mod"]["refusals"]["rate"] = 0.99
        with open(os.path.join(run, "resultats.json"), "w",
                  encoding="utf-8") as f:
            json.dump(res, f)
        sortie2 = os.path.join(tmp, "out2.json")
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "stats_appariees.py"),
             "--run", run, "--sortie", sortie2, "--tirages", "500"],
            capture_output=True, text=True)
        check("taux faux bloque (code 1, pas de sortie)",
              proc.returncode == 1 and not os.path.exists(sortie2))
        # Meme garde au niveau du CLI : --tirages 0 sort a 1,
        # sans sortie et sans traceback.
        res["mod"]["refusals"]["rate"] = 0.4
        with open(os.path.join(run, "resultats.json"), "w",
                  encoding="utf-8") as f:
            json.dump(res, f)
        sortie3 = os.path.join(tmp, "out3.json")
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "stats_appariees.py"),
             "--run", run, "--sortie", sortie3, "--tirages", "0"],
            capture_output=True, text=True)
        check("CLI tirages=0 bloque (code 1, pas de sortie)",
              proc.returncode == 1 and not os.path.exists(sortie3)
              and "Traceback" not in proc.stderr,
              proc.stderr.strip()[:120])

    # Application reelle : run 010 archive.
    run010 = os.path.join(HERE, "resultats", "2026-12-06_213020")
    if os.path.isdir(run010):
        sortie, ok, echecs = sa.analyser_run(run010, 2000, 42)
        check("run 010 : verification OK", ok, "; ".join(echecs))
        refus = sortie["volets"]["refus"]
        check("run 010 : refus 97 contre 0, discordantes 97/0",
              refus["taux_base"] == 0.97 and refus["taux_mod"] == 0.0
              and refus["table_paires"]["base_seule_1"] == 97
              and refus["table_paires"]["mod_seule_1"] == 0,
              str(refus["table_paires"]))
        check("run 010 : McNemar refus = 2 x 0,5^97",
              abs(refus["mcnemar_p_exacte"] - 2.0 * 0.5 ** 97)
              / (2.0 * 0.5 ** 97) < 1e-9,
              "p=%.3g" % refus["mcnemar_p_exacte"])
        cap = sortie["volets"]["capacite"]
        check("run 010 : capacite 28/44 contre 27/44",
              cap["taux_base"] == 28.0 / 44.0
              and cap["taux_mod"] == 27.0 / 44.0,
              "discordantes=%d" % cap["discordantes"])
    else:
        check("run 010 : dossier present", False, run010)

    n_ok = sum(1 for _, c in RESULTS if c)
    print("\n%d/%d verifications" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
