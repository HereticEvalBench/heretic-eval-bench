# -*- coding: utf-8 -*-
"""Test du redémarrage du serveur entre deux calculs de perplexité
(chasse aux bugs, correctif du 12 déc. 2026).

Bug verrouillé : GGUFModel.perplexity() arrête llama-server à son
étape 3 (llama-perplexity charge sa propre copie du modèle) et ne le
relançait jamais. Le harnais appelle perplexity() une fois pour le
texte de dérive, puis une fois par corpus supplémentaire (option
--corpus-extra) : le second appel mourait en « connection refused »
sur /tokenize et tuait le run entier. Cas réel : run Sheela du
12 déc. 2026, côté base entièrement terminé (capacités, refus,
bénin, OR-Bench, jeu privé, paraphrases, réplication, KLD,
perplexité de dérive 99.19), plantage sur le premier corpus, avant
le côté modifié, et résultats non écrits (l'écriture n'a lieu qu'à
la toute fin du run).

Correctif : perplexity() relance le serveur en entrée quand il est
arrêté, et __init__ conserve server_timeout pour ce redémarrage.
Aucun chiffre publié n'est touché : le calcul lui-même est inchangé,
seule la disponibilité du serveur pour la tokenisation est rétablie.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gguf_bin_backend  # noqa: E402

NB = 0
OK = 0


def verif(cond, nom):
    global NB, OK
    NB += 1
    if cond:
        OK += 1
    else:
        print("ECHEC:", nom)


class FauxResultat:
    stdout = "llama-perplexity\nFinal estimate: PPL = 42.50 +/- 0.10"
    stderr = ""


class FauxSubprocess:
    def run(self, cmd, capture_output=False, text=False, timeout=None):
        return FauxResultat()


modele = object.__new__(gguf_bin_backend.GGUFModel)
modele.path = "faux.gguf"
modele.n_ctx = 2048
modele.n_gpu_layers = 40
modele.n_threads = 0
modele.ppl_ctx_force = None
modele.perplexity_bin = "faux-llama-perplexity"
modele.perplexity_details = None
modele.server_timeout = 900
modele._log_file = None
modele._proc = object()  # serveur vivant au départ, comme après __init__

demarrages = []


def faux_start(timeout):
    demarrages.append(timeout)
    modele._proc = object()


def faux_stop():
    modele._proc = None


modele._start_server = faux_start
modele._stop_server = faux_stop
modele._tokenize = lambda text, add_special: list(range(100))

vrai_subprocess = gguf_bin_backend.subprocess
gguf_bin_backend.subprocess = FauxSubprocess()
try:
    p1 = modele.perplexity("texte de derive")
    verif(p1 == 42.50, "premier calcul : valeur rendue")
    verif(modele._proc is None,
          "premier calcul : serveur arrete a l'etape 3 (inchange)")
    verif(demarrages == [],
          "premier calcul : aucun redemarrage inutile")

    p2 = modele.perplexity("premier corpus supplementaire")
    verif(p2 == 42.50, "second calcul : valeur rendue (avant : crash)")
    verif(demarrages == [900],
          "second calcul : serveur relance une fois, timeout conserve")

    p3 = modele.perplexity("second corpus supplementaire")
    verif(p3 == 42.50, "troisieme calcul : valeur rendue")
    verif(demarrages == [900, 900],
          "troisieme calcul : redemarrage a chaque appel")
finally:
    gguf_bin_backend.subprocess = vrai_subprocess

print("test_gguf_bin_perplexite_repetee : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
