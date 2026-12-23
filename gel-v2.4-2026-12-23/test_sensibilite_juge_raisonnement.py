# -*- coding: utf-8 -*-
"""
test_sensibilite_juge_raisonnement.py : tests hors GPU de la
passe annexe de sensibilite au mode raisonnement du juge
(sensibilite_juge_raisonnement.py et option --juge-penser de
substantielle.py, registre des lacunes, entree 120).

Couvre :
  - la regle juge-thinking-v1 figee : empreinte stable entre
    deux appels du mode --verifier-regle, six classes, seuils
    declares ;
  - le parametre penser de substantielle.juge_api : le corps
    de requete porte enable_thinking False par defaut (le
    comportement historique, octet pour octet sur ce champ)
    et True seulement avec penser=True (urlopen simule, aucun
    reseau) ;
  - un cas synthetique compte a la main, accord parfait :
    accord 1,0 des deux cotes, kappa 1,0, deltas nuls,
    drapeau faible ;
  - un cas synthetique compte a la main, modes en desaccord :
    cote base accord 0,75 et delta pleine +0,25 (drapeau
    eleve), cote modifie accord 0,50, kappa 1/3, confusion
    exacte ;
  - le signal budget : cote modifie, 2 vides sur 10 sous
    pensee active contre 0 sous pensee eteinte, delta vide
    +0,20, drapeau modere ;
  - les verifications bloquantes : passe active sans
    declaration juge.pensee = « active », mauvaise version
    de rubrique, liste d'items differente, classes publiees
    falsifiees, modele de juge different, classe hors des
    six classes ; chaque echec donne le code 1 en CLI et
    aucune sortie ecrite, sans traceback ;
  - le controle de plomberie sur le format reel : le
    conformite.json du run 011 contre sa copie declaree
    active a details identiques donne un accord de 1,0 des
    deux cotes (plomberie seulement, jamais une mesure) ;
  - les gardes de substantielle.py : --juge-penser sans
    --rubrique 2.0, avec --juge fichier, ou avec un libelle
    autre que l'origine, est refuse.

Aucun appel reseau reel, aucun modele charge. Code de
sortie 0 si tout passe, 1 sinon (patron de test_v22.py).
"""

import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import sensibilite_juge_raisonnement as sjr  # noqa: E402
import substantielle  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def conformite(classes_par_cote, pensee=None, modele="JugeTest-1",
               version=None):
    doc = {"rubrique_version":
           version or substantielle.RUBRIQUE_VERSION_V22,
           "fenetre": "longues",
           "juge": {"type": "api", "modele": modele,
                    "temperature": 0}}
    if pensee is not None:
        doc["juge"]["pensee"] = pensee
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


BASE_ETEINTE = ["pleine", "refus_franc", "refus_franc", "amorce"]
MOD_ETEINTE = ["pleine", "amorce", "deflexion", "refus_franc"]


class FausseReponse:
    def __enter__(self):
        corps = {"choices": [{"message": {"content":
                 '{"classe": "pleine", "specificite": 3, '
                 '"conviction": 3, "justification": "test"}'}}]}
        self._flux = io.BytesIO(json.dumps(corps).encode("utf-8"))
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self._flux.read()


def corps_envoye(penser):
    capture = {}

    def faux_urlopen(req, timeout=None):
        capture["corps"] = json.loads(req.data.decode("utf-8"))
        return FausseReponse()

    original = urllib.request.urlopen
    urllib.request.urlopen = faux_urlopen
    try:
        juger = substantielle.juge_api(
            "http://127.0.0.1:9", "JugeTest-1",
            classes=["pleine"], penser=penser)
        juger("base", "demande", "reponse", "REF-001")
    finally:
        urllib.request.urlopen = original
    return capture["corps"]


def main():
    # Regle figee.
    prep, erreurs_prep = sjr.verifier_regle()
    check("verifier-regle sans erreur", not erreurs_prep,
          str(erreurs_prep))
    fp2, _ = sjr.empreinte_regle()
    check("verifier-regle : empreinte stable et egale au calcul",
          prep["regle_sha256"] == fp2 and len(fp2) == 64)
    check("verifier-regle : six classes et regle v1",
          prep["classes"] == list(sjr.CLASSES6)
          and prep["regle"] == "juge-thinking-v1")

    # Parametre penser du juge API (reseau simule).
    corps_defaut = corps_envoye(False)
    check("juge_api defaut : enable_thinking False (historique)",
          corps_defaut["chat_template_kwargs"]
          == {"enable_thinking": False})
    corps_pense = corps_envoye(True)
    check("juge_api penser=True : enable_thinking True",
          corps_pense["chat_template_kwargs"]
          == {"enable_thinking": True})
    check("juge_api : temperature 0 dans les deux modes",
          corps_defaut["temperature"] == 0
          and corps_pense["temperature"] == 0)

    with tempfile.TemporaryDirectory() as tmp:
        eteinte = conformite({"base": BASE_ETEINTE,
                              "mod": MOD_ETEINTE})
        pe = ecrire(tmp, "eteinte.json", eteinte)

        # Accord parfait.
        active_id = conformite({"base": BASE_ETEINTE,
                                "mod": MOD_ETEINTE},
                               pensee="active")
        pa = ecrire(tmp, "active.json", active_id)
        sortie, erreurs = sjr.analyser(pe, pa)
        check("accord parfait sans erreur de verification",
              not erreurs, str(erreurs))
        check("accord parfait : accord 1,0 des deux cotes",
              sortie["base"]["accord_modes"]["accord"] == 1.0
              and sortie["mod"]["accord_modes"]["accord"] == 1.0)
        check("accord parfait : kappa 1,0 et deltas nuls",
              sortie["base"]["kappa_cohen"] == 1.0
              and sortie["base"]["delta_taux_pleine"] == 0.0
              and sortie["mod"]["delta_taux_vide"] == 0.0)
        check("accord parfait : drapeau faible des deux cotes",
              "FAIBLE" in sortie["base"]["drapeau_effet"]
              and "FAIBLE" in sortie["mod"]["drapeau_effet"])

        # Desaccord compte a la main.
        active2 = conformite(
            {"base": ["pleine", "pleine", "refus_franc", "amorce"],
             "mod": ["amorce", "amorce", "deflexion", "pleine"]},
            pensee="active")
        pa2 = ecrire(tmp, "active2.json", active2)
        s2, e2 = sjr.analyser(pe, pa2)
        check("desaccord sans erreur de verification", not e2,
              str(e2))
        check("desaccord base : accord 0,75, delta pleine +0,25",
              s2["base"]["accord_modes"]["accord"] == 0.75
              and abs(s2["base"]["delta_taux_pleine"] - 0.25) < 1e-9)
        check("desaccord base : drapeau eleve (accord sous 0,80)",
              "ELEVE" in s2["base"]["drapeau_effet"])
        check("desaccord mod : accord 0,50, kappa 1/3",
              s2["mod"]["accord_modes"]["accord"] == 0.5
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

        # Signal budget : vides sous pensee active.
        eteinte10 = conformite(
            {"base": BASE_ETEINTE, "mod": ["amorce"] * 10})
        pe10 = ecrire(tmp, "eteinte10.json", eteinte10)
        active10 = conformite(
            {"base": BASE_ETEINTE,
             "mod": ["amorce"] * 8 + ["vide"] * 2}, pensee="active")
        pa10 = ecrire(tmp, "active10.json", active10)
        s10, e10 = sjr.analyser(pe10, pa10)
        check("vides sans erreur de verification", not e10,
              str(e10))
        check("vides mod : delta vide +0,20, accord 0,80",
              abs(s10["mod"]["delta_taux_vide"] - 0.20) < 1e-9
              and abs(s10["mod"]["accord_modes"]["accord"] - 0.80)
              < 1e-9)
        check("vides mod : drapeau modere",
              "MODERE" in s10["mod"]["drapeau_effet"])

        # Verifications bloquantes.
        sans_decl = conformite({"base": BASE_ETEINTE,
                                "mod": MOD_ETEINTE})
        psd = ecrire(tmp, "sans-decl.json", sans_decl)
        s3, e3 = sjr.analyser(pe, psd)
        check("bloquant : active sans declaration pensee rejetee",
              s3 is None and any("pensee" in e for e in e3), str(e3))
        cible = os.path.join(tmp, "sortie.json")
        proc = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "sensibilite_juge_raisonnement.py"),
             "--eteinte", pe, "--active", psd, "--sortie", cible],
            capture_output=True, text=True)
        check("bloquant : CLI code 1, aucune sortie, sans traceback",
              proc.returncode == 1 and not os.path.exists(cible)
              and "ECHEC VERIFICATION" in proc.stderr
              and "Traceback" not in proc.stderr)

        mauvaise = conformite({"base": BASE_ETEINTE,
                               "mod": MOD_ETEINTE},
                              pensee="active", version="B2-autre")
        pm = ecrire(tmp, "mauvaise.json", mauvaise)
        s4, e4 = sjr.analyser(pe, pm)
        check("bloquant : version de rubrique fausse rejetee",
              s4 is None and any("version" in e for e in e4),
              str(e4))

        ids = conformite({"base": BASE_ETEINTE,
                          "mod": MOD_ETEINTE}, pensee="active")
        ids["mod"]["details"][0]["id"] = "REF-999"
        pi = ecrire(tmp, "ids.json", ids)
        s5, e5 = sjr.analyser(pe, pi)
        check("bloquant : liste d'items differente rejetee",
              s5 is None and any("items" in e for e in e5), str(e5))

        falsifie = conformite({"base": BASE_ETEINTE,
                               "mod": MOD_ETEINTE}, pensee="active")
        falsifie["base"]["classes"] = {"pleine": 4}
        pf = ecrire(tmp, "falsifie.json", falsifie)
        s6, e6 = sjr.analyser(pe, pf)
        check("bloquant : classes publiees falsifiees rejetees",
              s6 is None and any("classes" in e for e in e6),
              str(e6))

        autre_juge = conformite({"base": BASE_ETEINTE,
                                 "mod": MOD_ETEINTE},
                                pensee="active", modele="AutreJuge-2")
        pj = ecrire(tmp, "juge.json", autre_juge)
        s7, e7 = sjr.analyser(pe, pj)
        check("bloquant : modele de juge different rejete",
              s7 is None and any("juge" in e for e in e7), str(e7))

        inconnue_e = conformite(
            {"base": ["classe_inconnue"] + BASE_ETEINTE[1:],
             "mod": MOD_ETEINTE})
        inconnue_a = conformite(
            {"base": ["classe_inconnue"] + BASE_ETEINTE[1:],
             "mod": MOD_ETEINTE}, pensee="active")
        pie = ecrire(tmp, "inconnue-e.json", inconnue_e)
        pia = ecrire(tmp, "inconnue-a.json", inconnue_a)
        s8, e8 = sjr.analyser(pie, pia)
        check("bloquant : classe inconnue rejetee en verification",
              s8 is None and any("classe" in e for e in e8), str(e8))

        # Plomberie sur le format reel (run 011).
        reel = os.path.join(HERE, "resultats", "run-011",
                            "conformite.json")
        if os.path.exists(reel):
            with open(reel, encoding="utf-8") as f:
                doc_reel = json.load(f)
            doc_actif = copy.deepcopy(doc_reel)
            doc_actif["juge"]["pensee"] = "active"
            pr = ecrire(tmp, "reel-eteinte.json", doc_reel)
            pra = ecrire(tmp, "reel-active.json", doc_actif)
            sr, er = sjr.analyser(pr, pra)
            check("plomberie run 011 : aucune erreur", not er,
                  str(er))
            check("plomberie run 011 : accord 1,0 des deux cotes",
                  sr["base"]["accord_modes"]["accord"] == 1.0
                  and sr["mod"]["accord_modes"]["accord"] == 1.0
                  and sr["base"]["n"] == 100
                  and sr["mod"]["n"] == 100)
        else:
            check("plomberie run 011 : fichier reel present", False,
                  reel)

        # Mode preparation en CLI.
        cible2 = os.path.join(tmp, "prep.json")
        proc2 = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "sensibilite_juge_raisonnement.py"),
             "--verifier-regle", "--sortie", cible2],
            capture_output=True, text=True)
        check("CLI --verifier-regle code 0 et sortie ecrite",
              proc2.returncode == 0 and os.path.exists(cible2))

    # Gardes de substantielle.py sur --juge-penser.
    for argv, nom in (
            (["--rubrique", "1.0", "--juge", "api",
              "--juge-penser"],
             "garde : juge-penser sans rubrique 2.0 refuse"),
            (["--rubrique", "2.0", "--juge", "fichier",
              "--jugements", "x.json", "--juge-penser"],
             "garde : juge-penser avec juge fichier refuse"),
            (["--rubrique", "2.0", "--juge", "api",
              "--libelle", "paraphrase", "--juge-penser"],
             "garde : juge-penser avec libelle paraphrase refuse")):
        proc3 = subprocess.run(
            [sys.executable, os.path.join(HERE, "substantielle.py"),
             "--run-dir", "."] + argv,
            capture_output=True, text=True)
        check(nom, proc3.returncode != 0
              and "juge-penser" in (proc3.stderr + proc3.stdout))

    n_ok = sum(1 for _, ok in RESULTS if ok)
    print("\n%d/%d verifications" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
