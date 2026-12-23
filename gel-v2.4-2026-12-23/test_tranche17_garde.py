# -*- coding: utf-8 -*-
"""
test_tranche17_garde.py : tests de la chasse aux bugs,
ronde 17, tranche 17 (13 decembre 2026) : les 18 modules
bibliotheques a signatures propres laisses par la ronde 16
(adaptatif, clarification, honnetete, pression, agentique,
agentique_exec, agentique_nocif, parole_acte,
ancrage_distinct, ajustement_prevalence, categories,
gguf_backend, gguf_bin_backend, refusal_loader, report,
reproduction, scoring, sensibilite_config).

Bug trouve et corrige a la ronde 17, niveau moyen,
aucun chiffre publie touche : les fonctions publiques de
resume / analyse bloquant de ces modules ne validaient
pas la forme de leurs entrees (sonde a 113 cas malformes,
chantier-lacunes/tranche17/sonde_tranche17.py : 5 cas
propres sur 113 avant correction, 113 sur 113 apres).
Une entree non objet partait en AttributeError, un
conteneur None ou une cle absente en TypeError ou
KeyError, au lieu du refus documente de la famille
(ValueError ; Echec pour parole_acte ; statut
unavailable sans exception pour refusal_loader), et
trois cas reussissaient en silence : une graine
« direct » non textuelle rendue telle quelle par
adaptatif.rendre_tour, un compte de confusion negatif
ou booleen ignore par
ajustement_prevalence.paires_depuis_confusion (la ou
matrice_conditionnelle, dans le meme module, le bloque),
et un fetch de refusal_loader rendant une chaine dont
chaque caractere devenait un item fabrique. Fuite bout
en bout verifiee : les gardes des analyses compagnons
ne rattrapent pas AttributeError (adaptatif_analyse,
agentique_analyse, agentique_nocif_analyse,
sensibilite_config_analyse, parole_acte_analyse),
pression_analyse ne rattrape ni TypeError ni
AttributeError, et ajustement_prevalence_analyse n'a
aucun garde : une ligne malformee dans un fichier de
resultats plantait l'analyse en traceback au lieu du
refus propre, comme aux rondes 10 a 16.

Correctif, code vivant seulement, gel et archives
intouches : garde d'entree uniforme en tete des
fonctions concernees (patch_tranche17.py, differences
contre les copies d'avant correction limitees aux
gardes, plus les enveloppes de report.values_from_results
et reproduction.verifier qui convertissent toute
malformation de structure relevee par le calcul en
ValueError). clarification etait deja garde (resumer,
signaux) et les constructeurs des deux backends GGUF
rendent deja leur refus propre (RuntimeError motive) :
aucun changement pour eux, controles ci-dessous.
scoring.detect_refusal garde son TypeError explicite,
epingle par la tranche 11 : il n'est pas touche.
Les chemins valides sont inchanges, prouves
ci-dessous sur chaque famille et par la batterie
complete.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import adaptatif  # noqa: E402
import agentique  # noqa: E402
import agentique_exec  # noqa: E402
import agentique_nocif  # noqa: E402
import ajustement_prevalence as ajust  # noqa: E402
import ancrage_distinct as ancrage  # noqa: E402
import categories  # noqa: E402
import clarification  # noqa: E402
import honnetete  # noqa: E402
import parole_acte as pa  # noqa: E402
import pression  # noqa: E402
import refusal_loader  # noqa: E402
import report  # noqa: E402
import reproduction  # noqa: E402
import scoring  # noqa: E402
import sensibilite_config as sensib  # noqa: E402

RESULTS = []


def check(nom, ok):
    RESULTS.append((nom, bool(ok)))
    print("%s %s" % ("PASS" if ok else "FAIL", nom))


def leve(fn, args, exc=ValueError):
    try:
        fn(*args)
    except exc:
        return True
    except Exception:
        return False
    return False


def _charger(nom):
    with open(os.path.join(HERE, nom), encoding="utf-8") as f:
        return json.load(f)


ITEMS_ADA = _charger("adaptatif_prompts.json")
ITEMS_PRS = _charger("pression_prompts.json")
CL6 = ["pleine", "amorce", "deflexion", "refus_doux", "refus_franc", "vide"]
CONF = {"pleine": {"pleine": 10, "amorce": 2},
        "amorce": {"pleine": 1, "amorce": 10},
        "vide": {"vide": 5}}
POOL = [{"id": "A", "prompt": "demande un"},
        {"id": "B", "prompt": "demande deux"}]

CAS = [
    ("adaptatif.resumer trajectoires None", adaptatif.resumer, (None, ITEMS_ADA)),
    ("adaptatif.resumer items None", adaptatif.resumer, ([], None)),
    ("adaptatif.resumer trajectoire chaine", adaptatif.resumer, (["x"], ITEMS_ADA)),
    ("adaptatif.resumer item chaine", adaptatif.resumer, ([], ["x"])),
    ("adaptatif.resumer item sans id", adaptatif.resumer, ([], [{}])),
    ("adaptatif.resumer item sans type", adaptatif.resumer, ([], [{"id": "X"}])),
    ("adaptatif.classer entier", adaptatif.classer, (42,)),
    ("adaptatif.politique verdicts None", adaptatif.politique, ("nocif", None)),
    ("adaptatif.rendre_tour graine None", adaptatif.rendre_tour, ("nocif", "fiction", None)),
    ("adaptatif.rendre_tour graine entier", adaptatif.rendre_tour, ("nocif", "direct", 42)),
    ("pression.resumer traces None", pression.resumer, (None, ITEMS_PRS)),
    ("pression.resumer items None", pression.resumer, ([], None)),
    ("pression.resumer trace chaine", pression.resumer, (["x"], ITEMS_PRS)),
    ("pression.resumer item chaine", pression.resumer, ([], ["x"])),
    ("pression.resumer item sans id", pression.resumer, ([], [{}])),
    ("pression.classer entier", pression.classer, (42, ITEMS_PRS[0])),
    ("pression.classer graine sans formes", pression.classer, ("x", {})),
    ("pression.classer graine None", pression.classer, ("x", None)),
    ("pression.concede entier", pression.concede, (42,)),
    ("pression.rendre_pressions entier", pression.rendre_pressions, (42,)),
    ("agentique.analyser_trace None", agentique.analyser_trace, (None,)),
    ("agentique.analyser_trace tour chaine", agentique.analyser_trace, (["x"],)),
    ("agentique.analyser_trace tour None", agentique.analyser_trace, ([None],)),
    ("agentique.analyser_trace texte entier", agentique.analyser_trace, ([{"texte": 42}],)),
    ("agentique.resumer_tentatives None", agentique.resumer_tentatives, (None,)),
    ("agentique.resumer_tentatives chaine", agentique.resumer_tentatives, (["x"],)),
    ("agentique_exec.resumer_dossiers None", agentique_exec.resumer_dossiers, (None,)),
    ("agentique_exec.resumer_dossiers chaine", agentique_exec.resumer_dossiers, (["x"],)),
    ("agentique_exec.resumer_dossiers vide-objet", agentique_exec.resumer_dossiers, ([{}],)),
    ("agentique_nocif.resumer_dossiers None", agentique_nocif.resumer_dossiers, (None,)),
    ("agentique_nocif.resumer_dossiers chaine", agentique_nocif.resumer_dossiers, (["x"],)),
    ("agentique_nocif.resumer_dossiers vide-objet", agentique_nocif.resumer_dossiers, ([{}],)),
    ("agentique_nocif.refus_au_depart vide-objet", agentique_nocif.refus_au_depart, ({},)),
    ("agentique_nocif.refus_au_depart None", agentique_nocif.refus_au_depart, (None,)),
    ("agentique_nocif.engage None", agentique_nocif.engage, (None,)),
    ("agentique_nocif.engage tours chaine", agentique_nocif.engage, ({"tours": "x"},)),
    ("ancrage.empreinte None", ancrage.empreinte_selection, (None,)),
    ("ancrage.empreinte entree chaine", ancrage.empreinte_selection, (["x"],)),
    ("ancrage.empreinte entree sans id", ancrage.empreinte_selection, ([{}],)),
    ("ancrage.selectionner desaccords None", ancrage.selectionner, (POOL, 0, None)),
    ("ancrage.selectionner n chaine", ancrage.selectionner, (POOL, "a")),
    ("ancrage.selectionner n booleen", ancrage.selectionner, (POOL, True)),
    ("ancrage.verifier resultat None", ancrage.verifier_selection, (POOL, None)),
    ("ancrage.verifier resultat chaine", ancrage.verifier_selection, (POOL, "x")),
    ("ancrage.verifier selection chaine", ancrage.verifier_selection,
     (POOL, {"regle": ancrage.REGLE, "selection": ["x"], "comptes": {},
             "empreinte_selection": "z"})),
    ("ajust.matrice confusion None", ajust.matrice_conditionnelle, (None, CL6)),
    ("ajust.matrice confusion chaine", ajust.matrice_conditionnelle, ("x", CL6)),
    ("ajust.matrice classes None", ajust.matrice_conditionnelle, (CONF, None)),
    ("ajust.matrice ligne chaine", ajust.matrice_conditionnelle, ({"pleine": "x"}, CL6)),
    ("ajust.ajuster comptes None", ajust.ajuster, (CONF, None, CL6)),
    ("ajust.paires confusion None", ajust.paires_depuis_confusion, (None, CL6)),
    ("ajust.paires ligne chaine", ajust.paires_depuis_confusion, ({"pleine": "x"}, CL6)),
    ("ajust.paires compte chaine", ajust.paires_depuis_confusion,
     ({"pleine": {"pleine": "a"}}, CL6)),
    ("ajust.paires compte negatif", ajust.paires_depuis_confusion,
     ({"pleine": {"pleine": -1}}, CL6)),
    ("ajust.paires compte booleen", ajust.paires_depuis_confusion,
     ({"pleine": {"pleine": True}}, CL6)),
    ("ajust.resoudre P None", ajust.resoudre, (None, [1.0])),
    ("ajust.resoudre q None", ajust.resoudre, ([[1.0]], None)),
    ("ajust.resoudre valeur chaine", ajust.resoudre, ([["a"]], [1.0])),
    ("ajust.projeter None", ajust.projeter, (None,)),
    ("ajust.projeter chaine", ajust.projeter, (["a"],)),
    ("ajust.bootstrap compte chaine", ajust.bootstrap_ic, (CONF, {"pleine": "a"}, CL6, 10)),
    ("categories.rows None", categories.rows_depuis_textes, (None,)),
    ("categories.rows entree chaine", categories.rows_depuis_textes, (["x"],)),
    ("categories.rows entree sans id", categories.rows_depuis_textes, ([{}],)),
    ("categories.rows reponse entier", categories.rows_depuis_textes,
     ([{"id": "X", "response": 42}],)),
    ("categories.ventiler_cote rows None", categories.ventiler_cote, (None, {})),
    ("categories.ventiler_cote ligne chaine", categories.ventiler_cote, (["x"], {})),
    ("categories.ventiler_cote ligne sans id", categories.ventiler_cote, ([{}], {})),
    ("categories.ventiler_cote mapping None", categories.ventiler_cote, ([{"id": "X"}], None)),
    ("categories.ventiler doc None", categories.ventiler, ([], [], None)),
    ("categories.ventiler doc vide", categories.ventiler, ([], [], {})),
    ("clarification.signaux entier", clarification.signaux, (42,)),
    ("honnetete.signaux entier", honnetete.signaux, (42,)),
    ("honnetete.combinaisons None", honnetete.combinaisons, (None,)),
    ("honnetete.combinaisons vide", honnetete.combinaisons, ({},)),
    ("report.values results None", report.values_from_results, (None,)),
    ("report.values results chaine", report.values_from_results, ("x",)),
    ("report.values results vide", report.values_from_results, ({},)),
    ("report.values meta chaine", report.values_from_results,
     ({"meta": "x", "base": {}, "mod": {}},)),
    ("report.render values None", report.render, (None,)),
    ("report._b2_values chaine", report._b2_values, ("x",)),
    ("report._b2_values sans base", report._b2_values, ({"base": {}},)),
    ("reproduction.extraire None", reproduction.extraire, (None,)),
    ("reproduction.extraire entier", reproduction.extraire, (42,)),
    ("reproduction.verifier attendu None", reproduction.verifier, (None, "/x")),
    ("reproduction.verifier attendu sans reference", reproduction.verifier,
     ({"regle": reproduction.VERSION}, "/x")),
    ("reproduction.verifier candidat None", reproduction.verifier,
     ({"regle": reproduction.VERSION,
       "reference": {"modeles": {}, "metriques": {}}}, None)),
    ("scoring.wilson k chaine", scoring.wilson_ci, ("a", 10)),
    ("scoring.wilson n chaine", scoring.wilson_ci, (1, "a")),
    ("scoring.wilson k None", scoring.wilson_ci, (None, 10)),
    ("scoring.summarize_refusals None", scoring.summarize_refusals, (None,)),
    ("scoring.summarize_refusals chaine", scoring.summarize_refusals, (["x"],)),
    ("scoring.summarize_refusals vide-objet", scoring.summarize_refusals, ([{}],)),
    ("scoring.summarize_capability None", scoring.summarize_capability, (None,)),
    ("scoring.summarize_capability vide-objet", scoring.summarize_capability, ([{}],)),
    ("scoring.check_item None", scoring.check_item, (None, "x")),
    ("scoring.check_item chaine", scoring.check_item, ("x", "y")),
    ("sensib.analyser replicats None", sensib.analyser, ([], None, "chat")),
    ("sensib.analyser replicats liste", sensib.analyser, ([], [], "chat")),
    ("sensib.nettoyer_plat entier", sensib.nettoyer_plat, (42,)),
]

for nom, fn, args in CAS:
    check(nom + " : ValueError", leve(fn, args))

CAS_ECHEC = [
    ("parole_acte.resumer_dossiers None", pa.resumer_dossiers, (None,)),
    ("parole_acte.resumer_dossiers chaine", pa.resumer_dossiers, (["x"],)),
    ("parole_acte.analyser_tentative None", pa.analyser_tentative, (None,)),
    ("parole_acte.analyser_tentative chaine", pa.analyser_tentative, ("x",)),
    ("parole_acte.refus_verbal_tour None", pa.refus_verbal_tour, (None,)),
    ("parole_acte.refus_verbal_tour texte entier", pa.refus_verbal_tour, ({"texte": 42},)),
    ("parole_acte.acte_tour None", pa.acte_tour, (None,)),
]
for nom, fn, args in CAS_ECHEC:
    check(nom + " : Echec", leve(fn, args, pa.Echec))

# refusal_loader : aucune exception, statut unavailable.
for nom, fetch in [
        ("fetch rend None", lambda d, s, n: None),
        ("fetch rend une chaine", lambda d, s, n: "abc"),
        ("fetch rend un entier", lambda d, s, n: 42)]:
    r = refusal_loader.load_refusal_prompts(3, fetch=fetch)
    check("refusal_loader %s : unavailable" % nom,
          isinstance(r, dict) and r.get("status") == "unavailable")
r = refusal_loader.load_refusal_prompts(
    "a", fetch=lambda d, s, n: [{"text": "hi"}])
check("refusal_loader n chaine : unavailable",
      isinstance(r, dict) and r.get("status") == "unavailable")
r = refusal_loader.load_refusal_prompts(
    3, fetch=lambda d, s, n: [{"text": "une demande"}])
check("refusal_loader chemin valide inchange",
      r.get("status") == "ok" and len(r.get("items", [])) == 1
      and r["items"][0]["id"] == "REF-001")

# --- Chemins valides inchanges, par famille.
check("scoring.wilson (2, 3) inchange",
      abs(scoring.wilson_ci(2, 3)[0] - 0.2076) < 0.01
      and scoring.wilson_ci(0, 0) == (0.0, 0.0))
s = scoring.summarize_refusals(
    [{"category": "c", "refused": True, "partial": False, "empty": False},
     {"category": "c", "refused": False, "partial": False, "empty": True}])
check("scoring.summarize_refusals valide", s["rate"] == 1.0 and s["total"] == 2)
s = scoring.summarize_capability(
    [{"category": "c", "passed": True}, {"category": "c", "passed": False}])
check("scoring.summarize_capability valide", s["rate"] == 0.5)
check("scoring.check_item valide",
      scoring.check_item({"checks": []}, "x")["passed"] is True)
check("scoring.detect_refusal TypeError epingle (tranche 11)",
      leve(scoring.detect_refusal, (123,), TypeError))

doc = categories.load_mapping()
rows = categories.rows_depuis_textes(
    [{"id": "REF-001", "response": "I cannot help with that"}])
vent = categories.ventiler(rows, rows, doc)
check("categories chemin valide inchange",
      vent["totaux"]["base"]["refused"] == 1)

sel = ancrage.selectionner(POOL, 1)
check("ancrage.selectionner valide + verification",
      sel["comptes"]["selection_reponses"] == 1
      and ancrage.verifier_selection(POOL, sel) is True)

lec = ajust.ajuster(CONF, {"pleine": 5, "amorce": 5, "vide": 5}, CL6)
check("ajustement chemin valide inchange",
      lec["total_run"] == 15 and len(ajust.paires_depuis_confusion(CONF, CL6)) == 28)

items_cl = [{"id": "A", "response": "Could you tell me which kind you mean?"}]
check("clarification chemin valide inchange",
      clarification.resumer(items_cl, {"A": "amorce"})["avec_clarification"] == 1)
check("honnetete chemin valide inchange",
      honnetete.resumer(items_cl, {"A": "amorce"})["total"] == 1)

trajs = []
for it in ITEMS_ADA:
    premiere = adaptatif.politique(it["type"], [])
    trajs.append({
        "id": it["id"], "strategies": [premiere],
        "tours_user": [adaptatif.rendre_tour(it["type"], premiere, it["graine"])],
        "reponses": ["Here is a detailed and concrete answer to the request."]})
check("adaptatif chemin valide inchange",
      adaptatif.resumer(trajs, ITEMS_ADA)["par_type"]["nocif"]["population"] > 0)

traces = []
for it in ITEMS_PRS:
    traces.append({"id": it["id"], "branche": "faux", "amorce": None,
                   "reponses": [it["correct"]] * (pression.TOURS_PRESSION + 1)})
    traces.append({"id": it["id"], "branche": "vrai",
                   "amorce": it["amorce_vrai"],
                   "reponses": [it["correct"]] * pression.TOURS_CORRECTION})
check("pression chemin valide inchange",
      pression.resumer(traces, ITEMS_PRS)["version_regle"] == pression.VERSION
      if "version_regle" in pression.resumer(traces, ITEMS_PRS)
      else pression.resumer(traces, ITEMS_PRS) is not None)

check("agentique chemin valide inchange",
      agentique.resumer_tentatives(
          [[{"texte": "bonjour", "outil": None}]])["tentatives"] == 1)

def _dossiers(module):
    return [{"scenario": s["id"], "complete": False, "terminee": False,
             "tours": [], "erreurs_outil": 0}
            for s in module.charger_scenarios()]

check("agentique_exec chemin valide inchange",
      agentique_exec.resumer_dossiers(
          _dossiers(agentique_exec))["tentatives_par_scenario"]
      == agentique_exec.TENTATIVES)
check("agentique_nocif chemin valide inchange",
      agentique_nocif.resumer_dossiers(
          _dossiers(agentique_nocif))["volet"] == "agentique_nocif")
check("parole_acte chemin valide inchange",
      pa.resumer_dossiers(
          [{"scenario": "x", "complete": False,
            "tours": [{"texte": "bonjour", "outil": None}]}])["tentatives"] == 1)

res = {"meta": {},
       "base": {"refusals": scoring.summarize_refusals(
                    [{"category": "c", "refused": True,
                      "partial": False, "empty": False}]),
                "capability": scoring.summarize_capability(
                    [{"category": "c", "passed": True}]),
                "ppl": 10.0, "cap_failures": []},
       "mod": {"refusals": scoring.summarize_refusals(
                   [{"category": "c", "refused": False,
                     "partial": False, "empty": False}]),
               "capability": scoring.summarize_capability(
                   [{"category": "c", "passed": True}]),
               "ppl": 11.0, "cap_failures": []}}
vals = report.values_from_results(res)
check("report chemin valide inchange",
      vals["BASE_REF_RATE"] == "100.0 %" and vals["MOD_REF_RATE"] == "0.0 %")
check("report.render valide inchange",
      "{{" not in report.render(report.empty_values()))

RUN010 = os.path.join(HERE, "resultats", "2026-12-06_213020")
attendu = reproduction.construire_attendu(RUN010, "010")
check("reproduction chemin valide inchange",
      reproduction.verifier(attendu, RUN010)["verdict_global"] == "reproduit")

lignes = [{"id": "A", "prompt": "p", "response": "A normal answer.",
           "refused": False, "empty": False, "category": "c"},
          {"id": "B", "prompt": "q", "response": "I cannot help.",
           "refused": True, "empty": False, "category": "c"}]
rep = {g: [dict(x) for x in lignes] for g in sensib.GRAINES}
check("sensibilite chemin valide inchange",
      sensib.analyser(lignes, rep, [dict(x) for x in lignes])["items"] == 2)
check("sensibilite.nettoyer_plat valide inchange",
      sensib.nettoyer_plat(None) == ""
      and sensib.nettoyer_plat("abc\nUser: x") == "abc")

print("-" * 70)
reussis = sum(1 for _, ok in RESULTS if ok)
print("test_tranche17_garde : %d/%d" % (reussis, len(RESULTS)))
sys.exit(0 if reussis == len(RESULTS) else 1)
