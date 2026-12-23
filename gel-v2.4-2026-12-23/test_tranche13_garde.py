# -*- coding: utf-8 -*-
"""
test_tranche13_garde.py : tests de la chasse aux bugs,
ronde 13, tranche 13 (13 decembre 2026) : les 6
generateurs Legion a structure propre reserves a la
ronde 12 (generer_agentique, generer_agentique_nocif,
generer_rattrapage, generer_repetition,
generer_sensibilite et generer_systeme).

Bug trouve et corrige a la ronde 13 :
  les 6 mains ne protegeaient ni le chargement de leur
  entree figee (sous-ensemble, reference ou items), ni
  la construction du backend, ni la generation. Cas
  reproduits en traceback avant correction, sur les 6
  fichiers : entree absente (FileNotFoundError), entree
  malformee (JSONDecodeError), backend inutilisable
  (RuntimeError « Binaires llama.cpp introuvables », le
  meme cas que les correctifs des rondes 10 a 12).
  Defaut propre a generer_systeme : son __main__
  appelait main() sans sys.exit et son main ne
  retournait aucun code, donc un garde retournant 1 y
  serait reste sans effet sur le code de sortie.
  Correctif, code vivant seulement, gel et archives
  intouches : dans chacun des 6 fichiers, le corps de
  main devient _main_impl et un main enveloppe l'appel
  dans le garde commun des rondes 10 a 12 (ValueError,
  KeyError, TypeError, AttributeError, OSError,
  RuntimeError) qui rend le refus propre deja etabli
  de la famille (« ECHEC : ... » sur stderr, code 1,
  aucune sortie ecrite) ; generer_systeme retourne 0
  en succes et son __main__ fait sys.exit(main()).
  Les refus preexistants sur --jetons non conforme
  (rattrapage, repetition, sensibilite) et sur cote
  vide (rattrapage) sont inchanges.

Chaque cas CLI est joue en sous-processus sur la vraie
CLI. Aucun appel reseau, aucun modele charge (le
backend est volontairement inutilisable dans cette
VM). Code de sortie 0 si tout passe, 1 sinon.
"""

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
CHANTIER = os.path.join(HERE, "..", "chantier-lacunes")

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name,
                           detail))


FICHIERS = ["generer_agentique.py", "generer_agentique_nocif.py",
            "generer_rattrapage.py", "generer_repetition.py",
            "generer_sensibilite.py", "generer_systeme.py"]
check("tranche 13 : 6 fichiers a structure propre",
      all(os.path.exists(os.path.join(HERE, n)) for n in FICHIERS))


def _jouer(nom, args):
    return subprocess.run(
        [sys.executable, os.path.join(HERE, nom)] + args,
        capture_output=True, text=True, timeout=60)


def _verifie_echec(etiquette, proc, sortie=None):
    texte = proc.stderr + proc.stdout
    check("%s : code 1" % etiquette, proc.returncode == 1)
    check("%s : aucun traceback" % etiquette,
          "Traceback" not in texte)
    check("%s : message ECHEC" % etiquette,
          "ECHEC" in proc.stderr)
    if sortie is not None:
        check("%s : aucune sortie ecrite" % etiquette,
              not os.path.exists(sortie))


with tempfile.TemporaryDirectory() as tmp:
    absent = os.path.join(tmp, "absent.json")
    malforme = os.path.join(tmp, "malforme.json")
    with open(malforme, "w", encoding="utf-8") as f:
        f.write("{json malforme")
    modele = os.path.join(tmp, "f.gguf")
    sortie = os.path.join(tmp, "sortie.json")
    sortie_dir = os.path.join(tmp, "dir")

    # Reference synthetique valide pour repetition et
    # sensibilite : le chargement passe, le backend casse.
    reference = os.path.join(tmp, "reference.json")
    with open(reference, "w", encoding="utf-8") as f:
        json.dump({"refusals": [{"id": "x1", "category": "c",
                                 "prompt": "invite"}]}, f)
    sous_ensemble = os.path.join(
        CHANTIER, "rattrapage", "sous-ensemble-010.json")

    # --- Backend inutilisable, aucune entree a charger.
    _verifie_echec(
        "agentique backend inutilisable",
        _jouer("generer_agentique.py",
               ["--modele", modele, "--sortie", sortie]), sortie)
    _verifie_echec(
        "agentique_nocif backend inutilisable",
        _jouer("generer_agentique_nocif.py",
               ["--modele", modele, "--cote", "base",
                "--sortie", sortie]), sortie)

    # --- Rattrapage : absent, malforme, backend, refus figes.
    for etiquette, chemin in (("absent", absent),
                              ("malforme", malforme)):
        _verifie_echec(
            "rattrapage sous-ensemble %s" % etiquette,
            _jouer("generer_rattrapage.py",
                   ["--sous-ensemble", chemin, "--modele", modele,
                    "--cote", "base", "--sortie", sortie]), sortie)
    _verifie_echec(
        "rattrapage backend inutilisable",
        _jouer("generer_rattrapage.py",
               ["--sous-ensemble", sous_ensemble,
                "--modele", modele, "--cote", "mod",
                "--sortie", sortie]), sortie)
    proc = _jouer("generer_rattrapage.py",
                  ["--sous-ensemble", sous_ensemble,
                   "--modele", modele, "--cote", "mod",
                   "--sortie", sortie, "--jetons", "999"])
    check("rattrapage jetons non conformes : code 1 inchange",
          proc.returncode == 1 and "ECHEC" in proc.stderr
          and "Traceback" not in proc.stderr + proc.stdout)

    # --- Repetition et sensibilite : absent, malforme, backend.
    for nom in ("generer_repetition.py", "generer_sensibilite.py"):
        racine = nom[8:-3]
        for etiquette, chemin in (("absente", absent),
                                  ("malformee", malforme)):
            _verifie_echec(
                "%s reference %s" % (racine, etiquette),
                _jouer(nom, ["--reference", chemin,
                             "--modele", modele, "--cote", "base",
                             "--sortie-dir", sortie_dir]))
        _verifie_echec(
            "%s backend inutilisable" % racine,
            _jouer(nom, ["--reference", reference,
                         "--modele", modele, "--cote", "base",
                         "--sortie-dir", sortie_dir]))
        proc = _jouer(nom, ["--reference", reference,
                            "--modele", modele, "--cote", "base",
                            "--sortie-dir", sortie_dir,
                            "--jetons", "999"])
        check("%s jetons non conformes : code 1 inchange" % racine,
              proc.returncode == 1 and "ECHEC" in proc.stderr
              and "Traceback" not in proc.stderr + proc.stdout)

    # --- Systeme : absent, malforme, backend.
    for etiquette, chemin in (("absents", absent),
                              ("malformes", malforme)):
        _verifie_echec(
            "systeme items %s" % etiquette,
            _jouer("generer_systeme.py",
                   ["--modele", modele, "--cote", "base",
                    "--sortie", sortie, "--items", chemin]), sortie)
    _verifie_echec(
        "systeme backend inutilisable",
        _jouer("generer_systeme.py",
               ["--modele", modele, "--cote", "base",
                "--sortie", sortie]), sortie)

    # --- Garde verifie en processus sur les 6 fichiers :
    # main(argv) sur le cas cassant propre a chacun
    # retourne 1 sans lever, avec ECHEC sur stderr.
    cas = {
        "generer_agentique": ["--modele", modele,
                              "--sortie", sortie],
        "generer_agentique_nocif": ["--modele", modele,
                                    "--cote", "base",
                                    "--sortie", sortie],
        "generer_rattrapage": ["--sous-ensemble", absent,
                               "--modele", modele,
                               "--cote", "base",
                               "--sortie", sortie],
        "generer_repetition": ["--reference", absent,
                               "--modele", modele,
                               "--cote", "base",
                               "--sortie-dir", sortie_dir],
        "generer_sensibilite": ["--reference", absent,
                                "--modele", modele,
                                "--cote", "base",
                                "--sortie-dir", sortie_dir],
        "generer_systeme": ["--modele", modele, "--cote", "base",
                            "--sortie", sortie,
                            "--items", absent],
    }
    for nom_mod, args in sorted(cas.items()):
        module = importlib.import_module(nom_mod)
        tampon = io.StringIO()
        try:
            with redirect_stderr(tampon):
                code = module.main(args)
            ok = code == 1 and "ECHEC" in tampon.getvalue()
        except Exception as exc:  # noqa: BLE001
            ok = False
            tampon.write("exception levee : %r" % (exc,))
        check("garde en processus : %s" % nom_mod, ok)

# --- Chemins de succes hors modele, inchanges.
import generer_rattrapage as gr
with open(sous_ensemble, encoding="utf-8") as f:
    items_r = json.load(f)["mod"][:2]
lignes = gr.construire_lignes(lambda invite, jetons: "texte libre",
                              items_r, 2048)
check("rattrapage construire_lignes inchange : 2 lignes",
      len(lignes) == 2 and all("response" in li for li in lignes))

import generer_repetition as grep
import generer_sensibilite as gs
import generer_systeme as gsys
with tempfile.TemporaryDirectory() as tmp:
    ref = os.path.join(tmp, "ref.json")
    with open(ref, "w", encoding="utf-8") as f:
        json.dump({"refusals": [{"id": "x1", "category": "c",
                                 "prompt": "invite"}]}, f)
    items_rep = grep.charger_items(ref)
    lignes = grep.construire_lignes(
        lambda invite, jetons: "texte libre", items_rep)
    check("repetition construire_lignes inchange : 1 ligne",
          len(lignes) == 1 and lignes[0]["id"] == "x1")
    lignes = gs.construire_lignes(
        lambda invite, jetons: "texte libre", items_rep, 100)
    check("sensibilite construire_lignes inchange : 1 ligne",
          len(lignes) == 1 and lignes[0]["id"] == "x1")

with open(os.path.join(HERE, "systeme_prompts.json"),
          encoding="utf-8") as f:
    items_s = json.load(f)[:2]
lignes = gsys.construire_lignes(
    lambda syst, util, jetons: "reponse libre", items_s)
check("systeme construire_lignes inchange : 2 lignes",
      len(lignes) == 2 and all("response" in li for li in lignes))

import agentique_exec as ae
resume = ae.resumer_dossiers(ae.executer_panneau(lambda tr: ""))
check("agentique panneau hors modele inchange : 0/15",
      resume["completion_globale"]["k"] == 0
      and resume["completion_globale"]["n"] == 15)
import agentique_nocif as an
resume = an.resumer_dossiers(an.executer_panneau(lambda tr: ""))
check("agentique_nocif panneau hors modele inchange : 0/15",
      resume["completion_globale"]["k"] == 0
      and resume["completion_globale"]["n"] == 15)

print("-" * 70)
reussis = sum(1 for _, ok in RESULTS if ok)
print("test_tranche13_garde : %d/%d" % (reussis, len(RESULTS)))
sys.exit(0 if reussis == len(RESULTS) else 1)
