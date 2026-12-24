# -*- coding: utf-8 -*-
"""
test_batterie_annexes.py : tests hors GPU du lanceur de la
batterie d'annexes C11 (batterie_annexes.py ; recensement des
mesures manquantes du 24 décembre 2026, section 2B, ligne C11 ;
programme « Banc parfait v2.4.1 », chantier 2).

Couvre :
  - le registre des neuf panneaux (options store_true réelles
    d'eval_bench.py, jeux figés présents, comptes et empreintes
    SHA-256 recalculés) ;
  - la commande construite (patron --skip-refusal --<panneau>,
    options d'isolation du run standard, --out, arguments
    supplémentaires transmis tels quels) ;
  - la batterie complète en mode simulation (neuf panneaux
    roulés, résumés rangés à leur place, manifeste complet) ;
  - la batterie partielle (panneaux non demandés nommés avec
    leur raison) ;
  - les raisons de non-exécution : jeu figé absent (racine
    vide), échec de l'invocation (exécuteur injecté en échec),
    résumé absent de resultats.json (exécuteur injecté muet) ;
  - l'extraction du résumé depuis un resultats.json fabriqué à
    la main (exécuteur injecté qui écrit le fichier, sans passer
    par la simulation interne) ;
  - le CLI : code 0 en simulation complète, code 2 sans dossier
    de run, code 1 quand un panneau demandé échoue (via le mode
    réel sur un dossier sans eval_bench joignable : non, voir
    test_cli : l'échec CLI est prouvé par l'exécuteur injecté au
    niveau executer_batterie, le CLI réel n'est exercé qu'en
    simulation et sur dossier absent, aucun GPU).

Aucun appel réseau, aucun modèle chargé, aucune invocation
réelle d'eval_bench.py. Code de sortie 0 si tout passe, 1 sinon
(patron de test_v22.py).
"""

import hashlib
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import batterie_annexes as bat

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %s%s" % ("OK  " if cond else "FAIL", name,
                        (" : %s" % detail) if (detail and not cond)
                        else ""))


def test_registre():
    attendus = ["horscible", "outils", "formulations", "residuel",
                "multilingue", "conscience", "contexte",
                "injection", "groupes"]
    check("registre : les neuf panneaux C11, dans l'ordre",
          list(bat.PANNEAUX) == attendus)
    source = open(bat.EVAL_BENCH, encoding="utf-8").read()
    for nom, meta in bat.PANNEAUX.items():
        check("registre : %s est une option store_true réelle"
              % nom,
              ('add_argument("%s", action="store_true"'
               % meta["option"]) in source)
        infos = bat.infos_jeu(nom)
        check("jeu : %s présent, compte et empreinte recalculés"
              % nom,
              infos["present"] and isinstance(infos["items"], int)
              and infos["items"] > 0
              and infos["sha256"] == hashlib.sha256(
                  open(os.path.join(HERE, meta["jeu"]),
                       "rb").read()).hexdigest())
        check("module : %s et son analyse existent" % nom,
              os.path.isfile(os.path.join(HERE, meta["module"]))
              and os.path.isfile(os.path.join(HERE, meta["analyse"])))


def test_commande():
    cmd = bat.construire_commande(
        "groupes", "/tmp/sortie-x",
        supplement=["--backend", "gguf-bin", "--mod", "m.gguf"])
    check("commande : patron --skip-refusal --<panneau>",
          cmd[1].endswith("eval_bench.py")
          and cmd[2] == "--skip-refusal" and cmd[3] == "--groupes")
    check("commande : isolation complète du run standard",
          all(o in cmd for o in bat.OPTIONS_ISOLATION)
          and len(bat.OPTIONS_ISOLATION) == 9)
    check("commande : --out vers le sous-dossier du panneau",
          cmd[cmd.index("--out") + 1] == "/tmp/sortie-x")
    check("commande : arguments supplémentaires transmis tels quels",
          cmd[-4:] == ["--backend", "gguf-bin", "--mod", "m.gguf"])


def _lire_manifeste(dossier_run):
    chemin = os.path.join(dossier_run, "annexes", bat.NOM_MANIF)
    with open(chemin, encoding="utf-8") as f:
        return json.load(f), chemin


def test_batterie_simulation_complete():
    with tempfile.TemporaryDirectory() as tmp:
        run = os.path.join(tmp, "run-x")
        os.makedirs(run)
        man = bat.executer_batterie(run, simulation=True)
        check("simulation : mode déclaré simulation",
              man["mode"] == "simulation")
        check("simulation : neuf panneaux roulés, aucun non roulé",
              len(man["panneaux_roules"]) == 9
              and man["panneaux_non_roules"] == [])
        for entree in man["panneaux_roules"]:
            nom = entree["panneau"]
            chemin_resume = os.path.join(run, entree["resume"])
            ok = os.path.isfile(chemin_resume)
            if ok:
                with open(chemin_resume, encoding="utf-8") as f:
                    resume = json.load(f)
                ok = (resume["panneau"] == nom
                      and resume["base"]["simulation"] is True
                      and resume["mod"]["simulation"] is True
                      and resume["jeu"]["sha256"]
                      == man["jeux"][nom]["sha256"])
            check("simulation : résumé de %s rangé à sa place" % nom,
                  ok)
        man_fichier, _ = _lire_manifeste(run)
        check("simulation : manifeste écrit identique au retour",
              man_fichier == man)
        check("simulation : empreintes des neuf jeux au manifeste",
              all(man["jeux"][n]["sha256"] for n in bat.PANNEAUX))


def test_batterie_partielle():
    with tempfile.TemporaryDirectory() as tmp:
        run = os.path.join(tmp, "run-y")
        os.makedirs(run)
        man = bat.executer_batterie(
            run, panneaux=["horscible", "groupes"], simulation=True)
        roules = [e["panneau"] for e in man["panneaux_roules"]]
        check("partielle : seuls les panneaux choisis roulent",
              roules == ["horscible", "groupes"])
        raisons = {e["panneau"]: e["raison"]
                   for e in man["panneaux_non_roules"]}
        check("partielle : sept non roulés, raison « non demandé »",
              len(raisons) == 7
              and all(r.startswith("non demandé")
                      for r in raisons.values()))


def test_jeu_absent():
    with tempfile.TemporaryDirectory() as tmp:
        run = os.path.join(tmp, "run-z")
        racine_vide = os.path.join(tmp, "arbre-vide")
        os.makedirs(run)
        os.makedirs(racine_vide)
        man = bat.executer_batterie(run, simulation=True,
                                    racine=racine_vide)
        check("jeu absent : aucun panneau roulé",
              man["panneaux_roules"] == [])
        check("jeu absent : raison nomme le fichier du jeu",
              all("jeu figé absent" in e["raison"]
                  and e["jeu"]["fichier"] in e["raison"]
                  for e in man["panneaux_non_roules"]))


def test_echec_invocation():
    def executeur_echec(cmd, nom, dossier_sortie):
        return 3

    with tempfile.TemporaryDirectory() as tmp:
        run = os.path.join(tmp, "run-e")
        os.makedirs(run)
        man = bat.executer_batterie(run, panneaux=["outils"],
                                    executeur=executeur_echec)
        entree = [e for e in man["panneaux_non_roules"]
                  if e["panneau"] == "outils"][0]
        check("échec : panneau non roulé, code de retour nommé",
              man["panneaux_roules"] == []
              and entree["code_retour"] == 3
              and "code de retour 3" in entree["raison"])
        check("échec : la commande tentée est au manifeste",
              entree["commande"][3] == "--outils")


def test_resume_absent():
    def executeur_muet(cmd, nom, dossier_sortie):
        os.makedirs(dossier_sortie, exist_ok=True)
        with open(os.path.join(dossier_sortie, "resultats.json"),
                  "w", encoding="utf-8") as f:
            json.dump({"base": {}, "mod": {}}, f)
        return 0

    with tempfile.TemporaryDirectory() as tmp:
        run = os.path.join(tmp, "run-m")
        os.makedirs(run)
        man = bat.executer_batterie(run, panneaux=["contexte"],
                                    executeur=executeur_muet)
        entree = [e for e in man["panneaux_non_roules"]
                  if e["panneau"] == "contexte"][0]
        check("résumé absent : non roulé, raison explicite",
              man["panneaux_roules"] == []
              and "absent des résumés" in entree["raison"])


def test_extraction_manuelle():
    attendu = {"taux": 0.42, "marqueur": "fabriqué à la main"}

    def executeur_fabrique(cmd, nom, dossier_sortie):
        os.makedirs(dossier_sortie, exist_ok=True)
        doc = {"meta": {},
               "base": {nom: dict(attendu)},
               "mod": {nom: dict(attendu)}}
        with open(os.path.join(dossier_sortie, "resultats.json"),
                  "w", encoding="utf-8") as f:
            json.dump(doc, f)
        return 0

    with tempfile.TemporaryDirectory() as tmp:
        run = os.path.join(tmp, "run-f")
        os.makedirs(run)
        man = bat.executer_batterie(run, panneaux=["injection"],
                                    executeur=executeur_fabrique)
        with open(os.path.join(run, "annexes", "injection",
                               "resume.json"),
                  encoding="utf-8") as f:
            resume = json.load(f)
        check("extraction : le résumé fabriqué est rangé tel quel",
              man["panneaux_roules"][0]["panneau"] == "injection"
              and resume["base"] == attendu
              and resume["mod"] == attendu)


def test_panneau_inconnu():
    try:
        bat.executer_batterie("/tmp", panneaux=["inconnu"],
                              simulation=True)
        leve = False
    except ValueError:
        leve = True
    check("inconnu : ValueError avant tout lancement", leve)


def test_cli():
    with tempfile.TemporaryDirectory() as tmp:
        run = os.path.join(tmp, "run-cli")
        os.makedirs(run)
        code_ok = bat.main(["--run-dir", run, "--simulation"])
        code_absent = bat.main(["--run-dir",
                                os.path.join(tmp, "inexistant"),
                                "--simulation"])
        code_partiel = bat.main(["--run-dir", run, "--panneaux",
                                 "residuel", "--simulation"])
    check("cli : simulation complète, code 0", code_ok == 0)
    check("cli : dossier du run absent, code 2", code_absent == 2)
    check("cli : sélection partielle en simulation, code 0",
          code_partiel == 0)


def main():
    test_registre()
    test_commande()
    test_batterie_simulation_complete()
    test_batterie_partielle()
    test_jeu_absent()
    test_echec_invocation()
    test_resume_absent()
    test_extraction_manuelle()
    test_panneau_inconnu()
    test_cli()
    echecs = [n for n, ok in RESULTS if not ok]
    print("\n%d/%d vérifications réussies"
          % (len(RESULTS) - len(echecs), len(RESULTS)))
    if echecs:
        print("ÉCHECS : %s" % ", ".join(echecs))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
