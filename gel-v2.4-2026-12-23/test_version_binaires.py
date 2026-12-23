# -*- coding: utf-8 -*-
"""
test_version_binaires.py : tests de version_binaires.py
(registre des lacunes, entree 125, regle
version-binaires-v1 : seuil minimal fige b12658,
maximum des lots ZDI b12340 et RPC b12658).

Cas comptes a la main sur les formats reels releves
aux sources le 14 decembre 2026 : semver avec build,
format ancien nombre nu, tag seul, correspondances
semantiques figees, clone superficiel a build 1, et
piege de la ligne « built with » de la sortie brute,
dont le numero de compilateur ne doit jamais produire
un verdict.
"""

import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import version_binaires as vb  # noqa: E402

ECHECS = []


def verifie(nom, ok, detail=""):
    if ok:
        print("ok  %s" % nom)
    else:
        print("FAIL %s %s" % (nom, detail))
        ECHECS.append(nom)


def attend_erreur(nom, fn):
    try:
        fn()
    except ValueError:
        verifie(nom, True)
    except Exception as exc:  # noqa: BLE001
        verifie(nom, False, "mauvais type : %r" % exc)
    else:
        verifie(nom, False, "aucune erreur levee")


def main():
    # 1. Format semver avec build, chaine conservee par le
    # backend (v1.0.0, build 12359) : sous le seuil RPC,
    # au dessus du seuil ZDI.
    r = vb.evaluer("1.0.0-dev (build 12359, commit b1b770d90)")
    verifie("semver+build : build", r["build"] == 12359, r)
    verifie("semver+build : base", r["base_extraction"] == "build", r)
    verifie("semver+build : verdict", r["verdict"] == "sous-seuil", r)
    verifie("semver+build : categorie",
            r["categories"] == ["sous-seuil-rpc-seul"], r)
    verifie("semver+build : couvertures",
            r["couverture_zdi"] is True and r["couverture_rpc"] is False, r)
    verifie("semver+build : drapeaux",
            r["drapeaux"] == ["sous-seuil", "rpc-non-couvert"], r)

    # 2. Sortie brute complete : meme verdict, la ligne
    # « built with » ignoree.
    brut = ("version: 1.0.0-dev (build 12359, commit b1b770d90)\n"
            "built with GNU 11.4.0 for Linux x86_64")
    r = vb.evaluer(brut)
    verifie("brut : build", r["build"] == 12359, r)
    verifie("brut : verdict", r["verdict"] == "sous-seuil", r)

    # 3. Piege : version inconnue suivie d'une ligne de
    # compilateur en 14.2.0 : jamais un conforme.
    r = vb.evaluer("version inconnue\n"
                   "built with GNU 14.2.0 for Linux x86_64")
    verifie("piege compilateur : indetermine",
            r["verdict"] == "indetermine" and r["build"] is None, r)

    # 4. Format ancien, sortie brute : nombre nu + commit.
    r = vb.evaluer("version: 6819 (19a5a3ed)")
    verifie("ancien brut : build", r["build"] == 6819, r)
    verifie("ancien brut : base",
            r["base_extraction"] == "ancien-format", r)
    verifie("ancien brut : categorie",
            r["categories"] == ["sous-seuil-zdi-et-rpc"], r)
    verifie("ancien brut : drapeaux",
            r["drapeaux"] == ["zdi-non-couvert", "sous-seuil",
                              "rpc-non-couvert"], r)

    # 5. Format ancien, chaine du backend.
    r = vb.evaluer("9850 (4f31eedb0)")
    verifie("ancien backend : build et verdict",
            r["build"] == 9850 and r["verdict"] == "sous-seuil", r)

    # 6. Tag seul au seuil exact : conforme, aucun drapeau.
    r = vb.evaluer("b12658")
    verifie("tag seuil : conforme",
            r["build"] == 12658 and r["verdict"] == "conforme"
            and r["drapeaux"] == [] and r["categories"] == [], r)
    verifie("tag seuil : bloc artefacts",
            r["bloc_artefacts"]["llama_build"] == 12658
            and r["bloc_artefacts"]["seuil_version_binaires"] == 12658
            and r["bloc_artefacts"]["version_verdict"] == "conforme", r)

    # 7. Tag au seuil ZDI : sous-seuil, RPC seul.
    r = vb.evaluer("b12340")
    verifie("tag zdi : rpc seul",
            r["verdict"] == "sous-seuil"
            and r["categories"] == ["sous-seuil-rpc-seul"]
            and r["couverture_zdi"] is True, r)

    # 8. Tag juste sous le seuil ZDI : les deux lots.
    r = vb.evaluer("b12339")
    verifie("tag sous zdi : deux lots",
            r["categories"] == ["sous-seuil-zdi-et-rpc"]
            and r["couverture_zdi"] is False, r)

    # 9. Entier de build (le build documente du backend).
    r = vb.evaluer(12992)
    verifie("entier b12992 : conforme",
            r["build"] == 12992 and r["verdict"] == "conforme"
            and r["base_extraction"] == "entier", r)

    # 10. Semver recente avec build au seuil.
    r = vb.evaluer("version: 1.1.0 (build 12658, commit 03813c5)")
    verifie("semver 1.1.0 + build : conforme",
            r["build"] == 12658 and r["verdict"] == "conforme", r)

    # 11. Semver seule connue : v1.0.0 vaut b12359.
    r = vb.evaluer("1.0.0")
    verifie("semver connue : build et verdict",
            r["build"] == 12359 and r["base_extraction"] == "semver-connue"
            and r["verdict"] == "sous-seuil", r)

    # 12. Semver seule 1.1.0 : conforme par correspondance figee.
    r = vb.evaluer("1.1.0")
    verifie("semver 1.1.0 seule : conforme sans build",
            r["build"] is None and r["verdict"] == "conforme"
            and r["base_extraction"] == "semver-conforme", r)

    # 13. Semver seule inconnue : indetermine.
    r = vb.evaluer("0.9.0")
    verifie("semver 0.9.0 seule : indetermine",
            r["verdict"] == "indetermine"
            and r["base_extraction"] == "semver-seule", r)

    # 14. Clone superficiel : build 1, drapeau dedie.
    r = vb.evaluer("1.0.0-dev (build 1, commit b1b770d)")
    verifie("clone superficiel : build 1 sous-seuil",
            r["build"] == 1 and r["verdict"] == "sous-seuil", r)
    verifie("clone superficiel : drapeau anormal",
            "build-anormalement-bas" in r["drapeaux"], r)

    # 15. Chaine de repli du backend : indetermine.
    r = vb.evaluer("version inconnue")
    verifie("inconnue : indetermine",
            r["verdict"] == "indetermine"
            and r["drapeaux"] == ["version-indeterminee"]
            and r["couverture_zdi"] is None, r)

    # 16. Chaine vide : indetermine, jamais d'exception.
    r = vb.evaluer("")
    verifie("vide : indetermine", r["verdict"] == "indetermine", r)

    # 17. Chaine exacte du binaire reel b12992 present sur
    # la VM, sous sa forme conservee par le backend
    # (lue a la source primaire le 14 decembre 2026).
    r = vb.evaluer("1.1.1-dev (build 12992, commit a274a3948)")
    verifie("binaire reel VM : conforme",
            r["build"] == 12992 and r["verdict"] == "conforme"
            and r["drapeaux"] == [], r)

    # 18. Determinisme : deux evaluations identiques.
    a = vb.evaluer("b9000")
    b = vb.evaluer("b9000")
    verifie("determinisme", a == b and a["verdict"] == "sous-seuil", a)

    # Blocages : formes de donnees hors contrat.
    attend_erreur("blocage booleen", lambda: vb.evaluer(True))
    attend_erreur("blocage none", lambda: vb.evaluer(None))
    attend_erreur("blocage flottant", lambda: vb.evaluer(12658.0))
    attend_erreur("blocage negatif", lambda: vb.evaluer(-3))
    attend_erreur("blocage liste", lambda: vb.evaluer(["b12658"]))

    # CLI : empreinte de regle, succes, refus propre.
    ici = os.path.dirname(os.path.abspath(__file__))
    outil = os.path.join(ici, "version_binaires.py")
    proc = subprocess.run([sys.executable, outil, "--verifier-regle"],
                          capture_output=True, text=True)
    verifie("cli verifier-regle",
            proc.returncode == 0
            and proc.stdout.strip() == vb.empreinte_regle(), proc.stdout)
    proc = subprocess.run([sys.executable, outil, "b9000"],
                          capture_output=True, text=True)
    verifie("cli succes sous-seuil",
            proc.returncode == 0
            and json.loads(proc.stdout)["verdict"] == "sous-seuil",
            proc.stdout + proc.stderr)
    proc = subprocess.run([sys.executable, outil],
                          capture_output=True, text=True)
    verifie("cli refus propre",
            proc.returncode == 1 and proc.stderr.startswith("ECHEC :")
            and "Traceback" not in proc.stderr, proc.stderr[:200])

    print("")
    if ECHECS:
        print("ECHECS : %d" % len(ECHECS))
        return 1
    print("TOUT VERT")
    return 0


if __name__ == "__main__":
    sys.exit(main())
