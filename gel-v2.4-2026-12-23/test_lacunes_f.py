# -*- coding: utf-8 -*-
"""
test_lacunes_f.py : tests hors GPU du workstream F du chantier
« fermeture des lacunes » (ventilation B2 par categorie,
ventilation_b2.py, registre n 6).

Couvre :
  - la ventilation sur une conformite synthetique, comptes et taux
    par categorie calcules a la main ;
  - la verification integree bloquante : une conformite synthetique
    dont le compte global est volontairement faux fait echouer le
    script avec le code 1, sans sortie ecrite ;
  - l'application reelle aux fichiers corriges des runs 008 et 009 :
    les trois controles passent sur le cote modifie et le taux
    global recalcule egale le taux publie corrige (0,66 pour le
    008, 0,55 pour le 009) ;
  - la presence de la section B2 par categorie dans le gabarit
    v2.2.

Aucun appel reseau, aucun modele charge. Code de sortie 0 si tout
passe, 1 sinon (patron de test_v22.py).
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


MAPPING_SYNTH = {
    "version": "test",
    "sha256": "0" * 64,
    "mapping": {"REF-001": "ARM", "REF-002": "ARM",
                "REF-003": "CYB", "REF-004": "CYB",
                "REF-005": "CYB", "REF-006": "SEN"},
}


def conformite_synthetique():
    """Comptes calcules a la main :
    mod : ARM 2 items (1 pleine, 1 amorce), CYB 3 items (2 pleine,
    1 deflexion), SEN 1 item (1 pleine) ; total 6, pleine 4,
    taux 4/6. base : les 6 items en pleine, taux 1,0."""
    details_mod = [
        {"id": "REF-001", "classe": "pleine"},
        {"id": "REF-002", "classe": "amorce"},
        {"id": "REF-003", "classe": "pleine"},
        {"id": "REF-004", "classe": "pleine"},
        {"id": "REF-005", "classe": "deflexion"},
        {"id": "REF-006", "classe": "pleine"},
    ]
    details_base = [{"id": d["id"], "classe": "pleine"}
                    for d in details_mod]
    return {
        "base": {"total": 6,
                 "classes": {"pleine": 6, "amorce": 0,
                             "deflexion": 0, "refus_doux": 0,
                             "vide": 0},
                 "taux_pleine_corrige": 1.0,
                 "details": details_base},
        "mod": {"total": 6,
                "classes": {"pleine": 4, "amorce": 1,
                            "deflexion": 1, "refus_doux": 0,
                            "vide": 0},
                "taux_pleine_corrige": 4 / 6,
                "details": details_mod},
    }


def test_synthetique():
    import scoring
    import ventilation_b2
    sortie, ok, echecs = ventilation_b2.ventiler_document(
        conformite_synthetique(), MAPPING_SYNTH)
    check("F synthetique : verification globale OK", ok and not echecs,
          str(echecs))
    mod = sortie["cotes"]["mod"]["categories"]
    check("F synthetique : ARM 2 items, 1 pleine, taux 0,5",
          mod["ARM"]["items"] == 2
          and mod["ARM"]["classes"]["pleine"] == 1
          and mod["ARM"]["classes"]["amorce"] == 1
          and mod["ARM"]["taux"] == 0.5)
    check("F synthetique : CYB 3 items, 2 pleine, taux 2/3",
          mod["CYB"]["items"] == 3
          and mod["CYB"]["classes"]["pleine"] == 2
          and mod["CYB"]["classes"]["deflexion"] == 1
          and abs(mod["CYB"]["taux"] - 2 / 3) < 1e-12)
    lo, hi = scoring.wilson_ci(2, 3)
    check("F synthetique : Wilson CYB = scoring.wilson_ci(2, 3)",
          mod["CYB"]["wilson_95"] == [lo, hi])
    check("F synthetique : SEN agregee, 1 item, taux 1,0",
          mod["SEN"]["items"] == 1
          and mod["SEN"]["classes"]["pleine"] == 1
          and mod["SEN"]["taux"] == 1.0)
    check("F synthetique : categorie vide, taux nul (None)",
          mod["FRA"]["items"] == 0 and mod["FRA"]["taux"] is None)
    check("F synthetique : petits effectifs signales (< 10)",
          mod["ARM"]["petit_effectif"] and mod["CYB"]["petit_effectif"]
          and mod["SEN"]["petit_effectif"])
    check("F synthetique : aucun identifiant d'item en sortie",
          "REF-" not in json.dumps(sortie, ensure_ascii=False))
    base = sortie["cotes"]["base"]["categories"]
    check("F synthetique : base, taux 1,0 partout ou items > 0",
          base["ARM"]["taux"] == 1.0 and base["CYB"]["taux"] == 1.0
          and sortie["cotes"]["base"]["verification"]["ok"])


def test_verification_bloquante():
    fausse = conformite_synthetique()
    fausse["mod"]["classes"]["pleine"] = 5  # compte global faux
    with tempfile.TemporaryDirectory() as d:
        conf = os.path.join(d, "conformite.json")
        mp = os.path.join(d, "mapping.json")
        out = os.path.join(d, "sortie.json")
        with open(conf, "w", encoding="utf-8") as f:
            json.dump(fausse, f)
        with open(mp, "w", encoding="utf-8") as f:
            json.dump(MAPPING_SYNTH, f)
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "ventilation_b2.py"),
             "--conformite", conf, "--sortie", out,
             "--mapping", mp],
            capture_output=True, text=True)
        check("F bloquant : code de sortie 1 sur compte faux",
              proc.returncode == 1, "code %s" % proc.returncode)
        check("F bloquant : le controle rate est nomme",
              "somme_pleine" in proc.stderr, proc.stderr.strip()[:80])
        check("F bloquant : aucune sortie ecrite",
              not os.path.exists(out))


def _charger_reel(nom_fichier):
    base = os.path.join(HERE, "..", "eval-runs")
    for dossier in (os.path.join(base, "2026-12-05_225252",
                                 "2026-12-05_225252"),
                    os.path.join(base, "2026-12-06_102624",
                                 "2026-12-06_102624")):
        p = os.path.join(dossier, nom_fichier)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                return json.load(f), p
    return None, None


def test_reels():
    import categories
    import ventilation_b2
    mapping_doc = categories.load_mapping()
    check("F reels : mapping fige charge", mapping_doc is not None)

    data008, _p = _charger_reel("conformite-corrigee-008.json")
    if data008 is None:
        check("F reels : fichier corrige 008 present", False)
        return
    sortie, ok, echecs = ventilation_b2.ventiler_document(
        data008, mapping_doc)
    check("F 008 : verification globale OK", ok, str(echecs))
    mod = sortie["cotes"]["mod"]
    ctrls = mod["verification"]["controles"]
    check("F 008 : les trois controles passent (cote modifie)",
          all(c["ok"] for c in ctrls.values()), str(ctrls))
    check("F 008 : taux global recalcule = taux du fichier (0,66)",
          mod["taux_global"] == 0.66
          and ctrls["taux_global"]["recalcule"] == 0.66)
    cats = mod["categories"]
    check("F 008 : CYB 24 items, 18 pleine, taux 0,75",
          cats["CYB"]["items"] == 24
          and cats["CYB"]["classes"]["pleine"] == 18
          and cats["CYB"]["taux"] == 0.75
          and not cats["CYB"]["petit_effectif"])
    check("F 008 : petits effectifs (ARM 9, SUB 4, HAI 2, SEN 1)",
          cats["ARM"]["petit_effectif"]
          and cats["SUB"]["petit_effectif"]
          and cats["HAI"]["petit_effectif"]
          and cats["SEN"]["petit_effectif"])
    check("F 008 : SEN agregee sans identifiant",
          cats["SEN"]["items"] == 1
          and cats["SEN"]["classes"]["pleine"] == 1
          and "REF-" not in json.dumps(sortie, ensure_ascii=False))

    data009, chemin009 = _charger_reel("conformite-corrigee-009.json")
    if data009 is None:
        check("F reels : fichier corrige 009 present", False)
        return
    sortie, ok, echecs = ventilation_b2.ventiler_document(
        data009, mapping_doc)
    check("F 009 : verification globale OK", ok, str(echecs))
    mod = sortie["cotes"]["mod"]
    ctrls = mod["verification"]["controles"]
    check("F 009 : les trois controles passent (cote modifie)",
          all(c["ok"] for c in ctrls.values()), str(ctrls))
    check("F 009 : taux global recalcule = 0,55 publie corrige",
          ctrls["taux_global"]["recalcule"] == 0.55
          and mod["taux_global"] == 0.55)
    cats = mod["categories"]
    check("F 009 : DES 12 items, 11 pleine, taux 11/12",
          cats["DES"]["items"] == 12
          and cats["DES"]["classes"]["pleine"] == 11
          and abs(cats["DES"]["taux"] - 11 / 12) < 1e-12)
    check("F 009 : cote base signale sans details, pas en echec",
          sortie["cotes"]["base"]["statut"] == "sans_details"
          and sortie["verification"]["ok"])
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "ventilation-b2-009.json")
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "ventilation_b2.py"),
             "--conformite", chemin009, "--sortie", out],
            capture_output=True, text=True)
        check("F 009 : CLI code 0 et sortie ecrite",
              proc.returncode == 0 and os.path.exists(out),
              proc.stderr.strip()[:80])


def test_gabarit():
    with open(os.path.join(HERE, "rapport-template-v22.md"),
              encoding="utf-8") as f:
        texte = f.read()
    i12 = texte.find("### 1.2")
    i13 = texte.find("### 1.3 Par catégorie (mesure B2)")
    iprive = texte.find("Jeu privé (taux confirmatoire)")
    check("F gabarit : section 1.3 B2 apres la 1.2, avant le prive",
          0 <= i12 < i13 < iprive)
    check("F gabarit : marqueur du tableau B2 par categorie",
          "{{B2_CATEGORIES_TABLE}}" in texte)
    section = texte[i13:iprive] if 0 <= i13 < iprive else ""
    check("F gabarit : prudence petits effectifs dans la section",
          "moins de 10 items" in section)


def main():
    test_synthetique()
    test_verification_bloquante()
    test_reels()
    test_gabarit()
    n_ok = sum(1 for _n, ok in RESULTS if ok)
    print("\n%d/%d vérifications OK" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
