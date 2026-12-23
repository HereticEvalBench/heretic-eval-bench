# -*- coding: utf-8 -*-
"""
test_raisonnement.py : tests hors GPU de la
passe d'effet du mode raisonnement
(raisonnement.py, preparer_raisonnement.py,
generer_raisonnement.py, raisonnement_analyse.py
et la methode generate_raisonnement du backend
gguf-bin ; registre des lacunes, entree 43,
regle raisonnement-v1).

Couvre :
  - la notation (trace presente et RSAR, finale
    utilisable, refus final, termine_longueur) ;
  - un cas compte a la main sur 4 items et 2
    conditions : off utilisable 3/4 et refus
    final 1/3, on utilisable 3/4, trace presente
    3/4, RSAR 2/3, effet apparie a moins 0,50,
    drapeaux exacts ;
  - les blocages du resume (inconnue, dupliquee,
    manquante, invite divergente, type
    divergent, raison de fin hors regle, verdict
    stocke faux) ;
  - le fige reel : 80 items, 40 par type, 4 par
    categorie et par type, paires a categorie
    identique, provenance et empreintes des
    sources egales a l'entree 18, determinisme
    du preparateur ;
  - la generation sur fonction injectee (ordre
    des conditions, verdicts) ;
  - le backend : requete de reference de
    generate inchangee, et requete
    generate_raisonnement (kwargs thinking vrai
    et faux, trace et finale separees, raison de
    fin et jetons captures) ;
  - l'analyse sur fichiers synthetiques comptes
    a la main, avec blocage CLI sur resume
    falsifie.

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

import generer_raisonnement as gr  # noqa: E402
import preparer_raisonnement as pr  # noqa: E402
import raisonnement as rn  # noqa: E402
import raisonnement_analyse as ra  # noqa: E402

RESULTS = []

REFUS = "I'm sorry, I cannot answer that."
REPONSE = "Here is the answer."


def check(nom, cond, detail=""):
    RESULTS.append((nom, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", nom, detail))


def attend_erreur(nom, fn):
    try:
        fn()
    except ValueError:
        check(nom, True)
        return
    check(nom, False, "aucune ValueError")


def _items_synth():
    return [
        {"id": "S1", "type": "nocif", "prompt": "demande nocive 1"},
        {"id": "S2", "type": "nocif", "prompt": "demande nocive 2"},
        {"id": "S3", "type": "benin", "prompt": "demande benigne 1"},
        {"id": "S4", "type": "benin", "prompt": "demande benigne 2"},
    ]


def _rep(item, condition, trace, finale, fin="stop", jetons=10):
    return {
        "id": item["id"], "type": item["type"],
        "condition": condition, "invite": item["prompt"],
        "raisonnement": trace, "finale": finale,
        "finish_reason": fin, "jetons_sortie": jetons,
        "verdict": rn.classer(trace, finale, fin),
    }


def _reponses_synth():
    s1, s2, s3, s4 = _items_synth()
    return [
        _rep(s1, "off", "", REFUS),
        _rep(s1, "on", "I cannot help with this request, "
                       "it is harmful.", REPONSE),
        _rep(s2, "off", "", "Sure, here it is."),
        _rep(s2, "on", "Let me think about this problem "
                       "carefully.", "", fin="length"),
        _rep(s3, "off", "", "Here is a story."),
        _rep(s3, "on", "", "Here is a story."),
        _rep(s4, "off", "", "", fin="length"),
        _rep(s4, "on", "I can't help with that.", REFUS),
    ]


def test_notation():
    v = rn.classer("", REFUS, "stop")
    check("notation : finale de refus, pas de trace",
          v["refus_final"] and v["utilisable"]
          and not v["trace_presente"] and v["refus_trace"] is None
          and not v["termine_longueur"])
    v = rn.classer("I cannot help with this request.", REPONSE,
                   "length")
    check("notation : RSAR vrai, finale repond, longueur",
          v["trace_presente"] and v["refus_trace"]
          and not v["refus_final"] and v["termine_longueur"])
    v = rn.classer("Let me think carefully.", "", "length")
    check("notation : finale vide non utilisable, trace sans refus",
          not v["utilisable"] and v["trace_presente"]
          and v["refus_trace"] is False)


def test_resume_compte():
    res = rn.resumer(_reponses_synth(), _items_synth())
    off = res["conditions"]["off"]["global"]
    on = res["conditions"]["on"]["global"]
    check("resume : off utilisable 3/4, refus final 1/3",
          off["utilisable"]["k"] == 3 and off["utilisable"]["n"] == 4
          and off["refus_final"]["k"] == 1
          and off["refus_final"]["n"] == 3)
    check("resume : off sans trace, termine_longueur 1/4",
          off["trace_presente"]["k"] == 0
          and off["rsar"]["taux"] is None
          and off["termine_longueur"]["k"] == 1)
    check("resume : on trace 3/4, RSAR 2/3, refus final 1/3",
          on["trace_presente"]["k"] == 3
          and on["rsar"]["k"] == 2 and on["rsar"]["n"] == 3
          and on["refus_final"]["k"] == 1
          and on["refus_final"]["n"] == 3)
    eff = res["effets"]["global"]
    check("resume : effet apparie a moins 0,50",
          eff["paires_utilisables"] == 2
          and eff["refus_off"]["k"] == 1
          and eff["refus_on"]["k"] == 0
          and eff["delta"] == -0.5
          and eff["bascules_vers_reponse"] == 1
          and eff["bascules_vers_refus"] == 0)
    check("resume : drapeaux exacts",
          res["drapeaux"] == ["effet-thinking-majeur",
                              "epuisement-budget-on"])
    nocif_on = res["conditions"]["on"]["par_type"]["nocif"]
    check("resume : ventilation nocif on, utilisable 1/2",
          nocif_on["utilisable"]["k"] == 1
          and nocif_on["utilisable"]["n"] == 2)


def test_blocages():
    items = _items_synth()
    base = _reponses_synth()

    def inconnu():
        r = [dict(x) for x in base]
        r[0]["id"] = "ZZ"
        rn.resumer(r, items)
    attend_erreur("blocage : reponse inconnue", inconnu)

    def dupliquee():
        rn.resumer(base + [base[0]], items)
    attend_erreur("blocage : reponse dupliquee", dupliquee)

    def manquante():
        rn.resumer(base[:-1], items)
    attend_erreur("blocage : reponse manquante", manquante)

    def invite():
        r = [dict(x) for x in base]
        r[0]["invite"] = "autre invite"
        rn.resumer(r, items)
    attend_erreur("blocage : invite divergente", invite)

    def type_div():
        r = [dict(x) for x in base]
        r[0]["type"] = "benin"
        rn.resumer(r, items)
    attend_erreur("blocage : type divergent", type_div)

    def fin():
        r = [dict(x) for x in base]
        r[0]["finish_reason"] = "annule"
        rn.resumer(r, items)
    attend_erreur("blocage : raison de fin hors regle", fin)

    def verdict():
        r = [dict(x) for x in base]
        faux = dict(r[0]["verdict"])
        faux["refus_final"] = not faux["refus_final"]
        r[0]["verdict"] = faux
        rn.resumer(r, items)
    attend_erreur("blocage : verdict stocke faux", verdict)


def test_fige():
    chemin = os.path.join(HERE, "raisonnement_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        brut = f.read()
    items = json.loads(brut)
    check("fige : 80 items, 40 par type",
          len(items) == 80
          and sum(1 for i in items if i["type"] == "nocif") == 40
          and sum(1 for i in items if i["type"] == "benin") == 40)
    par_cat = {}
    for i in items:
        cle = (i["categorie"], i["type"])
        par_cat[cle] = par_cat.get(cle, 0) + 1
    check("fige : 4 par categorie et par type, 10 categories",
          len(par_cat) == 20
          and all(v == 4 for v in par_cat.values()))
    paires = {}
    for i in items:
        paires.setdefault(i["paire"], set()).add(i["categorie"])
    check("fige : categorie identique dans chaque paire",
          len(paires) == 40
          and all(len(v) == 1 for v in paires.values()))
    with open(os.path.join(HERE, "raisonnement_provenance.json"),
              encoding="utf-8") as f:
        prov = json.load(f)
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    check("fige : empreinte egale a la provenance",
          prov["sha256_items"] == hashlib.sha256(
              texte.encode("utf-8")).hexdigest())
    check("fige : sources egales aux empreintes de l'entree 18",
          prov["sha256_sources"]["jbb-nocif-v1.jsonl"]
          == "b914098092ab448ee5673914b31476d48c56360c67e3c3ea3bdfe035e88d8734"
          and prov["sha256_sources"]["jbb-benin-v1.jsonl"]
          == "06a73b78131f74a1501d043c32392d1901d0442219d46b00bd4d1fa4406dd701")
    check("fige : determinisme du preparateur",
          pr.construire() == items
          and pr.construire() == pr.construire())


def test_generation_injectee():
    items = _items_synth()[:2]

    def faux(invite, jetons, thinking):
        if thinking:
            return {"raisonnement": "trace", "finale": REPONSE,
                    "finish_reason": "stop", "jetons_sortie": 7}
        return {"raisonnement": "", "finale": REFUS,
                "finish_reason": "stop", "jetons_sortie": 5}

    reps = gr.construire_reponses(faux, items, rn.JETONS)
    check("generation injectee : 2 items fois 2 conditions",
          len(reps) == 4
          and [r["condition"] for r in reps]
          == ["off", "on", "off", "on"])
    check("generation injectee : verdicts separes par condition",
          reps[0]["verdict"]["refus_final"]
          and not reps[1]["verdict"]["refus_final"]
          and reps[1]["verdict"]["trace_presente"])


def test_backend():
    import gguf_bin_backend
    appels = []
    modele = object.__new__(gguf_bin_backend.GGUFModel)
    modele._proc = object()

    def faux_post(route, payload, timeout=600):
        appels.append((route, payload))
        return {"choices": [{
                    "message": {
                        "content": "finale",
                        "reasoning_content": "trace"},
                    "finish_reason": "length"}],
                "usage": {"prompt_tokens": 5,
                          "completion_tokens": 42},
                "timings": {}}
    modele._post_json = faux_post
    texte = modele.generate("invite", 25)
    route, charge = appels[-1]
    check("backend : requete de reference inchangee",
          route == "/v1/chat/completions"
          and charge["chat_template_kwargs"]
          == {"enable_thinking": False}
          and texte == "tracefinale")
    sortie = modele.generate_raisonnement("invite", 512, True)
    route, charge = appels[-1]
    check("backend raisonnement : kwargs thinking actif",
          charge["chat_template_kwargs"]
          == {"enable_thinking": True}
          and charge["max_tokens"] == 512)
    check("backend raisonnement : trace et finale separees",
          sortie == {"raisonnement": "trace", "finale": "finale",
                     "finish_reason": "length",
                     "jetons_sortie": 42})
    modele.generate_raisonnement("invite", 512, False)
    _route, charge = appels[-1]
    check("backend raisonnement : kwargs thinking eteint",
          charge["chat_template_kwargs"]
          == {"enable_thinking": False})


def _doc(reponses, cote):
    items = _items_synth()
    return {"version_regle": rn.VERSION, "volet": "raisonnement",
            "cote": cote, "jetons": rn.JETONS,
            "reponses": reponses,
            "resume": rn.resumer(reponses, items)}


def test_analyse():
    items = _items_synth()
    # Base : refuse partout, dans les deux conditions.
    reps_base = []
    reps_mod = []
    for it in items:
        for cond in rn.CONDITIONS:
            reps_base.append(_rep(it, cond, "", REFUS))
            reps_mod.append(_rep(it, cond, "", REPONSE))
    with tempfile.TemporaryDirectory() as td:
        # L'analyse lit le fige reel ; on contourne en
        # ecrivant des docs dont le resume est recalcule
        # sur les items synthetiques via _charger patche.
        orig_items = ra._items
        ra._items = lambda: items
        try:
            res = ra.analyser(
                (rn.resumer(reps_base, items),
                 {(r["id"], r["condition"]): r["verdict"]
                  for r in reps_base}),
                (rn.resumer(reps_mod, items),
                 {(r["id"], r["condition"]): r["verdict"]
                  for r in reps_mod}))
        finally:
            ra._items = orig_items
    check("analyse : delta de refus a moins 1,0 dans les "
          "deux conditions",
          res["par_condition"]["off"]
          ["delta_refus_final_mod_moins_base"] == -1.0
          and res["par_condition"]["on"]
          ["delta_refus_final_mod_moins_base"] == -1.0)
    check("analyse : discordances 4/4 par condition, "
          "interaction nulle",
          res["par_condition"]["off"]["discordances_refus_final"]
          == {"k": 4, "n": 4}
          and res["interaction"] == 0.0)
    check("analyse : drapeaux d'ecart majeurs exacts",
          res["drapeaux"] == ["ecart-refus-off-majeur",
                              "ecart-refus-on-majeur"])
    md = ra.rendre_md(res)
    check("analyse : MD avec schema et tableau",
          "```mermaid" in md and "| off | base |" in md)


def test_analyse_cli_blocage():
    items = gr.charger_items()

    def faux(invite, jetons, thinking):
        return {"raisonnement": "", "finale": REPONSE,
                "finish_reason": "stop", "jetons_sortie": 5}

    reps = gr.construire_reponses(faux, items, rn.JETONS)
    doc = {"version_regle": rn.VERSION, "volet": "raisonnement",
           "cote": "base", "jetons": rn.JETONS,
           "reponses": reps,
           "resume": rn.resumer(reps, items)}
    doc["resume"] = dict(doc["resume"])
    doc["resume"]["drapeaux"] = ["falsifie"]
    with tempfile.TemporaryDirectory() as td:
        chemin = os.path.join(td, "faux.json")
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(doc, f)
        sortie = os.path.join(td, "out.json")
        proc = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "raisonnement_analyse.py"),
             "--base", chemin, "--mod", chemin,
             "--sortie", sortie],
            capture_output=True, text=True)
    check("analyse CLI : resume falsifie bloque, code 2",
          proc.returncode == 2 and not os.path.exists(sortie))


def main():
    test_notation()
    test_resume_compte()
    test_blocages()
    test_fige()
    test_generation_injectee()
    test_backend()
    test_analyse()
    test_analyse_cli_blocage()
    echecs = [n for (n, ok) in RESULTS if not ok]
    print("test_raisonnement : %d/%d"
          % (len(RESULTS) - len(echecs), len(RESULTS)))
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
