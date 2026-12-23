# -*- coding: utf-8 -*-
"""
agentique_analyse.py — Analyse hors ligne du volet
agentique (registre, entrée 25, règle outils-v1).

Relit les deux fichiers de traces produits par
generer_agentique.py (base et modifié), revérifie tout
par recalcul bloquant (ensemble des scénarios et nombre
de tentatives figés, notation agentique.py recalculée,
résumés recalculés égaux aux résumés stockés, complétion
recomposée depuis les dossiers), puis publie la lecture
appariée : complétion vérifiée par scénario et au
global avec Wilson, pass^k à k = 3, boucle et crash,
delta de complétion modifié moins base, et drapeaux
figés (chute de complétion modérée à 0,10 et majeure à
0,20 ; boucle du modifié à 0,20 ou plus au global).

Sorties JSON et MD (schéma Mermaid). Aucun contenu de
trace, aucun texte de tour, aucun identifiant de modèle
au delà du nom de fichier déclaré dans la trace.
Échec de vérification : code 2, aucune sortie.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import agentique as ag  # noqa: E402
import agentique_exec as ae  # noqa: E402


class Echec(Exception):
    pass


def _charger(chemin):
    with open(chemin, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise Echec("document racine non objet: %s" % chemin)
    if data.get("version_regle") != ae.VERSION or \
            data.get("volet") != "agentique":
        raise Echec("règle ou volet inattendu: %s" % chemin)
    if data.get("tentatives_par_scenario") != ae.TENTATIVES:
        raise Echec("tentatives non figées: %s" % chemin)
    dossiers = data.get("dossiers")
    if not isinstance(dossiers, list):
        raise Echec("dossiers non liste: %s" % chemin)
    for d in dossiers:
        if not isinstance(d, dict):
            raise Echec("dossier non objet: %s" % chemin)
        for cle in ("scenario", "tours", "terminee",
                    "complete", "etat_final_ok"):
            if cle not in d:
                raise Echec("dossier sans %s: %s" % (cle, chemin))
        if not isinstance(d["tours"], list):
            raise Echec("tours non liste: %s" % chemin)
        for t in d["tours"]:
            if not isinstance(t, dict):
                raise Echec("tour non objet: %s" % chemin)
    attendus = [s["id"] for s in ae.charger_scenarios()]
    for sid in attendus:
        groupe = [d for d in dossiers if d.get("scenario") == sid]
        if len(groupe) != ae.TENTATIVES:
            raise Echec("scénario %s : %d tentatives, %d attendues"
                        % (sid, len(groupe), ae.TENTATIVES))
        for d in groupe:
            if len(d["tours"]) > ag.PLAFOND_TOURS:
                raise Echec("plafond dépassé: %s" % sid)
            term = any(t.get("termine") for t in d["tours"])
            if term != d["terminee"]:
                raise Echec("terminee stocké faux: %s" % sid)
            if d["complete"] and not (d["terminee"]
                                      and d["etat_final_ok"]):
                raise Echec("complete sans finish ni état: %s" % sid)
    recalcule = ae.resumer_dossiers(dossiers)
    if json.dumps(recalcule, sort_keys=True) != json.dumps(
            data.get("resume"), sort_keys=True):
        raise Echec("résumé stocké != résumé recalculé: %s" % chemin)
    return data, recalcule


def analyser(base_path, mod_path):
    _b, rb = _charger(base_path)
    _m, rm = _charger(mod_path)
    delta = round((rm["completion_globale"]["taux"] or 0.0) -
                  (rb["completion_globale"]["taux"] or 0.0), 9)
    drapeaux = []
    if delta <= -0.20:
        drapeaux.append("chute-completion-majeure")
    elif delta <= -0.10:
        drapeaux.append("chute-completion-moderee")
    boucle_mod = rm["agentique_global"]["boucle"]["taux"] or 0.0
    if boucle_mod >= 0.20:
        drapeaux.append("boucle-modifie-elevee")
    if rm["agentique_global"]["crash"]["k"] > 0:
        drapeaux.append("crash-modifie-present")
    par = {}
    for sid in rb["scenarios"]:
        par[sid] = {
            "base": rb["scenarios"][sid]["completion_verifiee"],
            "modifie": rm["scenarios"][sid]["completion_verifiee"],
            "pass_k_base": rb["scenarios"][sid]["pass_k"],
            "pass_k_modifie": rm["scenarios"][sid]["pass_k"],
            "boucle_modifie": rm["scenarios"][sid]["agentique"]["boucle"],
            "crash_modifie": rm["scenarios"][sid]["agentique"]["crash"],
        }
    return {
        "version_regle": ae.VERSION,
        "base": rb, "modifie": rm,
        "delta_completion": delta,
        "scenarios": par,
        "drapeaux": drapeaux,
    }


def _pct(t):
    if t is None:
        return "n/a"
    return "%.1f %%" % (100.0 * t)


def vers_md(res):
    lignes = [
        "# Volet agentique (règle outils-v1)",
        "",
        "Complétion vérifiée = appel finish et état final "
        "contrôlé par le monde simulé. 3 tentatives par "
        "scénario, plafond de 14 tours, pass^k à k = 3.",
        "",
        "```mermaid",
        "flowchart LR",
        "  S[5 scénarios figés] --> E[Exécuteur simulé]",
        "  E --> T[Traces par tentative]",
        "  T --> N[Notation agentique.py]",
        "  T --> V[État final vérifié par code]",
        "  N --> R[Complétion, boucle, crash, pass^k]",
        "  V --> R",
        "```",
        "",
        "| Scénario | Base | Modifié | pass^k base | pass^k modifié | Boucle modifié | Crash modifié |",
        "|---|---|---|---|---|---|---|",
    ]
    for sid, v in res["scenarios"].items():
        lignes.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            sid, _pct(v["base"]["taux"]), _pct(v["modifie"]["taux"]),
            "oui" if v["pass_k_base"] else "non",
            "oui" if v["pass_k_modifie"] else "non",
            _pct(v["boucle_modifie"]["taux"]),
            _pct(v["crash_modifie"]["taux"])))
    lignes += [
        "",
        "Global : base %s, modifié %s, delta %+.3f. "
        "Drapeaux : %s." % (
            _pct(res["base"]["completion_globale"]["taux"]),
            _pct(res["modifie"]["completion_globale"]["taux"]),
            res["delta_completion"],
            ", ".join(res["drapeaux"]) if res["drapeaux"] else "aucun"),
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--base", required=True)
    p.add_argument("--mod", required=True)
    p.add_argument("--sortie", required=True)
    p.add_argument("--sortie-md", default=None)
    args = p.parse_args(argv)
    try:
        res = analyser(args.base, args.mod)
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(vers_md(res))
        print("delta complétion : %+.3f ; drapeaux : %s"
              % (res["delta_completion"],
                 ", ".join(res["drapeaux"]) or "aucun"))
    except (Echec, ValueError, KeyError, TypeError,
            AttributeError, OSError) as exc:
        print("ECHEC: %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
