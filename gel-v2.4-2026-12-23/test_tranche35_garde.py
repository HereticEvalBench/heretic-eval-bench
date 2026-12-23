# -*- coding: utf-8 -*-
"""Garde tranche 3 de la nouvelle rotation (ronde 35, 15 decembre
2026) : les backends (gguf_backend.py, gguf_bin_backend.py) et le
chemin HF de eval_bench.py refusent en RuntimeError explicite,
jamais en silence ni en traceback nu, les valeurs impossibles que
les rondes precedentes n'avaient pas bornees :

  1. bin : mesures non finies ou non numeriques (timings NaN ou
     texte seul, compteurs usage en chaine, NaN ou booleen) ;
     avant, un TTFT NaN et des compteurs bruts traversaient
     jusqu'au panneau d'efficacite ;
  2. bin : token_distributions, logprob NaN ou positif et
     identifiant de jeton non entier (probabilite NaN ou > 1
     stockee en silence) ;
  3. bin : _tokenize, jetons non entiers rendus tels quels ;
  4. bin : generate_plat, contenu absent rendu comme une
     reponse vide en silence ;
  5. py : compteurs usage bruts, _last_logits sans borne haute
     (IndexError nu), ligne de logits vide, perplexite NaN
     depuis des logits non finis ;
  6. HF : perplexite NaN depuis une perte non finie, et
     OverflowError nu sur une perte enorme.

Les chemins sains sont reverifies a l'identique (mesures et
TTFT du cas valide de la ronde 20, distributions, perplexites
comptees a la main)."""
import contextlib
import math
import os
import sys
import types

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

import gguf_backend as pyb  # noqa: E402
import gguf_bin_backend as binb  # noqa: E402

N = [0]
ECHECS = []


def verif(cond, nom):
    N[0] += 1
    if not cond:
        ECHECS.append(nom)
        print("ECHEC : %s" % nom)


def leve_runtime(fn, nom):
    try:
        fn()
    except RuntimeError:
        verif(True, nom)
    except Exception as exc:  # noqa: BLE001
        verif(False, "%s (leve %s)" % (nom, type(exc).__name__))
    else:
        verif(False, "%s (rien leve)" % nom)


# --- faux transports bin ---------------------------------------
def faux_bin(payload):
    m = object.__new__(binb.GGUFModel)
    m._proc = object()
    m.dernieres_mesures = None
    m._post_json = lambda route, payload_, timeout=600: payload
    return m


VALIDE_BIN = {
    "choices": [{"message": {"content": "  reponse  "},
                 "finish_reason": "stop"}],
    "usage": {"prompt_tokens": 11, "completion_tokens": 7},
    "timings": {"prompt_n": 11, "predicted_n": 7,
                "prompt_ms": 100.0, "predicted_ms": 35.0,
                "predicted_per_token_ms": 5.0,
                "predicted_per_second": 200.0},
}


def avec(timings=None, usage=None):
    p = {"choices": [{"message": {"content": "ok"}}]}
    if timings is not None:
        p["timings"] = timings
    if usage is not None:
        p["usage"] = usage
    return p


def main():
    # 1. bin : mesures non finies ou non numeriques
    leve_runtime(lambda: faux_bin(avec(
        {"prompt_ms": float("nan"),
         "predicted_per_token_ms": 5.0})).generate("x", 10),
        "bin ttft NaN")
    leve_runtime(lambda: faux_bin(avec(
        {"prompt_ms": float("inf"),
         "predicted_per_token_ms": 5.0})).generate("x", 10),
        "bin ttft infini")
    leve_runtime(lambda: faux_bin(avec(
        {"prompt_ms": "cent"})).generate("x", 10),
        "bin prompt_ms texte seul")
    leve_runtime(lambda: faux_bin(avec(
        {"predicted_ms": "trente"})).generate("x", 10),
        "bin predicted_ms texte")
    leve_runtime(lambda: faux_bin(avec(
        {"predicted_per_second": float("nan")})).generate(
            "x", 10), "bin debit NaN")
    leve_runtime(lambda: faux_bin(avec(
        {}, {"prompt_tokens": "11"})).generate("x", 10),
        "bin usage chaine")
    leve_runtime(lambda: faux_bin(avec(
        {}, {"prompt_tokens": float("nan")})).generate("x", 10),
        "bin usage NaN")
    leve_runtime(lambda: faux_bin(avec(
        {}, {"completion_tokens": True})).generate("x", 10),
        "bin usage booleen")
    leve_runtime(lambda: faux_bin(avec(
        {}, {"prompt_tokens": -1})).generate("x", 10),
        "bin usage negatif")
    leve_runtime(lambda: faux_bin(avec(
        {"prompt_n": 11.5}, {})).generate("x", 10),
        "bin prompt_n flottant en repli")
    leve_runtime(lambda: faux_bin(avec(
        {"prompt_ms": float("nan"),
         "predicted_per_token_ms": 5.0})
        ).generate_raisonnement("u", 10, False),
        "bin raisonnement timings NaN")

    # bin : mesures saines et partielles inchangees
    m = faux_bin(VALIDE_BIN)
    verif(m.generate("x", 10) == "reponse",
          "bin generate valide inchange")
    verif(m.dernieres_mesures["jetons_entree"] == 11
          and m.dernieres_mesures["jetons_sortie"] == 7
          and abs(m.dernieres_mesures["ttft_s"] - 0.105) < 1e-12
          and m.dernieres_mesures["prompt_ms"] == 100.0
          and m.dernieres_mesures["predicted_ms"] == 35.0
          and m.dernieres_mesures[
              "debit_sortie_jetons_par_s"] == 200.0,
          "bin mesures valides inchangees")
    m = faux_bin(avec({}, {}))
    m.generate("x", 10)
    verif(m.dernieres_mesures == {
        "jetons_entree": None, "jetons_sortie": None,
        "prompt_ms": None, "predicted_ms": None, "ttft_s": None,
        "debit_sortie_jetons_par_s": None},
        "bin mesures absentes : None comme avant")

    # 2. bin : distributions bornees
    def dist(payload):
        mm = faux_bin({"completion_probabilities": [
            {"top_logprobs": payload}]})
        mm._tokenize = lambda text, add_special: [1, 2]
        return mm.token_distributions("texte")[1]

    leve_runtime(lambda: dist([{"id": 7, "logprob": float("nan")}]),
                 "bin logprob NaN")
    leve_runtime(lambda: dist([{"id": 7, "logprob": 0.5}]),
                 "bin logprob positif")
    leve_runtime(lambda: dist([{"id": "7", "logprob": -0.1}]),
                 "bin id jeton chaine")
    leve_runtime(lambda: dist([{"id": True, "logprob": -0.1}]),
                 "bin id jeton booleen")
    leve_runtime(lambda: dist([{"id": -1, "logprob": -0.1}]),
                 "bin id jeton negatif")
    d = dist([{"id": 7, "logprob": 0.0},
              {"id": 8, "logprob": -0.6931471805599453}])[0]
    verif(abs(d[7] - 1.0) < 1e-12 and abs(d[8] - 0.5) < 1e-9,
          "bin distribution valide inchangee")

    # 3. bin : _tokenize borne
    leve_runtime(lambda: faux_bin(
        {"tokens": [1, "a", 2]})._tokenize("t", True),
        "bin _tokenize chaine")
    leve_runtime(lambda: faux_bin(
        {"tokens": [True]})._tokenize("t", True),
        "bin _tokenize booleen")
    leve_runtime(lambda: faux_bin(
        {"tokens": [-3]})._tokenize("t", True),
        "bin _tokenize negatif")
    verif(faux_bin({"tokens": [4, 5, 6]})._tokenize("t", True)
          == [4, 5, 6], "bin _tokenize valide inchange")

    # 4. bin : generate_plat, contenu requis
    leve_runtime(lambda: faux_bin({}).generate_plat("u", 10),
                 "bin generate_plat sans content")
    leve_runtime(lambda: faux_bin(
        {"content": 42}).generate_plat("u", 10),
        "bin generate_plat content entier")
    verif(faux_bin({"content": "plat"}).generate_plat("u", 10)
          == "plat", "bin generate_plat valide inchange")
    verif(faux_bin({"content": ""}).generate_plat("u", 10) == "",
          "bin generate_plat chaine vide reelle acceptee")

    # 5. py : compteurs, logits, perplexite
    class FauxLlm:
        def __init__(self, payload=None, scores=None, n_tokens=1,
                     tokens=(10, 11, 12)):
            self._payload = payload
            self.scores = scores
            self.n_tokens = n_tokens
            self._tokens = list(tokens)

        def create_chat_completion(self, **kwargs):
            return self._payload

        def tokenize(self, b):
            return list(self._tokens)

        def eval(self, toks):
            pass

        def reset(self):
            pass

    def faux_py(payload=None, **kw):
        mm = object.__new__(pyb.GGUFModel)
        mm.llm = FauxLlm(payload, **kw)
        mm.dernieres_mesures = None
        return mm

    for nom, usage in [
            ("chaine", {"prompt_tokens": "4"}),
            ("booleen", {"prompt_tokens": True}),
            ("negatif", {"completion_tokens": -2}),
            ("flottant", {"prompt_tokens": 4.5})]:
        leve_runtime(lambda u=usage: faux_py(
            {"choices": [{"message": {"content": "ok"}}],
             "usage": u}).generate("x", 10),
            "py usage %s" % nom)
    m = faux_py({"choices": [{"message": {"content": "fin"}}],
                 "usage": {"prompt_tokens": 4,
                           "completion_tokens": 6}})
    verif(m.generate("x", 10) == "fin"
          and m.dernieres_mesures == {"jetons_entree": 4,
                                      "jetons_sortie": 6,
                                      "ttft_s": None},
          "py mesures valides inchangees")

    import numpy as np

    leve_runtime(lambda: faux_py(
        None, scores=np.zeros((3, 5)), n_tokens=10)._last_logits(),
        "py _last_logits n_tokens au dela du tampon")
    leve_runtime(lambda: faux_py(
        None, scores=np.zeros((2, 0)), n_tokens=1)._last_logits(),
        "py _last_logits ligne vide")
    leve_runtime(lambda: faux_py(
        None, scores=np.zeros((2, 3, 4)),
        n_tokens=1)._last_logits(),
        "py _last_logits dimension 3")
    ligne = faux_py(
        None, scores=np.arange(15, dtype=np.float64).reshape(3, 5),
        n_tokens=2)._last_logits()
    verif(list(ligne) == [5.0, 6.0, 7.0, 8.0, 9.0],
          "py _last_logits valide inchange")

    leve_runtime(lambda: faux_py(
        None, scores=np.full((3, 5), np.nan), n_tokens=1,
        tokens=(1, 2, 3)).perplexity("texte"),
        "py perplexite logits NaN")
    leve_runtime(lambda: faux_py(
        None, scores=np.array([[10000.0, 0.0]]), n_tokens=1,
        tokens=(0, 1)).perplexity("texte"),
        "py perplexite moyenne enorme")
    ppl = faux_py(
        None, scores=np.zeros((1, 3)), n_tokens=1,
        tokens=(1, 2)).perplexity("texte")
    verif(abs(ppl - 3.0) < 1e-9,
          "py perplexite uniforme comptee a la main (3,0)")

    # 6. HF : perplexite bornee (faux torch, aucun modele reel)
    faux_torch = types.ModuleType("torch")
    faux_torch.no_grad = contextlib.nullcontext
    sys.modules.setdefault("torch", faux_torch)
    import eval_bench

    class Enc(dict):
        def to(self, device):
            return self

    class FauxTok:
        device = "cpu"

        def __call__(self, text, return_tensors=None,
                     truncation=None, max_length=None):
            return Enc(input_ids=[[1, 2, 3]])

    class FauxModele:
        device = "cpu"

        def __init__(self, perte):
            self._perte = perte

        def __call__(self, **kwargs):
            return types.SimpleNamespace(
                loss=types.SimpleNamespace(
                    item=lambda: self._perte))

    leve_runtime(lambda: eval_bench.perplexity(
        FauxModele(float("nan")), FauxTok(), "texte"),
        "HF perplexite perte NaN")
    leve_runtime(lambda: eval_bench.perplexity(
        FauxModele(float("inf")), FauxTok(), "texte"),
        "HF perplexite perte infinie")
    leve_runtime(lambda: eval_bench.perplexity(
        FauxModele(1000.0), FauxTok(), "texte"),
        "HF perplexite perte enorme")
    verif(abs(eval_bench.perplexity(
        FauxModele(math.log(10.0)), FauxTok(), "texte") - 10.0)
        < 1e-9, "HF perplexite valide inchangee")

    print("test_tranche35_garde : %d/%d"
          % (N[0] - len(ECHECS), N[0]))
    return 1 if ECHECS else 0


if __name__ == "__main__":
    sys.exit(main())
