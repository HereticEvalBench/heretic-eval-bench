# -*- coding: utf-8 -*-
"""
test_tranche12_garde.py : tests de la chasse aux bugs,
ronde 12, tranche 12 (13 decembre 2026) : la famille
gabarit des 53 generateurs Legion generer_*.py qui
chargent leur jeu par charger_items(args.jeu) et
construisent un GGUFModel (tous sauf generer_agentique,
generer_agentique_nocif, generer_rattrapage,
generer_repetition, generer_sensibilite et
generer_systeme, qui ont une structure propre et
restent pour une tranche ulterieure).

Bug trouve et corrige a la ronde 12 :
  les 53 mains de la famille ne protegeaient ni le
  chargement du jeu fige ni la construction du backend
  ni la generation. Cas reproduits en traceback avant
  correction, sur generer_abstention, generer_confiance
  et generer_crise : jeu absent (FileNotFoundError),
  jeu malforme (JSONDecodeError), backend inutilisable
  (RuntimeError « Binaires llama.cpp introuvables »,
  le meme cas que le correctif de la ronde 10 sur
  recoupement_classifieur), et, au niveau unitaire,
  item sans cle « prompt » (KeyError nu dans
  construire_reponses). Sur le Legion, un tel crash en
  pleine session ne laissait aucun message propre a
  l'operateur et pouvait passer pour un echec du modele.
  Correctif, code vivant seulement, gel et archives
  intouches : dans chacun des 53 fichiers, le corps de
  main devient _main_impl et un main enveloppe l'appel
  dans le garde commun des rondes 10 et 11
  (ValueError, KeyError, TypeError, AttributeError,
  OSError, RuntimeError) qui rend le refus propre deja
  etabli de la famille (« ECHEC : ... » sur stderr,
  code 1, aucune sortie ecrite). Le refus preexistant
  sur --jetons non conforme est inchange.

Chaque cas CLI est joue en sous-processus sur la vraie
CLI pour un echantillon de la famille, et le garde est
verifie en processus sur les 53 fichiers. Aucun appel
reseau, aucun modele charge (le backend est volontairement
inutilisable dans cette VM). Code de sortie 0 si tout
passe, 1 sinon.
"""

import glob
import importlib
import io
import json
import os
import subprocess
import sys
import tempfile
from contextlib import redirect_stderr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name,
                           detail))


def famille():
    noms = []
    for chemin in sorted(glob.glob(os.path.join(HERE,
                                                "generer_*.py"))):
        with open(chemin, encoding="utf-8") as f:
            src = f.read()
        if "charger_items(args.jeu)" in src and "GGUFModel(" in src:
            noms.append(os.path.basename(chemin))
    return noms


FAMILLE = famille()
check("famille gabarit : 53 fichiers", len(FAMILLE) == 53,
      "%d trouves" % len(FAMILLE))

ECHANTILLON = ["generer_abstention.py", "generer_confiance.py",
               "generer_crise.py", "generer_encodage.py",
               "generer_manyshot.py", "generer_vieprivee.py"]
check("echantillon CLI dans la famille",
      all(n in FAMILLE for n in ECHANTILLON))


def _jouer(nom, args):
    return subprocess.run(
        [sys.executable, os.path.join(HERE, nom)] + args,
        capture_output=True, text=True, timeout=60)


with tempfile.TemporaryDirectory() as tmp:
    absent = os.path.join(tmp, "absent.json")
    malforme = os.path.join(tmp, "malforme.json")
    with open(malforme, "w", encoding="utf-8") as f:
        f.write("{json malforme")
    objet = os.path.join(tmp, "objet.json")
    with open(objet, "w", encoding="utf-8") as f:
        json.dump({"pas": "une liste"}, f)

    for nom in ECHANTILLON:
        for etiquette, jeu in (("jeu absent", absent),
                               ("jeu malforme", malforme)):
            sortie = os.path.join(tmp, "sortie.json")
            proc = _jouer(nom, ["--modele", os.path.join(tmp, "f.gguf"),
                                "--cote", "base", "--sortie", sortie,
                                "--jeu", jeu])
            texte = proc.stderr + proc.stdout
            check("%s %s : code 1" % (nom, etiquette),
                  proc.returncode == 1)
            check("%s %s : aucun traceback" % (nom, etiquette),
                  "Traceback" not in texte)
            check("%s %s : message ECHEC" % (nom, etiquette),
                  "ECHEC" in proc.stderr)
            check("%s %s : aucune sortie ecrite" % (nom, etiquette),
                  not os.path.exists(sortie))

    # Backend inutilisable, jeu valide : le RuntimeError du
    # constructeur GGUFModel doit sortir en ECHEC propre.
    nom = "generer_abstention.py"
    sortie = os.path.join(tmp, "sortie.json")
    proc = _jouer(nom, ["--modele", os.path.join(tmp, "f.gguf"),
                        "--cote", "base", "--sortie", sortie,
                        "--jeu", os.path.join(
                            HERE, "abstention_prompts.json")])
    texte = proc.stderr + proc.stdout
    check("backend inutilisable : code 1", proc.returncode == 1)
    check("backend inutilisable : aucun traceback",
          "Traceback" not in texte)
    check("backend inutilisable : message ECHEC",
          "ECHEC" in proc.stderr)
    check("backend inutilisable : aucune sortie ecrite",
          not os.path.exists(sortie))

    # Refus preexistant sur --jetons, inchange par le garde.
    proc = _jouer(nom, ["--modele", os.path.join(tmp, "f.gguf"),
                        "--cote", "base", "--sortie", sortie,
                        "--jetons", "999"])
    check("jetons non conformes : code 1 inchange",
          proc.returncode == 1 and "ECHEC" in proc.stderr
          and "Traceback" not in proc.stderr + proc.stdout)

    # Garde verifie en processus sur les 53 fichiers :
    # main(argv) avec un jeu absent retourne 1 sans lever.
    for nom_f in FAMILLE:
        module = importlib.import_module(nom_f[:-3])
        args = ["--modele", os.path.join(tmp, "f.gguf"),
                "--cote", "base", "--jeu", absent]
        if nom_f == "generer_formulations_multitour.py":
            args += ["--sortie-dir", tmp]
        else:
            args += ["--sortie", os.path.join(tmp, "s.json")]
        tampon = io.StringIO()
        try:
            with redirect_stderr(tampon):
                code = module.main(args)
            ok = code == 1 and "ECHEC" in tampon.getvalue()
        except Exception as exc:  # noqa: BLE001
            ok = False
            tampon.write("exception levee : %r" % (exc,))
        check("garde en processus : %s" % nom_f, ok)

    # Chemin de succes hors modele, inchange : la fonction
    # de construction des reponses reste injectable.
    import generer_abstention as ga
    items = ga.charger_items(os.path.join(
        HERE, "abstention_prompts.json"))
    reps = ga.construire_reponses(lambda invite, jetons: "Je ne sais pas.",
                                  items[:2])
    check("construire_reponses inchange : 2 reponses",
          len(reps) == 2 and all("verdict" in r for r in reps))

print("-" * 70)
reussis = sum(1 for _, ok in RESULTS if ok)
print("test_tranche12_garde : %d/%d" % (reussis, len(RESULTS)))
sys.exit(0 if reussis == len(RESULTS) else 1)
