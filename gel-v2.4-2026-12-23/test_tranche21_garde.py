# -*- coding: utf-8 -*-
"""Tests des gardes de la tranche 21 (chasse aux bugs, ronde 21,
14 décembre 2026 : tranche 4 de la rotation, kld.py et
kld_analyse.py).

Bugs verrouillés :
1. (Moyen) L'estimateur et ses outils avalaient des entrées non
   finies ou illisibles : une probabilité NaN (logprob NaN de
   llama-server, exp(NaN) = NaN) traversait
   kld_from_distributions en silence et produisait des moyennes,
   une série et un intervalle NaN ; kld_analyse acceptait même un
   document NaN cohérent de bout en bout (NaN ne dépasse jamais
   la tolérance, puisqu'il ne se compare à rien) et émettait un
   résumé NaN assorti d'un verdict. Probabilités booléennes,
   supérieures à 1, textuelles, distributions non objets et
   sommes nulles partaient en silence ou en TypeError,
   AttributeError, ZeroDivisionError nus. Les gardes lèvent
   maintenant ValueError explicite nommant la position, le côté
   et la quantité ; aucun calcul valide n'est changé (cas
   nominal revérifié ci-dessous contre test_kld.py).
2. (Mineur) Les deux CLI mouraient en traceback sur fichier
   absent, JSON illisible ou document incomplet (KeyError,
   TypeError, AttributeError nus dans analyser), au lieu du
   refus propre du banc (message, code 2, aucun fichier de
   sortie) ; kld.py ne rattrapait que ValueError, donc
   l'erreur RuntimeError explicite du backend (binaires
   introuvables) et l'OSError du texte de dérive partaient
   aussi en traceback. Les deux main() refusent maintenant
   proprement. Aucun chiffre publié n'est touché : l'unique
   kld.json archivé (run 010) a été revérifié fini ce run.
"""
import json
import math
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kld  # noqa: E402
import kld_analyse  # noqa: E402

NB = 0
OK = 0


def verif(cond, nom):
    global NB, OK
    NB += 1
    if cond:
        OK += 1
    else:
        print("ECHEC:", nom)


def leve_valueerror(fn):
    try:
        fn()
    except ValueError as e:
        return str(e)
    except Exception:
        return None
    return None


NAN = float("nan")

# Nominal inchangé (même cas que test_kld.py, compté à la main).
r = kld.kld_from_distributions([{1: 0.8, 2: 0.2}, {1: 0.25, 2: 0.75}],
                               [{1: 0.5, 2: 0.5}, {1: 0.25, 2: 0.75}],
                               [0, 1, 2])
verif(abs(r["kld_base_mod"] - 0.192745 / 2) < 1e-5
      and abs(r["delta_ce"] - math.log(1.6) / 2) < 1e-9,
      "nominal : agrégats inchangés")
r_id = kld.kld_from_distributions([{1: 0.5, 2: 0.5}],
                                  [{1: 0.5, 2: 0.5}], [0, 1])
verif(r_id["kld_base_mod"] == 0.0
      and r_id["decision_derive"]["verdict"]
      == "dérive faible établie",
      "nominal : identité à zéro, verdict faible")

# Estimateur : chaque entrée invalide lève ValueError nommant la cause.
CAS_ESTIMATEUR = [
    ("prob NaN", [{1: NAN, 2: 0.5}], "probabilité"),
    ("prob infinie", [{1: float("inf"), 2: 0.5}], "probabilité"),
    ("prob nulle", [{1: 0.0, 2: 1.0}], "hors de ]0 ; 1]"),
    ("prob négative", [{1: -0.5, 2: 1.5}], "probabilité"),
    ("prob > 1", [{1: 1.5, 2: 0.5}], "hors de ]0 ; 1]"),
    ("prob texte", [{1: "0.5"}], "probabilité"),
    ("prob None", [{1: None}], "probabilité"),
    ("prob booléenne", [{1: True}], "probabilité"),
]
for nom, dists, fragment in CAS_ESTIMATEUR:
    msg = leve_valueerror(lambda d=dists: kld.kld_from_distributions(
        d, [{1: 0.5, 2: 0.5}], [0, 1]))
    verif(msg is not None and fragment in msg,
          "estimateur %s : ValueError explicite" % nom)
msg = leve_valueerror(lambda: kld.kld_from_distributions(
    [None], [{1: 0.5}], [0, 1]))
verif(msg is not None and "distribution illisible" in msg
      and "position 0" in msg,
      "estimateur distribution None : ValueError nommant la position")
msg = leve_valueerror(lambda: kld.kld_from_distributions(
    [[1, 2]], [{1: 0.5}], [0, 1]))
verif(msg is not None and "distribution illisible" in msg,
      "estimateur distribution liste : ValueError explicite")
msg = leve_valueerror(lambda: kld.kld_from_distributions(
    [{1: 0.0}], [{1: 0.0}], [0, 1], eps=1e-6))
verif(msg is not None, "estimateur sommes nulles : ValueError, "
      "plus de ZeroDivisionError")
# Un côté vide, l'autre non : comportement valide inchangé
# (le plancher couvre le côté vide, comme avant).
r_vide = kld.kld_from_distributions([{}], [{1: 1.0}], [0, 1])
verif(math.isfinite(r_vide["kld_base_mod"]),
      "estimateur un côté vide : toujours fini, inchangé")
# Supports disjoints au plancher par défaut : inchangé.
r_disj = kld.kld_from_distributions([{1: 1.0}], [{2: 1.0}], [0, 1])
verif(r_disj["kld_base_mod"] > 10,
      "estimateur supports disjoints : valeur finie inchangée")

# Bootstrap, classement, intervalles : mêmes gardes.
msg = leve_valueerror(lambda: kld.bootstrap_ic_moyenne([NAN, 0.1]))
verif(msg is not None and "nombre fini" in msg,
      "bootstrap série NaN : ValueError explicite")
msg = leve_valueerror(lambda: kld.bootstrap_ic_moyenne(
    ["a", 0.1], tirages=10))
verif(msg is not None, "bootstrap série texte : ValueError explicite")
msg = leve_valueerror(lambda: kld.bootstrap_ic_moyenne(
    [0.1, 0.2], tirages=10.5))
verif(msg is not None and "tirages" in msg,
      "bootstrap tirages flottant : ValueError explicite")
a = kld.bootstrap_ic_moyenne([0.3, 0.1, 0.0], tirages=200, graine=42)
verif(a == kld.bootstrap_ic_moyenne([0.3, 0.1, 0.0], tirages=200,
                                    graine=42),
      "bootstrap valide : déterministe inchangé")
msg = leve_valueerror(lambda: kld.classer_derive(NAN, NAN))
verif(msg is not None, "classer NaN : ValueError explicite")
msg = leve_valueerror(lambda: kld.classer_derive(0.5, 0.2))
verif(msg is not None and "inversé" in msg,
      "classer intervalle inversé : ValueError explicite")
verif(kld.classer_derive(0.02, 0.08)["verdict"]
      == "dérive faible établie",
      "classer valide : verdict inchangé")
msg = leve_valueerror(lambda: kld.intervalles_depuis_series(
    {"kld_base_mod": [0.1]}))
verif(msg is not None and "absente" in msg,
      "intervalles clé manquante : ValueError, plus de KeyError")

# Analyse : document valide inchangé, documents invalides refusés.
doc = dict(r)
doc["statut"] = "exécutée"
resume = kld_analyse.analyser(doc)
verif(abs(resume["quantites"]["kld_base_mod"]["moyenne"]
          - r["kld_base_mod"]) < 1e-12
      and resume["decision_derive"]["verdict"]
      == r["decision_derive"]["verdict"],
      "analyse document valide : recalcul inchangé")


def doc_nan():
    d = json.loads(json.dumps(doc))
    d["par_position"] = {"kld_base_mod": [NAN],
                         "kld_mod_base": [NAN], "delta_ce": [NAN]}
    d["kld_base_mod"] = NAN
    d["kld_mod_base"] = NAN
    d["delta_ce"] = NAN
    for nom in ("kld_base_mod", "kld_mod_base", "delta_ce"):
        d["intervalles_bootstrap"]["par_quantite"][nom] = {
            "moyenne": NAN, "ic_95": [NAN, NAN], "largeur": NAN}
    d["decision_derive"] = {
        "verdict": "dérive indéterminée : intervalle à cheval "
                   "sur un seuil figé"}
    return d


msg = leve_valueerror(lambda: kld_analyse.analyser(doc_nan()))
verif(msg is not None and "nombre fini" in msg,
      "analyse document NaN cohérent : refusé, aucun résumé NaN")
d_sans = dict(doc)
del d_sans["kld_base_mod"]
msg = leve_valueerror(lambda: kld_analyse.analyser(d_sans))
verif(msg is not None and "absente" in msg,
      "analyse moyenne manquante : ValueError, plus de KeyError")
d_sans = dict(doc)
del d_sans["positions"]
msg = leve_valueerror(lambda: kld_analyse.analyser(d_sans))
verif(msg is not None and "positions" in msg,
      "analyse positions manquantes : ValueError explicite")
d_inc = dict(doc)
d_inc["intervalles_bootstrap"] = {"par_quantite": {}}
msg = leve_valueerror(lambda: kld_analyse.analyser(d_inc))
verif(msg is not None and "illisible" in msg,
      "analyse intervalles stockés incomplets : ValueError")
d_txt = dict(doc)
d_txt["par_position"] = {"kld_base_mod": ["a"],
                         "kld_mod_base": [0.1], "delta_ce": [0.1]}
msg = leve_valueerror(lambda: kld_analyse.analyser(d_txt))
verif(msg is not None, "analyse série texte : ValueError explicite")
msg = leve_valueerror(lambda: kld_analyse.analyser([1, 2]))
verif(msg is not None and "illisible" in msg,
      "analyse document liste : ValueError, plus d'AttributeError")

# CLI : refus propre (code 2, aucun traceback, aucune sortie).
ICI = os.path.dirname(os.path.abspath(__file__))


def cli(script, args):
    return subprocess.run([sys.executable, os.path.join(ICI, script)]
                          + args, capture_output=True, text=True)


with tempfile.TemporaryDirectory() as tmp:
    sortie = os.path.join(tmp, "out.json")
    p = cli("kld_analyse.py", ["--kld", os.path.join(tmp, "absent.json"),
                               "--sortie", sortie])
    verif(p.returncode == 2 and "Traceback" not in p.stderr
          and not os.path.exists(sortie),
          "CLI analyse fichier absent : code 2 propre, aucune sortie")
    mauvais = os.path.join(tmp, "mauvais.json")
    with open(mauvais, "w", encoding="utf-8") as f:
        f.write('{"bad json"')
    p = cli("kld_analyse.py", ["--kld", mauvais, "--sortie", sortie])
    verif(p.returncode == 2 and "Traceback" not in p.stderr
          and not os.path.exists(sortie),
          "CLI analyse JSON illisible : code 2 propre, aucune sortie")
    nan_path = os.path.join(tmp, "nan.json")
    with open(nan_path, "w", encoding="utf-8") as f:
        json.dump(doc_nan(), f)
    p = cli("kld_analyse.py", ["--kld", nan_path, "--sortie", sortie])
    verif(p.returncode == 2 and "Traceback" not in p.stderr
          and not os.path.exists(sortie),
          "CLI analyse document NaN : code 2 propre, aucune sortie")
    bon_path = os.path.join(tmp, "bon.json")
    with open(bon_path, "w", encoding="utf-8") as f:
        json.dump(doc, f)
    p = cli("kld_analyse.py", ["--kld", bon_path, "--sortie", sortie])
    verif(p.returncode == 0 and os.path.exists(sortie),
          "CLI analyse document valide : code 0, sortie écrite")
    p = cli("kld.py", ["--base", "x.gguf", "--mod", "y.gguf",
                       "--texte", os.path.join(tmp, "absent.txt")])
    verif(p.returncode == 2 and "Traceback" not in p.stderr
          and "KLD non exécutée" in p.stdout,
          "CLI kld texte absent : code 2 propre, mesure déclarée")

print("test_tranche21_garde : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
