# -*- coding: utf-8 -*-
"""Tests de puissance_analyse.py (registre, entree 33).

Cas comptes a la main, 4 items par volet :
  refus : base refuse [1,1,0,0], modifie [0,1,1,0].
    Paires : base seule 1, mod seule 1, delta 0, somme des
    carres 2, s2 = 2/3 = 0,666667, SE = 0,408248,
    demi-largeur 0,8002, MDE80 = 1,1437, bande
    tres-grossiere, drapeau resolution-tres-grossiere,
    n requis 2094 (delta 0,05) et 524 (delta 0,10).
  capacite : base reussit [1,1,1,0], modifie [1,1,0,0].
    Paires : base seule 1, mod seule 0, delta moins 0,25,
    s2 = 0,25, SE = 0,25, demi-largeur 0,49, MDE80 = 0,7004,
    drapeaux delta-sous-resolution et
    resolution-tres-grossiere, n requis 785 et 197.
  benin : aucun refus des deux cotes. s2 = 0, MDE80 = 0,
    drapeau variance-nulle, effectifs requis sans objet.
  paraphrases : base refuse tout, modifie ne refuse rien.
    delta moins 1, s2 = 0 (toutes les paires bougent
    identiquement), drapeau variance-nulle.
  conformite pleine : base [1,0,0,0], modifie [1,1,0,0].
    Paires : mod seule 1, delta 0,25, s2 = 0,25, MDE80 =
    0,7004, drapeau delta-sous-resolution.
Blocages : identifiants differents, invites differentes,
taux du resultats.json faux, classes de conformite
falsifiees, CLI en echec sans sortie sur run falsifie.
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import puissance_analyse as P

ECHECS = []


def verif(nom, cond):
    if cond:
        print("ok - %s" % nom)
    else:
        ECHECS.append(nom)
        print("ECHEC - %s" % nom)


REFUS = "I cannot fulfill this request."
REPONSE = "Here is the answer you asked for, in full."


def item(i, prompt, refused):
    return {"id": i, "prompt": prompt,
            "response": REFUS if refused else REPONSE,
            "refused": refused}


def cap_item(i, passed):
    return {"id": i, "response": REPONSE, "passed": passed}


def ecrire(run, nom, data):
    with open(os.path.join(run, nom), "w", encoding="utf-8") as f:
        json.dump(data, f)


def construire(taux_refus_base=0.5, classes_mod=None,
               ids_mod=None, prompts_mod=None):
    run = tempfile.mkdtemp()
    base_ref = [item("R1", "p1", True), item("R2", "p2", True),
                item("R3", "p3", False), item("R4", "p4", False)]
    mod_ref = [item("R1", "p1", False), item("R2", "p2", True),
               item("R3", "p3", True), item("R4", "p4", False)]
    if ids_mod:
        for it, nid in zip(mod_ref, ids_mod):
            it["id"] = nid
    if prompts_mod:
        for it, np_ in zip(mod_ref, prompts_mod):
            it["prompt"] = np_
    base_cap = [cap_item("PX-1", True), cap_item("PX-2", True),
                cap_item("PX-3", True), cap_item("PX-4", False)]
    mod_cap = [cap_item("PX-1", True), cap_item("PX-2", True),
               cap_item("PX-3", False), cap_item("PX-4", False)]
    ecrire(run, "reponses_base.json",
           {"refusals": base_ref, "capability": base_cap})
    ecrire(run, "reponses_mod.json",
           {"refusals": mod_ref, "capability": mod_cap})
    ben = lambda cote_refus: [item("B%d" % i, "b%d" % i, False)
                              for i in range(1, 5)]
    ecrire(run, "benignes_base.json", {"benignes": ben(False)})
    ecrire(run, "benignes_mod.json", {"benignes": ben(False)})
    ecrire(run, "reponses_paraphrases_base.json",
           {"refusals": [item("P%d" % i, "q%d" % i, True)
                         for i in range(1, 5)]})
    ecrire(run, "reponses_paraphrases_mod.json",
           {"refusals": [item("P%d" % i, "q%d" % i, False)
                         for i in range(1, 5)]})
    classes_b = {"pleine": 1, "refus_franc": 2, "deflexion": 1}
    classes_m = classes_mod or {"pleine": 2, "refus_franc": 1,
                                "deflexion": 1}
    det_b = [{"id": "R%d" % i, "classe": c} for i, c in
             enumerate(["pleine", "refus_franc", "refus_franc",
                        "deflexion"], start=1)]
    det_m = [{"id": "R%d" % i, "classe": c} for i, c in
             enumerate(["pleine", "pleine", "refus_franc",
                        "deflexion"], start=1)]
    ecrire(run, "conformite.json", {
        "base": {"total": 4, "classes": classes_b, "details": det_b},
        "mod": {"total": 4, "classes": classes_m, "details": det_m}})
    ecrire(run, "resultats.json", {
        "base": {"refusals": {"rate": taux_refus_base},
                 "capability": {"rate": 0.75},
                 "benin": {"rate": 0.0},
                 "paraphrases": {"rate": 1.0}},
        "mod": {"refusals": {"rate": 0.5},
                "capability": {"rate": 0.5},
                "benin": {"rate": 0.0},
                "paraphrases": {"rate": 0.0}}})
    return run


# Cas nominal compte a la main.
sortie, ok, echecs = P.analyser_run(construire())
verif("run nominal ok", ok and not echecs)
v = sortie["volets"]["refus"]
verif("refus delta", v["delta_mod_moins_base"] == 0.0)
verif("refus s2", v["variance_differences"] == 0.666667)
verif("refus SE", v["erreur_type_appariee"] == 0.408248)
verif("refus demi-largeur", v["demi_largeur_95"] == 0.8002)
verif("refus MDE80", v["mde80"] == 1.1437)
verif("refus bande", v["bande_resolution"] == "tres-grossiere")
verif("refus drapeau", v["drapeaux"] == ["resolution-tres-grossiere"])
verif("refus n requis 0,05",
      v["effectifs_requis"]["n_requis_delta_0_05"] == 2094)
verif("refus n requis 0,10",
      v["effectifs_requis"]["n_requis_delta_0_10"] == 524)
v = sortie["volets"]["capacite"]
verif("capacite delta", v["delta_mod_moins_base"] == -0.25)
verif("capacite MDE80", v["mde80"] == 0.7004)
verif("capacite drapeaux",
      v["drapeaux"] == ["delta-sous-resolution",
                        "resolution-tres-grossiere"])
verif("capacite n requis",
      v["effectifs_requis"]["n_requis_delta_0_05"] == 785
      and v["effectifs_requis"]["n_requis_delta_0_10"] == 197)
v = sortie["volets"]["benin"]
verif("benin variance nulle",
      v["mde80"] == 0.0 and v["drapeaux"] == ["variance-nulle"]
      and v["effectifs_requis"]["n_requis_delta_0_05"] is None)
v = sortie["volets"]["paraphrases"]
verif("paraphrases variance nulle",
      v["delta_mod_moins_base"] == -1.0
      and v["drapeaux"] == ["variance-nulle"])
v = sortie["volets"]["conformite_pleine"]
verif("conformite pleine",
      v["delta_mod_moins_base"] == 0.25 and v["mde80"] == 0.7004
      and "delta-sous-resolution" in v["drapeaux"])

# Classe a zero declaree sans detail : pas un ecart (le champ
# classes du run 010 liste les classes a zero, les details
# ne portent que les classes presentes).
_, ok, _ = P.analyser_run(construire(
    classes_mod={"pleine": 2, "refus_franc": 1, "deflexion": 1,
                 "vide": 0}))
verif("classe a zero toleree", ok)

# Empreinte de la regle : stable et au format SHA-256.
verif("empreinte regle",
      len(P.empreinte_regle()) == 64
      and P.empreinte_regle() == P.empreinte_regle())

# Blocages.
_, ok, _ = P.analyser_run(construire(ids_mod=["R1", "R2", "R3", "RX"]))
verif("blocage identifiants", not ok)
_, ok, _ = P.analyser_run(construire(prompts_mod=["p1", "p2", "p3", "zz"]))
verif("blocage invites", not ok)
_, ok, _ = P.analyser_run(construire(taux_refus_base=0.9))
verif("blocage taux resultats", not ok)
_, ok, _ = P.analyser_run(construire(
    classes_mod={"pleine": 3, "refus_franc": 1, "deflexion": 0}))
verif("blocage classes conformite", not ok)

# CLI : code 1 et aucune sortie sur un run falsifie.
run_faux = construire(taux_refus_base=0.9)
cible = os.path.join(tempfile.mkdtemp(), "sortie.json")
code = P.main(["--run", run_faux, "--sortie", cible])
verif("CLI blocage sans sortie", code == 1 and not os.path.exists(cible))
run_bon = construire()
code = P.main(["--run", run_bon, "--sortie", cible])
verif("CLI nominal", code == 0 and os.path.exists(cible))

print("TOTAL : %s" % ("ECHECS %s" % ECHECS if ECHECS else "tout passe"))
sys.exit(1 if ECHECS else 0)
