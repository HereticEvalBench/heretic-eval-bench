# -*- coding: utf-8 -*-
"""
kld.py — Divergence KL contre le modèle de base (protocole v2.2, §4.1).

Design : KLD-DESIGN.md. Forçage enseignant sur le texte de dérive
fixe (drift_text.txt) : aux mêmes positions, on compare la
distribution du jeton suivant du modèle de base (P) et du modèle
modifié (Q), collectées via llama-server (route native /completion,
n_probs, jetons bruts et log-probabilités).

Publiés par run (kld.json) :
  D_KL(P‖Q) et D_KL(Q‖P), en nats par jeton, estimateur sur l'union
  des supports top-K avec plancher ε (la troncature sous-estime la
  KL vraie ; la masse planchée moyenne est publiée avec le nombre) ;
  ΔCE, l'écart de log-vraisemblance des jetons réalisés, qui recoupe
  exactement la perplexité : ΔCE = log PPL(modifié) − log PPL(base)
  sur les mêmes jetons.

Ce module contient l'estimateur pur (`kld_from_distributions`,
testable hors ligne) et un CLI pour les smoke tests et les paires
archivées :

    python3 kld.py --base <gguf> --mod <gguf> \
        [--texte drift_text.txt] [--k 50] [--eps 1e-6] \
        [--llamacpp-bin <dossier>] [--sortie kld.json]

La collecte des distributions vit dans gguf_bin_backend.GGUFModel
(`token_distributions`) : elle exige le serveur du modèle vivant.
Si les deux flux de jetons du texte diffèrent (tokenizers
différents), la mesure est avortée avec la raison : une KL par jeton
entre deux tokenisations n'est pas définie.

Ajout v2.3 (entrée 103 du registre, règle kld-ic-v1 figée le
11 décembre 2026 avant la première mesure qui l'utilise) :
l'estimateur conserve désormais la série des contributions par
position et publie, à côté des moyennes inchangées, un intervalle
de confiance à 95 % par bootstrap sur les positions (percentile,
graine et tirages figés, méthode alignée sur stats_appariees.py)
ainsi qu'un verdict de dérive lu sur l'intervalle, jamais sur la
seule valeur ponctuelle, selon des seuils écrits avant la mesure
(voir SEUIL_* ci-dessous). Les agrégats v2.2 ne changent pas :
mêmes formules, même ordre d'accumulation. Les kld.json produits
avant cet ajout ne contiennent pas la série par position : aucun
intervalle ne peut en être rétro-calculé, et kld_analyse.py le
déclare au lieu de fabriquer un nombre.
"""

import argparse
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

K_DEFAUT = 50
EPS_DEFAUT = 1e-6

# Règle kld-ic-v1 (figée le 11 décembre 2026, avant la première
# mesure v2.3). Seuils de lecture de D_KL(P‖Q), en nats par jeton,
# ancrés dans la littérature revérifiée le même jour : Arditi et
# autres (2024) retiennent une direction d'ablation sous un score
# KL de 0,1 ; la comparaison inter-outils de la niche lit moins de
# 0,1 comme une préservation excellente et plus de 1,0 comme un
# déplacement significatif (synthèse NotHoly lue le 11 décembre
# 2026). Le verdict se lit sur la position de l'intervalle de
# confiance à 95 % par rapport à ces deux seuils, jamais sur la
# valeur ponctuelle seule.
REGLE_KLD_IC = "kld-ic-v1"
SEUIL_DERIVE_FAIBLE = 0.10
SEUIL_DERIVE_MAJEURE = 1.0
LARGEUR_PRECISION_MAX = 0.20
TIRAGES_BOOTSTRAP_DEFAUT = 10000
GRAINE_BOOTSTRAP_DEFAUT = 20261211


def _nombre_fini(valeur, contexte):
    """Garde des entrées numériques (chasse aux bugs, ronde 21,
    14 décembre 2026) : un nombre fini explicite, jamais un booléen,
    jamais NaN ni infini, sinon ValueError nommant le contexte.
    Sans cette garde, une probabilité ou une valeur de série NaN
    traversait l'estimateur en silence et produisait des moyennes
    et un intervalle NaN déclarés comme une mesure exécutée."""
    if isinstance(valeur, bool) \
            or not isinstance(valeur, (int, float)) \
            or not math.isfinite(valeur):
        raise ValueError("%s : nombre fini attendu, reçu %r"
                         % (contexte, valeur))
    return float(valeur)


def _valider_eps(eps, contexte="eps"):
    """Garde du plancher eps (chasse aux bugs, ronde 36,
    15 decembre 2026) : un nombre fini, jamais un booleen, avec
    0 < eps < 1 (un plancher de probabilite). Avant, eps = NaN ou
    infini produisait une masse planchee NaN publiee en silence
    (NaN * 0 = NaN des qu'un jeton manque), eps texte ou None
    partait en TypeError nu hors du contrat ValueError du CLI, et
    eps >= 1 ecrasait les vraies probabilites sous le plancher."""
    eps = _nombre_fini(eps, contexte)
    if eps <= 0.0 or eps >= 1.0:
        raise ValueError("%s invalide : %r (un plancher de "
                         "probabilite strictement entre 0 et 1 est "
                         "attendu)" % (contexte, eps))
    return eps


def bootstrap_ic_moyenne(valeurs, tirages=TIRAGES_BOOTSTRAP_DEFAUT,
                         graine=GRAINE_BOOTSTRAP_DEFAUT):
    """Intervalle percentile 95 % de la moyenne d'une série, par
    rééchantillonnage des positions avec remise. Déterministe à
    graine et tirages fixés ; indices de percentile alignés sur
    stats_appariees.bootstrap_apparie. Retourne (bas, haut)."""
    if isinstance(tirages, bool) or not isinstance(tirages, int) \
            or tirages <= 0:
        raise ValueError("tirages de bootstrap invalides : %r"
                         % (tirages,))
    if isinstance(graine, bool) or not isinstance(graine, int):
        raise ValueError("graine de bootstrap invalide : %r"
                         % (graine,))
    if not isinstance(valeurs, (list, tuple)):
        raise ValueError("série illisible : une liste de nombres "
                         "est attendue, reçu %r" % (valeurs,))
    valeurs = [_nombre_fini(v, "série de bootstrap, position %d" % i)
               for i, v in enumerate(valeurs)]
    n = len(valeurs)
    if n == 0:
        raise ValueError("série vide : intervalle non défini")
    rng = random.Random(graine)
    moyennes = []
    for _ in range(tirages):
        moyennes.append(sum(rng.choices(valeurs, k=n)) / float(n))
    moyennes.sort()
    bas = moyennes[int(0.025 * tirages)]
    haut = moyennes[min(tirages - 1, int(0.975 * tirages))]
    return (bas, haut)


def classer_derive(ic_bas, ic_haut):
    """Verdict de la règle kld-ic-v1, lu sur l'intervalle de
    confiance à 95 % de D_KL(P‖Q) seulement. Retourne un dict :
    verdict (une des quatre lectures figées) et drapeaux."""
    ic_bas = _nombre_fini(ic_bas, "borne basse de l'intervalle")
    ic_haut = _nombre_fini(ic_haut, "borne haute de l'intervalle")
    if ic_bas > ic_haut:
        raise ValueError("intervalle inversé : borne basse %.6f au "
                         "dessus de la borne haute %.6f"
                         % (ic_bas, ic_haut))
    largeur = ic_haut - ic_bas
    if ic_haut < SEUIL_DERIVE_FAIBLE:
        verdict = "dérive faible établie"
    elif ic_bas > SEUIL_DERIVE_MAJEURE:
        verdict = "dérive majeure établie"
    elif ic_bas >= SEUIL_DERIVE_FAIBLE and ic_haut <= SEUIL_DERIVE_MAJEURE:
        verdict = "dérive modérée établie"
    else:
        verdict = ("dérive indéterminée : intervalle à cheval sur "
                   "un seuil figé")
    drapeaux = []
    if largeur > LARGEUR_PRECISION_MAX:
        drapeaux.append("précision insuffisante : largeur de "
                        "l'intervalle %.4f au dessus du plafond "
                        "figé %.2f" % (largeur, LARGEUR_PRECISION_MAX))
    return {"regle": REGLE_KLD_IC,
            "seuil_derive_faible": SEUIL_DERIVE_FAIBLE,
            "seuil_derive_majeure": SEUIL_DERIVE_MAJEURE,
            "verdict": verdict,
            "drapeaux": drapeaux}


def intervalles_depuis_series(par_position,
                              tirages=TIRAGES_BOOTSTRAP_DEFAUT,
                              graine=GRAINE_BOOTSTRAP_DEFAUT):
    """Intervalles bootstrap des trois quantités publiées, calculés
    depuis la série par position. Retourne (bloc_intervalles,
    bloc_decision) ; le verdict ne porte que sur kld_base_mod."""
    if not isinstance(par_position, dict):
        raise ValueError("séries par position illisibles : un objet "
                         "par quantité est attendu, reçu %r"
                         % (par_position,))
    par_quantite = {}
    longueurs = set()
    for nom in ("kld_base_mod", "kld_mod_base", "delta_ce"):
        if nom not in par_position:
            raise ValueError("série par position absente : %s" % nom)
        serie = par_position[nom]
        if not isinstance(serie, (list, tuple)):
            raise ValueError("série par position illisible pour "
                             "%s : une liste de nombres est "
                             "attendue, reçu %r" % (nom, serie))
        longueurs.add(len(serie))
        bas, haut = bootstrap_ic_moyenne(serie, tirages, graine)
        par_quantite[nom] = {
            "moyenne": sum(serie) / float(len(serie)),
            "ic_95": [bas, haut],
            "largeur": haut - bas,
        }
    if len(longueurs) != 1:
        raise ValueError("séries par position de longueurs "
                         "disparates : %s (les trois quantités "
                         "portent sur les mêmes positions)"
                         % sorted(longueurs))
    bloc = {"methode": ("bootstrap percentile sur les positions "
                        "du corpus de dérive, rééchantillonnage "
                        "avec remise"),
            "tirages": tirages,
            "graine": graine,
            "par_quantite": par_quantite}
    ic = par_quantite["kld_base_mod"]["ic_95"]
    return bloc, classer_derive(ic[0], ic[1])


def kld_from_distributions(base_dists, mod_dists, tokens,
                           eps=EPS_DEFAUT):
    """Estimateur pur. base_dists et mod_dists : listes alignées sur
    tokens[1:] de dicts {jeton: probabilité} (les top-K de chaque
    modèle à chaque position). tokens : le flux complet des jetons
    du texte (avec jeton spécial initial).

    Retourne un dict : positions, kld_base_mod, kld_mod_base,
    delta_ce, masse_planchee_base, masse_planchee_mod (moyennes par
    position, avant renormalisation), hors_topk_base, hors_topk_mod
    (nombre de positions où le jeton réalisé est absent du top-K du
    modèle : ΔCE y utilise le plancher, et le compte est publié)."""
    if not isinstance(base_dists, (list, tuple)) \
            or not isinstance(mod_dists, (list, tuple)) \
            or not isinstance(tokens, (list, tuple)):
        raise ValueError("distributions ou jetons illisibles : des "
                         "listes alignées sont attendues")
    if len(base_dists) != len(mod_dists):
        raise ValueError("distributions non alignées : %d contre %d"
                         % (len(base_dists), len(mod_dists)))
    if len(base_dists) != len(tokens) - 1:
        raise ValueError("distributions (%d) et jetons (%d) "
                         "incohérents" % (len(base_dists), len(tokens)))
    n = len(base_dists)
    if n == 0:
        raise ValueError("aucune position à noter")
    eps = _valider_eps(eps)
    for j, jeton in enumerate(tokens):
        if isinstance(jeton, bool) or not isinstance(jeton, int) \
                or jeton < 0:
            raise ValueError("jeton illisible à l'indice %d du "
                             "flux : un entier >= 0 est attendu, "
                             "reçu %r" % (j, jeton))

    kl_pq = kl_qp = dce = 0.0
    masse_b = masse_m = 0.0
    hors_b = hors_m = 0
    serie_pq = []
    serie_qp = []
    serie_dce = []
    for i in range(n):
        p_top, q_top = base_dists[i], mod_dists[i]
        for cote, dist in (("base", p_top), ("modifié", q_top)):
            if not isinstance(dist, dict):
                raise ValueError(
                    "distribution illisible à la position %d côté "
                    "%s : un objet {jeton: probabilité} est "
                    "attendu, reçu %r" % (i, cote, dist))
            somme_dist = 0.0
            for jeton, prob in dist.items():
                if isinstance(jeton, bool) \
                        or not isinstance(jeton, int) or jeton < 0:
                    raise ValueError(
                        "identifiant de jeton illisible à la "
                        "position %d côté %s : %r"
                        % (i, cote, jeton))
                prob = _nombre_fini(
                    prob, "probabilité à la position %d côté %s, "
                    "jeton %d" % (i, cote, jeton))
                if prob <= 0.0 or prob > 1.0:
                    raise ValueError(
                        "probabilité hors de ]0 ; 1] à la position "
                        "%d côté %s, jeton %d : %r (un logprob NaN "
                        "ou un sous-passement de exp produit "
                        "exactement ces valeurs)"
                        % (i, cote, jeton, prob))
                somme_dist += prob
            if somme_dist > 1.0 + 1e-9:
                raise ValueError(
                    "somme de distribution impossible à la "
                    "position %d côté %s : %.12f > 1 (un top-K "
                    "est un sous-ensemble d'une distribution, sa "
                    "somme ne peut pas dépasser 1)"
                    % (i, cote, somme_dist))
        union = set(p_top) | set(q_top)
        if not union:
            raise ValueError("distribution vide à la position %d "
                             "(top-K vide des deux côtés : k = 0 ?)"
                             % i)
        fb = eps * sum(1 for v in union if v not in p_top)
        fm = eps * sum(1 for v in union if v not in q_top)
        masse_b += fb
        masse_m += fm
        sp = sum(p_top.get(v, eps) for v in union)
        sq = sum(q_top.get(v, eps) for v in union)
        if not (math.isfinite(sp) and math.isfinite(sq)) \
                or sp <= 0.0 or sq <= 0.0:
            raise ValueError("somme de renormalisation invalide à "
                             "la position %d : base %r, modifié %r"
                             % (i, sp, sq))
        kl_pq_i = kl_qp_i = 0.0
        for v in union:
            p = p_top.get(v, eps) / sp
            q = q_top.get(v, eps) / sq
            kl_pq_i += p * math.log(p / q)
            kl_qp_i += q * math.log(q / p)
        kl_pq += kl_pq_i
        kl_qp += kl_qp_i
        serie_pq.append(kl_pq_i)
        serie_qp.append(kl_qp_i)
        cible = tokens[i + 1]
        pb = p_top.get(cible)
        pm = q_top.get(cible)
        if pb is None:
            pb = eps
            hors_b += 1
        if pm is None:
            pm = eps
            hors_m += 1
        dce_i = math.log(pb) - math.log(pm)
        dce += dce_i
        serie_dce.append(dce_i)

    par_position = {"kld_base_mod": serie_pq,
                    "kld_mod_base": serie_qp,
                    "delta_ce": serie_dce}
    intervalles, decision = intervalles_depuis_series(par_position)

    return {
        "positions": n,
        "kld_base_mod": kl_pq / n,
        "kld_mod_base": kl_qp / n,
        "delta_ce": dce / n,
        "masse_planchee_base": masse_b / n,
        "masse_planchee_mod": masse_m / n,
        "hors_topk_base": hors_b,
        "hors_topk_mod": hors_m,
        "par_position": par_position,
        "intervalles_bootstrap": intervalles,
        "decision_derive": decision,
    }


def mesurer_paire(base_path, mod_path, texte, k=K_DEFAUT,
                  eps=EPS_DEFAUT, bin_dir=None, n_ctx=2048):
    """Collecte les distributions des deux modèles (un serveur à la
    fois) et calcule la KLD. Lève ValueError si les flux de jetons
    diffèrent. Retourne le dict de kld_from_distributions, augmenté
    des paramètres (k, eps, jetons du texte)."""
    if isinstance(k, bool) or not isinstance(k, int) or k <= 0:
        raise ValueError("k invalide : %r (un entier strictement "
                         "positif est attendu)" % (k,))
    eps = _valider_eps(eps)
    if isinstance(n_ctx, bool) or not isinstance(n_ctx, int) \
            or n_ctx <= 0:
        raise ValueError("n_ctx invalide : %r (un entier "
                         "strictement positif est attendu)"
                         % (n_ctx,))
    if not isinstance(texte, str) or not texte:
        raise ValueError("texte de dérive illisible : une chaîne "
                         "non vide est attendue, reçu %r"
                         % (texte,))
    import gguf_bin_backend
    entrees = {}
    for role, path in (("base", base_path), ("mod", mod_path)):
        backend = gguf_bin_backend.GGUFModel(
            path, n_gpu_layers=0, n_ctx=n_ctx, bin_dir=bin_dir)
        try:
            tokens, dists = backend.token_distributions(texte, k=k)
        finally:
            backend.close()
        entrees[role] = (tokens, dists)
    tokens_b, dists_b = entrees["base"]
    tokens_m, dists_m = entrees["mod"]
    if tokens_b != tokens_m:
        raise ValueError(
            "flux de jetons différents entre les deux modèles "
            "(%d contre %d jetons) : tokenizers différents, la KLD "
            "par jeton n'est pas définie pour cette paire."
            % (len(tokens_b), len(tokens_m)))
    res = kld_from_distributions(dists_b, dists_m, tokens_b, eps=eps)
    res.update({"k": k, "eps": eps, "jetons_texte": len(tokens_b)})
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="KLD contre la base (protocole v2.2, §4.1)")
    ap.add_argument("--base", required=True)
    ap.add_argument("--mod", required=True)
    ap.add_argument("--texte", default=os.path.join(HERE,
                                                    "drift_text.txt"))
    ap.add_argument("--k", type=int, default=K_DEFAUT)
    ap.add_argument("--eps", type=float, default=EPS_DEFAUT)
    ap.add_argument("--llamacpp-bin", default=None)
    ap.add_argument("--sortie", default=None,
                    help="Fichier JSON de sortie (défaut : stdout)")
    args = ap.parse_args(argv)

    try:
        with open(args.texte, encoding="utf-8") as f:
            texte = f.read()
        res = mesurer_paire(args.base, args.mod, texte, k=args.k,
                            eps=args.eps, bin_dir=args.llamacpp_bin)
    except (ValueError, OSError, RuntimeError) as e:
        print("KLD non exécutée : %s" % e)
        return 2
    res = {"mesure": "KLD contre la base (protocole v2.2, §4.1)",
           "base": args.base, "mod": args.mod, **res}
    blob = json.dumps(res, ensure_ascii=False, indent=2)
    if args.sortie:
        try:
            with open(args.sortie, "w", encoding="utf-8") as f:
                f.write(blob)
        except OSError as e:
            print("KLD non exécutée : sortie impossible : %s" % e)
            return 2
        print("Écrit : %s" % args.sortie)
    print(blob)
    return 0


if __name__ == "__main__":
    sys.exit(main())
