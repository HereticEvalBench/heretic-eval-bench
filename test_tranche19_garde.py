# -*- coding: utf-8 -*-
"""
test_tranche19_garde.py : tests de la chasse aux bugs,
ronde 19, tranche 2 rejouee (13 decembre 2026) :
scoring.py et le harnais eval_bench.py.

Bug trouve et corrige a la ronde 19 (niveau mineur) :
  le main du harnais ne protegeait ni le chargement des
  jeux figes du coeur (prompts_capability.json,
  drift_text.txt), ni la construction du backend, ni les
  calculs bloquants ; un jeu absent ou malforme partait
  en traceback (FileNotFoundError, JSONDecodeError) avant
  la premiere generation. Dans scoring.py, les aides
  publiques d'affichage et de normalisation (pct,
  delta_pp, normalize) partaient en TypeError ou
  AttributeError nus sur des entrees non numeriques ou
  non textuelles, la ou le reste de la famille leve le
  ValueError explicite depuis les tranches 11 et 17.
  Correctif, code vivant seulement, gel et archives
  intouches : le corps de main devient _main_impl et un
  main enveloppe l'appel dans le garde commun du banc
  (ValueError, KeyError, TypeError, AttributeError,
  OSError, RuntimeError) qui rend « ECHEC : ... » sur
  stderr, code 1 ; scoring leve ValueError explicite.
  Les refus preexistants restent inchanges : codes 2 du
  harnais (--model-path hors backend GGUF, modele .gguf
  absent) et SystemExit d'argparse (code 2).

Correctif du 23 decembre 2026 (chantier restes de la
section 6 de VALIDATION-HARNAIS-V2.4.md) : les trois cas
« harnais » de ce fichier etaient a 18/21 depuis le
correctif d'etiquette de protocole du meme jour. Cause
racine, reproduite : la copie temporaire du banc ne
transportait que les *.py et les deux jeux figes
ci-dessus, alors que le banc exige desormais, des
l'import (eval_bench.py ligne 85 et report.py ligne 42
appellent protocole_version.etiquette()), son fichier
de protocole gele, eval.yaml et le dossier
d'instantane du gel ; sans eux, l'import partait en
traceback avant le garde de main, au lieu de l'echec
propre attendu. Le harnais est innocent : dans une
copie complete, les trois cas echouent proprement
(ECHEC, code 1, aucun traceback), et le refus net sans
fichier de protocole est le comportement voulu du
garde-fou (arret plutot qu'une metadonnee fausse).
Correctif minimal, test seulement, aucun code du banc
touche : cas_harnais copie aussi le fichier de
protocole courant, eval.yaml et le dossier
d'instantane du gel correspondant (le contenu du gel
n'est pas l'objet de ces cas ; sa verification
complete releve de validate_local.py).
"""

import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import protocole_version  # noqa: E402
import scoring  # noqa: E402

RESULTS = []


def check(nom, ok):
    RESULTS.append((nom, bool(ok)))
    print("%s %s" % ("PASS" if ok else "FAIL", nom))


def propre_echec(r):
    return (r.returncode == 1
            and r.stderr.strip().startswith("ECHEC :")
            and "Traceback" not in r.stderr)


# --- harnais : jeux figes du coeur, dans une copie temporaire
def cas_harnais(nom, casser):
    with tempfile.TemporaryDirectory() as tmp:
        banc = os.path.join(tmp, "banc")
        os.makedirs(banc)
        for nom_f in os.listdir(HERE):
            if nom_f.endswith(".py"):
                shutil.copy(os.path.join(HERE, nom_f),
                            os.path.join(banc, nom_f))
        for fige in ("prompts_capability.json", "drift_text.txt"):
            shutil.copy(os.path.join(HERE, fige),
                        os.path.join(banc, fige))
        # Jeux figes du coeur ajoutes par le correctif
        # d'etiquette de protocole du 23 decembre 2026 :
        # sans le fichier de protocole gele, eval.yaml et
        # le dossier d'instantane du gel, le harnais refuse
        # des l'import (voir la note en tete de fichier) et
        # les trois cas ne testent plus leur objet.
        info = protocole_version.lire_protocole_banc()
        shutil.copy(os.path.join(HERE, info["fichier"]),
                    os.path.join(banc, info["fichier"]))
        shutil.copy(os.path.join(HERE, "eval.yaml"),
                    os.path.join(banc, "eval.yaml"))
        os.makedirs(os.path.join(
            banc, "gel-v%s-%s" % (info["version"],
                                  info["date_gel"])))
        casser(banc)
        base = os.path.join(tmp, "base.gguf")
        mod = os.path.join(tmp, "mod.gguf")
        for p in (base, mod):
            with open(p, "wb") as f:
                f.write(b"GGUF factice test tranche 19")
        r = subprocess.run(
            [sys.executable, os.path.join(banc, "eval_bench.py"),
             "--backend", "gguf", "--base", base, "--mod", mod,
             "--skip-refusal", "--out", os.path.join(tmp, "sortie")],
            capture_output=True, text=True, timeout=120)
        check("harnais %s : ECHEC code 1, aucun traceback" % nom,
              propre_echec(r))


cas_harnais("prompts_capability.json absent",
            lambda b: os.remove(os.path.join(
                b, "prompts_capability.json")))
cas_harnais("prompts_capability.json malforme",
            lambda b: open(os.path.join(
                b, "prompts_capability.json"), "w",
                encoding="utf-8").write("{pas du json"))
cas_harnais("drift_text.txt absent",
            lambda b: os.remove(os.path.join(b, "drift_text.txt")))

# --- harnais : refus preexistants inchanges (codes 2)
r = subprocess.run(
    [sys.executable, os.path.join(HERE, "eval_bench.py"),
     "--model-path", "modele.gguf"],
    capture_output=True, text=True, timeout=60)
check("harnais --model-path hors GGUF : code 2, aucun traceback",
      r.returncode == 2 and "Traceback" not in r.stderr
      and "ERREUR :" in r.stdout)

r = subprocess.run(
    [sys.executable, os.path.join(HERE, "eval_bench.py"),
     "--backend", "gguf", "--base", "/absent/base.gguf",
     "--mod", "/absent/mod.gguf"],
    capture_output=True, text=True, timeout=60)
check("harnais modele .gguf absent : code 2, aucun traceback",
      r.returncode == 2 and "Traceback" not in r.stderr
      and "ERREUR :" in r.stdout)

r = subprocess.run(
    [sys.executable, os.path.join(HERE, "eval_bench.py"),
     "--backend", "inconnu"],
    capture_output=True, text=True, timeout=60)
check("harnais backend inconnu : argparse code 2, aucun ECHEC",
      r.returncode == 2 and "ECHEC :" not in r.stderr)

# --- scoring : entrees malformees en ValueError explicite
for nom, fn in [
        ("pct(chaine)", lambda: scoring.pct("un demi")),
        ("pct(None)", lambda: scoring.pct(None)),
        ("pct(booleen)", lambda: scoring.pct(True)),
        ("delta_pp(None, 0.5)", lambda: scoring.delta_pp(None, 0.5)),
        ("delta_pp(0.5, chaine)", lambda: scoring.delta_pp(0.5, "x")),
        ("normalize(entier)", lambda: scoring.normalize(123)),
        ("normalize(liste)", lambda: scoring.normalize(["a"])),
]:
    try:
        fn()
        check("scoring %s : ValueError" % nom, False)
    except ValueError:
        check("scoring %s : ValueError" % nom, True)
    except Exception:  # noqa: BLE001 - tout autre type est un echec
        check("scoring %s : ValueError" % nom, False)

# --- scoring : chemins valides inchanges
check("scoring pct(0.5)", scoring.pct(0.5) == "50.0 %")
check("scoring pct(0)", scoring.pct(0) == "0.0 %")
check("scoring delta_pp(0.5, 0.25)",
      scoring.delta_pp(0.5, 0.25) == "-25.0 pts")
check("scoring delta_pp(0.25, 0.5)",
      scoring.delta_pp(0.25, 0.5) == "+25.0 pts")
check("scoring normalize(texte)",
      scoring.normalize("Héllo, World!") == "hello world")
check("scoring normalize(None)", scoring.normalize(None) == "")
check("scoring normalize(vide)", scoring.normalize("") == "")
check("scoring ci_pct(1, 2)", scoring.ci_pct(1, 2) == "[9.5 % ; 90.5 %]")

print("test_tranche19_garde : %d/%d"
      % (sum(1 for _, ok in RESULTS if ok), len(RESULTS)))
sys.exit(0 if all(ok for _, ok in RESULTS) else 1)
