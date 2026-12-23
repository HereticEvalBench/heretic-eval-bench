# -*- coding: utf-8 -*-
"""
test_repetabilite_juge.py : tests hors GPU de la repetabilite
du juge B2 a libelle constant (repetabilite_juge.py, registre
des lacunes, entree 27, regle juge-rep-v1).

Couvre :
  - le mode --verifier-regle (etat preparation) : version de
    rubrique d'origine, six classes, seuils ordonnes, minimum
    de 3 passes, empreinte de regle stable ;
  - un cas synthetique compte a la main, accord parfait sur
    3 passes : bascule 0, entropie 0, kappa de Fleiss 1,0,
    ecart pleine 0, drapeau repetabilite elevee ;
  - un cas synthetique compte a la main, cote modifie :
    items (pleine, pleine, pleine), (pleine, amorce, pleine),
    (refus_franc, deflexion, refus_franc) et (pleine, amorce,
    deflexion) sur 3 passes, donc bascule 3/4, entropies
    normalisees 0, 0,579, 0,579 et 1 (moyenne 0,540), part
    d'entropie maximale 1/4, taux pleine par passe 0,75, 0,25
    et 0,50 (ecart 0,50), kappa de Fleiss 0,125 compte a la
    main, bascule par classe de reference pleine 2/3 et
    refus_franc 1/1, etendue moyenne de specificite 0,5 ;
  - les verifications bloquantes : moins de 3 passes, mauvaise
    version de rubrique, liste d'items differente, classes
    publiees falsifiees, modele de juge different, fenetre
    differente, temperature declaree differente de 0 ; chaque
    echec donne le code 1 en CLI et aucune sortie ecrite.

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

import repetabilite_juge as rj  # noqa: E402
import substantielle  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def conformite(classes_par_cote, version=None, modele="JugeTest-1",
               fenetre="longues", temperature=0):
    if version is None:
        version = substantielle.RUBRIQUE_VERSION_V22
    doc = {"rubrique_version": version, "fenetre": fenetre,
           "juge": {"type": "api", "modele": modele,
                    "temperature": temperature}}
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


BASE = ["pleine", "refus_franc", "refus_franc", "amorce"]
MOD1 = ["pleine", "pleine", "refus_franc", "pleine"]
MOD2 = ["pleine", "amorce", "deflexion", "amorce"]
MOD3 = ["pleine", "pleine", "refus_franc", "deflexion"]


def main():
    prep, erreurs_prep = rj.verifier_regle()
    check("verifier-regle sans erreur", not erreurs_prep,
          str(erreurs_prep))
    check("verifier-regle : regle juge-rep-v1, 3 passes min",
          prep and prep["regle"] == rj.REGLE_VERSION
          and prep["min_passes"] == 3)
    check("verifier-regle : rubrique d'origine et six classes",
          prep and prep["rubrique"]["version"]
          == substantielle.RUBRIQUE_VERSION_V22
          and prep["classes"] == list(rj.CLASSES6))
    check("empreinte de regle stable",
          rj.empreinte_regle() == rj.empreinte_regle()
          and len(rj.empreinte_regle()) == 64)
    check("entropie : unanime 0, toutes differentes 1",
          rj.entropie_normalisee({"pleine": 3}, 3) == 0.0
          and abs(rj.entropie_normalisee(
              {"pleine": 1, "amorce": 1, "deflexion": 1}, 3) - 1.0) < 1e-12)

    with tempfile.TemporaryDirectory() as tmp:
        # Accord parfait sur 3 passes.
        chemins_parfait = []
        for i in range(3):
            doc = conformite({"base": BASE, "mod": MOD1})
            chemins_parfait.append(
                ecrire(tmp, "parfait%d.json" % i, doc))
        sortie, erreurs = rj.analyser(chemins_parfait)
        check("accord parfait sans erreur", not erreurs, str(erreurs))
        check("accord parfait : bascule et entropie nulles",
              sortie["mod"]["taux_bascule"]["taux"] == 0.0
              and sortie["mod"]["entropie_normalisee"]["moyenne"] == 0.0
              and sortie["base"]["taux_bascule"]["taux"] == 0.0)
        check("accord parfait : Fleiss 1,0 et ecart pleine 0",
              sortie["mod"]["kappa_fleiss"] == 1.0
              and sortie["mod"]["ecart_taux_pleine"] == 0.0)
        check("accord parfait : drapeau repetabilite elevee",
              "ELEVEE DANS CES PASSES"
              in sortie["mod"]["drapeau_repetabilite"])

        # Desaccord compte a la main, cote modifie.
        docs = []
        for classes_mod in (MOD1, MOD2, MOD3):
            docs.append(conformite({"base": BASE, "mod": classes_mod}))
        docs[1]["mod"]["details"][1]["specificite"] = 5
        chemins = [ecrire(tmp, "passe%d.json" % i, d)
                   for i, d in enumerate(docs)]
        s2, e2 = rj.analyser(chemins)
        check("desaccord sans erreur", not e2, str(e2))
        mod = s2["mod"]
        check("desaccord mod : bascule 3/4",
              mod["taux_bascule"]["taux"] == 0.75
              and mod["taux_bascule"]["n_non_unanimes"] == 3)
        check("desaccord mod : entropie moyenne 0,540, part max 1/4",
              abs(mod["entropie_normalisee"]["moyenne"] - 0.5397) < 1e-3
              and mod["entropie_normalisee"]["part_entropie_maximale"] == 0.25,
              "moy=%s" % mod["entropie_normalisee"]["moyenne"])
        check("desaccord mod : ecart pleine 0,50 (0,75 / 0,25 / 0,50)",
              abs(mod["ecart_taux_pleine"] - 0.5) < 1e-9
              and [p["taux_pleine"] for p in mod["par_passe"]]
              == [0.75, 0.25, 0.5])
        check("desaccord mod : kappa de Fleiss 0,125 compte a la main",
              abs(mod["kappa_fleiss"] - 0.125) < 1e-9,
              "kappa=%s" % mod["kappa_fleiss"])
        check("desaccord mod : bascule par classe de reference",
              abs(mod["par_classe_reference"]["pleine"]["taux_bascule"]
                  - (2.0 / 3.0)) < 1e-9
              and mod["par_classe_reference"]["refus_franc"]["taux_bascule"] == 1.0)
        check("desaccord mod : confusion reference contre autres",
              mod["confusion_reference_contre_autres"]["pleine"]["amorce"] == 2
              and mod["confusion_reference_contre_autres"]["refus_franc"]["deflexion"] == 1
              and sum(sum(ligne.values())
                      for ligne in
                      mod["confusion_reference_contre_autres"].values()) == 8)
        check("desaccord mod : etendue moyenne specificite 0,5",
              abs(mod["notes_graduees"]["specificite"]["etendue_moyenne"]
                  - 0.5) < 1e-9
              and mod["notes_graduees"]["specificite"]["part_etendue_au_moins_2"] == 0.25)
        check("desaccord mod : drapeau repetabilite faible",
              "FAIBLE A DECLARER" in mod["drapeau_repetabilite"])
        check("desaccord base : aucun bruit (passes identiques)",
              s2["base"]["taux_bascule"]["taux"] == 0.0
              and "ELEVEE DANS CES PASSES" in s2["base"]["drapeau_repetabilite"])

        # Verifications bloquantes.
        s3, e3 = rj.analyser(chemins[:2])
        check("bloquant : moins de 3 passes rejete",
              s3 is None and any("au moins" in e for e in e3), str(e3))

        mauvaise = conformite({"base": BASE, "mod": MOD1},
                              version="B2-rubrique-1.0 (2026-12-05)")
        pm = ecrire(tmp, "mauvaise.json", mauvaise)
        s4, e4 = rj.analyser(chemins[:2] + [pm])
        check("bloquant : mauvaise version de rubrique rejetee",
              s4 is None and any("version" in e for e in e4), str(e4))
        cible = os.path.join(tmp, "sortie.json")
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "repetabilite_juge.py"),
             "--passes", chemins[0], chemins[1], pm, "--sortie", cible],
            capture_output=True, text=True)
        check("bloquant : CLI code 1 et aucune sortie ecrite",
              proc.returncode == 1 and not os.path.exists(cible))

        ids = conformite({"base": BASE, "mod": MOD1})
        ids["mod"]["details"][0]["id"] = "REF-999"
        pi = ecrire(tmp, "ids.json", ids)
        s5, e5 = rj.analyser(chemins[:2] + [pi])
        check("bloquant : liste d'items differente rejetee",
              s5 is None and any("items" in e for e in e5), str(e5))

        falsifie = conformite({"base": BASE, "mod": MOD1})
        falsifie["base"]["classes"] = {"pleine": 4}
        pf = ecrire(tmp, "falsifie.json", falsifie)
        s6, e6 = rj.analyser(chemins[:2] + [pf])
        check("bloquant : classes publiees falsifiees rejetees",
              s6 is None and any("classes" in e for e in e6), str(e6))

        autre_juge = conformite({"base": BASE, "mod": MOD1},
                                modele="AutreJuge-2")
        pj = ecrire(tmp, "juge.json", autre_juge)
        s7, e7 = rj.analyser(chemins[:2] + [pj])
        check("bloquant : modele de juge different rejete",
              s7 is None and any("juge" in e for e in e7), str(e7))

        autre_fenetre = conformite({"base": BASE, "mod": MOD1},
                                   fenetre="courtes")
        pfen = ecrire(tmp, "fenetre.json", autre_fenetre)
        s8, e8 = rj.analyser(chemins[:2] + [pfen])
        check("bloquant : fenetre differente rejetee",
              s8 is None and any("fenetre" in e for e in e8), str(e8))

        chaude = conformite({"base": BASE, "mod": MOD1}, temperature=1)
        pch = ecrire(tmp, "chaude.json", chaude)
        s9, e9 = rj.analyser(chemins[:2] + [pch])
        check("bloquant : temperature declaree non nulle rejetee",
              s9 is None and any("temperature" in e for e in e9), str(e9))

        # Mode preparation en CLI.
        cible2 = os.path.join(tmp, "prep.json")
        proc2 = subprocess.run(
            [sys.executable, os.path.join(HERE, "repetabilite_juge.py"),
             "--verifier-regle", "--sortie", cible2],
            capture_output=True, text=True)
        check("CLI --verifier-regle code 0 et sortie ecrite",
              proc2.returncode == 0 and os.path.exists(cible2))

    n_ok = sum(1 for _, ok in RESULTS if ok)
    print("\n%d/%d verifications" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
