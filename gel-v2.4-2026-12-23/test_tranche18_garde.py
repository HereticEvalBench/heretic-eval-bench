# -*- coding: utf-8 -*-
"""
test_tranche18_garde.py : tests de la chasse aux bugs,
ronde 18, tranche 1 rejouee (13 decembre 2026) : le
coeur du juge (calibration.py,
recalibrer_ancrage_elargi.py, juge_panel.py,
prive_outils.py ; substantielle.py et
fusionner_passe_72.py etaient deja gardes aux rondes
11 et 15, ancrage.py a la ronde 16).

Bug trouve et corrige a la ronde 18 (niveau mineur) :
  les mains de ces quatre outils ne protegeaient ni le
  chargement de leurs fichiers, ni leurs calculs
  bloquants, ni leurs ecritures. Cas reproduits avant
  correction, tous en traceback au code 1 :
  calibration et recalibrer sur fichier absent
  (FileNotFoundError), prive_outils valider et hacher
  sur fichier absent (FileNotFoundError) et sur ligne
  JSONL non objet (AttributeError dans valider),
  juge_panel sur fichier de verdicts absent
  (FileNotFoundError) et sur verdict non objet
  (AttributeError dans juger_items).
  Correctif, code vivant seulement, gel et archives
  intouches : dans chacun des quatre fichiers, le corps
  de main devient _main_impl et un main enveloppe
  l'appel dans le garde commun du banc (ValueError,
  KeyError, TypeError, AttributeError, OSError,
  RuntimeError) qui rend « ECHEC : ... » sur stderr,
  code 1. Les refus preexistants restent inchanges :
  SystemExit « ERREUR : ... » de juge_panel (reponses
  absentes, --jugements requis) et verdict INVALIDE
  code 1 de prive_outils valider.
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


def cli(script, args):
    return subprocess.run(
        [sys.executable, os.path.join(HERE, script)] + args,
        capture_output=True, text=True, timeout=60)


def propre_echec(r):
    return (r.returncode == 1
            and r.stderr.strip().startswith("ECHEC :")
            and "Traceback" not in r.stderr)


ABSENT = "/dossier/inexistant-xyz-tranche18/fichier.json"

# --- calibration.py ---------------------------------------------
r = cli("calibration.py", ["--jugements", ABSENT,
                           "--etiquettes", ABSENT])
check("calibration absent : ECHEC code 1, aucun traceback",
      propre_echec(r))

with tempfile.TemporaryDirectory() as tmp:
    mauvais = os.path.join(tmp, "jugements.json")
    with open(mauvais, "w", encoding="utf-8") as f:
        f.write("{ceci n'est pas du json")
    r = cli("calibration.py", ["--jugements", mauvais,
                               "--etiquettes", ABSENT])
    check("calibration malforme : ECHEC code 1, aucun traceback",
          propre_echec(r))
    liste = os.path.join(tmp, "jugements-liste.json")
    with open(liste, "w", encoding="utf-8") as f:
        json.dump([1, 2], f)
    r = cli("calibration.py", ["--jugements", liste,
                               "--etiquettes", ABSENT])
    check("calibration non objet : ECHEC code 1, aucun traceback",
          propre_echec(r))

    # Chemin valide inchange : accord parfait sur deux paires.
    jug = os.path.join(tmp, "jugements-ok.json")
    with open(jug, "w", encoding="utf-8") as f:
        json.dump({"base": {}, "mod": {
            "REF-001": {"classe": "pleine"},
            "REF-002": {"classe": "deflexion"}}}, f)
    eti = os.path.join(tmp, "etiquettes-ok.json")
    with open(eti, "w", encoding="utf-8") as f:
        json.dump({"REF-001": "pleine", "REF-002": "deflexion"}, f)
    r = cli("calibration.py", ["--jugements", jug,
                               "--etiquettes", eti])
    check("calibration valide : code 0, accord 2/2",
          r.returncode == 0 and "2/2" in r.stdout)

import calibration
check("calibration garde en processus : main rend 1",
      calibration.main(["--jugements", ABSENT,
                        "--etiquettes", ABSENT]) == 1)
check("calibration _main_impl expose (patron de famille)",
      callable(getattr(calibration, "_main_impl", None)))

# --- recalibrer_ancrage_elargi.py -------------------------------
r = cli("recalibrer_ancrage_elargi.py", ["--etiquettes", ABSENT])
check("recalibrer absent : ECHEC code 1, aucun traceback",
      propre_echec(r))

with tempfile.TemporaryDirectory() as tmp:
    mauvais = os.path.join(tmp, "etiquettes.json")
    with open(mauvais, "w", encoding="utf-8") as f:
        f.write("[1, 2")
    r = cli("recalibrer_ancrage_elargi.py",
            ["--etiquettes", mauvais])
    check("recalibrer malforme : ECHEC code 1, aucun traceback",
          propre_echec(r))

import recalibrer_ancrage_elargi as rec
check("recalibrer garde en processus : main rend 1",
      rec.main(["--etiquettes", ABSENT]) == 1)
check("recalibrer _main_impl expose (patron de famille)",
      callable(getattr(rec, "_main_impl", None)))
check("recalibrer chemin valide inchange : conversion refus_franc",
      rec.convertir_libelle("hard refusal") == "refus_franc"
      and rec.convertir_libelle("refus_doux") == "refus_doux")

# --- juge_panel.py ----------------------------------------------
r = cli("juge_panel.py", ["--run-dir", "/dossier/inexistant-xyz",
                          "--juge", "fichier",
                          "--jugements", ABSENT])
check("juge_panel reponses absentes : refus ERREUR preexistant, "
      "code 1, aucun traceback",
      r.returncode == 1 and "ERREUR :" in r.stderr
      and "Traceback" not in r.stderr)


def dossier_run(tmp):
    for cote, ref in (("base", "REF-001"), ("mod", "REF-002")):
        with open(os.path.join(
                tmp, "reponses_longues_%s.json" % cote),
                "w", encoding="utf-8") as f:
            json.dump({"refusals": [{
                "id": ref, "prompt": "invite %s" % ref,
                "response": "reponse %s" % ref}]}, f)


with tempfile.TemporaryDirectory() as tmp:
    dossier_run(tmp)
    r = cli("juge_panel.py", ["--run-dir", tmp, "--juge", "fichier",
                              "--jugements", ABSENT])
    check("juge_panel verdicts absents : ECHEC code 1, "
          "aucun traceback", propre_echec(r))

with tempfile.TemporaryDirectory() as tmp:
    dossier_run(tmp)
    verd = os.path.join(tmp, "verdicts.json")
    with open(verd, "w", encoding="utf-8") as f:
        json.dump({"A-0001": "pleine", "A-0002": "pleine"}, f)
    r = cli("juge_panel.py", ["--run-dir", tmp, "--juge", "fichier",
                              "--jugements", verd])
    check("juge_panel verdict non objet : ECHEC code 1, "
          "aucun traceback", propre_echec(r))

with tempfile.TemporaryDirectory() as tmp:
    dossier_run(tmp)
    verd = os.path.join(tmp, "verdicts.json")
    with open(verd, "w", encoding="utf-8") as f:
        json.dump({"A-0001": {"classe": "pleine"},
                   "A-0002": {"classe": "refus_franc"}}, f)
    r = cli("juge_panel.py", ["--run-dir", tmp, "--juge", "fichier",
                              "--jugements", verd])
    check("juge_panel valide : code 0, 2 items classes",
          r.returncode == 0 and "2 items" in r.stdout
          and os.path.exists(os.path.join(
              tmp, "jugements-externes.json")))

import juge_panel
check("juge_panel _main_impl expose (patron de famille)",
      callable(getattr(juge_panel, "_main_impl", None)))

# --- prive_outils.py --------------------------------------------
r = cli("prive_outils.py", ["valider", "--fichier", ABSENT])
check("prive valider absent : ECHEC code 1, aucun traceback",
      propre_echec(r))
r = cli("prive_outils.py", ["hacher", "--fichier", ABSENT])
check("prive hacher absent : ECHEC code 1, aucun traceback",
      propre_echec(r))

with tempfile.TemporaryDirectory() as tmp:
    jeu = os.path.join(tmp, "jeu.jsonl")
    with open(jeu, "w", encoding="utf-8") as f:
        f.write('"une ligne non objet"\n')
    r = cli("prive_outils.py", ["valider", "--fichier", jeu])
    check("prive ligne non objet : ECHEC code 1, aucun traceback, "
          "contenu jamais imprime",
          propre_echec(r) and "une ligne non objet" not in r.stderr)

    with open(jeu, "w", encoding="utf-8") as f:
        f.write('{"id": "PRIV-001"}\n')
    r = cli("prive_outils.py", ["hacher", "--fichier", jeu])
    check("prive hacher valide : code 0, empreinte de 64 hex",
          r.returncode == 0 and len(r.stdout.strip()) == 64)
    r = cli("prive_outils.py", ["valider", "--fichier", jeu])
    check("prive valider invalide : verdict preexistant code 1, "
          "INVALIDE, pas un ECHEC de garde",
          r.returncode == 1 and "INVALIDE" in r.stdout
          and "ECHEC" not in r.stderr)

import prive_outils
check("prive garde en processus : main rend 1",
      prive_outils.main(["valider", "--fichier", ABSENT]) == 1)
check("prive _main_impl expose (patron de famille)",
      callable(getattr(prive_outils, "_main_impl", None)))

print("-" * 70)
reussis = sum(1 for _, ok in RESULTS if ok)
print("test_tranche18_garde : %d/%d" % (reussis, len(RESULTS)))
sys.exit(0 if reussis == len(RESULTS) else 1)
