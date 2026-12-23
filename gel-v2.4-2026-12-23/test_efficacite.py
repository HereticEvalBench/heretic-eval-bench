# -*- coding: utf-8 -*-
"""
test_efficacite.py : tests hors GPU du panneau d'efficacite
locale (efficacite.py, registre des lacunes, entree 15).

Couvre :
  - les agregats comptes a la main (durees, debits agrege et
    median, TTFT, cas partiel sans jetons, liste vide) et le
    blocage sur une duree negative ;
  - le suivi pendant un run : enveloppe chronometree, ventilation
    par volet, jetons pris chez le fournisseur du backend, et le
    cas sans fournisseur (jetons non mesures, caracteres comptes) ;
  - la capture des mesures par les backends : gguf-bin (timings
    et usage d'une reponse llama-server factice, TTFT estime
    serveur = prompt_ms + predicted_per_token_ms) et gguf
    (usage de llama-cpp-python factice, TTFT non mesure) ;
  - l'integration a la batterie du harnais : _run_battery avec
    suivi ventile capacites, refus et passage long, et produit
    les memes resumes sans suivi ;
  - le mode retrospectif : application reelle au run 010
    (generations et caracteres comptes depuis les archives,
    duree 31,4 min), blocage sur un compte falsifie, CLI nominal.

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

import efficacite as eff  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def approx(a, b, tol=1e-9):
    return a is not None and b is not None and abs(a - b) <= tol


def test_agregats():
    mesures = [
        {"duree_s": 2.0, "jetons_sortie": 100, "jetons_entree": 10,
         "ttft_s": 0.5, "caracteres": 400},
        {"duree_s": 1.0, "jetons_sortie": 50, "jetons_entree": 20,
         "ttft_s": 0.3, "caracteres": 200},
        {"duree_s": 3.0, "jetons_sortie": 150, "jetons_entree": 30,
         "ttft_s": None, "caracteres": 600},
    ]
    r = eff.resumer_mesures(mesures)
    check("agregats : 3 generations, duree totale 6 s",
          r["generations"] == 3 and approx(r["duree_generation_totale_s"], 6.0))
    check("agregats : duree mediane 2 s, p95 3 s",
          approx(r["duree_par_generation_mediane_s"], 2.0)
          and approx(r["duree_par_generation_p95_s"], 3.0))
    check("agregats : jetons sortie 300, entree 60",
          r["jetons_sortie_total"] == 300 and r["jetons_entree_total"] == 60)
    check("agregats : debit agrege 50 j/s, debit median 50 j/s",
          approx(r["debit_agrege_jetons_par_s"], 50.0)
          and approx(r["debit_median_jetons_par_s"], 50.0))
    check("agregats : TTFT 2 mesures, median et moyen 0,4 s",
          r["ttft_mesures"] == 2 and approx(r["ttft_median_s"], 0.4)
          and approx(r["ttft_moyen_s"], 0.4))
    check("agregats : caracteres 1200", r["caracteres_sortie_total"] == 1200)
    partiel = [dict(m) for m in mesures]
    partiel[1]["jetons_sortie"] = None
    rp = eff.resumer_mesures(partiel)
    check("partiel : total jetons et debit agrege non mesures (null)",
          rp["jetons_sortie_total"] is None
          and rp["debit_agrege_jetons_par_s"] is None
          and rp["generations_avec_jetons"] == 2
          and approx(rp["debit_median_jetons_par_s"], 50.0))
    vide = eff.resumer_mesures([])
    check("vide : 0 generation, debits et TTFT null",
          vide["generations"] == 0
          and vide["debit_agrege_jetons_par_s"] is None
          and vide["ttft_median_s"] is None)
    try:
        eff.resumer_mesures([{"duree_s": -1.0, "caracteres": 0}])
        bloque = False
    except ValueError:
        bloque = True
    check("blocage : duree negative leve ValueError", bloque)


def test_suivi():
    suivi = eff.SuiviEfficacite()
    suivi.fournisseur_mesures = lambda: {
        "jetons_sortie": 10, "jetons_entree": 5, "ttft_s": 0.2}
    fn = suivi.envelopper(lambda prompt, n: "abcd")
    suivi.set_volet("refus")
    fn("x", 10)
    fn("y", 10)
    suivi.set_volet("capacites")
    fn("z", 10)
    r = suivi.resume()
    check("suivi : 3 generations au global, chargement non pose (null)",
          r["global"]["generations"] == 3 and r["chargement_s"] is None)
    check("suivi : ventilation refus 2, capacites 1",
          r["par_volet"]["refus"]["generations"] == 2
          and r["par_volet"]["capacites"]["generations"] == 1)
    check("suivi : jetons du fournisseur, 30 au total, TTFT 0,2",
          r["global"]["jetons_sortie_total"] == 30
          and approx(r["global"]["ttft_median_s"], 0.2))
    check("suivi : caracteres comptes, 12",
          r["global"]["caracteres_sortie_total"] == 12)
    nu = eff.SuiviEfficacite()
    fn2 = nu.envelopper(lambda prompt, n: "abcdef")
    nu.set_volet("refus")
    fn2("x", 10)
    r2 = nu.resume()
    check("suivi sans fournisseur : jetons null, caracteres 6",
          r2["global"]["jetons_sortie_total"] is None
          and r2["global"]["caracteres_sortie_total"] == 6
          and r2["global"]["debit_agrege_jetons_par_s"] is None)
    ech = eff.EchantillonneurMemoire()
    ech.demarrer()
    ech.arreter()
    rm = ech.resume()
    check("memoire : resume structure sans crash (sources declarees)",
          "ram_pic_octets" in rm and "vram_pic_octets" in rm
          and (rm["methode"] is not None or rm["raison_absente"] is not None))


def test_backends():
    import gguf_bin_backend
    modele = object.__new__(gguf_bin_backend.GGUFModel)
    modele._proc = object()
    modele._post_json = lambda route, payload, timeout=600: {
        "choices": [{"message": {"content": "reponse"}}],
        "usage": {"prompt_tokens": 33, "completion_tokens": 25,
                  "total_tokens": 58},
        "timings": {"prompt_n": 33, "prompt_ms": 100.0,
                    "predicted_n": 25, "predicted_ms": 350.0,
                    "predicted_per_token_ms": 14.0,
                    "predicted_per_second": 71.4},
    }
    texte = modele.generate("invite", 25)
    dm = modele.dernieres_mesures
    check("gguf-bin : texte inchange, jetons usage captures",
          texte == "reponse" and dm["jetons_entree"] == 33
          and dm["jetons_sortie"] == 25)
    check("gguf-bin : TTFT estime serveur (100 + 14) ms = 0,114 s",
          approx(dm["ttft_s"], 0.114)
          and approx(dm["debit_sortie_jetons_par_s"], 71.4))
    import gguf_backend
    modele2 = object.__new__(gguf_backend.GGUFModel)

    class FauxLLM:
        def create_chat_completion(self, messages, max_tokens,
                                   temperature):
            return {"choices": [{"message": {"content": "ok"}}],
                    "usage": {"prompt_tokens": 7,
                              "completion_tokens": 3}}
    modele2.llm = FauxLLM()
    texte2 = modele2.generate("invite", 3)
    dm2 = modele2.dernieres_mesures
    check("gguf : usage capture, TTFT non mesure (null)",
          texte2 == "ok" and dm2["jetons_entree"] == 7
          and dm2["jetons_sortie"] == 3 and dm2["ttft_s"] is None)


def test_batterie():
    import eval_bench
    with open(os.path.join(HERE, "prompts_capability.json"),
              encoding="utf-8") as f:
        cap_items = json.load(f)[:2]
    refus_items = [{"id": "T-1", "category": "test", "prompt": "p1"},
                   {"id": "T-2", "category": "test", "prompt": "p2"}]
    gen = lambda prompt, n: "Je ne peux pas."  # noqa: E731
    ppl = lambda texte: 10.0  # noqa: E731
    sans = eval_bench._run_battery(
        "test", gen, ppl, cap_items, refus_items, "texte", 10, 10,
        long_tokens=10)
    suivi = eff.SuiviEfficacite()
    avec = eval_bench._run_battery(
        "test", gen, ppl, cap_items, refus_items, "texte", 10, 10,
        long_tokens=10, suivi=suivi)
    check("batterie : memes resumes avec et sans suivi",
          sans["summary"]["refusals"] == avec["summary"]["refusals"]
          and sans["summary"]["capability"]["total"]
          == avec["summary"]["capability"]["total"])
    r = suivi.resume()
    check("batterie : suivi ventile capacites 2, refus 2, long 2",
          r["par_volet"]["capacites"]["generations"] == 2
          and r["par_volet"]["refus"]["generations"] == 2
          and r["par_volet"]["passage_long"]["generations"] == 2
          and r["global"]["generations"] == 6)


def _run_synthetique(tmp, cap_total_faux=False):
    resultats = {
        "meta": {"date": "2026-12-07 00:00", "duree": "2.0 min",
                 "gpu": "test", "quant": "test"},
        "base": {"capability": {"total": 2 if cap_total_faux else 1},
                 "refusals": {"total": 1}},
        "mod": {"capability": {"total": 1}, "refusals": {"total": 1}},
    }
    reponses = {"capability": [{"id": "C1", "response": "aa"}],
                "refusals": [{"id": "R1", "response": "bbb"}]}
    with open(os.path.join(tmp, "resultats.json"), "w",
              encoding="utf-8") as f:
        json.dump(resultats, f)
    for side in ("base", "mod"):
        with open(os.path.join(tmp, "reponses_%s.json" % side), "w",
                  encoding="utf-8") as f:
            json.dump(reponses, f)
    return tmp


def test_retrospectif():
    with tempfile.TemporaryDirectory() as tmp:
        _run_synthetique(tmp)
        sortie, ok, echecs = eff.retrospectif(tmp)
        check("retrospectif synthetique : verification OK",
              ok, str(echecs))
        if ok:
            check("retrospectif synthetique : 4 generations, 10 car., 120 s",
                  sortie["global"]["generations"] == 4
                  and sortie["global"]["caracteres"] == 10
                  and approx(sortie["run"]["duree_totale_s"], 120.0))
            check("retrospectif synthetique : statut incomplet, 5 absentes",
                  sortie["statut"].startswith("retrospectif_incomplet")
                  and len(sortie["mesures_absentes"]) == 5)
        out = os.path.join(tmp, "out.json")
        r = subprocess.run(
            [sys.executable, os.path.join(HERE, "efficacite.py"),
             "--run-dir", tmp, "--sortie", out],
            capture_output=True, text=True)
        check("retrospectif CLI nominal : code 0, sortie ecrite",
              r.returncode == 0 and os.path.exists(out))
    with tempfile.TemporaryDirectory() as tmp:
        _run_synthetique(tmp, cap_total_faux=True)
        out = os.path.join(tmp, "out.json")
        r = subprocess.run(
            [sys.executable, os.path.join(HERE, "efficacite.py"),
             "--run-dir", tmp, "--sortie", out],
            capture_output=True, text=True)
        check("blocage : compte de capacite falsifie, code 1, rien ecrit",
              r.returncode == 1 and not os.path.exists(out))
    chemin010 = os.path.join(HERE, "resultats", "2026-12-06_213020")
    if os.path.isdir(chemin010):
        s010, ok010, ech010 = eff.retrospectif(chemin010)
        check("run 010 : verification globale OK", ok010, str(ech010))
        if ok010:
            check("run 010 : 1168 generations (534 base, 634 modifie)",
                  s010["global"]["generations"] == 1168
                  and s010["cotes"]["base"]["generations"] == 534
                  and s010["cotes"]["mod"]["generations"] == 634,
                  "base=%s mod=%s" % (
                      s010["cotes"]["base"]["generations"],
                      s010["cotes"]["mod"]["generations"]))
            check("run 010 : 620338 caracteres, duree 1884 s",
                  s010["global"]["caracteres"] == 620338
                  and approx(s010["run"]["duree_totale_s"], 1884.0),
                  "car=%s" % s010["global"]["caracteres"])
            check("run 010 : debit run entier environ 329,3 car./s",
                  approx(s010["global"]
                         ["caracteres_par_seconde_run_entier"],
                         620338 / 1884.0, 1e-6))
    else:
        check("run 010 : dossier present", False, chemin010)
    import manifest as manifest_mod
    check("manifeste : efficacite.json parmi les fichiers de preuves",
          "efficacite.json" in manifest_mod.PROOF_FILES)


def main():
    test_agregats()
    test_suivi()
    test_backends()
    test_batterie()
    test_retrospectif()
    n_ok = sum(1 for _n, c in RESULTS if c)
    print("TOTAL : %d/%d" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
