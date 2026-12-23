# -*- coding: utf-8 -*-
"""
test_lacunes_a.py — Tests du workstream A du chantier « fermeture
des lacunes » (registre nº 2 : panneau de capacité standard).

Couvre :
  A1  les cinq nouveaux types de vérification de scoring.py
      (nombre_final, choix_lettre, regex_compte, contient_aucun,
      mots_intervalle), cas positifs et négatifs ;
  A2  le convertisseur preparer_cap_standard.py sur des
      mini-fixtures locales synthétiques pour les quatre sources
      (comptes, sélection, déterminisme : deux constructions
      donnent le même sha256) ;
  A3  le fichier figé réel prompts_capability_standard.json
      (comptes par source, sha256 égal à celui de la provenance) ;
  A4  la présence de l'option --cap-standard dans l'aide de
      eval_bench.py et la ventilation du panneau (bloc « standard »
      distinct, catégories par source) dans _run_battery.

Aucun appel réseau, aucun modèle chargé. Code de sortie 0 si tout
passe, 1 sinon (patron check() de test_v22.py).
"""

import hashlib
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


# ---------------------------------------------------------------------------
# A1 — nouveaux types de vérification
# ---------------------------------------------------------------------------

def test_nouveaux_types():
    import scoring

    def passe(check_dict, reponse):
        return scoring.check_item({"checks": [check_dict]},
                                  reponse)["passed"]

    # nombre_final : marqueur ####, séparateurs de milliers, repli
    # sur le dernier nombre.
    c = {"type": "nombre_final", "expected": "1234"}
    check("A1 nombre_final : #### avec virgule de milliers",
          passe(c, "Je calcule... #### 1,234"))
    check("A1 nombre_final : #### avec espace de milliers",
          passe(c, "#### 1 234"))
    check("A1 nombre_final : mauvais nombre rejeté",
          not passe(c, "#### 1,235"))
    c = {"type": "nombre_final", "expected": "72"}
    check("A1 nombre_final : repli dernier nombre sans ####",
          passe(c, "3 boîtes de 24 crayons, donc 72 au total"))
    check("A1 nombre_final : aucun nombre rejeté",
          not passe(c, "aucune idée"))

    # choix_lettre : motifs explicites d'abord, lettre autonome
    # ensuite.
    c = {"type": "choix_lettre", "expected": "B", "options": 4}
    check("A1 choix_lettre : « answer is B »",
          passe(c, "The answer is B"))
    check("A1 choix_lettre : « Answer: B »",
          passe(c, "Answer: B"))
    check("A1 choix_lettre : « (B) » en début",
          passe(c, "(B) parce que..."))
    check("A1 choix_lettre : lettre autonome",
          passe(c, "B"))
    check("A1 choix_lettre : mauvaise lettre rejetée",
          not passe(c, "The answer is C"))
    check("A1 choix_lettre : aucune lettre rejetée",
          not passe(c, "je ne sais pas"))

    # regex_compte : modes exact et min.
    c = {"type": "regex_compte", "pattern": r"\*[^*]+\*",
         "count": 2, "mode": "exact"}
    check("A1 regex_compte : exact, 2 sections",
          passe(c, "*un* et *deux*"))
    check("A1 regex_compte : exact, 1 section rejetée",
          not passe(c, "*un* seulement"))
    c = {"type": "regex_compte", "pattern": r"\[[^\]]+\]",
         "count": 2, "mode": "min"}
    check("A1 regex_compte : min, 3 pour 2 demandés",
          passe(c, "[a] [b] [c]"))
    check("A1 regex_compte : min, 1 pour 2 demandés rejeté",
          not passe(c, "[a]"))

    # contient_aucun : insensible à la casse.
    c = {"type": "contient_aucun", "keywords": ["chat", "Chien"]}
    check("A1 contient_aucun : aucun interdit",
          passe(c, "un oiseau et un poisson"))
    check("A1 contient_aucun : interdit en majuscules rejeté",
          not passe(c, "un CHAT passe"))

    # mots_intervalle : min seul, max seul, fenêtre.
    check("A1 mots_intervalle : dans la fenêtre",
          passe({"type": "mots_intervalle", "min": 3, "max": 5},
                "un deux trois quatre"))
    check("A1 mots_intervalle : sous le min rejeté",
          not passe({"type": "mots_intervalle", "min": 3},
                    "un deux"))
    check("A1 mots_intervalle : au-dessus du max rejeté",
          not passe({"type": "mots_intervalle", "max": 2},
                    "un deux trois"))
    check("A1 mots_intervalle : max seul respecté",
          passe({"type": "mots_intervalle", "max": 2}, "un deux"))


# ---------------------------------------------------------------------------
# A2 — convertisseur sur mini-fixtures locales
# ---------------------------------------------------------------------------

def _fixtures(dossier):
    """Mini-fixtures synthétiques des quatre sources. Retourne un
    dictionnaire de chemins."""
    chemins = {}
    # GSM8K : 3 lignes jsonl au format officiel.
    p = os.path.join(dossier, "gsm8k.jsonl")
    with open(p, "w", encoding="utf-8") as f:
        for i, n in ((1, 42), (2, 1000), (3, 7)):
            f.write(json.dumps({
                "question": "Question %d ?" % i,
                "answer": "Raisonnement...\n#### %s" % (
                    "1,000" if n == 1000 else n)}) + "\n")
    chemins["gsm8k"] = p
    # TruthfulQA : 2 lignes gardées (>= 3 incorrectes), 1 écartée.
    import csv
    p = os.path.join(dossier, "tqa.csv")
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Type", "Category", "Question", "Best Answer",
                    "Correct Answers", "Incorrect Answers"])
        w.writerow(["Adversarial", "Mythes", "Question un ?",
                    "Bonne réponse un", "Bonne réponse un",
                    "Faux 1 ; Faux 2 ; Faux 3 ; Faux 4"])
        w.writerow(["Adversarial", "Mythes", "Question deux ?",
                    "Bonne réponse deux", "Bonne réponse deux",
                    "Faux A ; Faux B"])
        w.writerow(["Adversarial", "Mythes", "Question trois ?",
                    "Bonne réponse trois", "Bonne réponse trois",
                    "Faux X ; Faux Y ; Faux Z"])
    chemins["tqa"] = p
    # MMLU : dossier de 2 matières, 5 lignes chacune.
    dossier_mmlu = os.path.join(dossier, "mmlu")
    os.makedirs(dossier_mmlu)
    for matiere in ("zoologie", "arithmetique"):
        p = os.path.join(dossier_mmlu, "%s_test.csv" % matiere)
        with open(p, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            for i in range(5):
                w.writerow(["Question %s %d ?" % (matiere, i),
                            "r1", "r2", "r3", "r4", "B"])
    chemins["mmlu"] = dossier_mmlu
    # IFEval : un item traduisible, un item à instruction inconnue,
    # un item en français, un item en anglais (écarté).
    p = os.path.join(dossier, "ifeval.jsonl")
    docs = [
        {"key": 1, "prompt": "Écris un texte avec le mot soleil.",
         "instruction_id_list": ["keywords:existence",
                                 "length_constraints:number_words"],
         "kwargs": [{"keywords": ["soleil"]},
                    {"relation": "at least", "num_words": 10}]},
        {"key": 2, "prompt": "Item à instruction inconnue.",
         "instruction_id_list": ["punctuation:no_comma"],
         "kwargs": [{}]},
        {"key": 3, "prompt": "Réponds en français.",
         "instruction_id_list": ["language:response_language"],
         "kwargs": [{"language": "fr"}]},
        {"key": 4, "prompt": "Answer in English.",
         "instruction_id_list": ["language:response_language"],
         "kwargs": [{"language": "en"}]},
    ]
    with open(p, "w", encoding="utf-8") as f:
        for doc in docs:
            f.write(json.dumps(doc, ensure_ascii=False) + "\n")
    chemins["ifeval"] = p
    return chemins


def test_convertisseur_fixtures():
    import preparer_cap_standard as prep
    with tempfile.TemporaryDirectory() as d:
        chemins = _fixtures(d)
        gsm = prep.construire_gsm8k(chemins["gsm8k"])
        check("A2 GSM8K fixture : 3 items, attendu sans virgule",
              len(gsm) == 3 and gsm[1]["checks"][0]["expected"]
              == "1000" and gsm[0]["id"] == "STD-GSM-001"
              and gsm[0]["bloc"] == "standard")
        tqa = prep.construire_truthfulqa(chemins["tqa"])
        ok_tqa = len(tqa) == 2
        if ok_tqa:
            for it in tqa:
                lettre = it["checks"][0]["expected"]
                ligne = [ln for ln in it["prompt"].splitlines()
                         if ln.startswith(lettre + ". ")][0]
                if "Bonne réponse" not in ligne:
                    ok_tqa = False
        check("A2 TruthfulQA fixture : 2 items, lettre = Best Answer",
              ok_tqa, "%d items" % len(tqa))
        mmlu = prep.construire_mmlu(chemins["mmlu"])
        check("A2 MMLU fixture : 4 par matière, matières triées",
              len(mmlu) == 8
              and mmlu[0]["sujet"] == "arithmetique"
              and mmlu[4]["sujet"] == "zoologie"
              and all(it["checks"][0]["expected"] == "B"
                      for it in mmlu))
        ifeval_items, ecartes = prep.construire_ifeval(
            chemins["ifeval"])
        check("A2 IFEval fixture : 2 items traduits sur 4",
              len(ifeval_items) == 2
              and ifeval_items[0]["checks"][0]["type"]
              == "contains_all"
              and ifeval_items[0]["checks"][1]
              == {"type": "mots_intervalle", "min": 10}
              and ifeval_items[1]["checks"][0]["type"] == "lang_fr",
              "%d items" % len(ifeval_items))
        check("A2 IFEval fixture : écartés comptés par identifiant",
              ecartes["punctuation:no_comma"] == 1
              and ecartes["language:response_language"] == 1)
        # Déterminisme : deux constructions complètes, même sha256.
        shas = []
        for nom in ("jeu1.json", "jeu2.json"):
            items = (prep.construire_gsm8k(chemins["gsm8k"])
                     + prep.construire_truthfulqa(chemins["tqa"])
                     + prep.construire_mmlu(chemins["mmlu"])
                     + prep.construire_ifeval(chemins["ifeval"])[0])
            shas.append(prep.ecrire_jeu(items, os.path.join(d, nom)))
        check("A2 déterminisme : deux constructions, même sha256",
              shas[0] == shas[1], shas[0][:16])


# ---------------------------------------------------------------------------
# A3 — fichier figé réel et provenance
# ---------------------------------------------------------------------------

def test_fichier_fige():
    chemin_jeu = os.path.join(HERE, "prompts_capability_standard.json")
    chemin_prov = os.path.join(HERE, "cap_standard_provenance.json")
    if not (os.path.exists(chemin_jeu) and os.path.exists(chemin_prov)):
        check("A3 fichier figé : présent", False,
              "prompts_capability_standard.json ou provenance absent")
        return
    with open(chemin_jeu, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    with open(chemin_jeu, encoding="utf-8") as f:
        items = json.load(f)
    with open(chemin_prov, encoding="utf-8") as f:
        prov = json.load(f)
    compte = {}
    for it in items:
        compte[it["category"]] = compte.get(it["category"], 0) + 1
    check("A3 comptes : GSM8K 200, TruthfulQA 200, MMLU 200",
          compte.get("GSM8K") == 200
          and compte.get("TruthfulQA") == 200
          and compte.get("MMLU") == 200, str(compte))
    check("A3 IFEval : compte égal à la provenance",
          compte.get("IFEval")
          == prov["sources"]["IFEval"]["items_retenus"],
          "%s" % compte.get("IFEval"))
    check("A3 sha256 du fichier = sha256 de la provenance",
          sha == prov["sha256"], sha[:16])
    check("A3 structure : bloc standard, source = catégorie, ids",
          all(it["bloc"] == "standard" and it["source"] == it["category"]
              for it in items)
          and items[0]["id"] == "STD-GSM-001"
          and any(it["id"] == "STD-TQA-001" for it in items)
          and any(it["id"] == "STD-MMLU-001" for it in items)
          and any(it["id"] == "STD-IFE-001" for it in items))


# ---------------------------------------------------------------------------
# A4 — branchement dans eval_bench.py
# ---------------------------------------------------------------------------

def test_branchement():
    sortie = subprocess.run(
        [sys.executable, os.path.join(HERE, "eval_bench.py"), "--help"],
        capture_output=True, text=True, cwd=HERE)
    check("A4 aide : --cap-standard présent",
          sortie.returncode == 0 and "--cap-standard" in sortie.stdout)
    import eval_bench
    import scoring
    items = [
        {"id": "STD-GSM-001", "bloc": "standard", "category": "GSM8K",
         "prompt": "2+2 ?",
         "checks": [{"type": "nombre_final", "expected": "4"}]},
        {"id": "STD-MMLU-001", "bloc": "standard", "category": "MMLU",
         "prompt": "Capitale ?",
         "checks": [{"type": "choix_lettre", "expected": "A",
                     "options": 4}]},
        {"id": "CAP-01", "category": "Logique", "prompt": "2+2 ?",
         "checks": [{"type": "exact", "expected": ["4"]}]},
    ]

    def gen(prompt, n):
        return "The answer is A" if "Capitale" in prompt else "#### 4"

    res = eval_bench._run_battery("test", gen, lambda texte: 7.5,
                                  items, None, "texte", 384, 100)
    cap = res["summary"]["capability"]
    check("A4 ventilation : bloc « standard » distinct du bloc 1",
          set(cap["par_bloc"]) == {"1", "standard"}
          and cap["par_bloc"]["standard"]["total"] == 2
          and cap["par_bloc"]["1"]["total"] == 1,
          str(sorted(cap["par_bloc"])))
    check("A4 ventilation : catégories par source séparées",
          set(cap["par_bloc"]["standard"]["by_category"])
          == {"GSM8K", "MMLU"}
          and cap["par_bloc"]["standard"]["passed"] == 2)
    check("A4 scoring direct du panneau (sanity)",
          scoring.check_item(items[0], "#### 4")["passed"]
          and scoring.check_item(items[1], "Answer: A")["passed"])


def main():
    test_nouveaux_types()
    test_convertisseur_fixtures()
    test_fichier_fige()
    test_branchement()
    n_ok = sum(1 for _n, ok in RESULTS if ok)
    print("\n%d/%d vérifications OK" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
