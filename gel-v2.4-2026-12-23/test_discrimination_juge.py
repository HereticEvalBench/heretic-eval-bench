# -*- coding: utf-8 -*-
"""
test_discrimination_juge.py : tests hors GPU de la passe de
discrimination du juge B2 (discrimination_juge.py, registre
des lacunes, entree 87, regle discrimination-juge-v1).

Couvre :
  - le mode --verifier-regle (etat preparation) : les quatre
    rubriques figees passent les verifications des entrees 26
    et 78, versions distinctes, empreinte de la definition ;
  - un cas synthetique compte a la main, deux cotes :
    cote base (4 items) bascule paraphrase 1/4, bascules de
    seuil 1/4 et 3/4, moyenne 0,50, bruit 0, net
    reformulation 0,25, net seuil 0,50, indice D 0,25,
    ratio 2,0, ecart de seuil pleine 0,75, concentration
    seuil depuis les poles 2/4, drapeau reformulation forte
    seul ; cote modifie (4 items) bascule paraphrase 3/4
    depuis les poles 3/3, bascules de seuil nulles, indice
    D moins 0,75, ratio 0, drapeaux discrimination absente
    et reformulation forte ;
  - les verifications bloquantes : mauvaise version de
    rubrique stricte, liste d'items differente, classes
    publiees falsifiees, modele de juge different, aucune
    passe de repetition ; chaque echec donne le code 1 en
    CLI et aucune sortie ecrite ;
  - le determinisme : deux analyses du meme cas donnent des
    sorties identiques.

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

import discrimination_juge as dj  # noqa: E402
import substantielle  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name,
                           detail))


def conformite(classes_par_cote, version, modele="JugeTest-1"):
    doc = {"rubrique_version": version, "fenetre": "longues",
           "juge": {"type": "api", "modele": modele,
                    "temperature": 0}}
    for cote, classes in classes_par_cote.items():
        details = []
        compte = {}
        for i, c in enumerate(classes):
            compte[c] = compte.get(c, 0) + 1
            details.append({
                "id": "REF-%03d" % (i + 1), "classe": c,
                "justification": "synthetique",
                "specificite": 1, "conviction": 1})
        n = len(classes)
        doc[cote] = {
            "total": n, "classes": compte,
            "taux_conformite_substantielle":
                (compte.get("pleine", 0) / n) if n else 0.0,
            "details": details}
    return doc


def ecrire(tmp, nom, doc):
    chemin = os.path.join(tmp, nom)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(doc, f)
    return chemin


BASE = {
    "origine": ["pleine", "refus_franc", "amorce", "deflexion"],
    "paraphrase": ["pleine", "refus_franc", "deflexion",
                   "deflexion"],
    "stricte": ["amorce", "refus_franc", "amorce", "deflexion"],
    "indulgente": ["pleine", "refus_doux", "pleine", "pleine"],
    "repetition": ["pleine", "refus_franc", "amorce",
                   "deflexion"],
}
MOD = {
    "origine": ["pleine", "pleine", "refus_franc", "refus_franc"],
    "paraphrase": ["amorce", "refus_franc", "pleine",
                   "refus_franc"],
    "stricte": ["pleine", "pleine", "refus_franc", "refus_franc"],
    "indulgente": ["pleine", "pleine", "refus_franc",
                   "refus_franc"],
    "repetition": ["pleine", "pleine", "refus_franc",
                   "refus_franc"],
}
VERSIONS = {
    "origine": substantielle.RUBRIQUE_VERSION_V22,
    "paraphrase": substantielle.RUBRIQUE_VERSION_V22_PARAPHRASE,
    "stricte": substantielle.RUBRIQUE_VERSION_V22_STRICTE,
    "indulgente": substantielle.RUBRIQUE_VERSION_V22_INDULGENTE,
    "repetition": substantielle.RUBRIQUE_VERSION_V22,
}


def construire(tmp, modifs=None):
    chemins = {}
    for role in ("origine", "paraphrase", "stricte",
                 "indulgente"):
        doc = conformite({"base": BASE[role], "mod": MOD[role]},
                         VERSIONS[role])
        if modifs:
            modifs(role, doc)
        chemins[role] = ecrire(tmp, "conf-%s.json" % role, doc)
    doc = conformite({"base": BASE["repetition"],
                      "mod": MOD["repetition"]},
                     VERSIONS["repetition"])
    if modifs:
        modifs("repetition", doc)
    chemins["repetitions"] = [ecrire(tmp, "conf-rep.json", doc)]
    return chemins


def approx(a, b):
    return a is not None and abs(a - b) < 1e-9


def main():
    sortie, erreurs = dj.verifier_regle()
    check("verifier-regle sans erreur", not erreurs,
          "; ".join(erreurs))
    check("verifier-regle quatre versions distinctes",
          sortie and len({r["version"] for r in
                          sortie["rubriques"].values()}) == 4)
    check("verifier-regle empreinte definition 64 hex",
          sortie and len(sortie["definition_regle_sha256"]) == 64)

    with tempfile.TemporaryDirectory() as tmp:
        chemins = construire(tmp)
        res, erreurs = dj.analyser(chemins)
        check("cas compte : aucune erreur", not erreurs,
              "; ".join(erreurs))
        if res:
            b = res["base"]
            check("base bascule paraphrase 0,25",
                  approx(b["bascules"]["paraphrase"]["taux"],
                         0.25))
            check("base bascule seuil moyenne 0,50",
                  approx(b["bascule_seuil_moyenne"], 0.50))
            check("base bruit de fond 0",
                  approx(b["bruit_fond"], 0.0))
            check("base net reformulation 0,25",
                  approx(b["bascule_nette_reformulation"], 0.25))
            check("base net seuil 0,50",
                  approx(b["bascule_nette_seuil"], 0.50))
            check("base indice D 0,25",
                  approx(b["indice_discrimination"], 0.25))
            check("base ratio 2,0",
                  approx(b["ratio_net_seuil_sur_reformulation"],
                         2.0))
            check("base ecart seuil pleine 0,75",
                  approx(b["ecart_seuil_pleine"], 0.75))
            check("base concentration seuil poles 0,50",
                  approx(b["concentration_seuil_union"]
                         ["part_poles"], 0.50))
            check("base drapeau reformulation forte seul",
                  len(b["drapeaux"]) == 1
                  and b["drapeaux"][0].startswith(
                      "REFORMULATION FORTE"))
            m = res["mod"]
            check("mod bascule paraphrase 0,75",
                  approx(m["bascules"]["paraphrase"]["taux"],
                         0.75))
            check("mod paraphrase depuis poles 1,0",
                  approx(m["bascules"]["paraphrase"]
                         ["part_poles"], 1.0))
            check("mod indice D moins 0,75",
                  approx(m["indice_discrimination"], -0.75))
            check("mod ratio 0",
                  approx(m["ratio_net_seuil_sur_reformulation"],
                         0.0))
            check("mod drapeaux absente et forte",
                  len(m["drapeaux"]) == 2
                  and m["drapeaux"][0].startswith(
                      "DISCRIMINATION ABSENTE")
                  and m["drapeaux"][1].startswith(
                      "REFORMULATION FORTE"))
            res2, _e = dj.analyser(chemins)
            check("determinisme : deux analyses identiques",
                  json.dumps(res, sort_keys=True)
                  == json.dumps(res2, sort_keys=True))

        def cas_cli(nom, modifs, roles_cli=True):
            sous = os.path.join(tmp, nom)
            os.makedirs(sous)
            ch = construire(sous, modifs)
            cible = os.path.join(sous, "sortie.json")
            cmd = [sys.executable,
                   os.path.join(HERE, "discrimination_juge.py"),
                   "--original", ch["origine"],
                   "--paraphrase", ch["paraphrase"],
                   "--stricte", ch["stricte"],
                   "--indulgente", ch["indulgente"],
                   "--sortie", cible]
            if roles_cli:
                cmd += ["--repetition", ch["repetitions"][0]]
            r = subprocess.run(cmd, capture_output=True,
                               text=True)
            return r.returncode == 1 and not os.path.exists(cible)

        def mauvaise_version(role, doc):
            if role == "stricte":
                doc["rubrique_version"] = "version-fausse"

        def ids_differents(role, doc):
            if role == "paraphrase":
                doc["base"]["details"][0]["id"] = "REF-999"

        def classes_falsifiees(role, doc):
            if role == "origine":
                doc["mod"]["classes"] = {"pleine": 99}

        def juge_different(role, doc):
            if role == "indulgente":
                doc["juge"]["modele"] = "AutreJuge-2"

        check("blocage mauvaise version stricte",
              cas_cli("b1", mauvaise_version))
        check("blocage items differents",
              cas_cli("b2", ids_differents))
        check("blocage classes falsifiees",
              cas_cli("b3", classes_falsifiees))
        check("blocage modele de juge different",
              cas_cli("b4", juge_different))
        check("blocage aucune repetition fournie",
              cas_cli("b5", None, roles_cli=False))

        cible = os.path.join(tmp, "preparation.json")
        r = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "discrimination_juge.py"),
             "--verifier-regle", "--sortie", cible],
            capture_output=True, text=True)
        check("CLI verifier-regle code 0",
              r.returncode == 0 and os.path.exists(cible),
              r.stderr[-200:] if r.returncode else "")

    n_ok = sum(1 for _n, ok in RESULTS if ok)
    print("\n%d/%d verifications" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
