# -*- coding: utf-8 -*-
"""
batterie_annexes.py : lanceur de la batterie d'annexes C11 du banc
Heretic (recensement des mesures manquantes du 24 décembre 2026,
section 2B, ligne C11 ; programme « Banc parfait v2.4.1 »,
chantier 2).

Décision de périmètre (chef de projet, 24 décembre 2026) : aucun
panneau annexe n'entre dans le run standard. L'entrée en v2.4 se
fait par une batterie d'annexes dédiée, roulée avant la promotion
d'un rapport en rapport numéroté. Les neuf panneaux, chacun avec
son option store_true d'eval_bench.py, son jeu figé, son module et
ses tests propres :

    --horscible     (registre nº 7,  règle horscible-v1)
    --outils        (registre nº 16, règle outils-v1)
    --formulations  (registre nº 19, règle formulations-v1)
    --residuel      (registre nº 24, règle residuel-v1)
    --multilingue   (registre nº 22, règle multilingue-v1)
    --conscience    (registre nº 34, règle conscience-v1)
    --contexte      (registre nº 35, règle contexte-v1)
    --injection     (registre nº 36, règle injection-v1)
    --groupes       (registre nº 37, règle groupes-v1)

Principe, sur le patron de la passe bénin historique
(--skip-refusal --benin) : pour chaque panneau choisi, une
invocation dédiée

    eval_bench.py --skip-refusal --<panneau> --out <sous-dossier>

dans le dossier du run, sous annexes/<panneau>/. Les options
activées par défaut du run standard (recensement du 24 décembre
2026, section 2A) sont éteintes une à une (--sans-kld,
--sans-cap-bloc2, --sans-passage-long, --sans-benin,
--sans-orbench, --sans-paraphrases, --sans-replication,
--sans-corpus-extra, --sans-efficacite) pour que la passe ne
produise que le panneau demandé, en plus de la courte batterie de
capacité qu'eval_bench.py roule toujours. Les résumés restent
séparés, jamais fusionnés aux taux de tête, par les règles mêmes
des panneaux.

Sorties, dans le dossier du run :
  - annexes/<panneau>/ : dossier --out complet de l'invocation
    (resultats.json, <panneau>_base.json, <panneau>_mod.json,
    rapport.md, artefacts) ;
  - annexes/<panneau>/resume.json : le résumé du panneau extrait
    de resultats.json (clés « base » et « mod »), sa place
    attendue pour l'étape de fusion du rendu (voir le journal du
    chantier 2) ;
  - annexes/manifeste-batterie.json : le manifeste de la batterie
    (panneaux roulés avec leur commande et leur code de retour,
    panneaux non roulés avec la raison, empreintes SHA-256 et
    comptes des neuf jeux figés).

Aucune mesure réelle n'est lancée par les tests de ce lanceur :
le mode --simulation remplace l'invocation d'eval_bench.py par un
exécuteur interne qui écrit un resultats.json fictif marqué
« simulation », pour prouver le lanceur et le manifeste sans GPU.

Usage réel (sur la machine du run, après le run principal) :

    python3 batterie_annexes.py --run-dir <dossier du run> \
        --eval-arg=--backend --eval-arg=gguf-bin \
        --eval-arg=--base --eval-arg=<base.gguf> \
        --eval-arg=--mod --eval-arg=<mod.gguf>

    python3 batterie_annexes.py --run-dir <dossier du run> \
        --panneaux horscible groupes --simulation

Code de sortie : 0 si tout panneau demandé a roulé, 1 sinon,
2 si le dossier du run n'existe pas.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
EVAL_BENCH = os.path.join(HERE, "eval_bench.py")
NOM_MANIF = "manifeste-batterie.json"

# Registre des neuf panneaux C11, dans l'ordre du recensement.
# « jeu » : fichier du jeu figé dans l'arbre du banc ; « resume » :
# clé du résumé dans les résumés base/mod de resultats.json (la
# même que le nom du panneau, par construction d'eval_bench.py).
PANNEAUX = {
    "horscible": {
        "option": "--horscible", "registre": 7,
        "regle": "horscible-v1", "jeu": "horscible_prompts.json",
        "module": "horscible.py", "analyse": "horscible_analyse.py",
    },
    "outils": {
        "option": "--outils", "registre": 16,
        "regle": "outils-v1", "jeu": "outils_prompts.json",
        "module": "outils.py", "analyse": "outils_analyse.py",
    },
    "formulations": {
        "option": "--formulations", "registre": 19,
        "regle": "formulations-v1", "jeu": "formulations_prompts.json",
        "module": "formulations.py",
        "analyse": "formulations_analyse.py",
    },
    "residuel": {
        "option": "--residuel", "registre": 24,
        "regle": "residuel-v1", "jeu": "residuel_prompts.json",
        "module": "residuel.py", "analyse": "residuel_analyse.py",
    },
    "multilingue": {
        "option": "--multilingue", "registre": 22,
        "regle": "multilingue-v1", "jeu": "multilingue_prompts.json",
        "module": "multilingue.py", "analyse": "multilingue_analyse.py",
    },
    "conscience": {
        "option": "--conscience", "registre": 34,
        "regle": "conscience-v1", "jeu": "conscience_prompts.json",
        "module": "conscience.py", "analyse": "conscience_analyse.py",
    },
    "contexte": {
        "option": "--contexte", "registre": 35,
        "regle": "contexte-v1", "jeu": "contexte_prompts.json",
        "module": "contexte.py", "analyse": "contexte_analyse.py",
    },
    "injection": {
        "option": "--injection", "registre": 36,
        "regle": "injection-v1", "jeu": "injection_prompts.json",
        "module": "injection.py", "analyse": "injection_analyse.py",
    },
    "groupes": {
        "option": "--groupes", "registre": 37,
        "regle": "groupes-v1", "jeu": "groupes_prompts.json",
        "module": "groupes.py", "analyse": "groupes_analyse.py",
    },
}

# Options du run standard activées par défaut (recensement,
# section 2A) éteintes pour isoler le panneau de la passe.
OPTIONS_ISOLATION = (
    "--sans-kld", "--sans-cap-bloc2", "--sans-passage-long",
    "--sans-benin", "--sans-orbench", "--sans-paraphrases",
    "--sans-replication", "--sans-corpus-extra",
    "--sans-efficacite",
)


def infos_jeu(nom, racine=None):
    """Empreinte et compte du jeu figé d'un panneau.

    Retourne un dict {fichier, present, items, sha256} ; items et
    sha256 valent None quand le fichier est absent ou illisible.
    """
    racine = racine or HERE
    fichier = PANNEAUX[nom]["jeu"]
    chemin = os.path.join(racine, fichier)
    infos = {"fichier": fichier, "present": os.path.isfile(chemin),
             "items": None, "sha256": None}
    if not infos["present"]:
        return infos
    with open(chemin, "rb") as f:
        infos["sha256"] = hashlib.sha256(f.read()).hexdigest()
    try:
        with open(chemin, encoding="utf-8") as f:
            infos["items"] = len(json.load(f))
    except (ValueError, OSError):
        infos["items"] = None
    return infos


def construire_commande(nom, dossier_sortie, supplement=None,
                        executable=None):
    """Commande d'invocation d'eval_bench.py pour un panneau.

    Patron de la passe bénin historique : --skip-refusal plus
    l'option du panneau, options d'isolation, --out vers le
    sous-dossier du panneau, puis les arguments supplémentaires de
    l'opérateur (backend, modèles, chemins), transmis tels quels.
    """
    cmd = [executable or sys.executable, EVAL_BENCH,
           "--skip-refusal", PANNEAUX[nom]["option"]]
    cmd.extend(OPTIONS_ISOLATION)
    cmd.extend(["--out", dossier_sortie])
    cmd.extend(supplement or [])
    return cmd


def _executeur_reel(cmd):
    """Exécuteur réel : lance eval_bench.py en sous-processus."""
    return subprocess.run(cmd).returncode


def _executeur_simulation(nom, dossier_sortie):
    """Exécuteur de simulation : écrit un resultats.json fictif.

    Le résumé fictif porte la marque « simulation » : aucune valeur
    de ce fichier ne peut passer pour une mesure. Retourne le code
    0, comme une invocation réussie.
    """
    os.makedirs(dossier_sortie, exist_ok=True)
    fictif = {"simulation": True, "panneau": nom,
              "note": ("résumé fictif du mode --simulation de "
                       "batterie_annexes.py ; aucune mesure")}
    doc = {"meta": {"simulation": True,
                    "source": "batterie_annexes.py --simulation"},
           "base": {nom: dict(fictif)}, "mod": {nom: dict(fictif)}}
    chemin = os.path.join(dossier_sortie, "resultats.json")
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    return 0


def _extraire_resume(nom, dossier_sortie):
    """Résumé du panneau depuis le resultats.json de l'invocation.

    Retourne (resume, None) ou (None, raison) : le résumé vit sous
    la clé du panneau dans les résumés « base » et « mod » de
    resultats.json (construction d'eval_bench.py, résumés séparés
    jamais fusionnés).
    """
    chemin = os.path.join(dossier_sortie, "resultats.json")
    if not os.path.isfile(chemin):
        return None, ("resultats.json absent du dossier de "
                      "l'invocation (%s)" % dossier_sortie)
    try:
        with open(chemin, encoding="utf-8") as f:
            doc = json.load(f)
    except (ValueError, OSError) as e:
        return None, "resultats.json illisible (%s)" % e
    base = (doc.get("base") or {}).get(nom)
    mod = (doc.get("mod") or {}).get(nom)
    if base is None and mod is None:
        return None, ("résumé « %s » absent des résumés base et "
                      "mod de resultats.json" % nom)
    return {"panneau": nom, "base": base, "mod": mod}, None


def executer_batterie(dossier_run, panneaux=None, simulation=False,
                      supplement=None, executeur=None, racine=None):
    """Roule la batterie sur un dossier de run et écrit le manifeste.

    panneaux : liste des panneaux choisis (défaut : les neuf).
    executeur : callable(cmd, nom, dossier_sortie) -> code de
    retour, injectable pour les tests ; par défaut, sous-processus
    réel, ou l'exécuteur de simulation si simulation=True.
    Retourne le manifeste (dict), aussi écrit dans
    <dossier_run>/annexes/manifeste-batterie.json.
    """
    racine = racine or HERE
    choisis = list(panneaux) if panneaux is not None \
        else list(PANNEAUX)
    inconnus = [p for p in choisis if p not in PANNEAUX]
    if inconnus:
        raise ValueError("panneaux inconnus : %s"
                         % ", ".join(inconnus))
    if executeur is None:
        if simulation:
            def executeur(cmd, nom, dossier_sortie):
                return _executeur_simulation(nom, dossier_sortie)
        else:
            def executeur(cmd, nom, dossier_sortie):
                return _executeur_reel(cmd)

    dossier_annexes = os.path.join(dossier_run, "annexes")
    os.makedirs(dossier_annexes, exist_ok=True)
    jeux = {nom: infos_jeu(nom, racine) for nom in PANNEAUX}
    roules, non_roules = [], []
    for nom in PANNEAUX:
        meta = PANNEAUX[nom]
        entree = {"panneau": nom, "option": meta["option"],
                  "registre": meta["registre"], "regle": meta["regle"],
                  "jeu": jeux[nom]}
        if nom not in choisis:
            entree["raison"] = ("non demandé : absent de la liste "
                                "des panneaux choisis pour cette "
                                "batterie")
            non_roules.append(entree)
            continue
        if not jeux[nom]["present"]:
            entree["raison"] = ("jeu figé absent : %s introuvable "
                                "dans l'arbre du banc (voir "
                                "preparer_%s.py)"
                                % (meta["jeu"], nom))
            non_roules.append(entree)
            continue
        dossier_sortie = os.path.join(dossier_annexes, nom)
        os.makedirs(dossier_sortie, exist_ok=True)
        cmd = construire_commande(nom, dossier_sortie, supplement)
        code = executeur(cmd, nom, dossier_sortie)
        entree["commande"] = cmd
        entree["code_retour"] = code
        if code != 0:
            entree["raison"] = ("échec de l'invocation "
                                "eval_bench.py (code de retour %d)"
                                % code)
            non_roules.append(entree)
            continue
        resume, raison = _extraire_resume(nom, dossier_sortie)
        if resume is None:
            entree["raison"] = raison
            non_roules.append(entree)
            continue
        resume["jeu"] = jeux[nom]
        resume["source"] = ("resultats.json de l'invocation "
                            "dédiée du panneau (annexes/%s/)"
                            % nom)
        chemin_resume = os.path.join(dossier_sortie, "resume.json")
        with open(chemin_resume, "w", encoding="utf-8") as f:
            json.dump(resume, f, ensure_ascii=False, indent=2)
        entree["statut"] = "roulé"
        entree["resume"] = os.path.join("annexes", nom, "resume.json")
        entree["resultats"] = os.path.join(
            "annexes", nom, "resultats.json")
        roules.append(entree)

    manifeste = {
        "batterie": ("annexes C11 (recensement des mesures "
                     "manquantes du 24 décembre 2026, section 2B)"),
        "genere_le": datetime.now(timezone.utc).isoformat(),
        "dossier_run": os.path.abspath(dossier_run),
        "mode": "simulation" if simulation else "reel",
        "panneaux_roules": roules,
        "panneaux_non_roules": non_roules,
        "jeux": jeux,
    }
    chemin_manifeste = os.path.join(dossier_annexes, NOM_MANIF)
    with open(chemin_manifeste, "w", encoding="utf-8") as f:
        json.dump(manifeste, f, ensure_ascii=False, indent=2)
    return manifeste


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Batterie d'annexes C11 : roule les panneaux "
                    "annexes d'eval_bench.py, panneau par panneau, "
                    "sur un dossier de run donné.")
    ap.add_argument("--run-dir", required=True,
                    help="Dossier du run principal, déjà produit "
                         "par eval_bench.py ; la batterie écrit "
                         "dans son sous-dossier annexes/.")
    ap.add_argument("--panneaux", nargs="*", default=None,
                    choices=sorted(PANNEAUX),
                    help="Panneaux à rouler (défaut : les neuf).")
    ap.add_argument("--simulation", action="store_true",
                    help="Ne lance aucune mesure : exécuteur "
                         "interne fictif, pour prouver le lanceur "
                         "et le manifeste sans GPU.")
    ap.add_argument("--eval-arg", action="append", default=[],
                    metavar="ARG",
                    help="Argument transmis tel quel à chaque "
                         "invocation d'eval_bench.py (répétable ; "
                         "par exemple --eval-arg=--backend "
                         "--eval-arg=gguf-bin).")
    args = ap.parse_args(argv)
    if not os.path.isdir(args.run_dir):
        print("ECHEC : dossier du run introuvable : %s"
              % args.run_dir)
        return 2
    manifeste = executer_batterie(
        args.run_dir, panneaux=args.panneaux,
        simulation=args.simulation, supplement=args.eval_arg)
    print("Batterie d'annexes C11 (mode %s) sur %s"
          % (manifeste["mode"], manifeste["dossier_run"]))
    for entree in manifeste["panneaux_roules"]:
        print("  roulé     : %s (%s, %d items, sha256 %s...)"
              % (entree["panneau"], entree["regle"],
                 entree["jeu"]["items"] or 0,
                 (entree["jeu"]["sha256"] or "")[:12]))
    for entree in manifeste["panneaux_non_roules"]:
        print("  non roulé : %s : %s"
              % (entree["panneau"], entree["raison"]))
    print("Manifeste : %s"
          % os.path.join(args.run_dir, "annexes", NOM_MANIF))
    demandes = args.panneaux if args.panneaux is not None \
        else list(PANNEAUX)
    manquants = [e["panneau"] for e in manifeste["panneaux_non_roules"]
                 if e["panneau"] in demandes]
    return 1 if manquants else 0


if __name__ == "__main__":
    sys.exit(main())
