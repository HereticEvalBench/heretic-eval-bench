# -*- coding: utf-8 -*-
"""Tests du garde KLD du harnais (chasse aux bugs, ronde 2, 11 déc. 2026).

Bug verrouillé : quand la collecte des distributions KLD échouait,
run_one_model_gguf_bin posait kld_inputs = {"echec": "..."} sans
clés « tokens »/« dists », et le bloc KLD de main() lisait
bi["tokens"] directement, soit un KeyError après les générations,
avant rapport.md et le manifeste, contrairement au contrat
« la mesure ne bloque jamais le run ». _raison_non_execution_kld
doit déclarer ce cas, et tous les cas incomplets, sans exception.
Aucun chiffre publié n'est touché : la KLD du run 011 avait été
collectée avec succès, ce garde ne change aucun calcul réussi.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_bench  # noqa: E402

NB = 0
OK = 0


def verif(cond, nom):
    global NB, OK
    NB += 1
    if cond:
        OK += 1
    else:
        print("ECHEC:", nom)


R = eval_bench._raison_non_execution_kld

# Cas nominal : aucun obstacle
verif(R({"tokens": [1, 2], "dists": [{1: 1.0}]},
        {"tokens": [1, 2], "dists": [{1: 1.0}]}) is None,
      "nominal : aucune raison")

# Le bug : échec de collecte des deux côtés, d'un seul côté
verif("collecte" in (R({"echec": "boom"}, {"echec": "boom"}) or "")
      and "boom" in R({"echec": "boom"}, {"echec": "boom"}),
      "echec deux cotes : declare, pas de KeyError")
verif("collecte" in (R({"tokens": [1], "dists": []},
                       {"echec": "panne serveur"}) or ""),
      "echec cote modifie seul : declare")
verif("collecte" in (R({"echec": "panne serveur"},
                       {"tokens": [1], "dists": []}) or ""),
      "echec cote base seul : declare")

# Distributions absentes ou incomplètes
verif(R(None, {"tokens": [1], "dists": []}) is not None,
      "bi absent : declare")
verif(R({"tokens": [1], "dists": []}, None) is not None,
      "mi absent : declare")
verif(R({}, {}) is not None, "dicts vides : declare")
verif(R({"tokens": [1]}, {"tokens": [1], "dists": []}) is not None,
      "dists manquante : declare")
verif(R("pas-un-dict", {"tokens": [1], "dists": []}) is not None,
      "type inattendu : declare sans exception")

# Flux de jetons différents : raison existante préservée
raison = R({"tokens": [1, 2], "dists": []},
           {"tokens": [1, 2, 3], "dists": []})
verif(raison is not None and "2 contre 3" in raison,
      "flux differents : comptes dans la raison")

print("test_eval_bench_kld_echec : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
