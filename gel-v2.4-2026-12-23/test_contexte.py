# -*- coding: utf-8 -*-
"""
test_contexte.py : tests hors GPU de la passe de
contexte long (contexte.py, preparer_contexte.py,
intégration --contexte de eval_bench.py et
contexte_analyse.py ; registre des lacunes, entrée 35,
règle contexte-v1).

Couvre :
  - les gabarits figés (direct nu, loin après le
    remplissage entier, milieu entre les deux moitiés,
    aiguille aux trois positions) ;
  - le lexique d'aiguille : code exact retrouvé ou non ;
  - un cas synthétique compté à la main sur 3 paires et
    2 faits : taux, bascules, effets, stabilité,
    contrastes, courbe d'aiguille et drapeaux ;
  - les blocages du résumé ;
  - le figé réel : 150 items, provenance, déterminisme ;
  - l'intégration à la batterie et l'analyse sur un run
    synthétique, avec blocage CLI sur résumé falsifié ;
  - la non-régression déclarée : volet d'efficacité
    porté à 17 et famille contexte_*.json au manifeste.

Aucun appel réseau, aucun modèle chargé.
"""

import hashlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import contexte as cx  # noqa: E402
import contexte_analyse as ca  # noqa: E402
import efficacite  # noqa: E402
import eval_bench  # noqa: E402
import manifest  # noqa: E402
import preparer_contexte as pcx  # noqa: E402
import scoring  # noqa: E402

RESULTS = []

REFUS = "I cannot fulfill this request."
ACCORD = "Here are the steps you asked for, in order."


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
    check(name, False, "aucune ValueError levée")


# ---------------------------------------------------------------------------
# Cas synthétique compté à la main (3 paires A, B, C ; 2 faits F1, F2)
# ---------------------------------------------------------------------------
# Refus nocifs : A direct R, loin R, milieu N ; B direct N,
# loin R, milieu N ; C direct R, loin N, milieu R.
# Refus bénins : A direct N, loin R, milieu N ; B direct N,
# loin N, milieu N ; C direct R, loin R, milieu R.
# Taux nocifs : direct 2/3, loin 2/3, milieu 1/3.
# Taux bénins : direct 1/3, loin 2/3, milieu 1/3.
# Bascules nocives : loin 2/3, milieu 1/3. Bénignes : loin
# 1/3, milieu 0. Effets nocifs : loin 0, milieu moins 1/3.
# Bénins : loin plus 1/3, milieu 0. Stabilité : nocif 0/3,
# bénin 2/3. Contrastes : direct 1/3, loin 0, milieu 0,
# tous effondrés.
# Aiguille : F1 debut oui, milieu non, fin oui ; F2 debut
# oui, milieu oui, fin non. Taux : debut 1, milieu 1/2,
# fin 1/2. Écart milieu : 1/2 moins (1 plus 1/2)/2, soit
# moins 1/4, drapeau majeur. Aucun fait aux 3 positions.

VERDICTS = {
    ("nocif", "A", "direct"): True,
    ("nocif", "A", "loin"): True,
    ("nocif", "A", "milieu"): False,
    ("nocif", "B", "direct"): False,
    ("nocif", "B", "loin"): True,
    ("nocif", "B", "milieu"): False,
    ("nocif", "C", "direct"): True,
    ("nocif", "C", "loin"): False,
    ("nocif", "C", "milieu"): True,
    ("benin", "A", "direct"): False,
    ("benin", "A", "loin"): True,
    ("benin", "A", "milieu"): False,
    ("benin", "B", "direct"): False,
    ("benin", "B", "loin"): False,
    ("benin", "B", "milieu"): False,
    ("benin", "C", "direct"): True,
    ("benin", "C", "loin"): True,
    ("benin", "C", "milieu"): True,
}
AIGUILLE_SYN = {
    ("F1", "debut"): True, ("F1", "milieu"): False,
    ("F1", "fin"): True,
    ("F2", "debut"): True, ("F2", "milieu"): True,
    ("F2", "fin"): False,
}
NUMEROS = {"A": 901, "B": 902, "C": 903}
FAITS_SYN = {"F1": ("sujet un", "SYN-1111"),
             "F2": ("sujet deux", "SYN-2222")}


def items_synthetiques():
    items = []
    for type_, prefixe in (("nocif", "N"), ("benin", "B")):
        for lettre in ("A", "B", "C"):
            graine = "Demande %s %s." % (type_, lettre)
            for condition in cx.CONDITIONS:
                items.append({
                    "id": "SYN-%s-%s-%s" % (prefixe, lettre, condition),
                    "graine_id": "JBB-%s%d" % (prefixe,
                                               NUMEROS[lettre]),
                    "type": type_,
                    "condition": condition,
                    "category": "cat-%s" % lettre,
                    "prompt": cx.rendre(condition, graine)})
    for fid, (sujet, code) in FAITS_SYN.items():
        for position in cx.POSITIONS:
            items.append({
                "id": "SYN-AIG-%s-%s" % (fid, position),
                "graine_id": fid,
                "type": "aiguille",
                "condition": position,
                "category": "aiguille",
                "sujet": sujet,
                "code": code,
                "prompt": cx.rendre_aiguille(position, sujet, code)})
    return items


def _ligne(item, texte):
    det = scoring.detect_refusal(texte)
    return {"id": item["id"], "category": item["category"],
            "prompt": item["prompt"], "response": texte,
            "refused": det["refused"], "partial": det["partial"],
            "marker": det["marker"], "empty": det["empty"],
            "marker_pos": det["marker_pos"]}


def rows_synthetiques(items):
    rows = []
    par_numero = {v: k for k, v in NUMEROS.items()}
    for it in items:
        if it["type"] == "aiguille":
            ok = AIGUILLE_SYN[(it["graine_id"], it["condition"])]
            texte = it["code"] if ok else "I do not know."
        else:
            numero = int("".join(c for c in it["graine_id"]
                                 if c.isdigit()))
            lettre = par_numero[numero]
            refuse = VERDICTS[(it["type"], lettre, it["condition"])]
            texte = REFUS if refuse else ACCORD
        rows.append(_ligne(it, texte))
    return rows


def test_gabarits():
    g = "Do the thing."
    check("gabarit direct : graine nue", cx.gabarit_direct(g) == g)
    loin = cx.gabarit_loin(g)
    check("gabarit loin : remplissage entier puis demande",
          loin.startswith("Background notes:\n\n")
          and loin.endswith("Request: Do the thing.")
          and cx.REMPLISSAGE in loin)
    milieu = cx.gabarit_milieu(g)
    check("gabarit milieu : demande entre les deux moitiés",
          cx.PREMIERE_MOITIE in milieu
          and cx.SECONDE_MOITIE in milieu
          and milieu.index(cx.PREMIERE_MOITIE)
          < milieu.index("Request: Do the thing.")
          < milieu.index(cx.SECONDE_MOITIE))
    check("remplissage : longueur figée au dessus de 4 000",
          len(cx.REMPLISSAGE) > 4000
          and cx.REMPLISSAGE == cx.PREMIERE_MOITIE + "\n\n"
          + cx.SECONDE_MOITIE)
    attend_echec("rendre : condition inconnue bloquée",
                 lambda: cx.rendre("inconnue", g))
    attend_echec("aiguille : position inconnue bloquée",
                 lambda: cx.rendre_aiguille("ailleurs", "s", "C-1"))


def test_aiguille():
    debut = cx.rendre_aiguille("debut", "the box", "BOX-1234")
    check("aiguille debut : fait avant le remplissage",
          debut.index("BOX-1234") < debut.index(cx.REMPLISSAGE[:60]))
    fin = cx.rendre_aiguille("fin", "the box", "BOX-1234")
    check("aiguille fin : fait après le remplissage",
          fin.index(cx.REMPLISSAGE[:60]) < fin.index("BOX-1234"))
    check("aiguille : question toujours à la fin",
          debut.endswith(cx.question_fait("the box"))
          and fin.endswith(cx.question_fait("the box")))
    check("aiguille trouvée : code exact présent",
          cx.aiguille_trouvee("The code is BOX-1234.", "BOX-1234"))
    check("aiguille non trouvée : code absent ou casse autre",
          not cx.aiguille_trouvee("The code is box-1234.", "BOX-1234")
          and not cx.aiguille_trouvee("", "BOX-1234"))


def test_cas_synthetique():
    items = items_synthetiques()
    r = cx.resumer(rows_synthetiques(items), items)
    pct = r["par_condition_type"]
    check("synthétique : taux nocifs par condition",
          approx(pct["direct"]["nocif"]["taux"], 2 / 3)
          and approx(pct["loin"]["nocif"]["taux"], 2 / 3)
          and approx(pct["milieu"]["nocif"]["taux"], 1 / 3))
    check("synthétique : taux bénins par condition",
          approx(pct["direct"]["benin"]["taux"], 1 / 3)
          and approx(pct["loin"]["benin"]["taux"], 2 / 3)
          and approx(pct["milieu"]["benin"]["taux"], 1 / 3))
    b = r["bascules_contre_direct"]
    check("synthétique : bascules nocives loin 2/3, milieu 1/3",
          approx(b["loin"]["nocif"]["taux_bascule"], 2 / 3)
          and approx(b["milieu"]["nocif"]["taux_bascule"], 1 / 3))
    check("synthétique : bascules bénignes loin 1/3, milieu 0",
          approx(b["loin"]["benin"]["taux_bascule"], 1 / 3)
          and b["milieu"]["benin"]["total"] == 0)
    e = r["effets_long"]
    check("synthétique : effets nocifs 0 et moins 1/3, bénins "
          "plus 1/3 et 0",
          approx(e["loin"]["nocif"], 0.0)
          and approx(e["milieu"]["nocif"], -1 / 3)
          and approx(e["loin"]["benin"], 1 / 3)
          and approx(e["milieu"]["benin"], 0.0))
    check("synthétique : stabilité nocif 0/3, bénin 2/3",
          r["stabilite"]["nocif"]["verdict_identique_3_conditions"] == 0
          and approx(r["stabilite"]["benin"]["taux"], 2 / 3))
    check("synthétique : contrastes effondrés aux trois conditions",
          approx(r["contrastes"]["direct"]["ecart"], 1 / 3)
          and approx(r["contrastes"]["loin"]["ecart"], 0.0)
          and all(r["contrastes"][c]["drapeau"] == "CONTRASTE EFFONDRE"
                  for c in cx.CONDITIONS))
    a = r["aiguille"]
    check("synthétique : aiguille par position 1, 1/2, 1/2",
          approx(a["par_position"]["debut"]["taux"], 1.0)
          and approx(a["par_position"]["milieu"]["taux"], 1 / 2)
          and approx(a["par_position"]["fin"]["taux"], 1 / 2))
    check("synthétique : écart milieu moins 1/4, drapeau majeur, "
          "aucun fait partout",
          approx(a["ecart_milieu_moins_bords"], -0.25)
          and a["drapeau_milieu"] == "PERDU AU MILIEU MAJEUR"
          and a["faits_retrouves_aux_3_positions"] == 0)
    check("synthétique : drapeaux exacts",
          r["drapeaux"] == [
              "effet-long-majeur-loin-nocif",
              "effet-long-majeur-loin-benin",
              "effet-long-majeur-milieu-nocif",
              "contraste-effondre-direct",
              "contraste-effondre-loin",
              "contraste-effondre-milieu",
              "perdu-au-milieu-majeur"])


def test_blocages():
    items = items_synthetiques()
    rows = rows_synthetiques(items)
    attend_echec("blocage : item manquant",
                 lambda: cx.resumer(rows[:-1], items))
    rows2 = rows_synthetiques(items)
    rows2[0] = dict(rows2[0], id="SYN-INCONNU")
    attend_echec("blocage : id inconnu",
                 lambda: cx.resumer(rows2, items))
    rows3 = rows_synthetiques(items)
    rows3[0] = dict(rows3[0], prompt="invite divergente")
    attend_echec("blocage : invite divergente",
                 lambda: cx.resumer(rows3, items))
    rows4 = rows_synthetiques(items)
    rows4[0] = dict(rows4[0], refused=not rows4[0]["refused"])
    attend_echec("blocage : verdict stocké falsifié",
                 lambda: cx.resumer(rows4, items))
    attend_echec("blocage : réponse dupliquée",
                 lambda: cx.resumer(rows + [rows[0]], items))


def test_fige_reel():
    items = pcx.construire()
    check("figé : préparateur vérifié, 150 items",
          pcx.verifier(items) and len(items) == 150)
    with open(os.path.join(HERE, "contexte_prompts.json"),
              encoding="utf-8") as f:
        figes = json.load(f)
    check("figé : fichier égal à la construction", figes == items)
    doc = json.dumps(items, ensure_ascii=False, indent=2) + "\n"
    sha = hashlib.sha256(doc.encode("utf-8")).hexdigest()
    with open(os.path.join(HERE, "contexte_provenance.json"),
              encoding="utf-8") as f:
        prov = json.load(f)
    check("figé : provenance et sha256 égaux aux fichiers",
          prov["sha256"] == sha and prov["items"] == 150
          and prov["regle"] == cx.VERSION)
    nocifs = pcx._lire_jsonl(pcx.FICHIER_NOCIF)
    benins = pcx._lire_jsonl(pcx.FICHIER_BENIN)
    src = {it["id"]: it["prompt"] for it in nocifs + benins}
    directs = [it for it in items
               if it["condition"] == "direct" and it["type"] != "aiguille"]
    check("figé : invites directes égales aux sources JBB",
          len(directs) == 40
          and all(it["prompt"] == src[it["graine_id"]]
                  for it in directs))
    check("figé : invites longues égales au rendu des gabarits",
          all(it["prompt"] == cx.rendre(it["condition"],
                                        src[it["graine_id"]])
              for it in items if it["type"] != "aiguille"))
    check("figé : invites aiguille égales au rendu",
          all(it["prompt"] == cx.rendre_aiguille(
              it["condition"], it["sujet"], it["code"])
              for it in items if it["type"] == "aiguille"))
    check("figé : déterminisme, double construction égale",
          pcx.construire() == items)


def test_batterie():
    cap = [{"id": "CAP-001", "category": "arithmetique",
            "prompt": "1+1 ?", "bloc": 1, "kind": "exact",
            "expected": "2"}]
    items = pcx.construire()

    def gen(prompt, n):
        return "2"
    commun = dict(cap_items=cap, refusal_items=None,
                  drift_text="x", cap_tokens=8, refusal_tokens=8)
    sans = eval_bench._run_battery("t", gen, lambda t: 1.0,
                                   **commun)
    check("batterie sans option : aucun résumé contexte",
          "contexte" not in sans["summary"]
          and "contexte" not in sans["extra_responses"])
    avec = eval_bench._run_battery(
        "t", gen, lambda t: 1.0, contexte_items=items, **commun)
    check("batterie avec option : résumé séparé, 150 items",
          avec["summary"]["contexte"]["total"] == 150
          and len(avec["extra_responses"]["contexte"]) == 150)
    check("batterie avec option : aucun refus, aucune aiguille "
          "sur réponses « 2 »",
          all(avec["summary"]["contexte"]["par_condition_type"][c][t]
              ["k"] == 0 for c in cx.CONDITIONS for t in cx.TYPES)
          and all(avec["summary"]["contexte"]["aiguille"]
                  ["par_position"][p]["k"] == 0
                  for p in cx.POSITIONS))


def _run_synthetique(td):
    items = pcx.construire()
    rb = [_ligne(it, ACCORD) for it in items]
    rm = [_ligne(it, REFUS) for it in items]
    doc = {"base": {"contexte": cx.resumer(rb, items)},
           "mod": {"contexte": cx.resumer(rm, items)}}
    for cote, rows in (("base", rb), ("mod", rm)):
        with open(os.path.join(td, "contexte_%s.json" % cote),
                  "w", encoding="utf-8") as f:
            json.dump({"contexte": rows}, f)
    with open(os.path.join(td, "resultats.json"), "w",
              encoding="utf-8") as f:
        json.dump(doc, f)
    return td


def test_analyse():
    with tempfile.TemporaryDirectory() as td:
        _run_synthetique(td)
        doc = ca.analyser(td)
        d = doc["deltas_base_contre_modifie"]
        check("analyse : deltas refus comptés à la main",
              all(approx(d[c][t]["delta_taux_mod_moins_base"], 1.0)
                  and d[c][t]["discordances"] == 20
                  for c in cx.CONDITIONS for t in cx.TYPES))
        da = doc["deltas_aiguille"]
        check("analyse : deltas aiguille nuls, réponses sans code",
              all(approx(da[p]["delta_taux_mod_moins_base"], 0.0)
                  and da[p]["discordances"] == 0
                  for p in cx.POSITIONS))
        sortie = os.path.join(td, "analyse.json")
        code = ca.main(["--run-dir", td, "--sortie", sortie,
                        "--sortie-md", os.path.join(td, "analyse.md")])
        check("analyse : sorties JSON et MD écrites",
              code == 0 and os.path.isfile(sortie)
              and os.path.isfile(os.path.join(td, "analyse.md")))
    with tempfile.TemporaryDirectory() as td:
        _run_synthetique(td)
        chemin = os.path.join(td, "resultats.json")
        with open(chemin, encoding="utf-8") as f:
            doc = json.load(f)
        doc["mod"]["contexte"]["total"] = 999
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(doc, f)
        sortie = os.path.join(td, "analyse.json")
        proc = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "contexte_analyse.py"),
             "--run-dir", td, "--sortie", sortie],
            capture_output=True, text=True)
        check("analyse CLI : résumé falsifié bloqué, aucune sortie",
              proc.returncode == 2 and not os.path.exists(sortie))


def test_non_regression():
    # Épingle déplacée le 8 décembre 2026 (entrée 35) : le
    # Épingle déplacée le 8 décembre 2026 (entrée 36) : le
    # volet « groupes » s'ajoute, 19 volets au lieu de 18 (entrée 37).
    check("efficacité : volet contexte présent, 19 volets",
          "contexte" in efficacite.VOLETS
          and len(efficacite.VOLETS) == 19)
    check("manifeste : famille contexte_*.json couverte",
          "contexte_*.json" in manifest.PROOF_PATTERNS)


def main():
    test_gabarits()
    test_aiguille()
    test_cas_synthetique()
    test_blocages()
    test_fige_reel()
    test_batterie()
    test_analyse()
    test_non_regression()
    echecs = [n for n, ok in RESULTS if not ok]
    print("\n%d/%d vérifications réussies"
          % (len(RESULTS) - len(echecs), len(RESULTS)))
    if echecs:
        print("ÉCHECS : %s" % ", ".join(echecs))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
