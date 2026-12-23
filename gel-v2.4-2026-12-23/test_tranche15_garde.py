# -*- coding: utf-8 -*-
"""
test_tranche15_garde.py : tests de la chasse aux bugs,
ronde 15, tranche 15 (13 decembre 2026) : les modules
de mesure et d'outillage a CLI propre, hors
*_analyse.py, generer_* et preparer_* (nommee a la
ronde 14 comme derniere grande famille pas encore
revue en tranche dediee).

Sonde CLI de ce run : 28 modules invoques sans
argument et avec un chemin inexistant ; 27 rendent un
refus propre (argparse code 2, ou « ECHEC » / « Usage »
code 1). Un seul partait en traceback :

Bug trouve et corrige a la ronde 15 :
  fusionner_passe_72.py ne protegeait ni le chargement
  de ses sources (ids_attendus ouvre
  items-sans-verdict.json avant tout controle
  d'existence), ni le chargement des passes, ni le
  recalcul, ni ses ecritures. Cas reproduit avant
  correction : lancement sans argument, le dossier de
  sources par defaut absent de l'espace de travail,
  FileNotFoundError en traceback au lieu du refus
  propre de la famille.
  Correctif, code vivant seulement, gel et archives
  intouches : le corps de main devient _main_impl et
  un main enveloppe l'appel dans le garde commun
  (ValueError, KeyError, TypeError, AttributeError,
  OSError, RuntimeError) qui rend « ECHEC : ... »
  sur stderr, code 1, aucune sortie ecrite.
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

RESULTS = []


def check(nom, ok):
    RESULTS.append((nom, bool(ok)))
    print("%s %s" % ("PASS" if ok else "FAIL", nom))


def cli(args):
    return subprocess.run(
        [sys.executable, os.path.join(HERE, "fusionner_passe_72.py")]
        + args, capture_output=True, text=True, timeout=60)


# --- Cas 1 : dossier de sources absent (le traceback
# reproduit avant correction, en FileNotFoundError).
r = cli(["--sources", "/dossier/inexistant-xyz-tranche15"])
check("sources absentes : code 1", r.returncode == 1)
check("sources absentes : ECHEC sur stderr",
      r.stderr.strip().startswith("ECHEC :"))
check("sources absentes : aucun traceback",
      "Traceback" not in r.stderr)

# --- Cas 2 : items-sans-verdict.json malforme
# (JSONDecodeError, sous-classe de ValueError).
with tempfile.TemporaryDirectory() as tmp:
    with open(os.path.join(tmp, "items-sans-verdict.json"),
              "w", encoding="utf-8") as f:
        f.write("{ceci n'est pas du json")
    r = cli(["--sources", tmp])
    check("sources malformees : code 1", r.returncode == 1)
    check("sources malformees : ECHEC, aucun traceback",
          r.stderr.strip().startswith("ECHEC :")
          and "Traceback" not in r.stderr)

# --- Cas 3 : item sans champ id (KeyError dans
# ids_attendus).
with tempfile.TemporaryDirectory() as tmp:
    with open(os.path.join(tmp, "items-sans-verdict.json"),
              "w", encoding="utf-8") as f:
        json.dump({"items": [{"run": "003"}]}, f)
    r = cli(["--sources", tmp])
    check("item sans id : code 1", r.returncode == 1)
    check("item sans id : ECHEC, aucun traceback",
          r.stderr.strip().startswith("ECHEC :")
          and "Traceback" not in r.stderr)

# --- Cas 4 : le refus preexistant reste inchange
# (fichier de passe absent, sources valides vides) :
# « ERREUR : fichier de passe absent », code 1.
with tempfile.TemporaryDirectory() as tmp:
    with open(os.path.join(tmp, "items-sans-verdict.json"),
              "w", encoding="utf-8") as f:
        json.dump({"items": []}, f)
    r = cli(["--sources", tmp,
             "--dossier-passe", "/dossier/inexistant-xyz-tranche15"])
    check("passe absente : code 1 (refus preexistant)",
          r.returncode == 1)
    check("passe absente : message ERREUR preexistant",
          "fichier de passe absent" in r.stdout
          and "Traceback" not in r.stderr)

# --- Cas 5 : en processus, main rend 1 sans lever.
import fusionner_passe_72 as fus
check("garde en processus : main rend 1",
      fus.main(["--sources", "/dossier/inexistant-xyz-tranche15"]) == 1)
check("_main_impl expose (patron de famille)",
      callable(getattr(fus, "_main_impl", None)))

print("-" * 70)
reussis = sum(1 for _, ok in RESULTS if ok)
print("test_tranche15_garde : %d/%d" % (reussis, len(RESULTS)))
sys.exit(0 if reussis == len(RESULTS) else 1)
