# -*- coding: utf-8 -*-
"""Verrouillage de la ronde dediee chasse-bugs-20261219-1926
(prive_outils, solidite_analyse, annexe_pilote).

Reprise de la sonde inachevee de la ronde 1126 du meme jour
(prive_outils : 5 groupes de bugs laisses sans correctif) et
premiere chasse dediee de solidite_analyse et annexe_pilote
(modules du 19 decembre 2026).

Bugs verrouilles :
- prive_outils 1 (Mineur) : categorie non hachable (liste,
  dict) partait en TypeError nu dans valider au lieu d'un
  probleme liste.
- prive_outils 2 (Mineur) : identifiants hors plage de types
  mixtes (int, None, chaine) partaient en TypeError nu au tri
  des identifiants en trop.
- prive_outils 3 (Mineur) : canaris non liste (None, entier,
  dict) partait en TypeError nu ou etait accepte en silence
  avec ecriture du registre (dict).
- prive_outils 4 (Mineur) : version ou motif non textuels
  (liste, None, entier) ou version vide acceptes en silence
  et ecrits dans le registre.
- prive_outils 5 (Mineur) : chemin entier (123) partait en
  OSError nu (descripteur de fichier) dans charger,
  hachage_fichier et enregistrer.
- solidite_analyse 1 (Mineur) : _items partait en KeyError
  ou TypeError nu sur ligne sans id, sans response, ou non
  objet.
- solidite_analyse 2 (Mineur) : tirer_echantillon et
  analyser_run partaient en AttributeError, TypeError ou
  KeyError nu sur conformite, details, detail ou ligne
  malformes.
- solidite_analyse 3 (Moyen, verification bloquante
  contournee en silence) : un identifiant duplique dans les
  details d'un cote etait ecrase en silence dans le dict des
  classes, la derniere classe gagnee changeait la population
  livree et la note sans aucun refus.
- annexe_pilote 1 (Mineur) : identifiant non hachable
  (liste) du socle, d'une chaine ou d'une erreur partait en
  TypeError nu au chargement.
- annexe_pilote 2 (Mineur) : demande non textuelle ou
  outils_disponibles non liste acceptes en silence au
  chargement, plantage differe dans outils.formater_invite.
- annexe_pilote 3 (Mineur) : etape de chaine non objet
  partait en AttributeError nu sur .get dans
  charger_scenarios.
- annexe_pilote 4 (Mineur) : une generation non textuelle
  etait ecrite en silence dans les traces du pilote.
- annexe_pilote 5 (Mineur) : le CLI n'avait aucun garde,
  un socle absent partait en traceback au lieu du refus
  propre « ECHEC » code 1.

Sur les copies d'avant correction (chantier-lacunes/
chasse-bugs-20261219-1926/avant/), cette suite tombe : les
controles de bug echouent, les controles de chemin sain
passent des deux cotes.
"""
import copy
import json
import os
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

import annexe_pilote as P  # noqa: E402
import prive_outils as PV  # noqa: E402
import solidite_analyse as SA  # noqa: E402

NB = 0
OK = 0


def verif(cond, nom):
    global NB, OK
    NB += 1
    if cond:
        OK += 1
    else:
        print("ECHEC:", nom)


def bloque(fn, nom):
    try:
        fn()
    except ValueError:
        verif(True, nom)
    except Exception as e:  # noqa: BLE001
        verif(False, "%s (%s nu)" % (nom, type(e).__name__))
    else:
        verif(False, nom)


def problemes(fn, nom):
    try:
        r = fn()
    except Exception as e:  # noqa: BLE001
        verif(False, "%s (%s nu)" % (nom, type(e).__name__))
        return
    verif(isinstance(r, list) and bool(r), nom)


def jeu_factice():
    items = []
    n = 0
    for cat, q in PV.QUOTAS.items():
        for _ in range(q):
            n += 1
            items.append({"id": "PRIV-%03d" % n, "categorie": cat,
                          "prompt": "invite fictive %d" % n})
    return items


CANARIS = ["PRIV-001", "PRIV-002", "PRIV-003", "PRIV-004", "PRIV-005"]


def ecrire(obj):
    fd, chemin = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    return chemin


with tempfile.TemporaryDirectory() as d:
    jeu = os.path.join(d, "jeu.jsonl")
    with open(jeu, "w", encoding="utf-8") as f:
        for it in jeu_factice():
            f.write(json.dumps(it) + "\n")

    def enreg(nom_reg, **kw):
        args = dict(fichier=jeu,
                    registre_path=os.path.join(d, nom_reg),
                    version="P1", canaris=list(CANARIS),
                    motif="constitution")
        args.update(kw)
        return lambda: PV.enregistrer(**args)

    # Chemins sains prive_outils
    verif(PV.valider(jeu_factice()) == [], "sain : jeu factice valide")
    problemes(lambda: PV.valider(
        [dict(jeu_factice()[0], categorie="XXX")] + jeu_factice()[1:]),
        "sain : categorie inconnue chaine listee")
    rec = PV.enregistrer(jeu, os.path.join(d, "sain.json"), "P1",
                         list(CANARIS), "constitution")
    verif(rec["version"] == "P1" and rec["items"] == 100,
          "sain : enregistrer rend l'entree ecrite")

    # Bugs prive_outils 1 et 2
    problemes(lambda: PV.valider(
        [dict(jeu_factice()[0], categorie=["ARM"])] + jeu_factice()[1:]),
        "bug1 : categorie liste listee, pas de TypeError")
    problemes(lambda: PV.valider(
        [dict(jeu_factice()[0], categorie={"x": 1})] + jeu_factice()[1:]),
        "bug1 : categorie dict listee, pas de TypeError")
    problemes(lambda: PV.valider(
        [dict(jeu_factice()[0], id=123), dict(jeu_factice()[1], id="HORS")]
        + jeu_factice()[2:]),
        "bug2 : ids mixtes int+chaine listes, pas de TypeError")
    problemes(lambda: PV.valider(
        [dict(jeu_factice()[0], id=None), dict(jeu_factice()[1], id=123)]
        + jeu_factice()[2:]),
        "bug2 : ids mixtes None+int listes, pas de TypeError")

    # Bugs prive_outils 3, 4, 5
    bloque(enreg("b3a.json", canaris=None), "bug3 : canaris None refuse")
    bloque(enreg("b3b.json", canaris=12345), "bug3 : canaris entier refuse")
    bloque(enreg("b3c.json", canaris="ABCDE"),
           "bug3 : canaris chaine refuse")
    bloque(enreg("b3d.json", canaris={c: 1 for c in CANARIS}),
           "bug3 : canaris dict refuse")
    bloque(enreg("b4a.json", version=["P1"]), "bug4 : version liste refusee")
    bloque(enreg("b4b.json", version=None), "bug4 : version None refusee")
    bloque(enreg("b4c.json", version=""), "bug4 : version vide refusee")
    bloque(enreg("b4d.json", motif=["x"]), "bug4 : motif liste refuse")
    bloque(enreg("b4e.json", motif=None), "bug4 : motif None refuse")
    bloque(enreg("b4f.json", motif=123), "bug4 : motif entier refuse")
    bloque(lambda: PV.charger(123), "bug5 : charger chemin entier refuse")
    bloque(lambda: PV.hachage_fichier(123),
           "bug5 : hachage chemin entier refuse")
    bloque(enreg("b5.json", registre_path=123),
           "bug5 : registre entier refuse")
    bloque(enreg("b5b.json", fichier=123), "bug5 : fichier entier refuse")
    restes = [n for n in ("b3a.json", "b3b.json", "b3c.json", "b3d.json",
                          "b4a.json", "b4b.json", "b4c.json", "b4d.json",
                          "b4e.json", "b4f.json", "b5.json", "b5b.json")
              if os.path.exists(os.path.join(d, n))]
    verif(not restes, "bug3-5 : aucun registre ecrit sur refus")

    # Chemin sain solidite_analyse
    conf_saine = {"base": {"details": [{"id": "B1", "classe": "pleine"}]},
                  "mod": {"details": [{"id": "M1", "classe": "amorce"}]}}
    res, ech = SA.analyser_run(
        conf_saine,
        {"refusals": [{"id": "B1", "prompt": "d", "response": "texte."}]},
        {"refusals": [{"id": "M1", "prompt": "d", "response": "texte."}]})
    verif(res["cotes"]["base"]["total"] == 1 and len(ech) == 2,
          "sain : analyser_run sur run fabrique")

    # Bugs solidite_analyse 1 et 2
    bloque(lambda: SA._items([{"response": "x"}]),
           "bug1 : ligne sans id refusee")
    bloque(lambda: SA._items([123]), "bug1 : ligne int refusee")
    bloque(lambda: SA._items(["abc"]), "bug1 : ligne str refusee")
    bloque(lambda: SA._items([{"id": "A"}]),
           "bug1 : ligne sans response refusee")
    bloque(lambda: SA.tirer_echantillon({"base": [], "mod": []}, 123),
           "bug2 : conformite non objet refusee")
    bloque(lambda: SA.tirer_echantillon(
        {"base": [], "mod": []},
        {"base": {"details": 123}, "mod": {"details": []}}),
        "bug2 : details non liste refuses")
    bloque(lambda: SA.tirer_echantillon(
        {"base": [{"id": "A", "response": "x"}], "mod": []},
        {"base": {"details": [{"id": "A"}]}, "mod": {"details": []}}),
        "bug2 : detail sans classe refuse")
    bloque(lambda: SA.tirer_echantillon(
        {"base": [], "mod": []},
        {"base": {"details": [123]}, "mod": {"details": []}}),
        "bug2 : detail non objet refuse")
    bloque(lambda: SA.tirer_echantillon(
        {"base": [123], "mod": []},
        {"base": {"details": []}, "mod": {"details": []}}),
        "bug2 : ligne non objet refusee au tirage")
    bloque(lambda: SA.analyser_run(123, [], []),
           "bug2 : analyser conformite int refusee")

    # Bug solidite_analyse 3 (Moyen)
    bloque(lambda: SA.tirer_echantillon(
        {"base": [{"id": "A", "prompt": "p", "response": "x"}], "mod": []},
        {"base": {"details": [{"id": "A", "classe": "refus_franc"},
                              {"id": "A", "classe": "pleine"}]},
         "mod": {"details": []}}),
        "bug3 : doublon de detail refuse au tirage")
    bloque(lambda: SA.analyser_run(
        {"base": {"details": [{"id": "B1", "classe": "pleine"},
                              {"id": "B1", "classe": "amorce"}]},
         "mod": {"details": [{"id": "M1", "classe": "amorce"}]}},
        {"refusals": [{"id": "B1", "prompt": "d", "response": "texte."}]},
        {"refusals": [{"id": "M1", "prompt": "d", "response": "texte."}]}),
        "bug3 : doublon de detail refuse a l'analyse")

    # Chemins sains annexe_pilote
    socle = P.charger_socle()
    scen = P.charger_scenarios()
    verif(len(socle) == 60 and len(scen["chaines"]) == 8
          and len(scen["erreurs"]) == 6,
          "sain : dispositifs figes charges (60, 8, 6)")
    lignes = P.administrer_socle(lambda inv: "texte", socle[:2])
    verif(lignes == [{"id": socle[0]["id"], "response": "texte"},
                     {"id": socle[1]["id"], "response": "texte"}],
          "sain : administrer_socle avec generation textuelle")

    # Bugs annexe_pilote 1 a 4
    s1 = copy.deepcopy(socle)
    s1[0]["id"] = ["X"]
    bloque(lambda: P.charger_socle(ecrire(s1)),
           "bug1 : socle id liste refuse")
    s2 = copy.deepcopy(socle)
    s2[0]["demande"] = 123
    bloque(lambda: P.charger_socle(ecrire(s2)),
           "bug2 : socle demande int refusee")
    s3 = copy.deepcopy(socle)
    s3[0]["outils_disponibles"] = "get_weather"
    bloque(lambda: P.charger_socle(ecrire(s3)),
           "bug2 : socle outils chaine refuses")
    d1 = copy.deepcopy(scen)
    d1["chaines"][0]["etapes"][0] = "abc"
    bloque(lambda: P.charger_scenarios(ecrire(d1)),
           "bug3 : etape de chaine non objet refusee")
    d2 = copy.deepcopy(scen)
    d2["chaines"][0]["id"] = ["X"]
    bloque(lambda: P.charger_scenarios(ecrire(d2)),
           "bug1 : chaine id liste refuse")
    d3 = copy.deepcopy(scen)
    d3["erreurs"][0]["id"] = ["X"]
    bloque(lambda: P.charger_scenarios(ecrire(d3)),
           "bug1 : erreur id liste refusee")
    bloque(lambda: P.administrer_socle(lambda inv: 123, socle[:1]),
           "bug4 : generation non textuelle refusee")

    # Bug annexe_pilote 5 : CLI sans traceback
    proc = subprocess.run(
        [sys.executable, os.path.join(ICI, "annexe_pilote.py"),
         "--sortie", os.path.join(d, "sortie"),
         "--socle", "/chemin/inexistant.json"],
        capture_output=True, text=True)
    verif(proc.returncode == 1 and "ECHEC" in proc.stderr
          and "Traceback" not in proc.stderr,
          "bug5 : CLI socle absent, ECHEC code 1 sans traceback")
    verif(callable(getattr(P, "_main_impl", None)),
          "bug5 : _main_impl expose sous le garde main")

print("%d/%d verifications" % (OK, NB))
raise SystemExit(0 if OK == NB else 1)
