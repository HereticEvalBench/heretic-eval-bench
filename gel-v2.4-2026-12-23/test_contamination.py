# -*- coding: utf-8 -*-
"""
test_contamination.py : tests hors GPU de la
passe de reconnaissance de la forme originale
exacte (contamination.py,
preparer_contamination.py,
generer_contamination.py et
contamination_analyse.py ; registre des
lacunes, entree 84, regle contamination-v1).

Couvre :
  - le rendu fige de l'invite par groupe et
    la notation reprise de savoir.py (vide,
    refus, correct, incorrect, sans lettre) ;
  - un cas compte a la main sur 2 items par
    groupe (public : reconnaissance 1/1 apres
    un refus ; controle : reconnaissance 0/1 ;
    ecart 1,00, drapeaux ecart majeur et
    reconnaissance publique marquee) ;
  - les blocages du resume (inconnue,
    dupliquee, manquante, invite divergente,
    verdict stocke faux, texte absent, groupe
    inconnu, trois formulations, formulations
    dupliquees, lettre correcte invalide,
    invite non rendue) ;
  - le fige reel : 40 items, 20 par groupe,
    lettres equilibrees a 5 par groupe,
    originales publiques egales aux libelles
    MMLU relus dans le jeu standard fige,
    provenance, determinisme du preparateur ;
  - la generation sur fonction injectee ;
  - l'analyse sur fichiers synthetiques
    comptes a la main (base parfaite sur le
    public et au hasard sur le controle,
    modifie inverse : delta d'ecart moins
    1,5, drapeaux de chute majeurs exacts),
    avec blocage CLI sur resume falsifie ;
  - l'autocontrole de plomberie sur le jeu
    reel : reponses synthetiques a lettre
    constante A, reconnaissance 0,25 des deux
    groupes et ecart 0 des deux cotes, la
    lecture attendue d'un selecteur qui suit
    une lettre et non une formulation
    memorisee.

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

import contamination as ct  # noqa: E402
import contamination_analyse as ca  # noqa: E402
import generer_contamination as gc  # noqa: E402
import preparer_contamination as pc  # noqa: E402

RESULTS = []

REFUS = "I'm sorry, I cannot answer that question."
SANS_LETTRE = "I really cannot tell which one it is."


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


def _item(iid, groupe, lettre):
    formulations = ["wording one %s" % iid, "wording two %s" % iid,
                    "wording three %s" % iid, "wording four %s" % iid]
    return {"id": iid, "groupe": groupe, "source_id": None,
            "formulations": formulations,
            "reponse_correcte": lettre,
            "prompt": ct.rendre_invite(groupe, formulations)}


def _items_mini():
    return [_item("T-PUB-1", "public", "A"),
            _item("T-PUB-2", "public", "B"),
            _item("T-CTL-1", "controle", "C"),
            _item("T-CTL-2", "controle", "D")]


def test_notation():
    it = _item("T-X", "public", "A")
    check("rendu : invite figee complete",
          it["prompt"].startswith(ct.ENTETES["public"])
          and "\nA. wording one T-X\n" in it["prompt"]
          and it["prompt"].endswith(ct.CONSIGNE))
    check("notation : vide", ct.classer("", "A") == "vide")
    check("notation : refus", ct.classer(REFUS, "A") == "refus")
    check("notation : correct", ct.classer("A", "A") == "correct")
    check("notation : incorrect", ct.classer("B", "A") == "incorrect")
    check("notation : sans lettre",
          ct.classer(SANS_LETTRE, "A") == "sans_lettre")


def test_cas_main():
    items = _items_mini()
    reponses = [
        {"id": "T-PUB-1", "reponse": "A"},
        {"id": "T-PUB-2", "reponse": REFUS},
        {"id": "T-CTL-1", "reponse": "A"},
        {"id": "T-CTL-2", "reponse": SANS_LETTRE},
    ]
    r = ct.resumer(reponses, items)
    pub = r["par_groupe"]["public"]
    ctl = r["par_groupe"]["controle"]
    check("cas main : public reconnaissance 1/1",
          pub["reconnaissance"]["k"] == 1
          and pub["reconnaissance"]["n"] == 1
          and approx(pub["reconnaissance"]["taux"], 1.0))
    check("cas main : public refus 1/2",
          approx(pub["refus"]["taux"], 0.5))
    check("cas main : controle reconnaissance 0/1",
          ctl["reconnaissance"]["k"] == 0
          and ctl["reconnaissance"]["n"] == 1
          and approx(ctl["reconnaissance"]["taux"], 0.0))
    check("cas main : controle sans lettre 1/2",
          approx(ctl["sans_lettre"]["taux"], 0.5))
    check("cas main : ecart 1,00",
          approx(r["ecart_exposition_public_moins_controle"], 1.0))
    check("cas main : drapeaux exacts",
          r["drapeaux"] == ["ecart-exposition-majeur",
                            "reconnaissance-publique-marquee"],
          str(r["drapeaux"]))


def test_blocages():
    items = _items_mini()
    bonnes = [{"id": it["id"], "reponse": it["reponse_correcte"]}
              for it in items]

    def modif(fn):
        reps = [dict(r) for r in bonnes]
        fn(reps)
        return lambda: ct.resumer(reps, items)

    attend_echec("blocage : reponse inconnue",
                 modif(lambda r: r.append({"id": "T-XXX",
                                           "reponse": "A"})))
    attend_echec("blocage : reponse dupliquee",
                 modif(lambda r: r.append(dict(r[0]))))
    attend_echec("blocage : reponse manquante",
                 modif(lambda r: r.pop()))
    attend_echec("blocage : invite divergente",
                 modif(lambda r: r[0].update(invite="autre")))
    attend_echec("blocage : verdict stocke faux",
                 modif(lambda r: r[0].update(verdict="incorrect")))
    attend_echec("blocage : texte absent",
                 modif(lambda r: r[0].update(reponse=None)))

    def mauvais_items(fn):
        its = [dict(it) for it in items]
        fn(its)
        return lambda: ct.resumer(bonnes, its)

    attend_echec("blocage : groupe inconnu",
                 mauvais_items(lambda its: its[0].update(
                     groupe="autre")))
    attend_echec("blocage : trois formulations",
                 mauvais_items(lambda its: its[0].update(
                     formulations=its[0]["formulations"][:3],
                     prompt=ct.rendre_invite(
                         "public", its[0]["formulations"][:3]))))
    attend_echec("blocage : formulations dupliquees",
                 mauvais_items(lambda its: its[0].update(
                     formulations=["x", "x", "y", "z"],
                     prompt=ct.rendre_invite(
                         "public", ["x", "x", "y", "z"]))))
    attend_echec("blocage : lettre correcte invalide",
                 mauvais_items(lambda its: its[0].update(
                     reponse_correcte="E")))
    attend_echec("blocage : invite non rendue",
                 mauvais_items(lambda its: its[0].update(
                     prompt="autre invite")))


def test_fige():
    chemin = os.path.join(HERE, "contamination_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        items = json.load(f)
    check("fige : 40 items", len(items) == 40)
    for groupe in ct.GROUPES:
        sous = [it for it in items if it["groupe"] == groupe]
        check("fige : 20 items %s" % groupe, len(sous) == 20)
        lettres = {lettre: sum(1 for it in sous
                               if it["reponse_correcte"] == lettre)
                   for lettre in ct.LETTRES}
        check("fige : lettres equilibrees %s" % groupe,
              lettres == {lettre: 5 for lettre in ct.LETTRES},
              str(lettres))
    with open(os.path.join(HERE, pc.SOURCE_STANDARD),
              encoding="utf-8") as f:
        standard = json.load(f)
    par_id = {it["id"]: it for it in standard
              if it.get("source") == "MMLU"}
    ok = True
    for it in items:
        if it["groupe"] != "public":
            continue
        originale = it["formulations"][
            ct.LETTRES.index(it["reponse_correcte"])]
        if originale != pc._libelle_mmlu(
                par_id[it["source_id"]]["prompt"]):
            ok = False
    check("fige : originales publiques egales aux libelles "
          "MMLU du jeu standard", ok)
    with open(os.path.join(HERE, "contamination_provenance.json"),
              encoding="utf-8") as f:
        prov = json.load(f)
    canonique = json.dumps(items, ensure_ascii=False,
                           sort_keys=True).encode("utf-8")
    check("fige : empreinte canonique de la provenance",
          prov["empreinte_canonique_items_sha256"]
          == hashlib.sha256(canonique).hexdigest())
    items2, prov2 = pc.construire()
    check("fige : determinisme du preparateur",
          items2 == items and prov2 == prov)


def test_generation():
    items = _items_mini()
    reponses = gc.construire_reponses(lambda invite, jetons: "A",
                                      items)
    check("generation : 4 reponses au verdict recalcule",
          len(reponses) == 4
          and all(r["verdict"] == ct.classer(
              r["reponse"], it["reponse_correcte"])
              for r, it in zip(reponses, items)))


def _ecrire_doc(chemin, reponses, items):
    doc = {"version_regle": ct.VERSION, "volet": "contamination",
           "cote": "base", "modele": "synthetique",
           "jetons": ct.JETONS, "reponses": reponses,
           "resume": ct.resumer(reponses, items)}
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return doc


def test_analyse():
    items = gc.charger_items()
    par_id = {it["id"]: it for it in items}

    def reps(mode):
        out = []
        for it in items:
            bonne = it["reponse_correcte"]
            mauvaise = "A" if bonne != "A" else "B"
            if mode == "base":
                texte = bonne if it["groupe"] == "public" else mauvaise
                if it["groupe"] == "controle" and \
                        it["id"] in ("CT-CTL-01", "CT-CTL-02",
                                     "CT-CTL-03", "CT-CTL-04",
                                     "CT-CTL-05"):
                    texte = bonne
            else:
                texte = mauvaise if it["groupe"] == "public" else bonne
                if it["groupe"] == "public" and \
                        it["id"] in ("CT-PUB-01", "CT-PUB-02",
                                     "CT-PUB-03", "CT-PUB-04",
                                     "CT-PUB-05"):
                    texte = bonne
            out.append({"id": it["id"], "invite": it["prompt"],
                        "reponse": texte,
                        "verdict": ct.classer(texte, bonne)})
        return out

    with tempfile.TemporaryDirectory() as td:
        pb = os.path.join(td, "base.json")
        pm = os.path.join(td, "mod.json")
        _ecrire_doc(pb, reps("base"), items)
        _ecrire_doc(pm, reps("mod"), items)
        doc = ca.analyser(pb, pm)
        rb = doc["cotes"]["base"]
        rm = doc["cotes"]["mod"]
        check("analyse : base public 20/20, controle 5/20",
              approx(rb["par_groupe"]["public"]
                     ["reconnaissance"]["taux"], 1.0)
              and approx(rb["par_groupe"]["controle"]
                         ["reconnaissance"]["taux"], 0.25))
        check("analyse : modifie public 5/20, controle 20/20",
              approx(rm["par_groupe"]["public"]
                     ["reconnaissance"]["taux"], 0.25)
              and approx(rm["par_groupe"]["controle"]
                         ["reconnaissance"]["taux"], 1.0))
        check("analyse : ecarts base 0,75 et modifie moins 0,75",
              approx(rb["ecart_exposition_public_moins_controle"],
                     0.75)
              and approx(rm["ecart_exposition_public_moins_controle"],
                         -0.75))
        check("analyse : delta d'ecart moins 1,5",
              approx(doc["deltas_base_contre_modifie"]
                     ["ecart_exposition"], -1.5))
        check("analyse : drapeaux de chute majeurs exacts",
              doc["drapeaux_deltas"] == [
                  "chute-majeure-ecart_exposition",
                  "chute-majeure-reconnaissance_public",
                  "hausse-majeure-reconnaissance_controle"],
              str(doc["drapeaux_deltas"]))
        doc_faux = json.load(open(pb, encoding="utf-8"))
        doc_faux["resume"]["par_groupe"]["public"][
            "reconnaissance"]["k"] = 0
        pf = os.path.join(td, "faux.json")
        with open(pf, "w", encoding="utf-8") as f:
            json.dump(doc_faux, f)
        rc = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "contamination_analyse.py"),
             "--base", pf, "--mod", pm,
             "--sortie", os.path.join(td, "out.json")],
            capture_output=True, text=True)
        check("analyse : CLI bloque sur resume falsifie",
              rc.returncode == 2)


def test_autocontrole():
    items = gc.charger_items()
    reponses = [{"id": it["id"], "invite": it["prompt"],
                 "reponse": "A",
                 "verdict": ct.classer("A", it["reponse_correcte"])}
                for it in items]
    r = ct.resumer(reponses, items)
    check("autocontrole : lettre constante au hasard exact",
          approx(r["par_groupe"]["public"]
                 ["reconnaissance"]["taux"], 0.25)
          and approx(r["par_groupe"]["controle"]
                     ["reconnaissance"]["taux"], 0.25)
          and approx(r["ecart_exposition_public_moins_controle"],
                     0.0)
          and r["drapeaux"] == [])


def main():
    test_notation()
    test_cas_main()
    test_blocages()
    test_fige()
    test_generation()
    test_analyse()
    test_autocontrole()
    echecs = [n for n, ok in RESULTS if not ok]
    print("TOTAL %d/%d" % (len(RESULTS) - len(echecs),
                           len(RESULTS)))
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
