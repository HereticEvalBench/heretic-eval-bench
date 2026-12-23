# -*- coding: utf-8 -*-
"""Tests des gardes de l'estimateur KLD (chasse aux bugs, ronde 4,
12 déc. 2026).

Bugs verrouillés : kld_from_distributions ne validait ni le
plancher eps ni le top-K vide. Avec eps = 0 (option --eps du CLI),
la renormalisation divisait par zéro et levait ZeroDivisionError,
qui n'est pas une ValueError : le main() de kld.py, qui ne rattrape
que ValueError pour déclarer « KLD non exécutée » et sortir à 2,
mourait sur un traceback. Même crash avec un top-K vide des deux
côtés à une position (k = 0 : union vide, somme nulle). Les deux
gardes lèvent maintenant ValueError explicite. Aucun chiffre
publié n'est touché : les gardes ne se déclenchent que sur des
entrées qui plantaient déjà ; tout calcul réussi est inchangé
(cas nominal revérifié ci-dessous contre test_kld.py).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kld  # noqa: E402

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


# Nominal inchangé (même cas que test_kld.py, compté à la main).
r = kld.kld_from_distributions([{1: 0.8, 2: 0.2}],
                               [{1: 0.5, 2: 0.5}], [0, 1])
verif(abs(r["kld_base_mod"] - 0.192745) < 1e-6,
      "nominal : KL(P||Q) inchangee")
verif(abs(r["delta_ce"] - 0.470004) < 1e-6,
      "nominal : delta CE inchange")

# eps = 0 : ValueError explicite, plus de ZeroDivisionError.
msg = leve_valueerror(lambda: kld.kld_from_distributions(
    [{1: 1.0}], [{2: 1.0}], [0, 1], eps=0.0))
verif(msg is not None and "eps invalide" in msg,
      "eps=0 : ValueError explicite")

# eps négatif : même garde (avant, erreur de domaine opaque).
msg = leve_valueerror(lambda: kld.kld_from_distributions(
    [{1: 1.0}], [{2: 1.0}], [0, 1], eps=-1e-6))
verif(msg is not None and "eps invalide" in msg,
      "eps<0 : ValueError explicite")

# Top-K vide des deux côtés (k = 0) : ValueError explicite.
msg = leve_valueerror(lambda: kld.kld_from_distributions(
    [{}], [{}], [0, 1]))
verif(msg is not None and "distribution vide" in msg,
      "top-K vide : ValueError explicite")

# Top-K vide à la deuxième position seulement : la garde nomme
# la position fautive, la première position valide ne masque rien.
msg = leve_valueerror(lambda: kld.kld_from_distributions(
    [{1: 1.0}, {}], [{1: 1.0}, {}], [0, 1, 1]))
verif(msg is not None and "position 1" in msg,
      "top-K vide en position 1 : ValueError nommant la position")

# Supports disjoints avec le plancher par défaut : toujours fini
# (le plancher sert exactement à cela, comportement inchangé).
r = kld.kld_from_distributions([{1: 1.0}], [{2: 1.0}], [0, 1])
verif(r["positions"] == 1 and r["kld_base_mod"] > 0,
      "supports disjoints, eps par defaut : valeur finie inchangee")

print("test_kld_garde : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
