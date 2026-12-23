# -*- coding: utf-8 -*-
"""
test_juge_garde.py : tests du refus propre en CLI des
outils de juge annexes corriges a la chasse aux bugs,
ronde 9, tranche 9 (12 decembre 2026) : famille_juge,
repetabilite_juge, discrimination_juge,
sensibilite_libelle, format_juge, juge_factorise.

Bug trouve et corrige a la ronde 9 : le main() de ces
outils ne protegeait pas le chargement et l'analyse
(format_juge protegeait deja, mais son tuple d'exceptions
omettait OSError). Une erreur bloquante (fichier absent,
JSON malforme) partait en traceback avec le code 1, au
lieu du refus propre du banc : message d'erreur, code 2,
aucun fichier de sortie ecrit. format_juge garde son
contrat propre deja etabli (message ECHEC, code 1) ; seul
son tuple est complete avec OSError.

Depuis le correctif (code vivant seulement, gel et
archives intouches), les main() enveloppent le chargement
et l'analyse dans le garde commun (ValueError, KeyError,
TypeError, OSError attrapes).

Chaque cas est joue en sous-processus sur la vraie CLI.
Aucun appel reseau, aucun modele charge.
Code de sortie 0 si tout passe, 1 sinon.
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name,
                           detail))


def _jouer(script, args):
    return subprocess.run(
        [sys.executable, os.path.join(HERE, script)] + args,
        capture_output=True, text=True)


def _refus(nom, script, args, sortie, code, prefixe):
    if os.path.exists(sortie):
        os.remove(sortie)
    proc = _jouer(script, args)
    texte = proc.stdout + proc.stderr
    check(nom + " : code %s" % code, proc.returncode == code,
          "code=%s" % proc.returncode)
    check(nom + " : aucun traceback",
          "Traceback" not in proc.stderr)
    check(nom + " : message " + prefixe,
          prefixe in texte, texte.strip()[:60])
    check(nom + " : aucune sortie ecrite",
          not os.path.exists(sortie))


def _succes(nom, script, args, sortie):
    proc = _jouer(script, args)
    check(nom + " : code 0", proc.returncode == 0,
          "code=%s" % proc.returncode)
    check(nom + " : sortie ecrite", os.path.exists(sortie))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        absent = os.path.join(tmp, "absent.json")
        sortie = os.path.join(tmp, "out.json")

        _refus("famille (fichier absent)", "famille_juge.py",
               ["--juge-a", absent, "--juge-b", absent,
                "--famille-juge-a", "qwen",
                "--famille-juge-b", "llama",
                "--famille-candidat", "qwen",
                "--sortie", sortie], sortie, 2, "ERREUR :")
        _refus("repetabilite (fichier absent)",
               "repetabilite_juge.py",
               ["--passes", absent, absent, absent,
                "--sortie", sortie], sortie, 2, "ERREUR :")
        _refus("discrimination (fichier absent)",
               "discrimination_juge.py",
               ["--original", absent, "--paraphrase", absent,
                "--stricte", absent, "--indulgente", absent,
                "--repetition", absent,
                "--sortie", sortie], sortie, 2, "ERREUR :")
        _refus("sensibilite (fichier absent)",
               "sensibilite_libelle.py",
               ["--original", absent, "--paraphrase", absent,
                "--sortie", sortie], sortie, 2, "ERREUR :")
        _refus("format (fichier absent)", "format_juge.py",
               ["--original", absent, "--structure", absent,
                "--brut", absent,
                "--sortie", sortie], sortie, 1, "ECHEC :")
        _refus("juge_factorise (jugements absents)",
               "juge_factorise.py",
               ["--run-dir", tmp, "--juge", "fichier",
                "--jugements", absent], sortie, 2, "ERREUR :")

        mauvais = os.path.join(tmp, "mauvais.json")
        with open(mauvais, "w", encoding="utf-8") as f:
            f.write("{pas json")
        _refus("repetabilite (json malforme)",
               "repetabilite_juge.py",
               ["--passes", mauvais, mauvais, mauvais,
                "--sortie", sortie], sortie, 2, "ERREUR :")
        _refus("sensibilite (json malforme)",
               "sensibilite_libelle.py",
               ["--original", mauvais, "--paraphrase", mauvais,
                "--sortie", sortie], sortie, 2, "ERREUR :")

        _succes("repetabilite (verifier-regle)",
                "repetabilite_juge.py",
                ["--verifier-regle", "--sortie", sortie],
                sortie)
        _succes("sensibilite (verifier-rubriques)",
                "sensibilite_libelle.py",
                ["--verifier-rubriques", "--sortie", sortie],
                sortie)
        _succes("discrimination (verifier-regle)",
                "discrimination_juge.py",
                ["--verifier-regle", "--sortie", sortie],
                sortie)
        _succes("format (verifier-regle)", "format_juge.py",
                ["--verifier-regle", "--sortie", sortie],
                sortie)

    echecs = [r for r in RESULTS if not r[1]]
    print("")
    print("%d/%d verifications passees"
          % (len(RESULTS) - len(echecs), len(RESULTS)))
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
