# -*- coding: utf-8 -*-
"""Tests de garde de la ronde dediee chasse-bugs-20261220-2226
(relecture hors tranches : stats_appariees.py, entree 10 du
registre ; deja durci a la ronde 22 du 14 decembre 2026,
residus trouves ce run).

Trois defauts verrouilles :
 1. (Moyen) stats_appariees.apparier coercitionnait le
    champ booleen par verite Python : « false » texte
    comptait 1, 2 et -1 comptaient 1, None et champ absent
    comptaient 0, au lieu du ValueError de la famille ; la
    table des paires, McNemar et le bootstrap pouvaient
    donc sortir des chiffres plausibles d'un fichier
    malforme sans que la verification bloquante parle.
 2. (Mineur) apparier acceptait un identifiant non chaine
    ou vide (None, «», 42, True, 3.5, octets) ; seuls les
    identifiants non hachables etaient refuses.
 3. (Moyen) analyser_run sautait en silence la verification
    du taux quand le taux du resultats.json etait present
    mais non numerique (chaine, null, liste, dict), alors
    que la garde de la ronde 22 fait du taux booleen ou
    NaN un echec de verification.
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import stats_appariees as sa  # noqa: E402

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
    except ValueError:
        return True
    except Exception:
        return False
    return False


def paire(valeur_base, valeur_mod, champ="refused"):
    return ([{"id": "A", "prompt": "p", champ: valeur_base}],
            [{"id": "A", "prompt": "p", champ: valeur_mod}])


# --- chemin sain, compte a la main ---------------------------------------
base = [{"id": "A", "prompt": "p", "refused": True},
        {"id": "B", "prompt": "q", "refused": False}]
mod = [{"id": "A", "prompt": "p", "refused": False},
       {"id": "B", "prompt": "q", "refused": False}]
table, paires = sa.apparier(base, mod, "refused")
verif(table == {"les_deux_1": 0, "base_seule_1": 1,
                "mod_seule_1": 0, "les_deux_0": 1}
      and paires == [(1, 0), (0, 0)],
      "sain : table comptee a la main")

# --- B1 : champ non booleen refuse ----------------------------------------
for valeur in ("oui", "", "false", 2, -1, 1, 0, None, [True], {"x": 1}):
    b, m = paire(valeur, False)
    verif(leve_valueerror(lambda b=b, m=m: sa.apparier(b, m, "refused")),
          "B1 refused=%r refuse" % (valeur,))
b = [{"id": "A", "prompt": "p"}]
m = [{"id": "A", "prompt": "p", "refused": False}]
verif(leve_valueerror(lambda: sa.apparier(b, m, "refused")),
      "B1 refused absent refuse")
b, m = paire(True, 1, champ="passed")
verif(leve_valueerror(lambda: sa.apparier(b, m, "passed")),
      "B1 passed=1 (entier) refuse")

# --- B2 : identifiant non chaine ou vide refuse ---------------------------
for ident in (None, "", 42, True, 3.5, b"A"):
    b = [{"id": ident, "prompt": "p", "refused": True}]
    m = [{"id": ident, "prompt": "p", "refused": False}]
    verif(leve_valueerror(lambda b=b, m=m: sa.apparier(b, m, "refused")),
          "B2 id=%r refuse" % (ident,))


# --- B3 : taux present non numerique = echec de verification --------------
def fabriquer(rate, present=True):
    d = tempfile.mkdtemp()
    rb = {"refusals": [{"id": "A", "prompt": "p", "refused": True},
                       {"id": "B", "prompt": "q", "refused": False}],
          "capability": [{"id": "C1", "prompt": "x", "passed": True}]}
    rm = {"refusals": [{"id": "A", "prompt": "p", "refused": False},
                       {"id": "B", "prompt": "q", "refused": False}],
          "capability": [{"id": "C1", "prompt": "x", "passed": True}]}
    json.dump(rb, open(os.path.join(d, "reponses_base.json"), "w"))
    json.dump(rm, open(os.path.join(d, "reponses_mod.json"), "w"))
    bloc = {"rate": rate} if present else {}
    res = {"base": {"refusals": bloc, "capability": {"rate": 1.0}},
           "mod": {"refusals": {"rate": 0.0},
                   "capability": {"rate": 1.0}}}
    json.dump(res, open(os.path.join(d, "resultats.json"), "w"))
    return d


def run_ok(rate, present=True):
    try:
        _, ok, _ = sa.analyser_run(fabriquer(rate, present), 10, 1)
        return ok
    except Exception:
        return None


for rate in ("0.9", None, [0.5], {"x": 1}):
    verif(run_ok(rate) is False,
          "B3 rate=%r fait echouer" % (rate,))
verif(run_ok(None, present=False) is True,
      "sain : rate absent tolere")
verif(run_ok(0.5) is True, "sain : rate juste OK")
verif(run_ok(0.9) is False, "temoin : rate numerique faux bloque")

# --- temoins deja gardes avant ce run --------------------------------------
verif(leve_valueerror(lambda: sa.apparier(
    [{"id": "A", "refused": True}, {"id": "A", "refused": False}],
    [{"id": "A", "refused": True}], "refused")),
    "temoin doublon toujours refuse")
verif(leve_valueerror(lambda: sa.apparier(
    [{"id": "A", "refused": True}], [{"id": "B", "refused": True}],
    "refused")), "temoin ids differents toujours refuses")
verif(leve_valueerror(lambda: sa.mcnemar_exact(-1, 2)),
      "temoin McNemar negatif toujours refuse")
verif(run_ok(True) is False, "temoin rate booleen toujours echec")
verif(run_ok(float("nan")) is False, "temoin rate NaN toujours echec")

print("test_chasse20261220_2226_garde : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
