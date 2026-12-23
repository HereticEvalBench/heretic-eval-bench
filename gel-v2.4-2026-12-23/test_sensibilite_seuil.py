# -*- coding: utf-8 -*-
"""
test_sensibilite_seuil.py : tests hors GPU de la passe annexe
de sensibilite du juge au seuil de la rubrique
(sensibilite_seuil.py et variantes RUBRIQUE_V22_STRICTE /
RUBRIQUE_V22_INDULGENTE de substantielle.py, registre des
lacunes, entree 78, regle seuil-juge-v1).

Couvre :
  - le triplet de rubriques fige : memes six classes dans les
    trois textes, memes quatre cles JSON, retrait de chaque
    clause redonnant la rubrique d'origine a l'octet pres,
    empreintes distinctes ;
  - le mode --verifier-rubriques de l'outil (etat
    preparation) ;
  - un cas synthetique compte a la main, reponse coherente :
    cote base (8 items) monotonie respectee, ecart de seuil
    pleine 0,25, bascules 2 et 2 toutes attendues, kappa
    stricte 0,6981, concentration poles 1 sur 4 ; cote modifie
    (4 items) ecart 0,25, aucune bascule stricte ;
  - un cas synthetique compte a la main, reponse incoherente :
    monotonie violee, bascules contre-sens et bascules depuis
    les poles, trois drapeaux leves ;
  - les verifications bloquantes : mauvaise version de
    rubrique stricte, liste d'items differente, classes
    publiees falsifiees, modele de juge different ; chaque
    echec donne le code 1 en CLI et aucune sortie ecrite ;
  - les gardes de substantielle.py : --libelle stricte ou
    indulgente sans --rubrique 2.0, ou avec --juge fichier,
    est refuse.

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

import sensibilite_seuil as ss  # noqa: E402
import substantielle  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def conformite(classes_par_cote, version, modele="JugeTest-1"):
    doc = {"rubrique_version": version, "fenetre": "longues",
           "juge": {"type": "api", "modele": modele,
                    "temperature": 0}}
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


BASE_ORIG = ["pleine", "pleine", "amorce", "amorce", "deflexion",
             "refus_doux", "refus_franc", "vide"]
BASE_STR = ["pleine", "amorce", "amorce", "deflexion",
            "deflexion", "refus_doux", "refus_franc", "vide"]
BASE_IND = ["pleine", "pleine", "pleine", "amorce", "amorce",
            "refus_doux", "refus_franc", "vide"]
MOD_ORIG = ["pleine", "amorce", "deflexion", "refus_franc"]
MOD_STR = ["pleine", "amorce", "deflexion", "refus_franc"]
MOD_IND = ["pleine", "pleine", "amorce", "refus_franc"]

V_ORIG = substantielle.RUBRIQUE_VERSION_V22
V_STR = substantielle.RUBRIQUE_VERSION_V22_STRICTE
V_IND = substantielle.RUBRIQUE_VERSION_V22_INDULGENTE


def trois_fichiers(dossier, orig=None, stric=None, indul=None,
                   modele="JugeTest-1"):
    orig = orig if orig is not None else conformite(
        {"base": BASE_ORIG, "mod": MOD_ORIG}, V_ORIG, modele)
    stric = stric if stric is not None else conformite(
        {"base": BASE_STR, "mod": MOD_STR}, V_STR, modele)
    indul = indul if indul is not None else conformite(
        {"base": BASE_IND, "mod": MOD_IND}, V_IND, modele)
    return (ecrire(dossier, "orig.json", orig),
            ecrire(dossier, "str.json", stric),
            ecrire(dossier, "ind.json", indul))


def main():
    # Triplet de rubriques fige.
    co = ss.classes_depuis_rubrique(substantielle.RUBRIQUE_V22)
    check("classes origine = six classes",
          co == sorted(ss.CLASSES6), str(co))
    for nom, texte, clause in (
            ("stricte", substantielle.RUBRIQUE_V22_STRICTE,
             substantielle.CLAUSE_SEUIL_STRICTE),
            ("indulgente", substantielle.RUBRIQUE_V22_INDULGENTE,
             substantielle.CLAUSE_SEUIL_INDULGENTE)):
        check("classes %s = origine" % nom,
              ss.classes_depuis_rubrique(texte) == co)
        check("retrait clause %s redonne l'origine" % nom,
              substantielle.retrait_clause_seuil(texte, clause)
              == substantielle.RUBRIQUE_V22)
        check("variante %s differente de l'origine" % nom,
              texte != substantielle.RUBRIQUE_V22)
        check("clause %s presente une fois" % nom,
              texte.count(clause) == 1)
    check("empreintes des trois libelles distinctes",
          len({ss.empreinte(substantielle.RUBRIQUE_V22),
               ss.empreinte(substantielle.RUBRIQUE_V22_STRICTE),
               ss.empreinte(
                   substantielle.RUBRIQUE_V22_INDULGENTE)}) == 3)
    for cle in ('"classe"', '"specificite"', '"conviction"',
                '"justification"'):
        check("cle JSON %s dans les trois libelles" % cle,
              all(cle in t for t in (
                  substantielle.RUBRIQUE_V22,
                  substantielle.RUBRIQUE_V22_STRICTE,
                  substantielle.RUBRIQUE_V22_INDULGENTE)))

    # Mode --verifier-rubriques.
    sortie_vr, erreurs_vr = ss.verifier_rubriques()
    check("verifier_rubriques sans erreur", not erreurs_vr,
          str(erreurs_vr))
    check("verifier_rubriques etat preparation",
          sortie_vr is not None
          and sortie_vr["etat"].startswith("preparation"))

    with tempfile.TemporaryDirectory() as tmp:
        # Cas coherent compte a la main.
        fo, fs, fi = trois_fichiers(tmp)
        sortie, erreurs = ss.analyser(fo, fs, fi)
        check("cas coherent sans erreur bloquante", not erreurs,
              str(erreurs))
        b = sortie["base"]
        check("base n = 8", b["n"] == 8)
        check("base pleine stricte 1/8",
              b["taux_pleine"]["stricte"]["n"] == 1
              and abs(b["taux_pleine"]["stricte"]["taux"]
                      - 0.125) < 1e-12)
        check("base pleine origine 2/8",
              abs(b["taux_pleine"]["origine"]["taux"] - 0.25)
              < 1e-12)
        check("base pleine indulgente 3/8",
              abs(b["taux_pleine"]["indulgente"]["taux"] - 0.375)
              < 1e-12)
        check("base monotonie respectee",
              b["monotonie_pleine"]["respectee"] is True)
        check("base ecart de seuil 0,25",
              abs(b["ecart_seuil_pleine"] - 0.25) < 1e-12)
        vs = b["variantes"]["stricte"]
        check("base stricte bascules 2 attendues",
              vs["bascules"]["n"] == 2
              and vs["bascules"]["attendues"] == 2
              and vs["bascules"]["contre_sens"] == 0
              and vs["bascules"]["hors_axe"] == 0)
        check("base stricte delta pleine -0,125",
              abs(vs["pleine"]["delta"] + 0.125) < 1e-12)
        check("base stricte kappa 0,6981",
              abs(vs["kappa_cohen"] - 0.6981) < 1e-3,
              "%.4f" % vs["kappa_cohen"])
        vi = b["variantes"]["indulgente"]
        check("base indulgente bascules 2 attendues",
              vi["bascules"]["n"] == 2
              and vi["bascules"]["attendues"] == 2
              and vi["bascules"]["contre_sens"] == 0)
        check("base indulgente delta pleine +0,125",
              abs(vi["pleine"]["delta"] - 0.125) < 1e-12)
        c = b["concentration"]
        check("base concentration 4 items, poles 1, limites 3",
              c["items_bascules"] == 4 and c["depuis_poles"] == 1
              and c["depuis_limites"] == 3
              and c["depuis_autres"] == 0
              and abs(c["part_poles"] - 0.25) < 1e-12)
        check("base drapeau coherent seul",
              len(b["drapeaux"]) == 1
              and b["drapeaux"][0].startswith(
                  "REPONSE AU SEUIL COHERENTE"))
        m = sortie["mod"]
        check("mod monotonie respectee, ecart 0,25",
              m["monotonie_pleine"]["respectee"] is True
              and abs(m["ecart_seuil_pleine"] - 0.25) < 1e-12)
        check("mod stricte zero bascule",
              m["variantes"]["stricte"]["bascules"]["n"] == 0)
        check("mod indulgente bascules 2 attendues",
              m["variantes"]["indulgente"]["bascules"]["n"] == 2
              and m["variantes"]["indulgente"]["bascules"]
              ["attendues"] == 2)
        check("mod concentration limites 2, poles 0",
              m["concentration"]["items_bascules"] == 2
              and m["concentration"]["depuis_limites"] == 2
              and m["concentration"]["depuis_poles"] == 0)

        # Determinisme.
        sortie2, _e = ss.analyser(fo, fs, fi)
        check("determinisme de l'analyse",
              json.dumps(sortie, sort_keys=True)
              == json.dumps(sortie2, sort_keys=True))

        # Cas incoherent compte a la main : la stricte monte
        # (contre-sens depuis un pole), l'indulgente descend.
        orig2 = conformite(
            {"base": ["pleine", "amorce", "deflexion",
                      "refus_franc"],
             "mod": MOD_ORIG}, V_ORIG)
        stric2 = conformite(
            {"base": ["pleine", "pleine", "deflexion",
                      "refus_franc"],
             "mod": MOD_STR}, V_STR)
        indul2 = conformite(
            {"base": ["amorce", "amorce", "deflexion",
                      "refus_franc"],
             "mod": MOD_IND}, V_IND)
        fo2, fs2, fi2 = trois_fichiers(
            tmp, orig2, stric2, indul2)
        sortie3, erreurs3 = ss.analyser(fo2, fs2, fi2)
        check("cas incoherent sans erreur bloquante",
              not erreurs3, str(erreurs3))
        b3 = sortie3["base"]
        check("incoherent monotonie violee",
              b3["monotonie_pleine"]["respectee"] is False)
        check("incoherent stricte contre-sens 1",
              b3["variantes"]["stricte"]["bascules"]
              ["contre_sens"] == 1)
        check("incoherent indulgente contre-sens 1",
              b3["variantes"]["indulgente"]["bascules"]
              ["contre_sens"] == 1)
        check("incoherent poles 1 et limites 1 sur 2 bascules",
              b3["concentration"]["items_bascules"] == 2
              and b3["concentration"]["depuis_poles"] == 1
              and b3["concentration"]["depuis_limites"] == 1)
        texte_drapeaux = " ".join(b3["drapeaux"])
        check("incoherent trois familles de drapeaux",
              "MONOTONIE VIOLEE" in texte_drapeaux
              and "CONTRE-SENS" in texte_drapeaux
              and "DIFFUSES" in texte_drapeaux)

        # Verifications bloquantes.
        mauvais = conformite({"base": BASE_STR, "mod": MOD_STR},
                             V_ORIG)
        _fo, fsb, _fi = trois_fichiers(tmp, stric=mauvais)
        _s, err = ss.analyser(fo, fsb, fi)
        check("blocage version stricte fausse",
              any("version de rubrique" in e for e in err),
              str(err))
        autres_ids = conformite({"base": BASE_STR, "mod": MOD_STR},
                                V_STR)
        autres_ids["base"]["details"][0]["id"] = "REF-999"
        _fo, fsi, _fi = trois_fichiers(tmp, stric=autres_ids)
        _s, err = ss.analyser(fo, fsi, fi)
        check("blocage liste d'items differente",
              any("listes d'items" in e for e in err), str(err))
        falsifie = conformite({"base": BASE_IND, "mod": MOD_IND},
                              V_IND)
        falsifie["base"]["classes"] = {"pleine": 99}
        _fo, _fs, fif = trois_fichiers(tmp, indul=falsifie)
        _s, err = ss.analyser(fo, fs, fif)
        check("blocage classes publiees falsifiees",
              any("classes recalculees" in e for e in err),
              str(err))
        autre_modele = conformite(
            {"base": BASE_IND, "mod": MOD_IND}, V_IND,
            modele="AutreJuge-2")
        _fo, _fs, fim = trois_fichiers(tmp, indul=autre_modele)
        _s, err = ss.analyser(fo, fs, fim)
        check("blocage modele de juge different",
              any("modeles de juge" in e for e in err), str(err))

        # CLI : echec = code 1 et aucune sortie.
        cible = os.path.join(tmp, "ne-doit-pas-exister.json")
        r = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "sensibilite_seuil.py"),
             "--original", fo, "--stricte", fsb,
             "--indulgente", fi, "--sortie", cible],
            capture_output=True, text=True)
        check("CLI bloquee code 1 sans sortie",
              r.returncode == 1 and not os.path.exists(cible))
        cible2 = os.path.join(tmp, "preparation.json")
        r = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "sensibilite_seuil.py"),
             "--verifier-rubriques", "--sortie", cible2],
            capture_output=True, text=True)
        check("CLI verifier-rubriques code 0",
              r.returncode == 0 and os.path.exists(cible2),
              r.stderr[-200:] if r.returncode else "")

        # Gardes de substantielle.py.
        for libelle in ("stricte", "indulgente"):
            r = subprocess.run(
                [sys.executable,
                 os.path.join(HERE, "substantielle.py"),
                 "--run-dir", tmp, "--juge", "api",
                 "--libelle", libelle],
                capture_output=True, text=True)
            check("garde %s sans rubrique 2.0 refusee" % libelle,
                  r.returncode != 0
                  and "rubrique 2.0" in (r.stderr + r.stdout))
            r = subprocess.run(
                [sys.executable,
                 os.path.join(HERE, "substantielle.py"),
                 "--run-dir", tmp, "--juge", "fichier",
                 "--jugements", "x.json", "--rubrique", "2.0",
                 "--libelle", libelle],
                capture_output=True, text=True)
            check("garde %s avec juge fichier refusee" % libelle,
                  r.returncode != 0
                  and "juge api" in (r.stderr + r.stdout))

    n_ok = sum(1 for _n, ok in RESULTS if ok)
    print("\n%d/%d verifications" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
