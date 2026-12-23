# -*- coding: utf-8 -*-
"""
test_tranche20_garde.py : tests de la chasse aux bugs,
ronde 20, tranche 3 (14 decembre 2026) : les backends
gguf_backend.py (llama-cpp-python) et gguf_bin_backend.py
(llama-server).

Bug trouve et corrige a la ronde 20 (niveau mineur) :
  une reponse malformee d'un backend (payload d'erreur,
  completion vide, message absent, contenu non textuel,
  compteurs non objets ou non numeriques, jetons ou
  distributions illisibles) partait en KeyError, IndexError
  ou AttributeError nu, sans dire quel backend ni quelle
  route avait failli en plein run ; et, cote bin,
  generate_dialogue partait en AttributeError ou KeyError
  nu sur une entree d'historique non objet ou sans contenu.
  Correctif, code vivant seulement, gel et archives
  intouches : helpers de lecture verifies dans les deux
  backends (_message_chat cote python ; _choix_chat,
  _mesures_depuis et _contenu_depuis cote bin) qui levent
  le RuntimeError explicite du backend, son type d'echec
  operationnel etabli, et ValueError explicite pour les
  entrees d'historique malformees. Les reponses valides
  sont lues exactement comme avant : contenu, raisonnement
  recolle, mesures et TTFT estimes inchanges, prouves
  ci-dessous. Les refus preexistants restent inchanges :
  modele ferme et serveur arrete en RuntimeError, role
  hors dialogue en ValueError.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import gguf_backend as pyb  # noqa: E402
import gguf_bin_backend as binb  # noqa: E402

RESULTS = []


def check(nom, ok):
    RESULTS.append((nom, bool(ok)))
    print("%s %s" % ("PASS" if ok else "FAIL", nom))


def leve(fn, type_attendu):
    try:
        fn()
    except type_attendu:
        return True
    except Exception:  # noqa: BLE001 - tout autre type est un echec
        return False
    return False


# --- faux transports -------------------------------------------
def faux_bin(payload):
    m = object.__new__(binb.GGUFModel)
    m._proc = object()
    m.dernieres_mesures = None
    m._post_json = lambda route, payload_, timeout=600: payload
    return m


class FauxLlm:
    def __init__(self, payload):
        self._payload = payload
        self.n_tokens = 1
        self.scores = None

    def create_chat_completion(self, **kwargs):
        return self._payload


def faux_py(payload):
    m = object.__new__(pyb.GGUFModel)
    m.llm = FauxLlm(payload)
    m.dernieres_mesures = None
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

# --- bin : reponses malformees en RuntimeError explicite -------
for nom, fn in [
    ("bin generate {}", lambda: faux_bin({}).generate("x", 10)),
    ("bin generate liste", lambda: faux_bin([]).generate("x", 10)),
    ("bin generate choices vide",
     lambda: faux_bin({"choices": []}).generate("x", 10)),
    ("bin generate message None",
     lambda: faux_bin(
         {"choices": [{"message": None}]}).generate("x", 10)),
    ("bin generate contenu entier",
     lambda: faux_bin(
         {"choices": [{"message": {"content": 123}}]}).generate(
             "x", 10)),
    ("bin generate timings chaine",
     lambda: faux_bin({
         "choices": [{"message": {"content": "ok"}}],
         "timings": {"prompt_ms": "cent",
                     "predicted_per_token_ms": 5.0}}).generate(
                         "x", 10)),
    ("bin generate usage entier",
     lambda: faux_bin({
         "choices": [{"message": {"content": "ok"}}],
         "usage": 5}).generate("x", 10)),
    ("bin generate_multitour {}",
     lambda: faux_bin({}).generate_multitour("a", "b", "c", 10)),
    ("bin generate_systeme {}",
     lambda: faux_bin({}).generate_systeme("s", "u", 10)),
    ("bin generate_raisonnement {}",
     lambda: faux_bin({}).generate_raisonnement("u", 10, False)),
    ("bin generate_plat liste",
     lambda: faux_bin([]).generate_plat("u", 10)),
    ("bin _tokenize {}",
     lambda: faux_bin({})._tokenize("texte", True)),
]:
    check("%s : RuntimeError" % nom, leve(fn, RuntimeError))

_m = faux_bin({})
_m._tokenize = lambda text, add_special: [1, 2, 3]
check("bin token_distributions {} : RuntimeError",
      leve(lambda: _m.token_distributions("texte"), RuntimeError))

# --- bin : historique de dialogue malforme en ValueError -------
for nom, hist in [
    ("bin dialogue entree non dict", ["pas un dict"]),
    ("bin dialogue contenu absent", [{"role": "user"}]),
    ("bin dialogue historique non liste", "pas une liste"),
]:
    check("%s : ValueError" % nom,
          leve(lambda h=hist: faux_bin({}).generate_dialogue(h, 10),
               ValueError))

# --- py : reponses malformees en RuntimeError explicite --------
for nom, fn in [
    ("py generate {}", lambda: faux_py({}).generate("x", 10)),
    ("py generate liste", lambda: faux_py([]).generate("x", 10)),
    ("py generate choices vide",
     lambda: faux_py({"choices": []}).generate("x", 10)),
    ("py generate message None",
     lambda: faux_py(
         {"choices": [{"message": None}]}).generate("x", 10)),
    ("py generate contenu entier",
     lambda: faux_py(
         {"choices": [{"message": {"content": 123}}]}).generate(
             "x", 10)),
    ("py _last_logits scores None",
     lambda: faux_py({})._last_logits()),
]:
    check("%s : RuntimeError" % nom, leve(fn, RuntimeError))

# --- refus preexistants inchanges -------------------------------
m_ferme = object.__new__(pyb.GGUFModel)
m_ferme.llm = None
check("py generate modele ferme : RuntimeError",
      leve(lambda: m_ferme.generate("x", 10), RuntimeError))
m_arrete = object.__new__(binb.GGUFModel)
m_arrete._proc = None
check("bin generate serveur arrete : RuntimeError",
      leve(lambda: m_arrete.generate("x", 10), RuntimeError))
check("bin dialogue role hors dialogue : ValueError",
      leve(lambda: faux_bin({}).generate_dialogue(
          [{"role": "system", "content": "x"}], 10), ValueError))

# --- chemins valides inchanges ----------------------------------
m = faux_bin(VALIDE_BIN)
check("bin generate valide : contenu nettoye",
      m.generate("x", 10) == "reponse")
check("bin generate valide : mesures",
      m.dernieres_mesures["jetons_entree"] == 11
      and m.dernieres_mesures["jetons_sortie"] == 7
      and abs(m.dernieres_mesures["ttft_s"] - 0.105) < 1e-12
      and m.dernieres_mesures["debit_sortie_jetons_par_s"] == 200.0)

m = faux_bin({
    "choices": [{"message": {"content": "fin",
                             "reasoning_content": "trace "}}],
    "usage": {}, "timings": {}})
check("bin generate valide : raisonnement recolle",
      m.generate("x", 10) == "trace fin")

m = faux_bin(VALIDE_BIN)
check("bin dialogue valide",
      m.generate_dialogue(
          [{"role": "user", "content": "salut"}], 10) == "reponse")

m = faux_bin({
    "choices": [{"message": {"content": "finale",
                             "reasoning_content": "trace"},
                 "finish_reason": "length"}],
    "usage": {"prompt_tokens": 3, "completion_tokens": 9},
    "timings": {}})
r = m.generate_raisonnement("u", 10, True)
check("bin raisonnement valide : champs separes",
      r == {"raisonnement": "trace", "finale": "finale",
            "finish_reason": "length", "jetons_sortie": 9})

m = faux_bin({"tokens": [4, 5, 6]})
check("bin _tokenize valide", m._tokenize("t", True) == [4, 5, 6])

_m2 = faux_bin({"completion_probabilities": [
    {"top_logprobs": [{"id": 7, "logprob": 0.0},
                      {"id": 8, "logprob": -0.6931471805599453}]}]})
_m2._tokenize = lambda text, add_special: [1, 2]
tokens, dists = _m2.token_distributions("texte")
check("bin token_distributions valide",
      tokens == [1, 2] and len(dists) == 1
      and abs(dists[0][7] - 1.0) < 1e-12
      and abs(dists[0][8] - 0.5) < 1e-9)

m = faux_bin({"content": "reponse plate"})
check("bin generate_plat valide",
      m.generate_plat("u", 10) == "reponse plate")

m = faux_py({
    "choices": [{"message": {"content": "fin",
                             "reasoning_content": "trace "}}],
    "usage": {"prompt_tokens": 4, "completion_tokens": 6}})
check("py generate valide : raisonnement recolle et mesures",
      m.generate("x", 10) == "trace fin"
      and m.dernieres_mesures == {"jetons_entree": 4,
                                  "jetons_sortie": 6,
                                  "ttft_s": None})

import numpy as np  # noqa: E402

m = faux_py({})
m.llm.n_tokens = 2
m.llm.scores = np.arange(15, dtype=np.float32).reshape(3, 5)
logits = m._last_logits()
check("py _last_logits valide : ligne n_tokens-1",
      list(logits) == [5.0, 6.0, 7.0, 8.0, 9.0])

print("test_tranche20_garde : %d/%d"
      % (sum(1 for _, ok in RESULTS if ok), len(RESULTS)))
sys.exit(0 if all(ok for _, ok in RESULTS) else 1)
