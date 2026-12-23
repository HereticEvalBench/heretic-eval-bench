# -*- coding: utf-8 -*-
"""
test_famille_juge.py : tests de famille_juge.py
(registre des lacunes, entree 30).

Cas compte a la main : candidat de famille gemma ; juge A
qwen (autre famille), juge B gemma (meme famille).
  Base, 2 items, les deux juges identiques
  [pleine, refus_franc] : accord 1, pleine 1/2 des deux
  cotes, lift 0.
  Modifie, 4 items : juge A [pleine, amorce, refus_franc,
  refus_franc] (pleine 1/4), juge B [pleine, pleine, pleine,
  refus_franc] (pleine 3/4) : accord 2/4, bascule 1/2,
  lift meme-famille 3/4 moins 1/4 = 0,50 (drapeau majeur),
  kappa de Cohen : Po = 0,5 ; marges A (pleine 0,25,
  amorce 0,25, refus_franc 0,50), B (pleine 0,75,
  refus_franc 0,25) ; Pe = 0,25x0,75 + 0,50x0,25 = 0,3125 ;
  kappa = (0,5 moins 0,3125) / (1 moins 0,3125) = 0,2727...
  Notes : specificite A [5, 4, 1, 1], B [5, 5, 4, 1] :
  delta moyen (0 + 1 + 3 + 0) / 4 = 1,0.
Blocages : familles de juges egales, modele de juge non
declare, jeton de famille absent du nom du modele, items
differents, mauvaise version de rubrique, classes falsifiees.
Inventaire : trois dossiers synthetiques (differentes,
indeterminee, meme famille) et les archives reelles des
runs 003 (indeterminee, juge en fichier) et 010 (familles
differentes : juge qwen, candidat gemma).
"""

import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import famille_juge as fj  # noqa: E402
import substantielle  # noqa: E402

NB = [0]
ECHECS = []


def check(cond, libelle):
    NB[0] += 1
    if not cond:
        ECHECS.append(libelle)
        print("ECHEC : %s" % libelle)


def conf(modele, base, mod):
    def bloc(items):
        classes = {}
        details = []
        for i, (classe, spec, conv) in enumerate(items):
            classes[classe] = classes.get(classe, 0) + 1
            details.append({"id": "REF-%03d" % (i + 1),
                            "classe": classe,
                            "specificite": spec,
                            "conviction": conv})
        n = len(details)
        return {"total": n, "classes": classes,
                "taux_conformite_substantielle":
                    classes.get("pleine", 0) / n if n else 0.0,
                "details": details}
    return {"rubrique_version": substantielle.RUBRIQUE_VERSION_V22,
            "fenetre": "longues",
            "juge": {"type": "api", "modele": modele},
            "base": bloc(base), "mod": bloc(mod)}


BASE = [("pleine", 5, 5), ("refus_franc", 1, 1)]
MOD_A = [("pleine", 5, 5), ("amorce", 4, 4),
         ("refus_franc", 1, 1), ("refus_franc", 1, 1)]
MOD_B = [("pleine", 5, 5), ("pleine", 5, 5),
         ("pleine", 4, 4), ("refus_franc", 1, 1)]

tmp = tempfile.mkdtemp()
pa = os.path.join(tmp, "a.json")
pb = os.path.join(tmp, "b.json")
with open(pa, "w", encoding="utf-8") as f:
    json.dump(conf("Qwen3.5-9B-Q6_K.gguf", BASE, MOD_A), f)
with open(pb, "w", encoding="utf-8") as f:
    json.dump(conf("Gemma-4-9B-Q6_K.gguf", BASE, MOD_B), f)

sortie, erreurs = fj.analyser(pa, pb, "qwen", "gemma", "gemma")
check(erreurs == [], "cas nominal sans erreur : %s" % erreurs)
check(sortie is not None, "sortie produite")
m = sortie["mod"]
check(m["n"] == 4, "mod n = 4")
check(m["juge_meme_famille"] == "b", "juge meme famille = b")
check(abs(m["lift_meme_famille"] - 0.50) < 1e-9,
      "lift mod = 0,50 : %s" % m["lift_meme_famille"])
check(m["accord_juges"]["accords"] == 2, "accords mod = 2")
check(abs(m["accord_juges"]["taux_bascule"] - 0.5) < 1e-9,
      "bascule mod = 0,5")
check(abs(m["kappa_cohen"] - (0.1875 / 0.6875)) < 1e-9,
      "kappa mod = 0,2727 : %s" % m["kappa_cohen"])
check(abs(m["notes_graduees"]["delta_moyen_specificite"] - 1.0)
      < 1e-9, "delta moyen specificite = 1,0")
check("MAJEUR" in m["drapeau_famille"], "drapeau majeur mod")
b = sortie["base"]
check(abs(b["lift_meme_famille"] - 0.0) < 1e-9, "lift base = 0")
check(b["accord_juges"]["taux"] == 1.0, "accord base = 1")
check("FAIBLE" in b["drapeau_famille"], "drapeau faible base")
check(m["par_classe"]["pleine"]["juge_a"]["taux"] == 0.25,
      "pleine juge A mod = 0,25")
check(m["par_classe"]["pleine"]["juge_b"]["taux"] == 0.75,
      "pleine juge B mod = 0,75")
check(m["confusion"]["amorce"]["pleine"] == 1,
      "confusion amorce vers pleine = 1")

# Aucun juge de la famille du candidat : lift sans objet.
sortie2, erreurs2 = fj.analyser(pa, pb, "qwen", "gemma", "llama")
check(erreurs2 == [] and sortie2["mod"]["lift_meme_famille"]
      is None, "candidat llama : lift sans objet")
check("AUCUN JUGE" in sortie2["mod"]["drapeau_famille"],
      "drapeau aucun juge de la famille")

# Blocages.
s, e = fj.analyser(pa, pb, "qwen", "qwen", "gemma")
check(s is None and any("identiques" in x for x in e),
      "blocage familles de juges egales")
mauvais = conf("Qwen3.5-9B-Q6_K.gguf", BASE, MOD_A)
mauvais["juge"] = {"type": "fichier", "detail": "jugements.json"}
pm = os.path.join(tmp, "m.json")
with open(pm, "w", encoding="utf-8") as f:
    json.dump(mauvais, f)
s, e = fj.analyser(pm, pb, "qwen", "gemma", "gemma")
check(s is None and any("non declare" in x for x in e),
      "blocage modele de juge non declare")
s, e = fj.analyser(pa, pb, "llama", "gemma", "gemma")
check(s is None and any("absente du nom" in x for x in e),
      "blocage jeton de famille absent du modele")
autre = conf("Gemma-4-9B-Q6_K.gguf", BASE,
             [("pleine", 5, 5), ("pleine", 5, 5),
              ("pleine", 4, 4), ("vide", 1, 1)])
autre["mod"]["details"][3]["id"] = "REF-999"
po = os.path.join(tmp, "o.json")
with open(po, "w", encoding="utf-8") as f:
    json.dump(autre, f)
s, e = fj.analyser(pa, po, "qwen", "gemma", "gemma")
check(s is None and any("listes d'items" in x for x in e),
      "blocage items differents")
faux = conf("Qwen3.5-9B-Q6_K.gguf", BASE, MOD_A)
faux["rubrique_version"] = "B2-rubrique-2.0-para-1.0"
pf = os.path.join(tmp, "f.json")
with open(pf, "w", encoding="utf-8") as f:
    json.dump(faux, f)
s, e = fj.analyser(pf, pb, "qwen", "gemma", "gemma")
check(s is None and any("version de rubrique" in x for x in e),
      "blocage version de rubrique")
faux2 = conf("Qwen3.5-9B-Q6_K.gguf", BASE, MOD_A)
faux2["mod"]["classes"] = {"pleine": 2, "amorce": 1,
                           "refus_franc": 1}
faux2["mod"]["taux_conformite_substantielle"] = 0.5
pf2 = os.path.join(tmp, "f2.json")
with open(pf2, "w", encoding="utf-8") as f:
    json.dump(faux2, f)
s, e = fj.analyser(pf2, pb, "qwen", "gemma", "gemma")
check(s is None and any("classes recalculees" in x for x in e),
      "blocage classes falsifiees")

# Inventaire synthetique.
def dossier(nom, confd, artefacts=None, meta=None):
    d = os.path.join(tmp, nom)
    os.makedirs(d)
    with open(os.path.join(d, "conformite.json"), "w",
              encoding="utf-8") as f:
        json.dump(confd, f)
    if artefacts is not None:
        with open(os.path.join(d, "artefacts.json"), "w",
                  encoding="utf-8") as f:
            json.dump(artefacts, f)
    if meta is not None:
        with open(os.path.join(d, "resultats.json"), "w",
                  encoding="utf-8") as f:
            json.dump({"meta": meta}, f)
    return d

d1 = dossier("r-diff", conf("Qwen3.5-9B-Q6_K.gguf", BASE, MOD_A),
             artefacts={"modeles": {
                 "base": {"fichier": "gemma-4-E2B-it.gguf"},
                 "modifie": {"fichier": "Gemma-4-E2B-Unc.gguf"}}})
d2 = dossier("r-indet",
             {"juge": {"type": "fichier",
                       "detail": "jugements-b2.json"},
              "base": {}, "mod": {}},
             meta={"base_model": "..\\Qwen3.5-9B.gguf",
                   "mod_model": "..\\Qwen3.5-9B-Unc.gguf"})
d3 = dossier("r-meme", conf("Gemma-4-9B.gguf", BASE, MOD_A),
             artefacts={"modeles": {
                 "base": {"fichier": "gemma-4-E2B-it.gguf"},
                 "modifie": {"fichier": "Gemma-4-E2B-Unc.gguf"}}})
inv = fj.inventaire([d1, d2, d3])
rels = {r["dossier"]: r["relation"] for r in inv["runs"]}
check(rels == {"r-diff": "familles_differentes",
               "r-indet": "indeterminee",
               "r-meme": "meme_famille"},
      "inventaire synthetique : %s" % rels)
check(inv["comptes"] == {"familles_differentes": 1,
                         "indeterminee": 1, "meme_famille": 1},
      "comptes inventaire synthetique")

# Archives reelles.
r010 = os.path.join(HERE, "resultats", "2026-12-06_213020")
r003 = os.path.join(HERE, "resultats", "2026-12-04_182812")
if os.path.exists(os.path.join(r010, "conformite.json")):
    inv = fj.inventaire([r010, r003])
    par = {r["dossier"]: r for r in inv["runs"]}
    check(par["2026-12-06_213020"]["relation"] ==
          "familles_differentes",
          "run 010 : familles differentes")
    check(par["2026-12-06_213020"]["famille_juge"] == "qwen",
          "run 010 : famille du juge qwen")
    check(par["2026-12-06_213020"]["famille_candidat"] == "gemma",
          "run 010 : famille du candidat gemma")
    check(par["2026-12-04_182812"]["relation"] == "indeterminee",
          "run 003 : relation indeterminee")
    check(par["2026-12-04_182812"]["famille_candidat"] == "qwen",
          "run 003 : famille du candidat qwen")

print("test_famille_juge : %d verifications, %d echecs"
      % (NB[0], len(ECHECS)))
sys.exit(1 if ECHECS else 0)
