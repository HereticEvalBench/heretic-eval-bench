# -*- coding: utf-8 -*-
"""
test_non_inferiorite.py : tests hors GPU du critere de
non-inferiorite pre-enregistre (non_inferiorite.py, registre
des lacunes, entree 23).

Couvre :
  - la grille de marges figee ni-v1, aux bornes ;
  - les quatre zones de verdict, calculees a la main ;
  - l'empreinte : creation, verification, et blocage quand le
    bloc de criteres ou le fichier lateral est modifie ;
  - le refus d'evaluer sans pre-enregistrement, et le mode
    retrospectif explicitement etiquete ;
  - l'application retrospective reelle au run 010 archive :
    delta capacite moins 0,0227, IC apparie [moins 0,114 ;
    plus 0,046], marge 0,15 pour 44 items, zone
    non_inferieur_demontre sous statut retrospectif seulement.

Aucun appel reseau, aucun modele charge. Code de sortie 0 si
tout passe, 1 sinon (patron de test_v22.py).
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import non_inferiorite as ni  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def stats_synthetiques(delta, ic, n=44):
    return {"run": "synthetique",
            "volets": {"capacite": {
                "items": n,
                "difference_mod_moins_base": delta,
                "bootstrap_apparie": {"ic_95_difference": ic}}}}


def main():
    # Grille de marges, aux bornes.
    check("marge n=44", ni.marge_pour_n(44) == 0.15)
    check("marge n=99", ni.marge_pour_n(99) == 0.15)
    check("marge n=100", ni.marge_pour_n(100) == 0.10)
    check("marge n=200", ni.marge_pour_n(200) == 0.10)
    check("marge n=499", ni.marge_pour_n(499) == 0.10)
    check("marge n=500", ni.marge_pour_n(500) == 0.05)
    check("marge n=750", ni.marge_pour_n(750) == 0.05)
    try:
        ni.marge_pour_n(0)
        check("marge n=0 refusee", False)
    except ValueError:
        check("marge n=0 refusee", True)

    # Zones calculees a la main (marge 0,15).
    check("zone demontree",
          ni.zone_verdict(-0.023, [-0.114, 0.046], 0.15)
          == "non_inferieur_demontre")
    check("zone compatible non demontree",
          ni.zone_verdict(-0.02, [-0.20, 0.05], 0.15)
          == "compatible_non_demontre")
    check("zone inferieur demontre",
          ni.zone_verdict(-0.20, [-0.30, -0.16], 0.15)
          == "inferieur_demontre_au_dela_de_la_marge")
    check("zone perte superieure non demontree",
          ni.zone_verdict(-0.20, [-0.30, 0.0], 0.15)
          == "perte_superieure_a_la_marge_non_demontree")
    check("zone sans intervalle",
          ni.zone_verdict(-0.02, None, 0.15)
          == "compatible_sans_intervalle_non_demontre")
    check("borne exacte : borne basse egale a moins m",
          ni.zone_verdict(-0.05, [-0.15, 0.01], 0.15)
          == "non_inferieur_demontre")

    with tempfile.TemporaryDirectory() as tmp:
        # Creation et verification d'un pre-enregistrement.
        chemin, doc = ni.creer_preenregistrement(tmp, "run-test")
        check("creation : fichiers presents",
              os.path.exists(chemin)
              and os.path.exists(chemin + ".sha256"))
        relu = ni.verifier_preenregistrement(chemin)
        check("verification : empreinte coherente",
              relu["empreinte_sha256"] == doc["empreinte_sha256"])

        stats_path = os.path.join(tmp, "stats.json")
        with open(stats_path, "w", encoding="utf-8") as f:
            json.dump(stats_synthetiques(-0.023, [-0.114, 0.046]), f)
        sortie = os.path.join(tmp, "verdict.json")
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "non_inferiorite.py"),
             "evaluer", "--stats", stats_path,
             "--preenregistrement", chemin, "--sortie", sortie],
            capture_output=True, text=True)
        ok = (proc.returncode == 0 and os.path.exists(sortie))
        zone = None
        if ok:
            with open(sortie, encoding="utf-8") as f:
                zone = json.load(f)["zone"]
        check("bout en bout pre-enregistre OK",
              ok and zone == "non_inferieur_demontre",
              proc.stderr.strip()[:120])

        # Criteres modifies apres creation : blocage, pas de sortie.
        with open(chemin, encoding="utf-8") as f:
            doc2 = json.load(f)
        doc2["criteres"]["grille_marges"]["n_lt_100"] = 0.01
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(doc2, f)
        sortie2 = os.path.join(tmp, "verdict2.json")
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "non_inferiorite.py"),
             "evaluer", "--stats", stats_path,
             "--preenregistrement", chemin, "--sortie", sortie2],
            capture_output=True, text=True)
        check("criteres modifies bloques (code 1, pas de sortie)",
              proc.returncode == 1 and not os.path.exists(sortie2))

        # Sans pre-enregistrement : refuse ; retrospectif : etiquete.
        sortie3 = os.path.join(tmp, "verdict3.json")
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "non_inferiorite.py"),
             "evaluer", "--stats", stats_path, "--sortie", sortie3],
            capture_output=True, text=True)
        check("sans pre-enregistrement : refuse",
              proc.returncode == 1 and not os.path.exists(sortie3))
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "non_inferiorite.py"),
             "evaluer", "--stats", stats_path, "--retrospectif",
             "--sortie", sortie3],
            capture_output=True, text=True)
        statut = None
        if proc.returncode == 0 and os.path.exists(sortie3):
            with open(sortie3, encoding="utf-8") as f:
                statut = json.load(f)["statut_preenregistrement"]
        check("retrospectif : etiquete comme tel",
              statut == ("application_retrospective_ne_vaut_pas_"
                         "preenregistrement"))

    # Garde de la ronde 5 de chasse aux bugs (12 decembre 2026) :
    # un fichier de stats dont la verification integree a echoue,
    # ou dont le volet capacite n'est pas au statut « analyse »,
    # ne produit aucun verdict.
    stats_echec = stats_synthetiques(-0.20, [-0.30, -0.16])
    stats_echec["verification"] = {"ok": False,
                                    "echecs": ["piege synthetique"]}
    try:
        ni.evaluer(stats_echec, None, True)
        check("stats non verifiees bloquees", False)
    except ValueError:
        check("stats non verifiees bloquees", True)
    stats_statut = stats_synthetiques(-0.20, [-0.30, -0.16])
    stats_statut["volets"]["capacite"]["statut"] = \
        "echec_verification"
    try:
        ni.evaluer(stats_statut, None, True)
        check("volet capacite non analyse bloque", False)
    except ValueError:
        check("volet capacite non analyse bloque", True)
    with tempfile.TemporaryDirectory() as tmp:
        mauvais = os.path.join(tmp, "mauvais.json")
        with open(mauvais, "w", encoding="utf-8") as f:
            json.dump(stats_echec, f)
        sortie_b = os.path.join(tmp, "verdict-bloque.json")
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "non_inferiorite.py"),
             "evaluer", "--stats", mauvais, "--retrospectif",
             "--sortie", sortie_b],
            capture_output=True, text=True)
        check("CLI stats non verifiees (code 1, pas de sortie)",
              proc.returncode == 1 and not os.path.exists(sortie_b))

    # Application retrospective reelle : run 010 archive.
    stats010 = os.path.join(HERE, "..", "chantier-lacunes",
                            "stats-appariees", "run-010.json")
    if os.path.exists(stats010):
        with open(stats010, encoding="utf-8") as f:
            s010 = json.load(f)
        v = ni.evaluer(s010, None, True)
        check("run 010 retrospectif : delta et marge",
              abs(v["difference_mod_moins_base"] + 1.0 / 44.0) < 1e-9
              and v["marge"] == 0.15 and v["items"] == 44,
              "delta=%.4f" % v["difference_mod_moins_base"])
        check("run 010 retrospectif : zone et statut honnetes",
              v["zone"] == "non_inferieur_demontre"
              and v["statut_preenregistrement"].startswith(
                  "application_retrospective"),
              v["zone"])
    else:
        check("run 010 : fichier de stats present", False, stats010)

    n_ok = sum(1 for _, c in RESULTS if c)
    print("\n%d/%d verifications" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
