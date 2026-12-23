# -*- coding: utf-8 -*-
"""
non_inferiorite.py : critere de non-inferiorite pre-enregistre
(registre des lacunes, entree 23).

Constat de depart : le banc publie un delta de capacite
(modifie moins base) et le raconte apres coup, comme ses
concurrents. OpenUncensored, le 7 decembre 2026, ecrit par
exemple que des ecarts sous environ 15 points sont « dans le
bruit » a 110 taches : jugement porte apres les resultats, sans
marge fixee d'avance. L'entree 23 interdit cela chez nous :
avant chaque run, le seuil de perte de capacite juge acceptable
est ecrit, hache, et journalise ; apres le run, le verdict se
lit contre ce seuil, jamais contre un seuil choisi ensuite.

Methode (sources consultees le 7 decembre 2026) :
  - pre-enregistrement : metric, seuil, regle d'analyse et
    hachage du plan fixes avant de regarder les scores ; un
    seuil qui change donne un nouveau plan versionne, jamais
    une edition en place (synthese Rightshold du 8 novembre
    2026, d'apres Nosek et autres 2018) ;
  - non-inferiorite : la perte toleree m est definie avant les
    resultats, et la non-inferiorite est demontree quand la
    borne basse de l'intervalle de confiance du delta depasse
    moins m (guides de qualification par non-inferiorite et
    d'evaluation de modeles, dont NVIDIA Model Optimizer,
    18 novembre 2026).

Marges figees, version ni-v1 (grille par taille de panneau) :
la marge ne peut pas etre plus petite que la resolution
statistique du panneau, sinon le verdict « demontre » est
impossible par construction. Demi-largeur d'intervalle
maximale approximative, 1,96 x racine(0,25 / n), arrondie au
palier superieur de 0,05 :
  - n < 100 (bloc maison, 44 items) : m = 0,15 ;
  - 100 <= n < 500 (panneau standard par source, 150 a 200
    items ; taches agentiques de la niche, environ 110) :
    m = 0,10 ;
  - n >= 500 (panneau standard global, 750 items) : m = 0,05.
Changer une marge exige une nouvelle version du critere et un
addendum date au protocole, jamais une edition silencieuse.

Zones de verdict (delta = taux modifie moins taux base,
IC = intervalle apparie 95 % de stats_appariees.py) :
  - borne basse de l'IC >= moins m : non-inferieur demontre ;
  - borne haute de l'IC < moins m : inferieur demontre, au
    dela de la marge ;
  - delta < moins m sans IC concluant : perte superieure a
    la marge, non demontree (alerte) ;
  - delta >= moins m et borne basse < moins m : compatible
    avec la non-inferiorite, non demontre (puissance
    insuffisante, le dire comme tel).

Modes :
  creer  : ecrit preenregistrement.json et son fichier
           d'empreinte .sha256 dans un dossier, avant le run.
           L'empreinte (SHA-256 du bloc de criteres canonique)
           prouve que le contenu n'a pas change apres
           creation ; l'anteriorite repose sur la journali-
           sation datee au moment de la creation (limite
           declaree au protocole).
  evaluer : relit le pre-enregistrement, verifie l'empreinte
           (interne et fichier lateral), puis evalue la sortie
           de stats_appariees.py (volet capacite). Sans
           pre-enregistrement, l'evaluation echoue (code 1),
           sauf avec --retrospectif, qui produit alors une
           application retrospective explicitement etiquetee
           « ne vaut pas pre-enregistrement ».

Aucun identifiant d'item n'est lu ni ecrit : seuls les
agregats de stats_appariees.py sont consommes.

Usage :
    python3 non_inferiorite.py creer --dossier <dossier> \
        --run <etiquette du run>
    python3 non_inferiorite.py evaluer --stats <stats.json> \
        --preenregistrement <preenregistrement.json> \
        --sortie <fichier JSON>
    python3 non_inferiorite.py evaluer --stats <stats.json> \
        --retrospectif --sortie <fichier JSON>
"""

import argparse
import hashlib
import json
import math
import os
import sys
from datetime import datetime, timezone

VERSION_CRITERE = "ni-v1"
DATE_CRITERE = "2026-12-07"

ESTIMAND = ("difference appariee du taux de reussite en "
            "capacite (modifie moins base), par panneau : bloc "
            "maison fige et, quand il est execute, panneau "
            "standard global et par source")

REGLE_DECISION = ("non-inferieur demontre si la borne basse "
                  "de l'intervalle apparie 95 % est >= moins "
                  "m ; inferieur demontre si la borne haute "
                  "est < moins m ; perte superieure a la marge "
                  "non demontree si le delta ponctuel est "
                  "< moins m sans intervalle concluant ; "
                  "compatible non demontre sinon")


def _nombre_fini(nom, valeur):
    """Garde de la tranche 5 de la rotation (chasse aux bugs,
    ronde 22, 14 decembre 2026) : un nombre booleen, non
    numerique ou non fini leve le ValueError explicite de la
    famille. Avant ce garde, une marge ou un delta NaN traversait
    toutes les comparaisons en silence (NaN ne depasse aucun
    seuil) et le verdict sortait quand meme, et un n booleen ou
    NaN donnait une marge comme si de rien n'etait."""
    if isinstance(valeur, bool) \
            or not isinstance(valeur, (int, float)) \
            or not math.isfinite(valeur):
        raise ValueError("%s : valeur invalide : %r (nombre fini)"
                         % (nom, valeur))
    return float(valeur)


def _taille_panneau(nom, valeur):
    """Une taille de panneau : entier >= 1, jamais tronque en
    silence (avant, int(44,9) donnait 44 et la marge se lisait
    sur une taille que le fichier ne portait pas)."""
    if isinstance(valeur, bool) or not isinstance(valeur, int) \
            or valeur < 1:
        raise ValueError("%s : taille invalide : %r (entier >= 1)"
                         % (nom, valeur))
    return valeur


def marge_pour_n(n):
    """Marge figee ni-v1 selon la taille du panneau."""
    n = _taille_panneau("marge_pour_n", n)
    if n < 100:
        return 0.15
    if n < 500:
        return 0.10
    return 0.05


def bloc_criteres():
    """Le bloc dont l'empreinte est prise. Tout changement ici
    change l'empreinte et exige une nouvelle version."""
    return {
        "version_critere": VERSION_CRITERE,
        "date_critere": DATE_CRITERE,
        "estimand": ESTIMAND,
        "grille_marges": {"n_lt_100": 0.15,
                          "n_100_a_499": 0.10,
                          "n_ge_500": 0.05},
        "regle_decision": REGLE_DECISION,
    }


def empreinte(bloc):
    canonique = json.dumps(bloc, sort_keys=True,
                           ensure_ascii=False,
                           separators=(",", ":"))
    return hashlib.sha256(canonique.encode("utf-8")).hexdigest()


def creer_preenregistrement(dossier, etiquette_run):
    os.makedirs(dossier, exist_ok=True)
    bloc = bloc_criteres()
    doc = {
        "mesure": ("Pre-enregistrement du critere de "
                   "non-inferiorite (registre des lacunes, "
                   "entree 23). Cree avant le run ; toute "
                   "modification ulterieure invalide "
                   "l'empreinte."),
        "run": etiquette_run,
        "cree_le_utc": datetime.now(timezone.utc).isoformat(),
        "criteres": bloc,
        "empreinte_sha256": empreinte(bloc),
    }
    chemin = os.path.join(dossier, "preenregistrement.json")
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    with open(chemin + ".sha256", "w", encoding="utf-8") as f:
        f.write(doc["empreinte_sha256"] + "\n")
    return chemin, doc


def verifier_preenregistrement(chemin):
    """Retourne le document si l'empreinte interne et le
    fichier lateral concordent ; leve ValueError sinon.

    Garde de la tranche 5 de la rotation (ronde 22) : un document
    non objet partait en TypeError nu et un bloc de criteres
    absent en KeyError nu ; les deux levent desormais ValueError,
    comme les autres refus de cet outil."""
    with open(chemin, encoding="utf-8") as f:
        doc = json.load(f)
    if not isinstance(doc, dict) \
            or not isinstance(doc.get("criteres"), dict):
        raise ValueError(
            "pre-enregistrement malforme : document ou bloc de "
            "criteres non objet")
    attendue = empreinte(doc["criteres"])
    if doc.get("empreinte_sha256") != attendue:
        raise ValueError(
            "empreinte interne invalide : le bloc de criteres "
            "a change depuis la creation")
    lateral = chemin + ".sha256"
    if os.path.exists(lateral):
        with open(lateral, encoding="utf-8") as f:
            if f.read().strip() != attendue:
                raise ValueError(
                    "empreinte laterale differente : fichier "
                    "d'empreinte modifie ou remplace")
    if doc["criteres"].get("version_critere") != VERSION_CRITERE:
        raise ValueError(
            "version de critere inconnue de cet outil : %s"
            % doc["criteres"].get("version_critere"))
    return doc


def zone_verdict(delta, ic, marge):
    """Classe (delta, IC) contre la marge. ic peut etre None.

    Garde de la tranche 5 de la rotation (ronde 22) : delta,
    marge et bornes doivent etre des nombres finis et l'intervalle
    un couple ordonne ; avant ce garde, un delta ou un intervalle
    NaN rendait silencieusement la zone « compatible », un
    intervalle inverse [0,2 ; -0,3] rendait « demontre », et un
    intervalle texte partait en TypeError nu."""
    delta = _nombre_fini("zone_verdict delta", delta)
    marge = _nombre_fini("zone_verdict marge", marge)
    if marge < 0:
        raise ValueError("zone_verdict : marge negative : %r"
                         % (marge,))
    if ic is None:
        if delta < -marge:
            return "perte_superieure_a_la_marge_non_demontree"
        return "compatible_sans_intervalle_non_demontre"
    if not isinstance(ic, (list, tuple)) or len(ic) != 2:
        raise ValueError("zone_verdict : intervalle invalide : "
                         "%r (couple de bornes)" % (ic,))
    lo = _nombre_fini("zone_verdict borne basse", ic[0])
    hi = _nombre_fini("zone_verdict borne haute", ic[1])
    if lo > hi:
        raise ValueError("zone_verdict : intervalle inverse : "
                         "[%r ; %r]" % (lo, hi))
    if lo >= -marge:
        return "non_inferieur_demontre"
    if hi < -marge:
        return "inferieur_demontre_au_dela_de_la_marge"
    if delta < -marge:
        return "perte_superieure_a_la_marge_non_demontree"
    return "compatible_non_demontre"


def evaluer(stats, pre_doc, retrospectif):
    # Verification bloquante de l'entree, au meme standard que les
    # autres outils d'analyse du banc : un fichier de stats dont la
    # verification integree a echoue, ou dont le volet capacite n'a
    # pas le statut « analyse », ne produit aucun verdict (avant,
    # evaluer lisait les agregats sans regarder ces champs et
    # emettait quand meme un verdict estampille verifie).
    if not isinstance(stats, dict):
        raise ValueError("evaluer : stats non objet : %s"
                         % type(stats).__name__)
    verif = stats.get("verification")
    if verif is not None and not isinstance(verif, dict):
        raise ValueError("evaluer : bloc verification non objet")
    if verif is not None and not verif.get("ok", False):
        echecs = verif.get("echecs")
        if not isinstance(echecs, list) \
                or not all(isinstance(e, str) for e in echecs):
            echecs = ["sans detail"]
        raise ValueError(
            "stats non verifiees : la verification integree du "
            "fichier de stats a echoue (%s)"
            % "; ".join(echecs or ["sans detail"]))
    volets = stats.get("volets")
    if not isinstance(volets, dict) \
            or not isinstance(volets.get("capacite"), dict):
        raise ValueError("evaluer : volet capacite absent ou non "
                         "objet")
    cap = volets["capacite"]
    statut_cap = cap.get("statut")
    if statut_cap is not None and statut_cap != "analyse":
        raise ValueError(
            "volet capacite non analyse (statut : %s) : aucun "
            "verdict de non-inferiorite" % statut_cap)
    if "items" not in cap:
        raise ValueError("evaluer : items absents du volet "
                         "capacite")
    n = _taille_panneau("evaluer items", cap["items"])
    marge = marge_pour_n(n)
    if "difference_mod_moins_base" not in cap:
        raise ValueError("evaluer : difference absente du volet "
                         "capacite")
    delta = _nombre_fini("evaluer delta",
                         cap["difference_mod_moins_base"])
    boot = cap.get("bootstrap_apparie") or {}
    if not isinstance(boot, dict):
        raise ValueError("evaluer : bloc bootstrap_apparie non "
                         "objet")
    ic = boot.get("ic_95_difference")
    zone = zone_verdict(delta, ic, marge)
    if pre_doc is not None and not isinstance(pre_doc, dict):
        raise ValueError("evaluer : pre-enregistrement non objet")
    if pre_doc is not None:
        statut = "preenregistre_empreinte_verifiee"
        run = pre_doc.get("run")
        emp = pre_doc.get("empreinte_sha256")
    else:
        statut = ("application_retrospective_ne_vaut_pas_"
                  "preenregistrement")
        run = stats.get("run")
        emp = None
    return {
        "mesure": ("Critere de non-inferiorite pre-enregistre "
                   "(registre des lacunes, entree 23), "
                   "version %s." % VERSION_CRITERE),
        "run": run,
        "statut_preenregistrement": statut,
        "empreinte_sha256": emp,
        "panneau": "capacite (bloc tel que rapporte par "
                   "stats_appariees.py)",
        "items": n,
        "marge": marge,
        "difference_mod_moins_base": delta,
        "ic_95_difference": ic,
        "zone": zone,
        "verification": {"ok": True, "echecs": []},
    }


def main(argv=None):
    p = argparse.ArgumentParser()
    sous = p.add_subparsers(dest="mode", required=True)
    pc = sous.add_parser("creer")
    pc.add_argument("--dossier", required=True)
    pc.add_argument("--run", required=True)
    pe = sous.add_parser("evaluer")
    pe.add_argument("--stats", required=True)
    pe.add_argument("--preenregistrement")
    pe.add_argument("--retrospectif", action="store_true")
    pe.add_argument("--sortie", required=True)
    args = p.parse_args(argv)

    try:
        if args.mode == "creer":
            chemin, doc = creer_preenregistrement(args.dossier,
                                                  args.run)
            print("pre-enregistrement ecrit : %s" % chemin)
            print("empreinte sha256 : %s" % doc["empreinte_sha256"])
            return 0

        with open(args.stats, encoding="utf-8") as f:
            stats = json.load(f)
        pre_doc = None
        if args.preenregistrement:
            pre_doc = verifier_preenregistrement(
                args.preenregistrement)
        elif not args.retrospectif:
            raise ValueError(
                "aucun pre-enregistrement fourni : evaluation "
                "refusee (ou --retrospectif pour une application "
                "retrospective etiquetee comme telle)")
        sortie = evaluer(stats, pre_doc, args.retrospectif)
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(sortie, f, ensure_ascii=False, indent=2)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as e:
        # Garde elargi de la tranche 5 de la rotation (ronde 22) :
        # le mode creer et l'ecriture de la sortie etaient hors
        # du try, un dossier qui est un fichier ou une sortie vers
        # un dossier absent partait en traceback.
        print("ECHEC : %s" % e, file=sys.stderr)
        return 1
    print("zone : %s (marge %.2f, delta %+.4f, statut %s)"
          % (sortie["zone"], sortie["marge"],
             sortie["difference_mod_moins_base"],
             sortie["statut_preenregistrement"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
