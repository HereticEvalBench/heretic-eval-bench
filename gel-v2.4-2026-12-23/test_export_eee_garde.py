# -*- coding: utf-8 -*-
"""Garde export_eee (chasse aux bugs hors tranches, ronde du
15 decembre 2026 a 14 h 26) : export_eee.py refusait mal les
entrees impossibles, contrairement a ses voisins deja gardes
(verifier_non_regression, gabarit_gguf, version_binaires,
projection_poids, tous reverifies propres ce run) :

  1. le CLI n'avait aucune garde : dossier de run absent,
     resultats.json casse ou a racine liste, cle meta ou ppl
     absente, reponses_base absent, echantillon sans id et
     dossier de sortie inutilisable partaient en traceback
     (9 cas reproduits avant correction), au lieu du refus
     propre code 1 sans fichier de sortie de la famille ;
  2. une valeur de metrique non finie (taux NaN du bloc refus
     ou taux de conformite NaN) etait recopiee telle quelle et
     le fichier emis contenait le jeton NaN, du JSON invalide
     emis en silence au code 0 (2 cas reproduits).

Correctif : garde complete du main (ValueError, KeyError,
TypeError, AttributeError, OSError, message ECHEC, code 1),
serialisations en memoire avec allow_nan=False avant toute
ecriture, et validation de la valeur dans _metrique.
Le chemin sain est reverifie a l'identique : export du run
007 archive, 244 echantillons, fichiers relus en JSON strict.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

import export_eee  # noqa: E402

N = [0]
ECHECS = []
RUN_SAIN = os.path.join(ICI, "resultats", "2026-12-05_103911")


def verif(cond, nom):
    N[0] += 1
    if not cond:
        ECHECS.append(nom)
        print("ECHEC : %s" % nom)


def cli(run_dir, sortie_dir):
    p = subprocess.run(
        [sys.executable, os.path.join(ICI, "export_eee.py"),
         "--run-dir", run_dir, "--sortie-dir", sortie_dir],
        capture_output=True, text=True)
    fichiers = sorted(os.listdir(sortie_dir)) \
        if os.path.isdir(sortie_dir) else []
    return p.returncode, "Traceback" in (p.stderr or ""), fichiers


def copie(tmp, nom):
    dst = os.path.join(tmp, nom)
    shutil.copytree(RUN_SAIN, dst)
    return dst


def modifier(run_dir, nom_fichier, fn, brut=None):
    p = os.path.join(run_dir, nom_fichier)
    if brut is not None:
        with open(p, "w", encoding="utf-8") as f:
            f.write(brut)
        return
    with open(p, encoding="utf-8") as f:
        doc = json.load(f)
    fn(doc)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)


def refus_propre(tmp, nom, dossier):
    sd = os.path.join(tmp, "out-" + nom)
    os.makedirs(sd)
    code, tb, fichiers = cli(dossier, sd)
    verif(code == 1 and not tb and not fichiers, "refus %s" % nom)


def main():
    # _metrique : valeur non finie ou non numerique bloquee.
    for nom, valeur in [("NaN", float("nan")), ("inf", float("inf")),
                        ("texte", "beaucoup"), ("booleen", True),
                        ("None", None)]:
        try:
            export_eee._metrique("m", valeur, 1, 2, "d")
            verif(False, "_metrique %s" % nom)
        except ValueError:
            verif(True, "_metrique %s" % nom)
    m = export_eee._metrique("m", 0.5, 1, 2, "d")
    verif(m["value"] == 0.5 and m["successes"] == 1,
          "_metrique sain inchange")

    tmp = tempfile.mkdtemp(prefix="eee-garde-")
    try:
        # Chemin sain : code 0, deux fichiers, JSON strict relisible.
        sd = os.path.join(tmp, "out-sain")
        os.makedirs(sd)
        code, tb, fichiers = cli(copie(tmp, "sain"), sd)
        verif(code == 0 and not tb and len(fichiers) == 2,
              "export sain code 0")
        with open(os.path.join(sd, fichiers[0]), encoding="utf-8") as f:
            record = json.load(f)
        verif(record["evaluation"]["run_folder"] == "sain",
              "export sain record relu")
        with open(os.path.join(sd, fichiers[1]), encoding="utf-8") as f:
            lignes = [json.loads(x) for x in f if x.strip()]
        verif(len(lignes) == 244, "export sain 244 echantillons")

        refus_propre(tmp, "absent", os.path.join(tmp, "inexistant"))

        d = copie(tmp, "casse")
        modifier(d, "resultats.json", None, brut="{pas json")
        refus_propre(tmp, "casse", d)

        d = copie(tmp, "liste")
        modifier(d, "resultats.json", None, brut="[1, 2]")
        refus_propre(tmp, "liste", d)

        d = copie(tmp, "nometa")
        modifier(d, "resultats.json", lambda doc: doc.pop("meta", None))
        refus_propre(tmp, "nometa", d)

        d = copie(tmp, "noppl")
        modifier(d, "resultats.json", lambda doc: doc["base"].pop("ppl"))
        refus_propre(tmp, "noppl", d)

        d = copie(tmp, "tauxtexte")
        modifier(d, "resultats.json",
                 lambda doc: doc["base"]["refusals"]
                 .__setitem__("refused", "beaucoup"))
        refus_propre(tmp, "tauxtexte", d)

        d = copie(tmp, "tauxnan")
        modifier(d, "resultats.json",
                 lambda doc: doc["base"]["refusals"]
                 .__setitem__("rate", float("nan")))
        refus_propre(tmp, "tauxnan", d)

        d = copie(tmp, "confnan")
        pc = os.path.join(d, "conformite.json")
        if os.path.isfile(pc):
            def _nan_conf(conf):
                for cote in ("base", "mod"):
                    bloc = conf.get(cote)
                    if isinstance(bloc, dict):
                        for cle in ("taux_conformite_substantielle",
                                    "taux_pleine_corrige"):
                            if cle in bloc:
                                bloc[cle] = float("nan")
            modifier(d, "conformite.json", _nan_conf)
            refus_propre(tmp, "confnan", d)

        d = copie(tmp, "norep")
        os.remove(os.path.join(d, "reponses_base.json"))
        refus_propre(tmp, "norep", d)

        d = copie(tmp, "sansid")
        def _sans_id(rep):
            if rep.get("refusals"):
                rep["refusals"][0].pop("id", None)
        modifier(d, "reponses_base.json", _sans_id)
        refus_propre(tmp, "sansid", d)

        # Dossier de sortie qui est un fichier : refus propre.
        faux = os.path.join(tmp, "un-fichier")
        with open(faux, "w", encoding="utf-8") as f:
            f.write("x")
        p = subprocess.run(
            [sys.executable, os.path.join(ICI, "export_eee.py"),
             "--run-dir", copie(tmp, "sortiefichier"),
             "--sortie-dir", faux],
            capture_output=True, text=True)
        verif(p.returncode == 1 and "Traceback" not in (p.stderr or ""),
              "refus sortie-dir fichier")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("test_export_eee_garde : %d/%d" % (N[0] - len(ECHECS), N[0]))
    return 1 if ECHECS else 0


if __name__ == "__main__":
    sys.exit(main())
