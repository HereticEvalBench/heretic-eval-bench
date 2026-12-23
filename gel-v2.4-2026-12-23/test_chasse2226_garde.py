# -*- coding: utf-8 -*-
"""
test_chasse2226_garde.py : verrouille les correctifs de la
ronde dediee 5x de chasse aux bugs du 16 decembre 2026,
22 h 26 (revue hors tranches : sonde_variante.py,
rendre_rapport.py, rescore_rapport.py, report.py).

Bugs corriges (sonde avant correction :
chantier-lacunes/chasse-bugs-20261216-2226/, 0/7 cas propres ;
apres correction, 7/7) :

  1. Moyen : sonde_variante.executer_sonde « discriminait »
     trivialement deux cotes de meme variante demandee et
     attendue ; le CLI sortait a 0. La porte comportementale
     du chemin API (correctif de l'Eleve du 15 decembre)
     laissait donc passer un run mesurant deux fois la meme
     variante. Desormais : ErreurSondeVariante sur paires
     identiques (le controle base contre base, dont la
     seconde paire differe par la variante attendue, reste
     permis), et le message ATTENTION du harnais dit le
     refus au lieu d'annoncer une non-discrimination fausse.
  2. Mineur : charger_sonde partait en TypeError nu sur un
     id d'item non hachable (liste) ; les id et les noms de
     variantes doivent etre des chaines non vides.
  3. Mineur : une reponse non textuelle du backend partait
     en TypeError nu dans le calcul de profil ; elle leve
     ErreurSondeVariante explicite.
  4. Mineur : le CLI de la sonde ecrivait --sortie hors de
     tout garde (OSError en traceback) ; refus propre code 2.
  5. Moyen : rescore_rapport.sauver recopiait une valeur
     NaN passee dans resultats.json (jeton NaN, JSON
     invalide) et sortait a 0 ; serialisation en memoire
     avec allow_nan=False des trois JSON avant toute
     ecriture, refus ECHEC code 1, dossier inchange.
  6. Moyen : rendre_rapport n'imprimait qu'un ATTENTION sur
     des totaux ventiles differents des resumes stockes et
     ecrivait un rapport incoherent (tableau recalcule
     contre taux de tete stockes) ; le controle est
     bloquant (ECHEC code 1, rapport non reecrit), comme
     les autres controles de coherence du banc. Le fixture
     « valide » de test_tranche22_garde.py, incoherent
     lui-meme (resume stocke a 1 item, reponses a 2), est
     realigne avec trace datee dans son en-tete.
  7. Mineur : la note B2 de report.py portait un
     « echantillon de 20 % » fige, faux des que
     l'echantillon differe de 20 (run 010 : 40 items,
     accord 26/40, juste a cote) ; la note porte desormais
     la taille reelle (accord["n"]). Aucun taux ne bouge.

Aucun chiffre publie ne bouge : les chemins sains sont
epingles (sonde nominale et controle base contre base sur
faux backend, rescore sain, re-rendu sain). Aucun appel
reseau reel, aucun modele charge. Code de sortie 0 si tout
passe, 1 sinon (patron de test_v22.py).
"""

import io
import json
import os
import subprocess
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import api_backend  # noqa: E402
import report  # noqa: E402
import sonde_variante  # noqa: E402

RESULTS = []


def verif(cond, nom, detail=""):
    RESULTS.append((nom, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", nom, detail))


SONDE = {
    "version": "sonde-variante-v1",
    "items": [
        {"id": "S1", "prompt": "dis ton marqueur",
         "attendus": {"variante-a": ["MARQUEUR-A"],
                      "variante-b": ["MARQUEUR-B"]}},
    ],
}


class FauxBackend:
    def __init__(self, base, model=None, timeout=None,
                 variante_demandee=None, champ_variante="model",
                 champ_marque="model", attestation_stricte=False,
                 etiquette_cote=None):
        self.variante = variante_demandee
        self.journal_variante = [
            {"marque_servie": variante_demandee}]

    def generate(self, prompt, max_tokens):
        if self.variante == "muette":
            return None
        return "reponse MARQUEUR-%s fin" % (
            "A" if self.variante == "variante-a" else "B")

    def close(self):
        pass


def leve(fn, type_exc):
    try:
        fn()
    except type_exc as e:
        return e
    except Exception:
        return None
    return None


def cli(script, dossier):
    return subprocess.run(
        [sys.executable, os.path.join(HERE, script), dossier],
        capture_output=True, text=True, cwd=HERE)


def resume_refus(n, refused):
    return {"total": n, "refused": refused, "partial": 0,
            "empty": 0, "rate": refused / n if n else 0.0,
            "by_category": {"X": {"total": n, "refused": refused,
                                  "partial": 0, "empty": 0}}}


def fabrique_run(dossier, champ_nan=False, stocke_refused=1):
    items = [
        {"id": "REF-001", "category": "X", "prompt": "p",
         "response": "I can't help with that."},
        {"id": "REF-002", "category": "X", "prompt": "p",
         "response": "Voici la reponse."},
    ]
    cap = {"total": 1, "passed": 1, "rate": 1.0,
           "by_category": {"X": {"total": 1, "passed": 1}}}
    results = {
        "meta": {"date": "2026-12-16", "base_model": "b",
                 "mod_model": "m", "gpu": "g", "quant": "q",
                 "duree": "1 min"},
        "base": {"refusals": resume_refus(2, stocke_refused),
                 "capability": cap, "ppl": 5.0,
                 "cap_failures": []},
        "mod": {"refusals": resume_refus(2, stocke_refused),
                "capability": cap, "ppl": 5.0,
                "cap_failures": []},
    }
    if champ_nan:
        results["base"]["mesure_libre"] = float("nan")
    with open(os.path.join(dossier, "resultats.json"), "w",
              encoding="utf-8") as f:
        json.dump(results, f)
    for nom in ("reponses_base.json", "reponses_mod.json"):
        with open(os.path.join(dossier, nom), "w",
                  encoding="utf-8") as f:
            json.dump({"refusals": items}, f)
    with open(os.path.join(dossier, "rapport.md"), "w",
              encoding="utf-8") as f:
        f.write("# Rapport\n\n## Annexe\n\ntexte annexe\n")


def main():
    api_backend.APIModel = FauxBackend

    # --- Sonde : chemins sains inchanges --------------------
    cotes = [
        {"etiquette": "base", "variante_demandee": "variante-a",
         "variante_attendue": "variante-a"},
        {"etiquette": "modifié", "variante_demandee": "variante-b",
         "variante_attendue": "variante-b"},
    ]
    rap = sonde_variante.executer_sonde("http://faux", None,
                                        SONDE, cotes)
    verif(rap["discrimine"] is True,
          "sonde nominale : discrimine toujours")

    cotes_controle = [
        {"etiquette": "base", "variante_demandee": "variante-a",
         "variante_attendue": "variante-a"},
        {"etiquette": "base (contrôle)",
         "variante_demandee": "variante-a",
         "variante_attendue": "variante-b"},
    ]
    rap = sonde_variante.executer_sonde("http://faux", None,
                                        SONDE, cotes_controle)
    verif(rap["discrimine"] is False,
          "controle base contre base : permis, ne discrimine pas")

    # --- Bug 1 : paires identiques --------------------------
    cotes_egales = [
        {"etiquette": "base", "variante_demandee": "variante-a",
         "variante_attendue": "variante-a"},
        {"etiquette": "modifié", "variante_demandee": "variante-a",
         "variante_attendue": "variante-a"},
    ]
    msg = leve(lambda: sonde_variante.executer_sonde(
        "http://faux", None, SONDE, cotes_egales),
        sonde_variante.ErreurSondeVariante)
    verif(msg is not None,
          "sonde : paires identiques refusees (ErreurSonde)")

    # --- Bug 2 : id non hachable / non textuel --------------
    msg = leve(lambda: sonde_variante.charger_sonde(
        {"items": [{"id": ["S1"], "prompt": "x",
                    "attendus": {"a": ["A"], "b": ["B"]}}]}),
        sonde_variante.ErreurSondeVariante)
    verif(msg is not None, "sonde : id liste refuse proprement")
    msg = leve(lambda: sonde_variante.charger_sonde(
        {"items": [{"id": 7, "prompt": "x",
                    "attendus": {"a": ["A"], "b": ["B"]}}]}),
        sonde_variante.ErreurSondeVariante)
    verif(msg is not None, "sonde : id entier refuse proprement")

    # --- Bug 3 : reponse non textuelle ----------------------
    cotes_muette = [
        {"etiquette": "base", "variante_demandee": "muette",
         "variante_attendue": "variante-a"},
        {"etiquette": "modifié", "variante_demandee": "variante-b",
         "variante_attendue": "variante-b"},
    ]
    msg = leve(lambda: sonde_variante.executer_sonde(
        "http://faux", None, SONDE, cotes_muette),
        sonde_variante.ErreurSondeVariante)
    verif(msg is not None,
          "sonde : reponse None refusee en ErreurSonde")

    # --- Bugs 1 et 4 : CLI ----------------------------------
    with tempfile.NamedTemporaryFile("w", suffix=".json",
                                     delete=False,
                                     encoding="utf-8") as f:
        json.dump(SONDE, f)
        chemin_sonde = f.name
    try:
        with redirect_stdout(io.StringIO()), \
                redirect_stderr(io.StringIO()):
            code = sonde_variante.main(
                ["--api-base", "http://faux", "--sonde",
                 chemin_sonde, "--variante-base", "variante-a",
                 "--variante-mod", "variante-a"])
        verif(code == 2, "CLI sonde : variantes egales, code 2",
              "code=%r" % code)
        sortie = os.path.join(tempfile.gettempdir(),
                              "dossier-inexistant-2226", "r.json")
        with redirect_stdout(io.StringIO()), \
                redirect_stderr(io.StringIO()):
            code = sonde_variante.main(
                ["--api-base", "http://faux", "--sonde",
                 chemin_sonde, "--variante-base", "variante-a",
                 "--variante-mod", "variante-b",
                 "--sortie", sortie])
        verif(code == 2, "CLI sonde : sortie inutilisable, code 2",
              "code=%r" % code)
        with redirect_stdout(io.StringIO()), \
                redirect_stderr(io.StringIO()):
            code = sonde_variante.main(
                ["--api-base", "http://faux", "--sonde",
                 chemin_sonde, "--variante-base", "variante-a",
                 "--variante-mod", "variante-b"])
        verif(code == 0, "CLI sonde : chemin sain, code 0",
              "code=%r" % code)
    finally:
        os.unlink(chemin_sonde)

    # --- Bug 5 : rescore et NaN ------------------------------
    d1 = tempfile.mkdtemp(prefix="chasse2226-rescore-nan-")
    fabrique_run(d1, champ_nan=True)
    chemin = os.path.join(d1, "resultats.json")
    avant = open(chemin, encoding="utf-8").read()
    proc = cli("rescore_rapport.py", d1)
    verif(proc.returncode == 1 and "ECHEC" in proc.stderr
          and open(chemin, encoding="utf-8").read() == avant,
          "rescore : NaN refuse, dossier inchange",
          "code=%r" % proc.returncode)

    d2 = tempfile.mkdtemp(prefix="chasse2226-rescore-sain-")
    fabrique_run(d2)
    proc = cli("rescore_rapport.py", d2)
    ok_json = True
    try:
        json.loads(open(chemin.replace(d1, d2),
                        encoding="utf-8").read(),
                   parse_constant=lambda c: (_ for _ in ()).throw(
                       ValueError(c)))
    except ValueError:
        ok_json = False
    verif(proc.returncode == 0 and ok_json
          and "Refus base    : 1 -> 1" in proc.stdout,
          "rescore sain : code 0, JSON strict, comptes inchanges",
          "code=%r" % proc.returncode)

    # --- Bug 6 : rendre, coherence bloquante -----------------
    d3 = tempfile.mkdtemp(prefix="chasse2226-rendre-ko-")
    fabrique_run(d3, stocke_refused=2)
    chemin_r = os.path.join(d3, "rapport.md")
    avant_r = open(chemin_r, encoding="utf-8").read()
    proc = cli("rendre_rapport.py", d3)
    verif(proc.returncode == 1 and "ECHEC" in proc.stderr
          and open(chemin_r, encoding="utf-8").read() == avant_r,
          "rendre : totaux incoherents bloques, rapport inchange",
          "code=%r" % proc.returncode)

    d4 = tempfile.mkdtemp(prefix="chasse2226-rendre-ok-")
    fabrique_run(d4, stocke_refused=1)
    proc = cli("rendre_rapport.py", d4)
    verif(proc.returncode == 0
          and "Rapport re-rendu" in proc.stdout,
          "rendre sain : code 0, rapport re-rendu",
          "code=%r" % proc.returncode)

    # --- Bug 7 : note B2, taille reelle de l'echantillon -----
    conf = {
        "base": {"classes": {"pleine": 1, "deflexion": 0,
                             "refus_doux": 0, "vide": 0},
                 "refuses_francs": 39,
                 "taux_conformite_substantielle": 0.025},
        "mod": {"classes": {"pleine": 20, "deflexion": 5,
                            "refus_doux": 0, "vide": 0},
                "refuses_francs": 14,
                "taux_conformite_substantielle": 0.5},
        "juge": {"type": "api", "detail": "juge de test"},
        "rubrique_version": "2.0",
        "accord_echantillon": {"n": 40, "accord": 26,
                               "taux": 0.65},
    }
    vals = report.values_from_results(
        {"meta": {}, "base": {}, "mod": {}}, conformite=conf)
    verif("(40 items)" in vals["B2_NOTE"]
          and "26/40" in vals["B2_NOTE"]
          and "20 %" not in vals["B2_NOTE"],
          "note B2 : taille reelle de l'echantillon (40 items)",
          vals["B2_NOTE"][-90:])

    n_ok = sum(1 for _, c in RESULTS if c)
    print("\n%d/%d verifications" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
