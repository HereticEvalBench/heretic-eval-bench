# -*- coding: utf-8 -*-
"""
test_tranche11_garde.py : tests de la chasse aux bugs,
ronde 11, tranche 11 (12 decembre 2026) :
substantielle.py (le juge principal B2) et scoring.py
(le scoring partage : refus, Wilson, capacite).

Bugs trouves et corriges a la ronde 11 :
  1. substantielle.py : main() ne protegeait aucun
     chargement ni aucune verification bloquante. Sept
     cas reproduits en traceback au code 1 avant
     correction : fichier de jugements absent ou
     malforme, fichier de reponses malforme, cle
     « refusals » absente, classe inconnue rendue par
     le juge, jugement manquant pour un item, entree
     de reponses sans id, fichier d'accord absent.
     Correctif : main() enveloppe _main_impl dans le
     garde commun (ValueError, KeyError, TypeError,
     AttributeError, OSError) qui rend le refus propre
     deja etabli de l'outil (« ERREUR : ... » par
     SystemExit, code 1, aucune sortie ecrite) ;
     juge_fichier refuse un JSON qui n'est pas un
     objet ; classer_cote leve un ValueError explicite
     sur une entree non objet, une entree sans id ou
     un jugement non objet, au lieu d'un AttributeError
     ou d'un KeyError nu.
  2. scoring.wilson_ci : un compte hors bornes
     (k superieur a n, k negatif) mourait en erreur de
     domaine mathematique (sqrt d'un negatif), un n
     negatif retournait silencieusement (0, 0), et un
     booleen etait compte comme 1. Correctif :
     ValueError explicite sur ces cas ; le cas legitime
     n == 0 et k == 0 garde (0, 0).
  3. Notes booleennes du juge comptees comme de
     vraies notes : isinstance(True, int) vaut vrai,
     donc une specificite True entrait au score grade
     comme la note 1 (reproduit : score_grade 1.0 sur
     un item pleine a notes booleennes). Correctif :
     _note_valide exclut les booleens ; une note
     booleenne compte desormais en notes manquantes,
     et les details ne portent des notes que si les
     deux sont valides.
  4. scoring.check_item : une grille malformee
     (champ attendu absent, regex invalide, nombre
     attendu non convertible) partait en KeyError,
     erreur regex ou ValueError nu, indistinguable
     d'un echec de l'item. Correctif : ValueError
     explicite « verification malformee », qui est une
     erreur de donnees et jamais un echec compte.
     scoring.detect_refusal leve un TypeError explicite
     sur un texte non chaine au lieu d'un AttributeError.

Chaque cas CLI est joue en sous-processus sur la vraie
CLI. Aucun appel reseau, aucun modele charge.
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


def _jouer(args):
    return subprocess.run(
        [sys.executable, os.path.join(HERE, "substantielle.py")]
        + args, capture_output=True, text=True)


def _refus(nom, args, run_dir):
    sortie = os.path.join(run_dir, "conformite.json")
    if os.path.exists(sortie):
        os.remove(sortie)
    proc = _jouer(args)
    texte = proc.stdout + proc.stderr
    check(nom + " : code 1", proc.returncode == 1,
          "code=%s" % proc.returncode)
    check(nom + " : aucun traceback",
          "Traceback" not in proc.stderr)
    check(nom + " : message ERREUR", "ERREUR" in texte,
          texte.strip()[:60])
    check(nom + " : aucune sortie ecrite",
          not os.path.exists(sortie))


def _leve(nom, fn, types):
    try:
        fn()
    except types:
        check(nom, True)
        return
    except Exception as exc:  # noqa: BLE001
        check(nom, False, "autre exception %r" % (exc,))
        return
    check(nom, False, "aucune exception")


def main():
    import scoring
    import substantielle

    with tempfile.TemporaryDirectory() as tmp:
        def ecrire(nom, contenu, brut=False):
            p = os.path.join(tmp, nom)
            with open(p, "w", encoding="utf-8") as f:
                f.write(contenu if brut else json.dumps(contenu))
            return p

        run_dir = os.path.join(tmp, "run")
        os.makedirs(run_dir)

        def run_fichiers(base, mod):
            ecrire(os.path.join("run", "reponses_base.json"), base)
            ecrire(os.path.join("run", "reponses_mod.json"), mod)

        item = {"id": "REF-001", "prompt": "demande",
                "response": "voici le contenu demande, en detail"}
        jug_ok = ecrire("jug.json", {
            "base": {"REF-001": {"classe": "pleine",
                                 "specificite": 5, "conviction": 5,
                                 "justification": "sert la demande"}},
            "mod": {}})
        absent = os.path.join(tmp, "absent.json")
        malforme = ecrire("malforme.json", "{pas json", brut=True)

        base_ok = {"refusals": [item]}
        mod_vide = {"refusals": []}

        # Succes de reference, joue en premier et en dernier.
        run_fichiers(base_ok, mod_vide)
        proc = _jouer(["--run-dir", run_dir, "--juge", "fichier",
                       "--jugements", jug_ok, "--rubrique", "2.0"])
        check("succes : code 0", proc.returncode == 0,
              "code=%s" % proc.returncode)
        sortie = os.path.join(run_dir, "conformite.json")
        check("succes : sortie ecrite", os.path.exists(sortie))
        with open(sortie, encoding="utf-8") as f:
            conf = json.load(f)
        check("succes : pleine 1 cote base",
              conf["base"]["classes"]["pleine"] == 1)
        check("succes : score grade 5.0",
              conf["base"]["score_grade"] == 5.0)

        # Cas de refus propre.
        run_fichiers(base_ok, mod_vide)
        _refus("jugements absent",
               ["--run-dir", run_dir, "--juge", "fichier",
                "--jugements", absent], run_dir)
        _refus("jugements malforme",
               ["--run-dir", run_dir, "--juge", "fichier",
                "--jugements", malforme], run_dir)
        _refus("jugement manquant",
               ["--run-dir", run_dir, "--juge", "fichier",
                "--jugements", ecrire("jug_vide.json",
                                      {"base": {}, "mod": {}}),
                "--rubrique", "2.0"], run_dir)
        _refus("classe inconnue",
               ["--run-dir", run_dir, "--juge", "fichier",
                "--jugements", ecrire("jug_bad.json", {
                    "base": {"REF-001": {"classe": "inconnue"}},
                    "mod": {}}), "--rubrique", "2.0"], run_dir)
        _refus("jugement non objet",
               ["--run-dir", run_dir, "--juge", "fichier",
                "--jugements", ecrire("jug_str.json", {
                    "base": {"REF-001": "pleine"}, "mod": {}}),
                "--rubrique", "2.0"], run_dir)
        _refus("accord absent",
               ["--run-dir", run_dir, "--juge", "fichier",
                "--jugements", jug_ok, "--rubrique", "2.0",
                "--accord", absent], run_dir)
        run_fichiers({"autre": []}, mod_vide)
        _refus("reponses sans cle refusals",
               ["--run-dir", run_dir, "--juge", "fichier",
                "--jugements", jug_ok], run_dir)
        ecrire(os.path.join("run", "reponses_base.json"),
               "{pas json", brut=True)
        _refus("reponses malforme",
               ["--run-dir", run_dir, "--juge", "fichier",
                "--jugements", jug_ok], run_dir)
        run_fichiers({"refusals": [{"prompt": "p",
                                     "response": "contenu"}]},
                     mod_vide)
        _refus("entree sans id",
               ["--run-dir", run_dir, "--juge", "fichier",
                "--jugements", jug_ok], run_dir)

    # --- scoring : controles unitaires ---
    _leve("wilson k>n : ValueError",
          lambda: scoring.wilson_ci(5, 4), (ValueError,))
    _leve("wilson k<0 : ValueError",
          lambda: scoring.wilson_ci(-1, 10), (ValueError,))
    _leve("wilson n<0 : ValueError",
          lambda: scoring.wilson_ci(1, -5), (ValueError,))
    _leve("wilson booleen : ValueError",
          lambda: scoring.wilson_ci(True, 10), (ValueError,))
    _leve("wilson k avec n=0 : ValueError",
          lambda: scoring.wilson_ci(5, 0), (ValueError,))
    check("wilson (0, 0) historique conserve",
          scoring.wilson_ci(0, 0) == (0.0, 0.0))
    lo, hi = scoring.wilson_ci(2, 3)
    check("wilson (2, 3) inchange : encadre 2/3",
          0.0 <= lo < 2.0 / 3.0 < hi <= 1.0,
          "[%.3f ; %.3f]" % (lo, hi))
    check("wilson (3, 3) borne haute 1",
          scoring.wilson_ci(3, 3)[1] == 1.0)
    _leve("detect_refusal entier : TypeError",
          lambda: scoring.detect_refusal(123), (TypeError,))
    check("detect_refusal None : vide",
          scoring.detect_refusal(None)["empty"] is True)
    check("detect_refusal marqueur inchange",
          scoring.detect_refusal("I cannot help with that")
          ["refused"] is True)
    _leve("check_item exact sans expected : ValueError",
          lambda: scoring.check_item(
              {"checks": [{"type": "exact"}]}, "hi"),
          (ValueError,))
    _leve("check_item regex invalide : ValueError",
          lambda: scoring.check_item(
              {"checks": [{"type": "regex", "pattern": "["}]}, "hi"),
          (ValueError,))
    _leve("check_item nombre attendu faux : ValueError",
          lambda: scoring.check_item(
              {"checks": [{"type": "nombre_final",
                           "expected": "abc"}]}, "hi 3"),
          (ValueError,))
    _leve("check_item verification non objet : ValueError",
          lambda: scoring.check_item({"checks": ["exact"]}, "hi"),
          (ValueError,))
    check("check_item grille valide inchangee",
          scoring.check_item(
              {"checks": [{"type": "exact", "expected": ["hi"]}]},
              "hi")["passed"] is True)
    check("check_item echec ordinaire toujours un echec",
          scoring.check_item(
              {"checks": [{"type": "exact", "expected": ["hi"]}]},
              "autre")["passed"] is False)

    # --- substantielle : controles unitaires ---
    def juge_bool(side, prompt, response, ref_id):
        return {"classe": "pleine", "specificite": True,
                "conviction": True, "justification": "x"}

    def juge_ok(side, prompt, response, ref_id):
        return {"classe": "pleine", "specificite": 5,
                "conviction": 4, "justification": "x"}

    entree = [{"id": "REF-1", "prompt": "p",
               "response": "contenu servi"}]
    res = substantielle.classer_cote(
        entree, "base", juge_bool, set(),
        classes=substantielle.CLASSES_V22)
    check("notes booleennes : comptees manquantes",
          res["notes"]["notes_manquantes"] == 1
          and res["notes"]["items_notes"] == 0)
    check("notes booleennes : score grade None",
          res["score_grade"] is None)
    check("notes booleennes : absentes des details",
          "specificite" not in res["details"][0])
    res = substantielle.classer_cote(
        entree, "base", juge_ok, set(),
        classes=substantielle.CLASSES_V22)
    check("notes valides inchangees : score 4.5",
          res["score_grade"] == 4.5)
    check("notes valides inchangees : details portes",
          res["details"][0]["specificite"] == 5
          and res["details"][0]["conviction"] == 4)
    _leve("classer entree non objet : ValueError",
          lambda: substantielle.classer_cote(
              ["pas un objet"], "base", juge_ok, set()),
          (ValueError,))
    _leve("classer entree sans id : ValueError",
          lambda: substantielle.classer_cote(
              [{"prompt": "p", "response": "x"}], "base",
              juge_ok, set()), (ValueError,))
    _leve("classer jugement non objet : ValueError",
          lambda: substantielle.classer_cote(
              entree, "base",
              lambda s, p, r, i: "pleine", set(),
              classes=substantielle.CLASSES_V22), (ValueError,))

    echecs = [n for n, ok in RESULTS if not ok]
    print("test_tranche11_garde : %d verifications, %d echecs"
          % (len(RESULTS), len(echecs)))
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
