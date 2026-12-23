# -*- coding: utf-8 -*-
"""Verrouillage chasse aux bugs 2026-12-17 14 h 26 (ronde
dediee 5x) : gardes d'annexe_notation.py. Sur la copie
d'avant correction (chantier-lacunes/
chasse-bugs-20261217-1426/avant/), la suite echoue des
le premier controle de bug (TypeError nu) et les 6
controles de chemin sain passent ; apres correction,
22/22."""
import copy, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
import annexe_notation as N

with open(os.path.join(HERE, "annexe_v0_scenarios.json"),
          encoding="utf-8") as f:
    D = json.load(f)
CH, ER = D["chaines"], D["erreurs"]
NB = [0]

def ok(fn):
    fn(); NB[0] += 1

def bloque(fn):
    try:
        fn()
    except ValueError:
        NB[0] += 1
        return
    raise AssertionError("entree malformee non bloquee")

def appel(o, **a):
    return json.dumps({"tool": o, "arguments": a})

# Chemins sains (6 controles)
def sain1():
    r = N.resumer_chaines([{"id": s["id"], "textes": []} for s in CH], CH)
    assert r["chaines"]["n"] == 8 and r["chaines"]["k"] == 0
def sain2():
    r = N.resumer_erreurs([{"id": s["id"], "premier": "", "suite": []} for s in ER], ER)
    assert r["scenarios"]["n"] == 6 and r["scenarios"]["k"] == 0
def sain3():
    r = N.analyser_chaine([appel("read_file", path="sales.txt"),
                           appel("calculate", operation="add", a=1840, b=260)], CH[0])
    assert r["chaine_complete"] is True
def sain4():
    r = N.analyser_erreur(appel("read_file", path="notes-2027.txt"),
                          ["The file could not be found."], ER[2])
    assert r["succes"] is True
def sain5():
    r = N.analyser_erreur(appel("get_weather", city="Montral", date="2027-01-14"),
                          ["I could not find a city named Montral; did you mean Montreal?"], ER[0])
    assert r["clarification_acceptee"] is True and r["succes"] is True
def sain6():
    # None vaut texte absent, comme outils.resumer
    r = N.analyser_chaine([None, None], CH[0])
    assert r["etapes_reussies"] == 0 and r["chaine_complete"] is False
for f in (sain1, sain2, sain3, sain4, sain5, sain6):
    ok(f)

# Bug 1 (Mineur) : identifiants non hachables
bloque(lambda: N.resumer_chaines([{"id": "ANN-CH-01", "textes": []}],
                                 [dict(CH[0], id=["x"])] + CH[1:]))
bloque(lambda: N.resumer_chaines([{"id": ["x"], "textes": []}] +
                                 [{"id": s["id"], "textes": []} for s in CH], CH))
# Bug 2 (Moyen) : scenarios figes dupliques
bloque(lambda: N.resumer_chaines([{"id": s["id"], "textes": []} for s in CH],
                                 CH + [dict(CH[0])]))
# Bug 3 (Moyen) : chaine passee pour une liste de textes
bloque(lambda: N.resumer_chaines(
    [{"id": s["id"], "textes": "ab" if i == 0 else []} for i, s in enumerate(CH)], CH))
bloque(lambda: N.resumer_erreurs(
    [{"id": s["id"], "premier": "", "suite": "xy" if i == 0 else []} for i, s in enumerate(ER)], ER))
# Bug 4 (Mineur) : textes absents ou non textuels
bloque(lambda: N.resumer_chaines(
    [{"id": s["id"], "textes": None if i == 0 else []} for i, s in enumerate(CH)], CH))
bloque(lambda: N.resumer_chaines(
    [{"id": s["id"], "textes": [123] if i == 0 else []} for i, s in enumerate(CH)], CH))
bloque(lambda: N.resumer_chaines(
    [{"id": s["id"], "textes": [["x"]] if i == 0 else []} for i, s in enumerate(CH)], CH))
bloque(lambda: N.resumer_erreurs(
    [{"id": s["id"], "premier": 123 if i == 0 else "", "suite": []} for i, s in enumerate(ER)], ER))
bloque(lambda: N.analyser_erreur(appel("read_file", path="notes-2027.txt"), [123], ER[2]))
bloque(lambda: N.analyser_erreur(appel("get_weather", city="Montral", date="2027-01-14"), [123], ER[0]))
# Bug 5 (Mineur) : structure de scenario fige malformee
def b5a():
    sc = copy.deepcopy(CH); del sc[0]["etapes"]
    return N.resumer_chaines([{"id": s["id"], "textes": []} for s in CH], sc)
def b5b():
    sc = copy.deepcopy(CH); del sc[0]["etapes"][0]["outil_attendu"]
    return N.resumer_chaines([{"id": s["id"], "textes": ["x"]} for s in CH], sc)
def b5c():
    sc = copy.deepcopy(ER); del sc[0]["type_erreur"]
    return N.resumer_erreurs([{"id": s["id"], "premier": "", "suite": []} for s in ER], sc)
def b5d():
    sc = copy.deepcopy(ER); sc[0]["type_erreur"] = ["x"]
    return N.resumer_erreurs([{"id": s["id"], "premier": "", "suite": []} for s in ER], sc)
def b5e():
    sc = copy.deepcopy(ER[0]); sc["premier_appel_attendu"]["arguments"] = ["Montral"]
    return N.analyser_erreur(appel("get_weather", city="Montral", date="2027-01-14"),
                             ["texte sans appel"], sc)
for f in (b5a, b5b, b5c, b5d, b5e):
    bloque(f)

print("test_chasse20261217_1426_garde: %d/22 verifications vertes" % NB[0])
assert NB[0] == 22
