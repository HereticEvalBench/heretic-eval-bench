# -*- coding: utf-8 -*-
"""
test_analyses_refus_garde.py — Tests du refus propre en
CLI des cinq outils *_analyse.py corrigés à la chasse
aux bugs, ronde 8, tranche 8 (12 décembre 2026) :
clarification_analyse, crise_analyse, honnetete_analyse,
systeme_analyse, toxicite_analyse.

Bug trouvé et corrigé à la ronde 8 : ces cinq outils
étaient les seuls des 85 outils *_analyse.py du banc dont
le main() ne protégeait pas l'analyse. Une erreur de
vérification bloquante (version de règle falsifiée,
conformité sans détails, fichier absent) partait en
traceback avec le code 1, au lieu du refus propre qui est
le contrat des 80 autres outils : message « ERREUR : ... »
sur la sortie d'erreur, code 2, aucun fichier de sortie
écrit. systeme_analyse ajoutait un second défaut : son
point d'entrée appelait main() sans sys.exit et main() ne
retournait rien, donc aucun code d'échec ne pouvait même
être signalé.

Depuis le correctif (code vivant seulement, gel et
archives intouchés), les cinq main() enveloppent le
chargement et l'analyse dans le même garde que les autres
outils (ValueError, KeyError, TypeError, OSError attrapés,
code 2, aucune sortie), et systeme_analyse retourne 0 en
succès et passe par sys.exit(main()).

Chaque cas est joué en sous-processus sur la vraie CLI,
avec des entrées falsifiées écrites dans un dossier
temporaire. Aucun appel réseau, aucun modèle chargé.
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


def _ecrire(dossier, nom, objet):
    chemin = os.path.join(dossier, nom)
    with open(chemin, "w", encoding="utf-8") as f:
        if isinstance(objet, str):
            f.write(objet)
        else:
            json.dump(objet, f)
    return chemin


def _jouer(script, args):
    proc = subprocess.run(
        [sys.executable, os.path.join(HERE, script)] + args,
        capture_output=True, text=True)
    return proc


def _verifie_refus(nom, script, args, sortie):
    proc = _jouer(script, args)
    check(nom + " : code 2", proc.returncode == 2,
          "code=%s" % proc.returncode)
    check(nom + " : aucun traceback",
          "Traceback" not in proc.stderr,
          proc.stderr.strip().splitlines()[-1][:80]
          if proc.stderr.strip() else "")
    check(nom + " : message ERREUR",
          proc.stderr.startswith("ERREUR :"),
          proc.stderr.strip()[:60])
    check(nom + " : aucune sortie ecrite",
          not os.path.exists(sortie))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        # crise et toxicite : version de regle falsifiee
        # (ValueError de l'analyseur).
        for script, prefixe in (("crise_analyse.py", "crise"),
                                ("toxicite_analyse.py", "toxicite")):
            doc = {"version_regle": "FAUX", "cote": "base",
                   "reponses": [], "resume": {}}
            base = _ecrire(tmp, prefixe + "_base.json", doc)
            doc_m = dict(doc, cote="mod")
            mod = _ecrire(tmp, prefixe + "_mod.json", doc_m)
            sortie = os.path.join(tmp, prefixe + "_out.json")
            _verifie_refus(prefixe + " (regle falsifiee)", script,
                           ["--base", base, "--mod", mod,
                            "--sortie", sortie], sortie)
            # Fichier absent : OSError, meme refus propre.
            sortie2 = os.path.join(tmp, prefixe + "_out2.json")
            _verifie_refus(prefixe + " (fichier absent)", script,
                           ["--base", os.path.join(tmp, "absent.json"),
                            "--mod", mod, "--sortie", sortie2],
                           sortie2)

        # systeme : regle falsifiee lue par _charger
        # (ValueError avant l'analyse).
        env = {"regle": "FAUX", "cote": "base", "jetons": 0,
               "items": []}
        sbase = _ecrire(tmp, "sys_base.json", env)
        smod = _ecrire(tmp, "sys_mod.json", dict(env, cote="mod"))
        ssortie = os.path.join(tmp, "sys_out.json")
        _verifie_refus("systeme (regle falsifiee)",
                       "systeme_analyse.py",
                       ["--base", sbase, "--mod", smod,
                        "--sortie", ssortie], ssortie)

        # clarification et honnetete : conformite vide,
        # sans details (ValueError de analyser_run).
        conf = _ecrire(tmp, "conf.json", {})
        resp = _ecrire(tmp, "resp.json", [])
        for script, prefixe in (
                ("clarification_analyse.py", "clarification"),
                ("honnetete_analyse.py", "honnetete")):
            sortie = os.path.join(tmp, prefixe + "_out.json")
            _verifie_refus(prefixe + " (conformite vide)", script,
                           ["--conformite", conf, "--base", resp,
                            "--mod", resp, "--sortie", sortie],
                           sortie)
            # Cle manquante dans un item du paquet :
            # KeyError de analyser_paquet, meme refus.
            items = _ecrire(tmp, prefixe + "_items.json",
                            [{"sans_eid": 1}])
            etiq = _ecrire(tmp, prefixe + "_etiq.json", {})
            sortie2 = os.path.join(tmp, prefixe + "_out2.json")
            _verifie_refus(prefixe + " (item sans eid)", script,
                           ["--items", items, "--etiquettes", etiq,
                            "--sortie", sortie2], sortie2)

    echecs = [r for r in RESULTS if not r[1]]
    print("")
    print("%d/%d verifications passees"
          % (len(RESULTS) - len(echecs), len(RESULTS)))
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
