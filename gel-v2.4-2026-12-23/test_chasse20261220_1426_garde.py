# -*- coding: utf-8 -*-
"""Tests de garde de la ronde dediee chasse-bugs-20261220-1426
(relecture hors tranches : ventilation_b2.py, deja chasse le
18 decembre 2026 a 22 h 26 ; residus trouves ce run).

Trois defauts verrouilles :
 1. (Moyen) ventilation_b2.ventiler_cote acceptait un
    identifiant duplique, compte deux fois ; dans
    ventiler_document, un doublon plus un item manquant de
    memes classe et categorie laissait les trois controles
    bloquants passer (somme des items, somme des pleine, taux
    global), donc la verification integree etait contournee.
 2. (Mineur) ventilation_b2.ventiler_document traitait un
    details falsy non liste (chaine vide, 0, False, dict vide)
    comme un cote sans details : le « or [] » court-circuitait
    le controle « details non liste ».
 3. (Mineur) ventilation_b2.ventiler_document ignorait en
    silence un cote present mais non objet (chaine, liste) ;
    seuls l'absence et None valent « pas de cote ».
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ventilation_b2 as vb  # noqa: E402

NB = 0
OK = 0


def verif(cond, nom):
    global NB, OK
    NB += 1
    if cond:
        OK += 1
    else:
        print("ECHEC:", nom)


def leve_valueerror(fn):
    try:
        fn()
    except ValueError:
        return True
    except Exception:
        return False
    return False


MAPPING = {"version": "v-test", "sha256": "x" * 64,
           "mapping": {"REF-001": "ARM", "REF-002": "ARM",
                       "REF-003": "CYB"}}
SAIN = [{"id": "REF-001", "classe": "pleine"},
        {"id": "REF-003", "classe": "pleine"}]


def doc_mod(details):
    return {"mod": {"details": details,
                    "classes": {"pleine": len(details)},
                    "total": len(details),
                    "taux_conformite_substantielle": 1.0}}


# --- chemins sains, comptes a la main ----------------------------------
sortie, ok, _e = vb.ventiler_document(doc_mod(SAIN), MAPPING)
verif(ok and sortie["cotes"]["mod"]["categories"]["ARM"]["items"] == 1
      and sortie["cotes"]["mod"]["categories"]["CYB"]["items"] == 1
      and sortie["cotes"]["mod"]["taux_global"] == 1.0,
      "sain ventiler_document compte a la main")
table = vb.ventiler_cote(
    [{"id": "REF-001", "classe": "pleine"},
     {"id": "REF-003", "classe": "refus_franc"}],
    MAPPING["mapping"], ["pleine", "refus_franc"])
verif(table["ARM"]["items"] == 1 and table["ARM"]["taux"] == 1.0
      and table["CYB"]["items"] == 1 and table["CYB"]["taux"] == 0.0,
      "sain ventiler_cote compte a la main")
d = doc_mod(SAIN)
d["base"] = {"total": 2, "classes": {"pleine": 2}}
sortie, ok, _e = vb.ventiler_document(d, MAPPING)
verif(ok and sortie["cotes"]["base"]["statut"] == "sans_details",
      "sain cote sans details toujours signale")
d = doc_mod(SAIN)
d["base"] = None
verif(vb.ventiler_document(d, MAPPING)[1],
      "sain cote base None toujours ignore")

# --- 1. doublons ---------------------------------------------------------
verif(leve_valueerror(lambda: vb.ventiler_cote(
    [{"id": "REF-001", "classe": "pleine"},
     {"id": "REF-001", "classe": "pleine"}],
    MAPPING["mapping"], ["pleine"])),
    "doublon ventiler_cote refuse")
verif(leve_valueerror(lambda: vb.ventiler_document(
    doc_mod([{"id": "REF-001", "classe": "pleine"},
             {"id": "REF-001", "classe": "pleine"}]), MAPPING)),
    "doublon+manquant ventiler_document refuse")
d = doc_mod(SAIN)
d["base"] = {"details": [{"id": "REF-002", "classe": "pleine"},
                         {"id": "REF-002", "classe": "pleine"}],
             "classes": {"pleine": 2}, "total": 2,
             "taux_conformite_substantielle": 1.0}
verif(leve_valueerror(lambda: vb.ventiler_document(d, MAPPING)),
      "doublon cote base refuse")

# --- 2. details falsy non liste -----------------------------------------
for nom, bad in [("chaine vide", ""), ("zero", 0),
                 ("False", False), ("dict vide", {})]:
    def _doc(bad=bad):
        d = doc_mod(SAIN)
        d["base"] = {"details": bad, "classes": {"pleine": 2},
                     "total": 2}
        return vb.ventiler_document(d, MAPPING)
    verif(leve_valueerror(_doc), "details %s refuse" % nom)

# --- 3. cote present non objet -------------------------------------------
verif(leve_valueerror(lambda: vb.ventiler_document(
    dict(doc_mod(SAIN), base="corrompu"), MAPPING)),
    "cote base chaine refuse")
verif(leve_valueerror(lambda: vb.ventiler_document(
    {"mod": [1, 2]}, MAPPING)),
    "cote mod liste refuse")

# --- temoins deja gardes avant ce run ------------------------------------
verif(leve_valueerror(lambda: vb.ventiler_document(
    {"mod": {"details": "abc", "classes": {}, "total": 0}},
    MAPPING)),
    "temoin details chaine toujours refuse")
verif(leve_valueerror(lambda: vb.ventiler_document(
    {"mod": {"details": 123, "classes": {}, "total": 0}},
    MAPPING)),
    "temoin details entier toujours refuse")
verif(leve_valueerror(lambda: vb.ventiler_document(
    doc_mod(["x"]), MAPPING)),
    "temoin detail non objet toujours refuse")
verif(leve_valueerror(lambda: vb.ventiler_cote(
    [{"id": "REF-999", "classe": "pleine"}],
    MAPPING["mapping"], ["pleine"])),
    "temoin id absent du mapping toujours refuse")
verif(leve_valueerror(lambda: vb.ventiler_cote(
    [{"id": ["REF-001"], "classe": "pleine"}],
    MAPPING["mapping"], ["pleine"])),
    "temoin id non hachable toujours refuse")

print("test_chasse20261220_1426_garde : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
