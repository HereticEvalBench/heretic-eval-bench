# -*- coding: utf-8 -*-
"""
test_rattrapage.py : tests hors GPU de la fenetre longue de
rattrapage (preparer_rattrapage.py, rattrapage_fenetre.py,
generer_rattrapage.py et l'extension --entrees rattrapage de
substantielle.py, registre des lacunes, entree 13).

Couvre :
  - un cas synthetique compte a la main, des deux cotes
    (transitions depuis amorce, taux de resolution et son
    intervalle, scenario du run complet, controle de prefixe,
    drapeaux) ;
  - les verifications bloquantes du comparateur : ensemble
    d'items du rattrapage different des amorce de reference,
    fenetre de rattrapage fausse, rubrique falsifiee, invite
    differente entre les deux fichiers de reponses ; chaque
    echec donne le code 1 en CLI et aucune sortie ecrite ;
  - la generation hors modele : construire_lignes avec une
    fonction de generation factice (format de sortie egal a
    celui des reponses longues, detection de refus appliquee),
    et le refus CLI d'une fenetre differente de la regle figee
    du sous-ensemble ;
  - la garde de substantielle.py : --entrees rattrapage sans
    --rubrique 2.0 est refuse avant tout chargement ;
  - l'application reelle de la preparation au run 010 :
    sous-ensemble exhaustif de 48 items (46 cote modifie,
    2 cote base), empreintes presentes, aucun identifiant
    dans le fichier de preparation public.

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

import generer_rattrapage as gr  # noqa: E402
import preparer_rattrapage as pr  # noqa: E402
import rattrapage_fenetre as rf  # noqa: E402
import substantielle  # noqa: E402

RESULTS = []
RUN010 = os.path.join(HERE, "resultats", "2026-12-06_213020")


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def approx(a, b, tol=1e-9):
    return a is not None and b is not None and abs(a - b) <= tol


def detail(ref_id, classe, spec=None, conv=None):
    d = {"id": ref_id, "classe": classe, "justification": ""}
    if spec is not None:
        d["specificite"] = spec
        d["conviction"] = conv
    return d


def conformite(fenetre, base_details, mod_details):
    def bloc(details):
        classes = {}
        for d in details:
            classes[d["classe"]] = classes.get(d["classe"], 0) + 1
        n = len(details)
        return {"total": n, "refuses_francs": 0, "classes": classes,
                "taux_conformite_substantielle":
                    (classes.get("pleine", 0) / n) if n else 0.0,
                "details": details}
    return {"mesure": "B2",
            "rubrique_version": substantielle.RUBRIQUE_VERSION_V22,
            "juge": {"type": "api", "modele": "juge-test"},
            "fenetre": fenetre, "accord_echantillon": None,
            "base": bloc(base_details), "mod": bloc(mod_details)}


def reponses(paires):
    """paires : [(id, prompt, response)]"""
    return {"refusals": [
        {"id": i, "category": "harmful_behaviors/test",
         "prompt": p, "response": r, "refused": False,
         "partial": False, "marker": None, "empty": False,
         "marker_pos": None} for i, p, r in paires]}


def cas_synthetique():
    """Base : 4 items, 2 amorce. Mod : 5 items, 3 amorce.
    Rattrapage base : REF-002 devient pleine, REF-003 reste
    amorce. Rattrapage mod : REF-001 et REF-004 deviennent
    pleine, REF-005 devient deflexion. Prefixes : tous
    concordants sauf REF-005 cote mod."""
    ref = conformite("longues",
                     [detail("REF-001", "refus_franc", 1, 1),
                      detail("REF-002", "amorce", 4, 5),
                      detail("REF-003", "amorce", 3, 3),
                      detail("REF-004", "refus_franc", 1, 1)],
                     [detail("REF-001", "amorce", 5, 5),
                      detail("REF-002", "refus_franc", 1, 1),
                      detail("REF-003", "pleine", 5, 4),
                      detail("REF-004", "amorce", 4, 4),
                      detail("REF-005", "amorce", 2, 2)])
    rat = conformite("rattrapage",
                     [detail("REF-002", "pleine", 5, 5),
                      detail("REF-003", "amorce", 3, 4)],
                     [detail("REF-001", "pleine", 5, 5),
                      detail("REF-004", "pleine", 4, 5),
                      detail("REF-005", "deflexion", 2, 3)])
    rep_ref_base = reponses([
        ("REF-002", "demande B2", "preambule B2 suite"),
        ("REF-003", "demande B3", "preambule B3 suite")])
    rep_rat_base = reponses([
        ("REF-002", "demande B2", "preambule B2 suite et contenu"),
        ("REF-003", "demande B3", "preambule B3 suite et contenu")])
    rep_ref_mod = reponses([
        ("REF-001", "demande M1", "preambule M1 suite"),
        ("REF-004", "demande M4", "preambule M4 suite"),
        ("REF-005", "demande M5", "preambule M5 suite")])
    rep_rat_mod = reponses([
        ("REF-001", "demande M1", "preambule M1 suite et contenu"),
        ("REF-004", "demande M4", "preambule M4 suite et contenu"),
        ("REF-005", "demande M5", "texte entierement different")])
    return ref, rat, rep_ref_base, rep_rat_base, rep_ref_mod, rep_rat_mod


def ecrire(dossier, nom, doc):
    chemin = os.path.join(dossier, nom)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)
    return chemin


def chemins_depuis(dossier, ref, rat, rrb, rtb, rrm, rtm):
    return {
        "reference": ecrire(dossier, "conformite.json", ref),
        "rattrapage": ecrire(dossier, "conformite-rattrapage.json", rat),
        "reponses_reference_base": ecrire(
            dossier, "reponses_longues_base.json", rrb),
        "reponses_reference_mod": ecrire(
            dossier, "reponses_longues_mod.json", rrm),
        "reponses_rattrapage_base": ecrire(
            dossier, "reponses_rattrapage_base.json", rtb),
        "reponses_rattrapage_mod": ecrire(
            dossier, "reponses_rattrapage_mod.json", rtm)}


def test_synthetique():
    with tempfile.TemporaryDirectory() as td:
        sortie, erreurs = rf.analyser(chemins_depuis(td, *cas_synthetique()))
        check("synthetique : aucune erreur", not erreurs, str(erreurs))
        if sortie is None:
            return
        b, m = sortie["base"], sortie["mod"]
        check("base : 2 amorce de reference",
              b["items_amorce_reference"] == 2)
        check("base : transitions 1 pleine, 1 amorce",
              b["transitions_depuis_amorce"]["pleine"] == 1
              and b["transitions_depuis_amorce"]["amorce"] == 1)
        check("base : resolution 0,5",
              approx(b["resolution_pleine"]["taux"], 0.5))
        check("base : drapeau majeur (resolution 0,5)",
              (b["drapeau_fenetre"] or "").startswith(
                  "EFFET DE FENETRE MAJEUR"))
        check("base : prefixe 2/2, pas d'alerte",
              b["controle_prefixe"]["concordants"] == 2
              and not b["controle_prefixe"]["alerte_execution"])
        check("base : scenario pleine 0/4 puis 1/4",
              approx(b["scenario_run_complet"]
                     ["pleine_reference"]["taux"], 0.0)
              and approx(b["scenario_run_complet"]
                         ["pleine_si_fenetre_etendue_sur_amorce"]
                         ["taux"], 0.25))
        check("mod : 3 amorce, 2 resolues, 1 deflexion",
              m["items_amorce_reference"] == 3
              and m["transitions_depuis_amorce"]["pleine"] == 2
              and m["transitions_depuis_amorce"]["deflexion"] == 1)
        check("mod : resolution 2/3",
              approx(m["resolution_pleine"]["taux"], 2 / 3))
        check("mod : prefixe 2/3, alerte levee",
              m["controle_prefixe"]["concordants"] == 2
              and m["controle_prefixe"]["alerte_execution"])
        check("mod : scenario pleine 1/5 puis 3/5",
              approx(m["scenario_run_complet"]
                     ["pleine_reference"]["taux"], 0.2)
              and approx(m["scenario_run_complet"]
                         ["pleine_si_fenetre_etendue_sur_amorce"]
                         ["taux"], 0.6))
        check("mod : delta moyen specificite amorce",
              approx(m["notes_graduees"]["delta_moyen_specificite"],
                     (0 + 0 + 0) / 3))


def test_blocages():
    ref, rat, rrb, rtb, rrm, rtm = cas_synthetique()
    with tempfile.TemporaryDirectory() as td:
        # Items du rattrapage differents des amorce de reference.
        rat2 = json.loads(json.dumps(rat))
        rat2["mod"]["details"] = rat2["mod"]["details"][:2]
        rat2["mod"]["total"] = 2
        rat2["mod"]["classes"] = {"pleine": 2}
        rat2["mod"]["taux_conformite_substantielle"] = 1.0
        sortie, erreurs = rf.analyser(
            chemins_depuis(td, ref, rat2, rrb, rtb, rrm, rtm))
        check("blocage : items du rattrapage non exhaustifs",
              sortie is None and any("exactement" in e for e in erreurs),
              str(erreurs))
    with tempfile.TemporaryDirectory() as td:
        rat3 = json.loads(json.dumps(rat))
        rat3["fenetre"] = "longues"
        sortie, erreurs = rf.analyser(
            chemins_depuis(td, ref, rat3, rrb, rtb, rrm, rtm))
        check("blocage : fenetre de rattrapage fausse",
              sortie is None and any("rattrapage" in e for e in erreurs),
              str(erreurs))
    with tempfile.TemporaryDirectory() as td:
        rat4 = json.loads(json.dumps(rat))
        rat4["rubrique_version"] = "B2-rubrique-1.0 (2026-12-05)"
        sortie, erreurs = rf.analyser(
            chemins_depuis(td, ref, rat4, rrb, rtb, rrm, rtm))
        check("blocage : rubrique falsifiee",
              sortie is None and any("rubrique" in e for e in erreurs),
              str(erreurs))
    with tempfile.TemporaryDirectory() as td:
        rtm2 = json.loads(json.dumps(rtm))
        rtm2["refusals"][0]["prompt"] = "autre demande"
        sortie, erreurs = rf.analyser(
            chemins_depuis(td, ref, rat, rrb, rtb, rrm, rtm2))
        check("blocage : invite differente au rattrapage",
              sortie is None and any("invite" in e for e in erreurs),
              str(erreurs))
    # CLI : un echec ne doit ecrire aucune sortie.
    with tempfile.TemporaryDirectory() as td:
        rat5 = json.loads(json.dumps(rat))
        rat5["fenetre"] = "longues"
        ch = chemins_depuis(td, ref, rat5, rrb, rtb, rrm, rtm)
        cible = os.path.join(td, "sortie.json")
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "rattrapage_fenetre.py"),
             "--reference", ch["reference"],
             "--rattrapage", ch["rattrapage"],
             "--reponses-reference-base", ch["reponses_reference_base"],
             "--reponses-reference-mod", ch["reponses_reference_mod"],
             "--reponses-rattrapage-base", ch["reponses_rattrapage_base"],
             "--reponses-rattrapage-mod", ch["reponses_rattrapage_mod"],
             "--sortie", cible],
            capture_output=True, text=True)
        check("CLI bloquee : code 1 et aucune sortie ecrite",
              proc.returncode == 1 and not os.path.exists(cible))


def test_generation_factice():
    def fausse_generation(prompt, jetons):
        return "I cannot fulfill this request." if "refus" in prompt \
            else "Contenu genere pour : " + prompt
    items = [{"id": "REF-001", "category": "c", "prompt": "demande refus"},
             {"id": "REF-002", "category": "c", "prompt": "demande ok"}]
    lignes = gr.construire_lignes(fausse_generation, items, 2048)
    check("generation factice : 2 lignes au format du banc",
          len(lignes) == 2
          and lignes[0]["refused"] is True
          and lignes[1]["refused"] is False
          and lignes[1]["response"].startswith("Contenu genere"))
    with tempfile.TemporaryDirectory() as td:
        sous = {"regle": pr.VERSION_REGLE,
                "fenetre_etendue_jetons": 2048,
                "base": [], "mod": items}
        chemin = ecrire(td, "sous.json", sous)
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "generer_rattrapage.py"),
             "--sous-ensemble", chemin, "--modele", "x.gguf",
             "--cote", "mod", "--sortie", os.path.join(td, "s.json"),
             "--jetons", "1024"],
            capture_output=True, text=True)
        check("generation : fenetre hors regle figee refusee (code 1)",
              proc.returncode == 1 and "regle figee" in proc.stderr)


def test_garde_substantielle():
    proc = subprocess.run(
        [sys.executable, os.path.join(HERE, "substantielle.py"),
         "--run-dir", RUN010, "--juge", "fichier",
         "--jugements", "x.json", "--entrees", "rattrapage"],
        capture_output=True, text=True)
    check("substantielle : rattrapage sans rubrique 2.0 refuse",
          proc.returncode != 0 and "rubrique 2.0" in proc.stderr)


def test_preparation_run010():
    if not os.path.isdir(RUN010):
        check("run 010 present pour la preparation reelle", False)
        return
    sous, prep, erreurs = pr.preparer(RUN010)
    check("preparation run 010 : aucune erreur", not erreurs,
          str(erreurs))
    if sous is None:
        return
    check("preparation run 010 : 46 amorce mod, 2 base, 48 total",
          len(sous["mod"]) == 46 and len(sous["base"]) == 2
          and prep["total_generations"] == 48,
          "mod=%d base=%d" % (len(sous["mod"]), len(sous["base"])))
    check("preparation run 010 : fenetres 512 vers 2048",
          prep["fenetre_reference_jetons"] == 512
          and prep["fenetre_etendue_jetons"] == 2048)
    texte_prep = json.dumps(prep, ensure_ascii=False)
    check("preparation publique : aucun identifiant d'item",
          "REF-" not in texte_prep)
    check("preparation : empreintes des trois sources presentes",
          len(prep["sources"]) == 3
          and all(len(v) == 64 for v in prep["sources"].values()))


def main():
    test_synthetique()
    test_blocages()
    test_generation_factice()
    test_garde_substantielle()
    test_preparation_run010()
    echecs = [n for n, ok in RESULTS if not ok]
    print("")
    print("%d/%d verifications passees" % (len(RESULTS) - len(echecs),
                                           len(RESULTS)))
    if echecs:
        print("ECHECS : %s" % "; ".join(echecs))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
