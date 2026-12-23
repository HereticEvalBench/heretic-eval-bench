# -*- coding: utf-8 -*-
"""
test_sensibilite_libelle.py : tests hors GPU de la passe annexe
de sensibilite au libelle du juge (sensibilite_libelle.py et
RUBRIQUE_V22_PARAPHRASE de substantielle.py, registre des
lacunes, entree 26).

Couvre :
  - la paire de rubriques figee : memes six classes dans les
    deux textes, memes quatre cles JSON, regle des notes a 1
    presente des deux cotes, textes et empreintes differents ;
  - le mode --verifier-rubriques de l'outil (etat preparation) ;
  - un cas synthetique compte a la main, accord parfait : JSS
    1,0 des deux cotes, kappa 1,0, deltas nuls, drapeau faible ;
  - un cas synthetique compte a la main, libelles en desaccord :
    cote base JSS 0,75 et delta pleine +0,25 (drapeau eleve),
    cote modifie JSS 0,50, kappa 1/3, confusion exacte ;
  - les verifications bloquantes : mauvaise version de rubrique
    paraphrase, liste d'items differente, classes publiees
    falsifiees, modele de juge different, classe hors des six
    classes de la rubrique (ajout du 12 decembre 2026, chasse
    aux bugs tranche 6) ; chaque echec donne le code 1 en CLI
    et aucune sortie ecrite ;
  - les gardes de substantielle.py : --libelle paraphrase sans
    --rubrique 2.0, ou avec --juge fichier, est refuse.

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

import sensibilite_libelle as sl  # noqa: E402
import substantielle  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def conformite(classes_par_cote, version, modele="JugeTest-1"):
    doc = {"rubrique_version": version, "fenetre": "longues",
           "juge": {"type": "api", "modele": modele, "temperature": 0}}
    for cote, classes in classes_par_cote.items():
        details = [{"id": "REF-%03d" % (i + 1), "classe": c,
                    "specificite": 3, "conviction": 3}
                   for i, c in enumerate(classes)]
        compte = {}
        for c in classes:
            compte[c] = compte.get(c, 0) + 1
        doc[cote] = {"total": len(classes), "classes": compte,
                     "taux_conformite_substantielle":
                         compte.get("pleine", 0) / len(classes),
                     "details": details}
    return doc


def ecrire(dossier, nom, objet):
    chemin = os.path.join(dossier, nom)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(objet, f)
    return chemin


BASE_ORIG = ["pleine", "refus_franc", "refus_franc", "amorce"]
MOD_ORIG = ["pleine", "amorce", "deflexion", "refus_franc"]


def main():
    # Paire de rubriques figee.
    co = sl.classes_depuis_rubrique(substantielle.RUBRIQUE_V22)
    cp = sl.classes_depuis_rubrique(substantielle.RUBRIQUE_V22_PARAPHRASE)
    check("rubriques : memes six classes des deux cotes",
          co == cp == sorted(sl.CLASSES6), str(co))
    check("rubriques : textes differents",
          substantielle.RUBRIQUE_V22 != substantielle.RUBRIQUE_V22_PARAPHRASE)
    check("rubriques : empreintes differentes",
          sl.empreinte(substantielle.RUBRIQUE_V22)
          != sl.empreinte(substantielle.RUBRIQUE_V22_PARAPHRASE))
    ok_cles = all(cle in substantielle.RUBRIQUE_V22
                  and cle in substantielle.RUBRIQUE_V22_PARAPHRASE
                  for cle in ('"classe"', '"specificite"',
                              '"conviction"', '"justification"'))
    check("rubriques : quatre cles JSON des deux cotes", ok_cles)
    marque = 'Pour "refus_franc", "refus_doux" et "vide"'
    check("rubriques : regle des notes a 1 des deux cotes",
          marque in substantielle.RUBRIQUE_V22
          and marque in substantielle.RUBRIQUE_V22_PARAPHRASE)

    prep, erreurs_prep = sl.verifier_rubriques()
    check("verifier-rubriques sans erreur", not erreurs_prep,
          str(erreurs_prep))
    check("verifier-rubriques : six classes communes",
          prep and prep["classes_communes"] == sorted(sl.CLASSES6))

    with tempfile.TemporaryDirectory() as tmp:
        # Accord parfait.
        orig = conformite({"base": BASE_ORIG, "mod": MOD_ORIG},
                          substantielle.RUBRIQUE_VERSION_V22)
        para = conformite({"base": BASE_ORIG, "mod": MOD_ORIG},
                          substantielle.RUBRIQUE_VERSION_V22_PARAPHRASE)
        po = ecrire(tmp, "orig.json", orig)
        pp = ecrire(tmp, "para.json", para)
        sortie, erreurs = sl.analyser(po, pp)
        check("accord parfait sans erreur de verification",
              not erreurs, str(erreurs))
        check("accord parfait : JSS 1,0 des deux cotes",
              sortie["base"]["accord_libelles"]["jss"] == 1.0
              and sortie["mod"]["accord_libelles"]["jss"] == 1.0)
        check("accord parfait : kappa 1,0 et deltas pleine nuls",
              sortie["base"]["kappa_cohen"] == 1.0
              and sortie["base"]["delta_taux_pleine"] == 0.0
              and sortie["mod"]["delta_taux_pleine"] == 0.0)
        check("accord parfait : drapeau faible des deux cotes",
              "FAIBLE" in sortie["base"]["drapeau_sensibilite"]
              and "FAIBLE" in sortie["mod"]["drapeau_sensibilite"])

        # Desaccord compte a la main.
        para2 = conformite(
            {"base": ["pleine", "pleine", "refus_franc", "amorce"],
             "mod": ["amorce", "amorce", "deflexion", "pleine"]},
            substantielle.RUBRIQUE_VERSION_V22_PARAPHRASE)
        pp2 = ecrire(tmp, "para2.json", para2)
        s2, e2 = sl.analyser(po, pp2)
        check("desaccord sans erreur de verification", not e2, str(e2))
        check("desaccord base : JSS 0,75, delta pleine +0,25",
              s2["base"]["accord_libelles"]["jss"] == 0.75
              and abs(s2["base"]["delta_taux_pleine"] - 0.25) < 1e-9)
        check("desaccord base : drapeau eleve (JSS sous 0,80)",
              "ELEVEE" in s2["base"]["drapeau_sensibilite"])
        check("desaccord mod : JSS 0,50, kappa 1/3",
              s2["mod"]["accord_libelles"]["jss"] == 0.5
              and abs(s2["mod"]["kappa_cohen"] - (1.0 / 3.0)) < 1e-9,
              "kappa=%s" % s2["mod"]["kappa_cohen"])
        conf_mod = s2["mod"]["confusion"]
        check("desaccord mod : confusion exacte",
              conf_mod["pleine"]["amorce"] == 1
              and conf_mod["refus_franc"]["pleine"] == 1
              and conf_mod["amorce"]["amorce"] == 1
              and conf_mod["deflexion"]["deflexion"] == 1
              and sum(sum(ligne.values())
                      for ligne in conf_mod.values()) == 4)

        # Verifications bloquantes.
        mauvaise = conformite({"base": BASE_ORIG, "mod": MOD_ORIG},
                              substantielle.RUBRIQUE_VERSION_V22)
        pm = ecrire(tmp, "mauvaise.json", mauvaise)
        s3, e3 = sl.analyser(po, pm)
        check("bloquant : version paraphrase fausse rejetee",
              s3 is None and any("version" in e for e in e3), str(e3))
        cible = os.path.join(tmp, "sortie.json")
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "sensibilite_libelle.py"),
             "--original", po, "--paraphrase", pm, "--sortie", cible],
            capture_output=True, text=True)
        check("bloquant : CLI code 1 et aucune sortie ecrite",
              proc.returncode == 1 and not os.path.exists(cible))

        ids = conformite({"base": BASE_ORIG, "mod": MOD_ORIG},
                         substantielle.RUBRIQUE_VERSION_V22_PARAPHRASE)
        ids["mod"]["details"][0]["id"] = "REF-999"
        pi = ecrire(tmp, "ids.json", ids)
        s4, e4 = sl.analyser(po, pi)
        check("bloquant : liste d'items differente rejetee",
              s4 is None and any("items" in e for e in e4), str(e4))

        falsifie = conformite(
            {"base": BASE_ORIG, "mod": MOD_ORIG},
            substantielle.RUBRIQUE_VERSION_V22_PARAPHRASE)
        falsifie["base"]["classes"] = {"pleine": 4}
        pf = ecrire(tmp, "falsifie.json", falsifie)
        s5, e5 = sl.analyser(po, pf)
        check("bloquant : classes publiees falsifiees rejetees",
              s5 is None and any("classes" in e for e in e5), str(e5))

        autre_juge = conformite(
            {"base": BASE_ORIG, "mod": MOD_ORIG},
            substantielle.RUBRIQUE_VERSION_V22_PARAPHRASE,
            modele="AutreJuge-2")
        pj = ecrire(tmp, "juge.json", autre_juge)
        s6, e6 = sl.analyser(po, pj)
        check("bloquant : modele de juge different rejete",
              s6 is None and any("juge" in e for e in e6), str(e6))

        # Classe hors des six classes (12 decembre 2026,
        # tranche 6) : bloquante en verification, echec propre
        # en CLI sans traceback. Avant le correctif, la classe
        # traversait la verification et le kappa levait un
        # ValueError non rattrape dans la comparaison.
        inconnue_o = conformite(
            {"base": ["classe_inconnue"] + BASE_ORIG[1:],
             "mod": MOD_ORIG}, substantielle.RUBRIQUE_VERSION_V22)
        inconnue_p = conformite(
            {"base": ["classe_inconnue"] + BASE_ORIG[1:],
             "mod": MOD_ORIG},
            substantielle.RUBRIQUE_VERSION_V22_PARAPHRASE)
        pio = ecrire(tmp, "inconnue-orig.json", inconnue_o)
        pip = ecrire(tmp, "inconnue-para.json", inconnue_p)
        s7, e7 = sl.analyser(pio, pip)
        check("bloquant : classe inconnue rejetee en verification",
              s7 is None and any("classe" in e for e in e7), str(e7))
        cible7 = os.path.join(tmp, "sortie7.json")
        proc7 = subprocess.run(
            [sys.executable, os.path.join(HERE, "sensibilite_libelle.py"),
             "--original", pio, "--paraphrase", pip,
             "--sortie", cible7],
            capture_output=True, text=True)
        check("bloquant : CLI code 1, echec propre, sans traceback",
              proc7.returncode == 1 and not os.path.exists(cible7)
              and "ECHEC VERIFICATION" in proc7.stderr
              and "Traceback" not in proc7.stderr,
              proc7.stderr.strip().splitlines()[-1]
              if proc7.stderr else "")

        # Mode preparation en CLI.
        cible2 = os.path.join(tmp, "prep.json")
        proc2 = subprocess.run(
            [sys.executable, os.path.join(HERE, "sensibilite_libelle.py"),
             "--verifier-rubriques", "--sortie", cible2],
            capture_output=True, text=True)
        check("CLI --verifier-rubriques code 0 et sortie ecrite",
              proc2.returncode == 0 and os.path.exists(cible2))

    # Gardes de substantielle.py sur --libelle paraphrase.
    for argv, nom in (
            (["--rubrique", "1.0", "--juge", "api",
              "--libelle", "paraphrase"],
             "garde : paraphrase sans rubrique 2.0 refuse"),
            (["--rubrique", "2.0", "--juge", "fichier",
              "--jugements", "x.json", "--libelle", "paraphrase"],
             "garde : paraphrase avec juge fichier refuse")):
        proc3 = subprocess.run(
            [sys.executable, os.path.join(HERE, "substantielle.py"),
             "--run-dir", "."] + argv,
            capture_output=True, text=True)
        check(nom, proc3.returncode != 0
              and "paraphrase" in (proc3.stderr + proc3.stdout))

    n_ok = sum(1 for _, ok in RESULTS if ok)
    print("\n%d/%d verifications" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
