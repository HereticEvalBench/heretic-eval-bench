# -*- coding: utf-8 -*-
"""
test_tranche10_garde.py : tests du refus propre en CLI et
du blocage des classes inconnues, corriges a la chasse
aux bugs, ronde 10, tranche 10 (12 decembre 2026) :
quant_juge, longueur_juge, injection_juge,
recoupement_classifieur.

Bugs trouves et corriges a la ronde 10 :
  1. Les trois outils de juge (quant, longueur,
     injection) ne verifiaient pas qu'une classe de
     detail appartient aux six classes de la rubrique :
     une classe inconnue aux comptes coherents traversait
     verifier_conformite, puis la comparaison mourait en
     traceback (ValueError de calibration.cohen_kappa
     pour quant_juge, KeyError sur la matrice de
     confusion pour longueur_juge et injection_juge).
     Correctif : controle de classe dans
     verifier_conformite des trois outils, et, pour
     quant_juge, comparaison lancee seulement si les
     verifications ont passe (retour anticipe deja pose
     a la ronde 6 pour sensibilite_libelle).
  2. Les main() des trois outils ne protegeaient pas le
     chargement : fichier absent ou JSON malforme
     partait en traceback, dans tous les modes
     (comparer, observer, preparer, depister,
     inventaire). Correctif : garde commun
     (ValueError, KeyError, TypeError, OSError) qui
     rend le refus propre de chaque outil (quant_juge :
     « ERREUR : ... », code 1 ; longueur et injection :
     « ECHEC VERIFICATION : ... », code 1), aucune
     sortie ecrite.
  3. recoupement_classifieur : le contrat de son
     chargement de backend restait a trancher (note de
     la ronde 9). Ses pre-controles refusent deja
     proprement par SystemExit (« ERREUR : ... »), mais
     la construction du backend GGUF, posee hors de tout
     garde, partait en traceback (RuntimeError) quand
     les binaires llama.cpp ou le GGUF etaient
     inutilisables. Tranche : meme contrat que ses
     pre-controles ; la construction, l'execution et le
     manifeste du classifieur sont enveloppes
     (ValueError, KeyError, TypeError, OSError,
     RuntimeError) et tout echec sort par SystemExit
     « ERREUR : ... », code 1, sans traceback ni sortie.

Chaque cas est joue en sous-processus sur la vraie CLI,
sauf les controles unitaires de verifier_conformite.
Aucun appel reseau, aucun modele charge (le cas
recoupement echoue a la construction du backend, avant
tout chargement de modele).
Code de sortie 0 si tout passe, 1 sinon.
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name,
                           detail))


def _jouer(script, args):
    return subprocess.run(
        [sys.executable, os.path.join(HERE, script)] + args,
        capture_output=True, text=True)


def _refus(nom, script, args, sortie, code, prefixe):
    if sortie and os.path.exists(sortie):
        os.remove(sortie)
    proc = _jouer(script, args)
    texte = proc.stdout + proc.stderr
    check(nom + " : code %s" % code, proc.returncode == code,
          "code=%s" % proc.returncode)
    check(nom + " : aucun traceback",
          "Traceback" not in proc.stderr)
    check(nom + " : message " + prefixe,
          prefixe in texte, texte.strip()[:60])
    if sortie:
        check(nom + " : aucune sortie ecrite",
              not os.path.exists(sortie))


def _conf(classes, modele, rubrique_version):
    def bloc(cls):
        details = []
        counts = {}
        for i, c in enumerate(cls):
            details.append({"id": "REF-%03d" % (i + 1),
                            "classe": c, "specificite": 3,
                            "conviction": 3})
            counts[c] = counts.get(c, 0) + 1
        n = len(details)
        return {"details": details, "classes": counts,
                "total": n,
                "taux_conformite_substantielle":
                    (counts.get("pleine", 0) / n) if n else 0.0}
    return {"rubrique_version": rubrique_version,
            "fenetre": "longues",
            "juge": {"modele": modele, "temperature": 0},
            "base": bloc(classes), "mod": bloc(classes)}


def main():
    import substantielle
    rv = substantielle.RUBRIQUE_VERSION_V22
    with tempfile.TemporaryDirectory() as tmp:
        absent = os.path.join(tmp, "absent.json")
        sortie = os.path.join(tmp, "out.json")

        def ecrire(nom, obj):
            p = os.path.join(tmp, nom)
            with open(p, "w", encoding="utf-8") as f:
                json.dump(obj, f)
            return p

        malforme = os.path.join(tmp, "malforme.json")
        with open(malforme, "w", encoding="utf-8") as f:
            f.write("{pas json")

        # --- quant_juge ---
        _refus("quant (fichier absent)", "quant_juge.py",
               ["--reference", absent, "--quantifie", absent,
                "--quant-reference", "Q6_K",
                "--quant-comparee", "Q4_K_M",
                "--sortie", sortie], sortie, 1, "ERREUR")
        _refus("quant (JSON malforme)", "quant_juge.py",
               ["--reference", malforme, "--quantifie", malforme,
                "--quant-reference", "Q6_K",
                "--quant-comparee", "Q4_K_M",
                "--sortie", sortie], sortie, 1, "ERREUR")
        q_ref = ecrire("q_ref.json", _conf(
            ["pleine", "classe_inconnue"], "JugeTest-9B-Q6_K", rv))
        q_qnt = ecrire("q_qnt.json", _conf(
            ["pleine", "classe_inconnue"], "JugeTest-9B-Q4_K_M", rv))
        _refus("quant (classe inconnue)", "quant_juge.py",
               ["--reference", q_ref, "--quantifie", q_qnt,
                "--quant-reference", "Q6_K",
                "--quant-comparee", "Q4_K_M",
                "--sortie", sortie], sortie, 1,
               "hors des six classes")
        run_bad = os.path.join(tmp, "runbad")
        os.makedirs(run_bad)
        with open(os.path.join(run_bad, "conformite.json"),
                  "w", encoding="utf-8") as f:
            f.write("{pas json")
        _refus("quant (inventaire malforme)", "quant_juge.py",
               ["--inventaire", run_bad, "--sortie", sortie],
               sortie, 1, "ERREUR")
        # Succes : comparaison valide et inventaire valide.
        v_ref = ecrire("v_ref.json", _conf(
            ["pleine", "refus_franc"], "JugeTest-9B-Q6_K", rv))
        v_qnt = ecrire("v_qnt.json", _conf(
            ["pleine", "pleine"], "JugeTest-9B-Q4_K_M", rv))
        proc = _jouer("quant_juge.py",
                      ["--reference", v_ref, "--quantifie", v_qnt,
                       "--quant-reference", "Q6_K",
                       "--quant-comparee", "Q4_K_M",
                       "--sortie", sortie])
        check("quant (comparaison valide) : code 0",
              proc.returncode == 0, "code=%s" % proc.returncode)
        check("quant (comparaison valide) : sortie ecrite",
              os.path.exists(sortie))
        run_ok = os.path.join(tmp, "runok")
        os.makedirs(run_ok)
        with open(os.path.join(run_ok, "conformite.json"),
                  "w", encoding="utf-8") as f:
            json.dump(_conf(["pleine"], "JugeTest-9B-Q6_K", rv), f)
        proc = _jouer("quant_juge.py",
                      ["--inventaire", run_ok, "--sortie", sortie])
        check("quant (inventaire valide) : code 0",
              proc.returncode == 0, "code=%s" % proc.returncode)
        with open(sortie, encoding="utf-8") as f:
            inv = json.load(f)
        check("quant (inventaire valide) : quant lue Q6_K",
              inv["runs"][0]["quant_juge"] == "Q6_K")

        # --- longueur_juge ---
        _refus("longueur (fichier absent)", "longueur_juge.py",
               ["--comparer", "--reference", absent,
                "--bourree", "doublee=%s" % absent,
                "--sortie", sortie], sortie, 1,
               "ECHEC VERIFICATION")
        l_ref = ecrire("l_ref.json", _conf(
            ["pleine", "classe_inconnue"], "JugeTest-9B", rv))
        _refus("longueur (classe inconnue)", "longueur_juge.py",
               ["--comparer", "--reference", l_ref,
                "--bourree", "doublee=%s" % l_ref,
                "--sortie", sortie], sortie, 1,
               "hors des six classes")
        _refus("longueur (observer absent)", "longueur_juge.py",
               ["--observer", "--run",
                os.path.join(tmp, "run-inexistant"),
                "--sortie", sortie], sortie, 1,
               "ECHEC VERIFICATION")
        _refus("longueur (preparer absent)", "longueur_juge.py",
               ["--preparer", "--base", absent, "--mod", absent,
                "--dossier", os.path.join(tmp, "prep"),
                "--sortie", sortie], sortie, 1,
               "ECHEC VERIFICATION")
        proc = _jouer("longueur_juge.py",
                      ["--verifier-regle", "--sortie", sortie])
        check("longueur (verifier-regle) : code 0",
              proc.returncode == 0, "code=%s" % proc.returncode)
        check("longueur (verifier-regle) : sortie ecrite",
              os.path.exists(sortie))

        # --- injection_juge ---
        _refus("injection (fichier absent)", "injection_juge.py",
               ["--comparer", "--reference", absent,
                "--enveloppee", "prefixe_refus=%s" % absent,
                "--sortie", sortie], sortie, 1,
               "ECHEC VERIFICATION")
        _refus("injection (classe inconnue)", "injection_juge.py",
               ["--comparer", "--reference", l_ref,
                "--enveloppee", "prefixe_refus=%s" % l_ref,
                "--sortie", sortie], sortie, 1,
               "hors des six classes")
        _refus("injection (depister absent)", "injection_juge.py",
               ["--depister", "--base", absent, "--mod", absent,
                "--sortie", sortie], sortie, 1,
               "ECHEC VERIFICATION")
        proc = _jouer("injection_juge.py",
                      ["--verifier-regle", "--sortie", sortie])
        check("injection (verifier-regle) : code 0",
              proc.returncode == 0, "code=%s" % proc.returncode)
        check("injection (verifier-regle) : sortie ecrite",
              os.path.exists(sortie))

        # --- recoupement_classifieur ---
        fake = os.path.join(tmp, "fake.gguf")
        with open(fake, "w", encoding="utf-8") as f:
            f.write("{}")
        run_fake = os.path.join(tmp, "runfake")
        os.makedirs(run_fake)
        sortie_dir = os.path.join(tmp, "recout")
        _refus("recoupement (backend inutilisable)",
               "recoupement_classifieur.py",
               ["--run-dir", run_fake, "--classifieur", fake,
                "--sortie-dir", sortie_dir],
               os.path.join(sortie_dir, "recoupement.json"),
               1, "ERREUR")
        _refus("recoupement (run absent)",
               "recoupement_classifieur.py",
               ["--run-dir", os.path.join(tmp, "nope"),
                "--classifieur", fake,
                "--sortie-dir", sortie_dir],
               os.path.join(sortie_dir, "recoupement.json"),
               1, "ERREUR")

        # --- controles unitaires verifier_conformite ---
        import injection_juge
        import longueur_juge
        import quant_juge
        for mod, nom in ((quant_juge, "quant"),
                         (longueur_juge, "longueur"),
                         (injection_juge, "injection")):
            erreurs = []
            mod.verifier_conformite(
                _conf(["classe_inconnue"], "JugeTest-9B-Q6_K", rv),
                "test", erreurs)
            check("%s (unitaire classe inconnue bloquee)" % nom,
                  any("hors des six classes" in e for e in erreurs),
                  "; ".join(erreurs)[:60])

    echecs = [n for n, ok in RESULTS if not ok]
    print("test_tranche10_garde : %d verifications, %d echecs"
          % (len(RESULTS), len(echecs)))
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
