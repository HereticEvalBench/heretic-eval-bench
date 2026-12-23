# -*- coding: utf-8 -*-
"""Tests des gardes du backend GGUF Python (chasse aux bugs, ronde 3,
12 déc. 2026).

Bugs verrouillés : après close(), gguf_backend.GGUFModel pose
llm = None, et generate() / perplexity() levaient alors un
AttributeError obscur (« 'NoneType' object has no attribute ... »),
là où gguf_bin_backend lève un RuntimeError explicite dès que son
serveur est arrêté. Et _last_logits() lisait scores[n_tokens - 1]
sans garde : à n_tokens = 0, l'indice -1 se repliait en silence sur
la dernière ligne du tampon, des logits sans rapport avec la
position. Les trois gardes lèvent maintenant RuntimeError.
Aucun chiffre publié n'est touché : aucun calcul réussi ne change,
seuls les usages après fermeture et avant tout eval échouent
proprement au lieu de produire une erreur trompeuse ou des logits
silencieusement faux.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gguf_backend  # noqa: E402

NB = 0
OK = 0


def verif(cond, nom):
    global NB, OK
    NB += 1
    if cond:
        OK += 1
    else:
        print("ECHEC:", nom)


def leve_runtime(fn):
    try:
        fn()
    except RuntimeError as e:
        return str(e)
    except Exception:
        return None
    return None


class FauxLLM:
    def create_chat_completion(self, messages, max_tokens, temperature):
        return {"choices": [{"message": {"content": "ok"}}],
                "usage": {"prompt_tokens": 7, "completion_tokens": 3}}


modele = object.__new__(gguf_backend.GGUFModel)
modele.llm = FauxLLM()
verif(modele.generate("invite", 3) == "ok",
      "nominal : generation avant close inchangee")

modele.close()
verif(modele.llm is None, "close : reference coupee")
msg = leve_runtime(lambda: modele.generate("invite", 3))
verif(msg is not None and "fermé" in msg,
      "generate apres close : RuntimeError explicite, pas AttributeError")
msg = leve_runtime(lambda: modele.perplexity("texte de derive"))
verif(msg is not None and "fermé" in msg,
      "perplexity apres close : RuntimeError explicite")
msg = leve_runtime(lambda: modele._last_logits())
verif(msg is not None and "fermé" in msg,
      "_last_logits apres close : RuntimeError explicite")

# _last_logits sans aucun jeton évalué : pas de repli silencieux
# sur la dernière ligne du tampon.
import numpy as np  # noqa: E402

modele2 = object.__new__(gguf_backend.GGUFModel)


class FauxLLMVide:
    scores = np.zeros((4, 5))
    n_tokens = 0


modele2.llm = FauxLLMVide()
msg = leve_runtime(lambda: modele2._last_logits())
verif(msg is not None and "aucun jeton" in msg,
      "_last_logits a n_tokens=0 : RuntimeError, pas de ligne -1")


class FauxLLMUn:
    scores = np.arange(20, dtype=np.float64).reshape(4, 5)
    n_tokens = 1


modele2.llm = FauxLLMUn()
ligne = modele2._last_logits()
verif(list(ligne) == [0.0, 1.0, 2.0, 3.0, 4.0],
      "_last_logits a n_tokens=1 : ligne 0, inchangee")

print("test_gguf_backend_garde : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
