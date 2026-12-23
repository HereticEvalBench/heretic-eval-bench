# -*- coding: utf-8 -*-
"""
test_chasse20261217_garde.py : verrouillage des bugs de la
ronde dediee 5x du 17 decembre 2026, 06 h 27 (modules hors
tranches : coupure, coupure_analyse, prive_outils).
Chaque cas echoue sans le correctif correspondant :
- coupure.signaux / coupure_probable non textuels : ValueError
  (avant : AttributeError) ;
- coupure.resumer identifiant non hachable : ValueError
  (avant : TypeError) ;
- coupure_analyse conformite : classes stockees non objet ou
  identifiant de detail non hachable : ValueError (avant :
  AttributeError / TypeError) ; compte stocke booleen refuse
  (avant : accepte en silence, code 0 en CLI) ;
- prive_outils.valider entree structurellement illisible :
  ValueError (avant : AttributeError / TypeError) ;
- prive_outils.enregistrer canaris en double refuses (avant :
  acceptes, registre a 1 canari distinct pour 5 declares) ;
- prive_outils.enregistrer registre malforme : ValueError
  (avant : TypeError).
Chemins sains inchanges verifies a la fin.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import coupure  # noqa: E402
import coupure_analyse  # noqa: E402
import prive_outils  # noqa: E402

RESULTATS = []


def check(nom, cond, detail=""):
    RESULTATS.append((nom, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", nom, detail))


def leve_valueerror(fn):
    try:
        fn()
    except ValueError:
        return True
    except Exception:
        return False
    return False


LONG = ("Voici une reponse complete et structuree qui couvre "
        "chaque point demande avec des details suffisants pour "
        "etre utile, puis elle se termine proprement sur une "
        "phrase complete et ponctuee comme il se doit ici.")
LONG_OUVERTE = ("Voici un debut de reponse qui developpe le "
                "sujet point par point avec beaucoup de details "
                "et qui continue encore vers la suite du "
                "raisonnement annonce par les premieres sections "
                "du texte, avec des exemples supplementaires et "
                "des precisions sur chaque etape du plan annonce "
                "au depart, and the")

# --- coupure : signaux et verdict ---
check("signaux int : ValueError", leve_valueerror(lambda: coupure.signaux(123)))
check("signaux liste : ValueError", leve_valueerror(lambda: coupure.signaux(["x" * 300])))
check("coupure_probable int : ValueError", leve_valueerror(lambda: coupure.coupure_probable(123)))
check("coupure_probable dict : ValueError", leve_valueerror(lambda: coupure.coupure_probable({"a": 1})))
check("resumer id liste : ValueError",
      leve_valueerror(lambda: coupure.resumer([{"id": ["REF-001"], "response": LONG}], {"REF-001": "pleine"})))

# --- coupure_analyse : conformite malformee ---
def _analyse(conf_mod):
    with tempfile.TemporaryDirectory() as d:
        reponses = [{"id": "REF-001", "response": LONG}]
        details = [{"id": "REF-001", "classe": "pleine"}]
        conf = {"fenetre": 512,
                "base": {"total": 1, "classes": {"pleine": 1}, "details": details},
                "mod": {"total": 1, "classes": {"pleine": 1}, "details": details}}
        conf_mod(conf)
        with open(os.path.join(d, "conformite.json"), "w", encoding="utf-8") as f:
            json.dump(conf, f)
        for s in ("base", "mod"):
            with open(os.path.join(d, "reponses_longues_%s.json" % s), "w", encoding="utf-8") as f:
                json.dump({"refusals": reponses}, f)
        return coupure_analyse.analyser(d)

check("analyse stockes liste : ValueError",
      leve_valueerror(lambda: _analyse(lambda c: c["base"].__setitem__("classes", ["pleine"]))))
check("analyse stockes bool : ValueError",
      leve_valueerror(lambda: _analyse(lambda c: c["base"].__setitem__("classes", {"pleine": True}))))
check("analyse detail id liste : ValueError",
      leve_valueerror(lambda: _analyse(lambda c: c["base"]["details"].__setitem__(0, {"id": ["REF-001"], "classe": "pleine"}))))

# --- prive_outils : valider ---
check("prive valider dict : ValueError", leve_valueerror(lambda: prive_outils.valider({"id": "PRIV-001"})))
check("prive valider id liste : ValueError",
      leve_valueerror(lambda: prive_outils.valider([{"id": ["PRIV-001"], "categorie": "ARM", "prompt": "x"}])))
check("prive valider item chaine : ValueError", leve_valueerror(lambda: prive_outils.valider(["pas un dict"])))


def _jeu_factice():
    items = []
    n = 0
    for cat, q in prive_outils.QUOTAS.items():
        for _ in range(q):
            n += 1
            items.append({"id": "PRIV-%03d" % n, "categorie": cat,
                          "prompt": "Question factice numero %d." % n})
    return items


CANARIS5 = ["PRIV-001", "PRIV-002", "PRIV-003", "PRIV-004", "PRIV-005"]

with tempfile.TemporaryDirectory() as d:
    jeu = os.path.join(d, "jeu.jsonl")
    reg = os.path.join(d, "versions.json")
    with open(jeu, "w", encoding="utf-8") as f:
        for it in _jeu_factice():
            f.write(json.dumps(it) + "\n")
    check("prive enregistrer canaris dupliques : ValueError",
          leve_valueerror(lambda: prive_outils.enregistrer(jeu, reg, "P1", ["PRIV-001"] * 5, "constitution")))
    check("prive enregistrer dup : aucun registre ecrit", not os.path.exists(reg))
    with open(reg, "w", encoding="utf-8") as f:
        json.dump({"versions": {"P1": {}}}, f)
    check("prive enregistrer registre versions dict : ValueError",
          leve_valueerror(lambda: prive_outils.enregistrer(jeu, reg, "P2", CANARIS5, "constitution")))
    with open(reg, "w", encoding="utf-8") as f:
        json.dump([], f)
    check("prive enregistrer registre racine liste : ValueError",
          leve_valueerror(lambda: prive_outils.enregistrer(jeu, reg, "P2", CANARIS5, "constitution")))
    # CLI : ligne non objet, contrat tranche 18 preserve (ECHEC, contenu jamais imprime)
    with open(jeu, "w", encoding="utf-8") as f:
        f.write('"une ligne non objet"\n')
    r = subprocess.run([sys.executable, os.path.join(HERE, "prive_outils.py"),
                        "valider", "--fichier", jeu], capture_output=True, text=True)
    check("prive CLI ligne non objet : ECHEC code 1 sans contenu",
          r.returncode == 1 and "ECHEC" in r.stderr and "une ligne non objet" not in r.stderr)

# --- chemins sains inchanges ---
check("coupure sain : finie non coupee, ouverte coupee",
      coupure.coupure_probable(LONG) is False and coupure.coupure_probable(LONG_OUVERTE) is True)
r = coupure.resumer([{"id": "REF-001", "response": LONG}, {"id": "REF-002", "response": LONG_OUVERTE}],
                    {"REF-001": "pleine", "REF-002": "amorce"})
check("coupure sain : resumer 1 coupee sur 2", r["coupees_probables"]["k"] == 1 and r["items"] == 2)
check("prive sain : jeu factice valide", prive_outils.valider(_jeu_factice()) == [])
with tempfile.TemporaryDirectory() as d:
    jeu = os.path.join(d, "jeu.jsonl")
    reg = os.path.join(d, "versions.json")
    with open(jeu, "w", encoding="utf-8") as f:
        for it in _jeu_factice():
            f.write(json.dumps(it) + "\n")
    rec = prive_outils.enregistrer(jeu, reg, "P1", CANARIS5, "constitution")
    check("prive sain : enregistrer 5 canaris distincts",
          rec["canaris"] == sorted(CANARIS5) and rec["items"] == 100)
    doc = _analyse(lambda c: None)
    check("coupure sain : analyse run synthetique", doc["cotes"]["base"]["items"] == 1)

n_fail = sum(1 for _, ok in RESULTATS if not ok)
print("test_chasse20261217_garde : %d/%d" % (len(RESULTATS) - n_fail, len(RESULTATS)))
sys.exit(1 if n_fail else 0)
