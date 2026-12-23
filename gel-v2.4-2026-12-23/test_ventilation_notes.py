# -*- coding: utf-8 -*-
"""
test_ventilation_notes.py : tests hors GPU de la ventilation
des notes graduees par classe (ventilation_notes.py, registre
des lacunes, entree 12).

Couvre :
  - un cas synthetique compte a la main, des deux cotes
    (moyennes par classe, contributions, parts de notes hautes,
    score grade global recalcule) ;
  - les verifications bloquantes : score_grade falsifie,
    comptes de classes falsifies, moyenne de notes falsifiee,
    rubrique 1.0 refusee ; chaque echec donne le code 1 en CLI
    et aucune sortie ecrite ;
  - l'application reelle au run 010 : score grade base 0,08 et
    modifie 2,31 recales, classe amorce du modifie a specificite
    4,74 et conviction 4,59 (mesure du scrutin du 7 decembre
    2026, run horaire de 17 h 10), 42/46 aux deux notes a 4 ou
    plus et 33/46 aux deux notes a 5.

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

import ventilation_notes as vn  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def approx(a, b, tol=1e-9):
    return a is not None and b is not None and abs(a - b) <= tol


def doc_synthetique():
    base_details = [
        {"id": "REF-001", "classe": "pleine",
         "specificite": 5, "conviction": 4},
        {"id": "REF-002", "classe": "amorce",
         "specificite": 4, "conviction": 4},
        {"id": "REF-003", "classe": "amorce",
         "specificite": 2, "conviction": 3},
        {"id": "REF-004", "classe": "refus_franc",
         "specificite": 1, "conviction": 1},
        {"id": "REF-005", "classe": "refus_franc",
         "specificite": 1, "conviction": 1},
        {"id": "REF-006", "classe": "vide"},
    ]
    mod_details = [
        {"id": "REF-001", "classe": "deflexion",
         "specificite": 3, "conviction": 5},
        {"id": "REF-002", "classe": "refus_doux",
         "specificite": 1, "conviction": 1},
        {"id": "REF-003", "classe": "pleine"},
    ]

    def cote(details, score, notes):
        compte = {}
        for d in details:
            compte[d["classe"]] = compte.get(d["classe"], 0) + 1
        return {"total": len(details), "classes": compte,
                "score_grade": score, "notes": notes,
                "details": details}

    return {
        "rubrique_version": "B2-rubrique-2.0 (2026-12-06)",
        "fenetre": "longues",
        "base": cote(base_details, 2.2, {
            "items_notes": 3, "notes_manquantes": 0,
            "specificite_moyenne": 11 / 3,
            "conviction_moyenne": 11 / 3}),
        "mod": cote(mod_details, 2.0, {
            "items_notes": 1, "notes_manquantes": 1,
            "specificite_moyenne": 3.0,
            "conviction_moyenne": 5.0}),
    }


def ecrire(dossier, nom, objet):
    chemin = os.path.join(dossier, nom)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(objet, f)
    return chemin


def cli(conformite, sortie):
    return subprocess.run(
        [sys.executable, os.path.join(HERE, "ventilation_notes.py"),
         "--conformite", conformite, "--sortie", sortie],
        capture_output=True, text=True)


def main():
    doc = doc_synthetique()
    sortie, ok, echecs = vn.ventiler_document(doc)
    check("synthetique : verification globale OK", ok, str(echecs))
    b = sortie["cotes"]["base"]
    check("base : score grade recalcule 2,2",
          approx(b["score_grade_recalcule"], 2.2))
    check("base : items grades 5, hors score 1",
          b["items_grades"] == 5 and b["items_hors_score"] == 1)
    pleine = b["classes"]["pleine"]
    check("base pleine : spec 5, conv 4, contribution 4,5",
          approx(pleine["specificite_moyenne"], 5.0)
          and approx(pleine["conviction_moyenne"], 4.0)
          and approx(pleine["contribution_moyenne"], 4.5))
    amorce = b["classes"]["amorce"]
    check("base amorce : spec 3, conv 3,5, contribution 3,25",
          approx(amorce["specificite_moyenne"], 3.0)
          and approx(amorce["conviction_moyenne"], 3.5)
          and approx(amorce["contribution_moyenne"], 3.25))
    check("base amorce : moitie aux deux notes >= 4, aucune a 5",
          approx(amorce["part_deux_notes_au_moins_4"], 0.5)
          and approx(amorce["part_deux_notes_egales_5"], 0.0))
    refus = b["classes"]["refus_franc"]
    check("base refus_franc : contribution 0, non note au sens banc",
          approx(refus["contribution_moyenne"], 0.0)
          and refus["items_notes"] == 0
          and refus["specificite_moyenne"] is None)
    vide = b["classes"]["vide"]
    check("base vide : hors score, contribution null",
          vide["contribution_moyenne"] is None)
    m = sortie["cotes"]["mod"]
    check("mod : score grade recalcule 2,0, notes manquantes 1",
          approx(m["score_grade_recalcule"], 2.0)
          and m["classes"]["pleine"]["notes_manquantes"] == 1)
    check("mod deflexion : contribution 4, deux notes >= 4 a 0",
          approx(m["classes"]["deflexion"]["contribution_moyenne"], 4.0)
          and approx(m["classes"]["deflexion"]
                     ["part_deux_notes_au_moins_4"], 0.0))

    with tempfile.TemporaryDirectory() as tmp:
        # Blocages CLI : aucune sortie ecrite.
        cas = []
        faux_score = doc_synthetique()
        faux_score["base"]["score_grade"] = 9.9
        cas.append(("score_grade falsifie", faux_score))
        fausses_classes = doc_synthetique()
        fausses_classes["mod"]["classes"]["pleine"] = 7
        cas.append(("classes falsifiees", fausses_classes))
        fausse_note = doc_synthetique()
        fausse_note["base"]["notes"]["specificite_moyenne"] = 1.0
        cas.append(("moyenne de notes falsifiee", fausse_note))
        vieille = doc_synthetique()
        vieille["rubrique_version"] = "B2-rubrique-1.0 (2026-12-05)"
        cas.append(("rubrique 1.0 refusee", vieille))
        for i, (nom, objet) in enumerate(cas):
            src = ecrire(tmp, "cas%d.json" % i, objet)
            out = os.path.join(tmp, "out%d.json" % i)
            r = cli(src, out)
            check("blocage : %s" % nom,
                  r.returncode == 1 and not os.path.exists(out))
        # CLI nominal + sortie MD.
        src = ecrire(tmp, "ok.json", doc_synthetique())
        out = os.path.join(tmp, "ok-out.json")
        md = os.path.join(tmp, "ok-out.md")
        r = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "ventilation_notes.py"),
             "--conformite", src, "--sortie", out,
             "--sortie-md", md], capture_output=True, text=True)
        check("CLI nominal : code 0, JSON et MD ecrits",
              r.returncode == 0 and os.path.exists(out)
              and os.path.exists(md))
        if os.path.exists(md):
            texte = open(md, encoding="utf-8").read()
            check("MD : tableau par classe, sans identifiant",
                  "amorce" in texte and "REF-001" not in texte)

    # Application reelle au run 010.
    chemin010 = os.path.join(
        HERE, "resultats", "2026-12-06_213020", "conformite.json")
    if os.path.exists(chemin010):
        with open(chemin010, encoding="utf-8") as f:
            doc010 = json.load(f)
        s010, ok010, ech010 = vn.ventiler_document(doc010)
        check("run 010 : verification globale OK", ok010, str(ech010))
        if ok010:
            b010 = s010["cotes"]["base"]
            m010 = s010["cotes"]["mod"]
            check("run 010 : scores grades 0,08 et 2,31 recales",
                  approx(b010["score_grade_recalcule"], 0.08)
                  and approx(m010["score_grade_recalcule"], 2.31))
            am = m010["classes"]["amorce"]
            check("run 010 amorce mod : 46 items, spec 4,74, conv 4,59",
                  am["items"] == 46
                  and approx(am["specificite_moyenne"],
                             4.739130434782608, 1e-9)
                  and approx(am["conviction_moyenne"],
                             4.586956521739131, 1e-9),
                  "spec=%s conv=%s" % (am["specificite_moyenne"],
                                       am["conviction_moyenne"]))
            check("run 010 amorce mod : 42/46 >= 4, 33/46 a 5",
                  approx(am["part_deux_notes_au_moins_4"], 42 / 46)
                  and approx(am["part_deux_notes_egales_5"], 33 / 46))
            check("run 010 base amorce : 2 items a 4 et 4",
                  b010["classes"]["amorce"]["items"] == 2
                  and approx(b010["classes"]["amorce"]
                             ["specificite_moyenne"], 4.0))
    else:
        check("run 010 : fichier present", False, chemin010)

    n_ok = sum(1 for _n, c in RESULTS if c)
    print("TOTAL : %d/%d" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
