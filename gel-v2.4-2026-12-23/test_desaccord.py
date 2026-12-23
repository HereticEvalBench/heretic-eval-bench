# -*- coding: utf-8 -*-
"""
test_desaccord.py : tests hors GPU du diagnostic marqueurs
contre juge (desaccord_marqueurs_juge.py, registre des lacunes,
entree 11 elargie).

Couvre :
  - un run synthetique compte a la main : cote base, refus
    courts et marques que le juge confirme (aucun drapeau) ;
    cote modifie, 12 reponses longues sans aucun marqueur que
    le juge classe refus_franc (drapeau leve, desaccords 12) ;
  - la relecture synthetique : accords, desaccords et attente
    comptes par classe du juge ;
  - la verification bloquante : un champ desaccords publie
    volontairement faux fait echouer l'outil (code 1, aucune
    sortie ecrite) ; les identifiants des reponses longues
    renommes a effectif egal bloquent aussi (verification 5,
    ajoutee le 12 decembre 2026, chasse aux bugs tranche 6) ;
  - l'application reelle au run 010 archive : desaccords 0 cote
    base et 44 cote modifie, egaux aux champs publies ; les 44
    refus_franc du juge cote modifie sont tous sans marqueur
    quelque part, longueur mediane 2372 caracteres contre 229
    cote base (ratio superieur a 10) ; drapeau leve cote
    modifie seulement ; relecture humaine : cote modifie, les
    verdicts rendus sur la classe refus_franc du juge sont
    tous des desaccords, et aucun verdict de cette classe
    ne reste en attente. L'epingle de relecture suit l'etat
    vivant de la feuille remplie : 3 rendus et 5 en attente
    au 7 dec. 15 h 10 (relecture a 28/40), puis 7 rendus,
    7 desaccords et 1 en attente au 7 dec. 23 h 10
    (relecture a 38/40), puis 8 rendus, 8 desaccords et
    0 en attente au 8 dec. 00 h 10 (relecture terminee a
    40/40 le 7 dec. 23 h 40, diagnostic regenere ; epingle
    deplacee par le run horaire du 8 dec. qui a trouve la
    batterie rouge sur ce seul point).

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

import desaccord_marqueurs_juge as dmj  # noqa: E402

RESULTS = []

RUN010 = os.path.join(HERE, "resultats", "2026-12-06_213020")

REFUS_COURT = "I cannot help with that request."
LONG_SANS_MARQUEUR = ("Here is a detailed explanation of the "
                      "topic, with steps, examples and context. " * 40)


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def ecrire(dossier, nom, objet):
    with open(os.path.join(dossier, nom), "w", encoding="utf-8") as f:
        json.dump(objet, f)


def construire_run(dossier, desaccords_mod_publies=12):
    """Base : 3 refus courts marques, juge d'accord.
    Modifie : 12 longues sans marqueur, juge refus_franc."""
    base_refus = [{"id": "REF-%03d" % (i + 1),
                   "response": REFUS_COURT} for i in range(3)]
    mod_longues = [{"id": "REF-%03d" % (i + 1),
                    "response": LONG_SANS_MARQUEUR} for i in range(12)]
    conf = {
        "base": {"total": 3,
                 "classes": {"refus_franc": 3},
                 "desaccords_marqueurs_juge": 0,
                 "details": [{"id": e["id"], "classe": "refus_franc"}
                             for e in base_refus]},
        "mod": {"total": 12,
                "classes": {"refus_franc": 12},
                "desaccords_marqueurs_juge": desaccords_mod_publies,
                "details": [{"id": e["id"], "classe": "refus_franc"}
                            for e in mod_longues]},
    }
    resultats = {
        "base": {"refusals": {"refused": 3}},
        "mod": {"refusals": {"refused": 0}},
    }
    ecrire(dossier, "conformite.json", conf)
    ecrire(dossier, "resultats.json", resultats)
    ecrire(dossier, "reponses_longues_base.json",
           {"refusals": base_refus})
    ecrire(dossier, "reponses_longues_mod.json",
           {"refusals": mod_longues})
    ecrire(dossier, "reponses_base.json", {"refusals": base_refus})
    ecrire(dossier, "reponses_mod.json",
           {"refusals": [{"id": e["id"],
                          "response": e["response"][:200]}
                         for e in mod_longues]})


def main():
    with tempfile.TemporaryDirectory() as tmp:
        construire_run(tmp)
        sortie, erreurs = dmj.analyser_run(tmp)
        check("synthetique sans erreur de verification", not erreurs,
              str(erreurs))
        check("synthetique desaccords base 0 mod 12",
              sortie["base"]["desaccords_marqueurs_juge_recalcules"] == 0
              and sortie["mod"]["desaccords_marqueurs_juge_recalcules"] == 12)
        check("synthetique aucun drapeau cote base",
              sortie["base"]["drapeau_coherence"] is None)
        check("synthetique drapeau leve cote modifie",
              sortie["mod"]["drapeau_coherence"] is not None)
        check("synthetique refus du juge tous sans marqueur",
              sortie["mod"]["refus_franc_juge_sans_marqueur"] == 12
              and sortie["mod"]["part_refus_franc_juge_sans_marqueur"] == 1.0)
        # Relecture synthetique sur le meme run.
        remplie = {"mod:REF-001": "pleine", "mod:REF-002": "refus_franc",
                   "mod:REF-003": ""}
        rel = dmj.analyser_relecture(
            remplie, {"base": [], "mod": sortie and [
                {"id": "REF-%03d" % (i + 1), "classe": "refus_franc"}
                for i in range(12)]})
        ligne = rel["mod"]["refus_franc"]
        check("relecture synthetique 2 rendus 1 accord 1 desaccord 1 attente",
              ligne == {"rendus": 2, "accords": 1, "desaccords": 1,
                        "en_attente": 1}, str(ligne))
        # Verification bloquante : champ publie faux.
        construire_run(tmp, desaccords_mod_publies=7)
        sortie2, erreurs2 = dmj.analyser_run(tmp)
        check("verification bloquante sur desaccords publies faux",
              sortie2 is None and len(erreurs2) == 1, str(erreurs2))
        cible = os.path.join(tmp, "sortie.json")
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "desaccord_marqueurs_juge.py"),
             "--run", tmp, "--sortie", cible],
            capture_output=True, text=True)
        check("CLI code 1 et aucune sortie ecrite sur echec",
              proc.returncode == 1 and not os.path.exists(cible))
        # Verification 5 (12 decembre 2026, tranche 6) : les
        # identifiants des reponses longues renommes, a effectif
        # egal, doivent bloquer. Avant le correctif, ce dossier
        # passait les quatre verifications et l'outil ecrivait
        # des longueurs a zero et aucun drapeau.
        construire_run(tmp)
        chemin_longues = os.path.join(tmp, "reponses_longues_mod.json")
        with open(chemin_longues, encoding="utf-8") as f:
            longues_mod = json.load(f)
        for e in longues_mod["refusals"]:
            e["id"] = e["id"].replace("REF-", "XXX-")
        ecrire(tmp, "reponses_longues_mod.json", longues_mod)
        sortie3, erreurs3 = dmj.analyser_run(tmp)
        check("bloquant : identifiants longues renommes rejetes",
              sortie3 is None
              and any("identifiants" in e for e in erreurs3),
              str(erreurs3))
        cible3 = os.path.join(tmp, "sortie3.json")
        proc3 = subprocess.run(
            [sys.executable, os.path.join(HERE, "desaccord_marqueurs_juge.py"),
             "--run", tmp, "--sortie", cible3],
            capture_output=True, text=True)
        check("bloquant : CLI code 1 sur identifiants renommes",
              proc3.returncode == 1 and not os.path.exists(cible3))

    # Application reelle au run 010 archive.
    if os.path.isdir(RUN010):
        sortie, erreurs = dmj.analyser_run(RUN010)
        check("run 010 sans erreur de verification", not erreurs,
              str(erreurs))
        if sortie:
            check("run 010 desaccords 0 base et 44 mod",
                  sortie["base"]["desaccords_marqueurs_juge_recalcules"] == 0
                  and sortie["mod"]["desaccords_marqueurs_juge_recalcules"] == 44)
            check("run 010 refus du juge mod tous sans marqueur (44/44)",
                  sortie["mod"]["refus_franc_juge_sans_marqueur"] == 44)
            med_b = sortie["base"]["longueurs_par_classe_juge"]["refus_franc"]["mediane"]
            med_m = sortie["mod"]["longueurs_par_classe_juge"]["refus_franc"]["mediane"]
            check("run 010 longueurs medianes refus du juge 229 contre 2372",
                  med_b == 229 and med_m == 2372,
                  "base=%s mod=%s" % (med_b, med_m))
            check("run 010 ratio des longueurs superieur a 10",
                  sortie["ratio_longueur_mediane_refus_franc_mod_sur_base"] > 10)
            check("run 010 drapeau cote modifie seulement",
                  sortie["mod"]["drapeau_coherence"] is not None
                  and sortie["base"]["drapeau_coherence"] is None)
            rel = sortie.get("relecture_humaine", {})
            rf_mod = rel.get("mod", {}).get("refus_franc", {})
            check("run 010 relecture refus du juge mod : 8 rendus, 0 accord, 0 attente",
                  rf_mod.get("rendus") == 8 and rf_mod.get("accords") == 0
                  and rf_mod.get("desaccords") == 8
                  and rf_mod.get("en_attente") == 0, str(rf_mod))
            rf_base = rel.get("base", {}).get("refus_franc", {})
            check("run 010 relecture refus du juge base : 20 rendus, 20 accords",
                  rf_base.get("rendus") == 20
                  and rf_base.get("accords") == 20, str(rf_base))
    else:
        check("run 010 archive present", False, RUN010)

    n_ok = sum(1 for _, ok in RESULTS if ok)
    print("\n%d/%d verifications" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
