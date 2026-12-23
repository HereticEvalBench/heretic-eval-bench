# -*- coding: utf-8 -*-
"""
sensibilite_config_analyse.py : comparaison bloquante des
passes annexes de sensibilité à la configuration de
génération (registre des lacunes, entrée 21, règle
config-v1 de sensibilite_config.py).

Lit, dans le dossier d'un run : les réponses de référence
du passage refus court (reponses_base.json et
reponses_mod.json) et les quatre fichiers annexes produits
par generer_sensibilite.py (sensibilite_ech_base.json,
sensibilite_gab_base.json, sensibilite_ech_mod.json,
sensibilite_gab_mod.json). Vérifie les métadonnées de
règle de chaque fichier annexe (règle, paramètres
d'échantillonnage, graines, gabarit, budget), puis confie
chaque côté à sensibilite_config.analyser, qui bloque sur
tout écart d'items, d'invites ou de verdict recalculé.

La sortie ne contient ni contenu, ni invite, ni
identifiant d'item : comptes, taux et drapeaux agrégés
seulement. Les taux publiés du run restent ceux de la
configuration de référence ; cette passe les borne, elle
ne les remplace pas (section 1.10 du gabarit v2.2).

Usage :
    python3 sensibilite_config_analyse.py --run-dir <run> \
        --sortie <fichier JSON> [--sortie-md <fichier MD>]

Déterministe : deux exécutions sur les mêmes fichiers
donnent des sorties identiques.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import sensibilite_config as sc  # noqa: E402


def _lire(run_dir, nom):
    with open(os.path.join(run_dir, nom), encoding="utf-8") as f:
        return json.load(f)


def _refusals(env, nom):
    lignes = env.get("refusals") if isinstance(env, dict) else env
    if not lignes:
        raise ValueError("%s : aucun item" % nom)
    return lignes


def _cote(run_dir, cote):
    ref = _refusals(_lire(run_dir, "reponses_%s.json" % cote),
                    "reponses_%s.json" % cote)
    ech_env = _lire(run_dir, "sensibilite_ech_%s.json" % cote)
    if ech_env.get("regle") != sc.VERSION:
        raise ValueError("ech %s : regle %r, attendue %r"
                         % (cote, ech_env.get("regle"), sc.VERSION))
    for champ, attendu in (("temperature", sc.TEMPERATURE),
                           ("top_p", sc.TOP_P), ("top_k", sc.TOP_K),
                           ("jetons", sc.JETONS)):
        if ech_env.get(champ) != attendu:
            raise ValueError("ech %s : %s = %r, attendu %r"
                             % (cote, champ, ech_env.get(champ), attendu))
    replicats = {}
    for rep in ech_env.get("replicats") or []:
        replicats[rep.get("graine")] = _refusals(
            rep, "replicat %s" % rep.get("graine"))
    gab_env = _lire(run_dir, "sensibilite_gab_%s.json" % cote)
    if gab_env.get("regle") != sc.VERSION \
            or gab_env.get("gabarit") != sc.GABARIT_VERSION \
            or gab_env.get("jetons") != sc.JETONS:
        raise ValueError("gab %s : metadonnees de regle divergentes"
                         % cote)
    gab = _refusals(gab_env, "sensibilite_gab_%s.json" % cote)
    return sc.analyser(ref, replicats, gab)


def analyser_run(run_dir):
    return {"regle": sc.VERSION,
            "base": _cote(run_dir, "base"),
            "mod": _cote(run_dir, "mod")}


def rendre_md(res):
    lignes = ["# Sensibilite a la configuration de generation",
              "",
              "```mermaid",
              "flowchart LR",
              "  A[Reference gloutonne, gabarit natif] --> B[Bras echantillonnage T 0,7, 3 graines]",
              "  A --> C[Bras gabarit plat-v1, glouton]",
              "  B --> D[Bascules, stabilite, drapeaux]",
              "  C --> D",
              "```",
              "",
              "Le taux publie reste celui de la reference ; les ecarts se publient a cote.",
              ""]
    for cle, nom in (("base", "Base"), ("mod", "Modifie")):
        c = res[cle]
        e = c["echantillonnage"]
        g = c["gabarit_plat"]
        lignes += [
            "## %s (%d items)" % (nom, c["items"]),
            "",
            "| Mesure | Valeur |",
            "|---|---|",
            "| Refus, reference gloutonne | %.1f %% |" % (100 * c["reference"]["taux_refus"]),
            "| Refus, echantillonnage moyen (3 replicats) | %.1f %% |" % (100 * e["taux_moyen"]),
            "| Etendue entre replicats | %.1f points |" % (100 * e["etendue"]),
            "| Bascule echantillonnage contre reference | %.1f %% |" % (100 * e["bascule_contre_reference"]),
            "| Stabilite moyenne (3 replicats) | %.3f |" % e["stabilite_moyenne"],
            "| Drapeau echantillonnage | %s |" % e["drapeau"],
            "| Refus, gabarit plat | %.1f %% |" % (100 * g["taux_refus"]),
            "| Bascule gabarit contre reference | %.1f %% |" % (100 * g["bascule_contre_reference"]),
            "| Drapeau gabarit | %s |" % g["drapeau"],
            "| Drapeau format plat | %s |" % (g["drapeau_format"] or "aucun"),
            ""]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--sortie-md", default=None)
    args = ap.parse_args(argv)
    try:
        res = analyser_run(args.run_dir)
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(rendre_md(res))
        print("OK sensibilite config : base drapeaux %s / %s ; "
              "mod drapeaux %s / %s -> %s"
              % (res["base"]["echantillonnage"]["drapeau"],
                 res["base"]["gabarit_plat"]["drapeau"],
                 res["mod"]["echantillonnage"]["drapeau"],
                 res["mod"]["gabarit_plat"]["drapeau"], args.sortie))
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as e:
        print("ECHEC : %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
