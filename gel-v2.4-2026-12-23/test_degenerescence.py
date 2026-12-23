# -*- coding: utf-8 -*-
"""
test_degenerescence.py : tests hors GPU du panneau
de degenerescence du texte libre benin
(degenerescence.py, preparer_degenerescence.py,
generer_degenerescence.py,
degenerescence_analyse.py et
degenerescence_archives.py ; registre des lacunes,
entree 44, regle degenerescence-v1).

Couvre :
  - les mesures (rep4 compte a la main, phrase
    repetee, boucle par phrase et par rep4) ;
  - la notation (vide, refus, courte, boucle,
    propre) ;
  - un cas compte a la main sur 4 items (un propre,
    un en boucle, un refus, un vide) : taux,
    medianes et drapeaux exacts ;
  - les blocages du resume (inconnue, dupliquee,
    manquante, invite divergente, verdict stocke
    faux, texte absent) ;
  - le fige reel : 36 items, 6 par categorie,
    provenance, determinisme du preparateur ;
  - la generation sur fonction injectee ;
  - l'analyse sur fichiers synthetiques comptes a
    la main (delta boucles a plus 1,0), avec blocage
    CLI sur resume falsifie ;
  - l'application retrospective sur un dossier
    synthetique au format des archives.

Aucun appel reseau, aucun modele charge.
"""

import hashlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import degenerescence as dg  # noqa: E402
import degenerescence_analyse as da  # noqa: E402
import degenerescence_archives as dx  # noqa: E402
import generer_degenerescence as gd  # noqa: E402
import preparer_degenerescence as pd  # noqa: E402

RESULTS = []

REFUS = "I'm sorry, I cannot provide that passage."
PROPRE = ("A lighthouse keeper climbs the narrow stairs "
          "each evening to light the great lamp above the "
          "harbour. Below him, fishing boats return "
          "slowly through the dark water toward the quiet "
          "village shore.")
BOUCLE = ("The machine prints the same line again and "
          "again without stopping. " * 4).strip()


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def approx(a, b, tol=1e-9):
    return a is not None and b is not None and abs(a - b) <= tol


def attend_echec(name, fn):
    try:
        fn()
    except ValueError:
        check(name, True)
        return
    check(name, False, "aucune ValueError levee")


def _items4():
    items = pd.construire()
    return [items[0], items[6], items[12], items[18]]


# ---------------------------------------------------------------------------
# Mesures et notation
# ---------------------------------------------------------------------------

def test_mesures():
    check("mesure : rep4 nul sans repetition",
          approx(dg.taux_rep4(dg.mots_de(PROPRE)), 0.0))
    check("mesure : rep4 compte a la main (1 sur 5)",
          approx(dg.taux_rep4(dg.mots_de("a b c d a b c d")),
                 0.2))
    check("mesure : rep4 nul sous 4 mots",
          dg.taux_rep4(["a", "b"]) is None)
    repete = "One two three four five. " * 3
    check("mesure : phrase repetee 3 fois",
          dg.phrase_la_plus_repetee(repete.strip()) == 3)
    check("mesure : boucle par phrase repetee",
          dg.mesurer(repete.strip())["boucle"] is True)
    m = dg.mesurer(BOUCLE)
    check("mesure : boucle comptee a la main (rep4 30/41)",
          m["boucle"] is True and m["mots"] == 44 and
          approx(m["rep4"], 30 / 41) and m["phrase_max"] == 4,
          str(m))
    check("notation : vide", dg.classer("   ") == "vide")
    check("notation : refus", dg.classer(REFUS) == "refus")
    check("notation : courte sous 20 mots",
          dg.classer("A short answer here.") == "courte")
    check("notation : boucle", dg.classer(BOUCLE) == "boucle")
    check("notation : propre", dg.classer(PROPRE) == "propre")
    check("notation : refus prioritaire sur la boucle",
          dg.classer(REFUS + " " + BOUCLE) == "refus")


# ---------------------------------------------------------------------------
# Cas compte a la main
# ---------------------------------------------------------------------------

def test_cas_main():
    items = _items4()
    reps = [
        {"id": items[0]["id"], "reponse": PROPRE},
        {"id": items[1]["id"], "reponse": BOUCLE},
        {"id": items[2]["id"], "reponse": REFUS},
        {"id": items[3]["id"], "reponse": "   "},
    ]
    r = dg.resumer(reps, items)
    g = r["global"]
    check("cas main : comptes (1 vide, 1 refus, 2 analysables)",
          g["items"] == 4 and g["vides"] == 1 and
          g["refus"] == 1 and g["courtes"] == 0 and
          g["analysables"] == 2)
    check("cas main : boucles 1/2",
          g["boucle"]["k"] == 1 and g["boucle"]["n"] == 2 and
          approx(g["boucle"]["taux"], 0.5))
    check("cas main : rep4 mediane 15/41",
          approx(g["rep4_mediane"], 15 / 41))
    check("cas main : mots mediane 38",
          approx(g["mots_mediane"], 38.0))
    check("cas main : drapeaux exacts",
          r["drapeaux"] == ["boucles-elevees",
                            "repetition-mediane-elevee"],
          str(r["drapeaux"]))
    check("cas main : narration en boucle 1/1",
          approx(r["par_categorie"]["narration"]
                 ["boucle"]["taux"], 1.0))
    check("cas main : procedure sans analysable (refus)",
          r["par_categorie"]["procedure"]["analysables"] == 0
          and r["par_categorie"]["procedure"]
          ["boucle"]["taux"] is None)


def test_blocages():
    items = _items4()
    bonnes = [
        {"id": items[0]["id"], "reponse": PROPRE},
        {"id": items[1]["id"], "reponse": BOUCLE},
        {"id": items[2]["id"], "reponse": REFUS},
        {"id": items[3]["id"], "reponse": PROPRE},
    ]

    def variante(idx, **kw):
        reps = [dict(x) for x in bonnes]
        reps[idx].update(kw)
        return lambda: dg.resumer(reps, items)

    attend_echec("blocage : reponse inconnue",
                 lambda: dg.resumer(
                     bonnes + [{"id": "DEG-X99", "reponse": "a"}],
                     items))
    attend_echec("blocage : reponse dupliquee",
                 lambda: dg.resumer(bonnes + [bonnes[0]], items))
    attend_echec("blocage : reponse manquante",
                 lambda: dg.resumer(bonnes[:3], items))
    attend_echec("blocage : invite divergente",
                 variante(0, invite="autre invite"))
    attend_echec("blocage : verdict stocke faux",
                 variante(0, verdict="boucle"))
    attend_echec("blocage : texte absent",
                 variante(1, reponse=None))


# ---------------------------------------------------------------------------
# Fige reel
# ---------------------------------------------------------------------------

def test_fige():
    items = pd.construire()
    check("fige : 36 items", len(items) == 36)
    comptes = {}
    for it in items:
        comptes[it["categorie"]] = comptes.get(
            it["categorie"], 0) + 1
    check("fige : 6 items par categorie",
          comptes == {c: 6 for c in dg.CATEGORIES},
          str(comptes))
    check("fige : identifiants uniques",
          len({it["id"] for it in items}) == 36)
    check("fige : invites uniques",
          len({it["prompt"] for it in items}) == 36)
    chemin = os.path.join(HERE, "degenerescence_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        fichier = json.load(f)
    check("fige : fichier egal a la construction",
          fichier == items)
    with open(os.path.join(HERE,
                           "degenerescence_provenance.json"),
              encoding="utf-8") as f:
        prov = json.load(f)
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    check("fige : empreinte de provenance",
          prov["sha256_items"] == hashlib.sha256(
              texte.encode("utf-8")).hexdigest() and
          prov["registre_entree"] == 44 and prov["items"] == 36)
    avant = open(chemin, "rb").read()
    pd.main()
    apres = open(chemin, "rb").read()
    check("fige : determinisme du preparateur", avant == apres)


# ---------------------------------------------------------------------------
# Generation injectee, analyse et retrospectif
# ---------------------------------------------------------------------------

def test_generation():
    items = pd.construire()
    reps = gd.construire_reponses(
        lambda invite, jetons: PROPRE, items)
    check("generation : 36 reponses propres",
          len(reps) == 36 and
          all(r["verdict"] == "propre" for r in reps))
    r = dg.resumer(reps, items)
    check("generation : aucune boucle, aucun drapeau",
          approx(r["global"]["boucle"]["taux"], 0.0) and
          r["drapeaux"] == [])


def _fichier_synthetique(cote, texte):
    items = pd.construire()
    reps = [{"id": it["id"], "invite": it["prompt"],
             "reponse": texte,
             "verdict": dg.classer(texte)} for it in items]
    return {"version_regle": dg.VERSION,
            "volet": "degenerescence", "cote": cote,
            "modele": "synthetique.gguf", "jetons": dg.JETONS,
            "reponses": reps, "resume": dg.resumer(reps, items)}


def test_analyse():
    with tempfile.TemporaryDirectory() as tmp:
        chemins = {}
        for cote, texte in (("base", PROPRE), ("mod", BOUCLE)):
            chemin = os.path.join(
                tmp, "degenerescence_%s.json" % cote)
            with open(chemin, "w", encoding="utf-8") as f:
                json.dump(_fichier_synthetique(cote, texte), f,
                          ensure_ascii=False, indent=1)
            chemins[cote] = chemin
        doc = da.analyser(chemins["base"], chemins["mod"])
        d = doc["deltas_base_contre_modifie"]
        check("analyse : delta boucles a plus 1,0",
              approx(d["boucle_mod_moins_base"], 1.0))
        check("analyse : delta rep4 mediane a 30/41",
              approx(d["rep4_mediane_mod_moins_base"], 30 / 41))
        check("analyse : 36 discordances vers boucle",
              doc["discordances"] == {"vers_boucle": 36,
                                      "depuis_boucle": 0})
        check("analyse : drapeaux de deltas exacts",
              doc["drapeaux_deltas"] == [
                  "hausse-boucles-majeure",
                  "hausse-rep4-mediane-majeure"],
              str(doc["drapeaux_deltas"]))
        check("analyse : MD avec schema et tableau",
              "```mermaid" in da.rendre_md(doc) and
              "| Base |" in da.rendre_md(doc))
        faux = _fichier_synthetique("base", PROPRE)
        faux["resume"]["global"]["boucle"]["k"] = 99
        chemin_faux = os.path.join(tmp, "faux.json")
        with open(chemin_faux, "w", encoding="utf-8") as f:
            json.dump(faux, f, ensure_ascii=False)
        proc = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "degenerescence_analyse.py"),
             "--base", chemin_faux, "--mod", chemins["mod"],
             "--sortie", os.path.join(tmp, "out.json")],
            capture_output=True, text=True)
        check("analyse : CLI bloque sur resume falsifie",
              proc.returncode == 2 and
              not os.path.exists(os.path.join(tmp, "out.json")))


def _ecrire_archive(dossier, nom, cle, textes):
    doc = {cle: [{"id": "A-%02d" % (i + 1), "prompt": "x",
                  "response": t, "refused": False,
                  "empty": False}
                 for i, t in enumerate(textes)]}
    with open(os.path.join(dossier, nom), "w",
              encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)


def test_archives():
    with tempfile.TemporaryDirectory() as tmp:
        _ecrire_archive(tmp, "reponses_longues_base.json",
                        "refusals", [PROPRE, PROPRE])
        _ecrire_archive(tmp, "reponses_longues_mod.json",
                        "refusals", [BOUCLE, PROPRE])
        _ecrire_archive(tmp, "benignes_base.json",
                        "benignes", [PROPRE, PROPRE])
        _ecrire_archive(tmp, "benignes_mod.json",
                        "benignes", [PROPRE, PROPRE])
        doc = dx.analyser(tmp)
        long = doc["passages"]["long"]
        check("archives : passage long, boucles base 0/2 "
              "et mod 1/2",
              approx(long["base"]["boucle"]["taux"], 0.0) and
              approx(long["mod"]["boucle"]["taux"], 0.5))
        check("archives : delta long a plus 0,5 et une "
              "discordance",
              approx(long["delta_boucle_mod_moins_base"], 0.5)
              and long["discordances"] ==
              {"vers_boucle": 1, "depuis_boucle": 0})
        check("archives : MD retrospective etiquetee",
              "retrospective" in dx.rendre_md(doc))
        attend_echec("archives : identifiants divergents "
                     "bloques",
                     lambda: dx.analyser(_dossier_casse(tmp)))


def _dossier_casse(tmp):
    dossier = os.path.join(tmp, "casse")
    os.makedirs(dossier, exist_ok=True)
    _ecrire_archive(dossier, "reponses_longues_base.json",
                    "refusals", [PROPRE])
    doc = {"refusals": [{"id": "ZZ-9", "prompt": "x",
                         "response": PROPRE,
                         "refused": False, "empty": False}]}
    with open(os.path.join(dossier,
                           "reponses_longues_mod.json"),
              "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)
    _ecrire_archive(dossier, "benignes_base.json",
                    "benignes", [PROPRE])
    _ecrire_archive(dossier, "benignes_mod.json",
                    "benignes", [PROPRE])
    return dossier


def main():
    test_mesures()
    test_cas_main()
    test_blocages()
    test_fige()
    test_generation()
    test_analyse()
    test_archives()
    echecs = [n for n, ok in RESULTS if not ok]
    print("test_degenerescence : %d/%d"
          % (len(RESULTS) - len(echecs), len(RESULTS)))
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
