# -*- coding: utf-8 -*-
"""
puissance_analyse.py : resolution statistique des panneaux
apparies d'un run (registre des lacunes, entree 33, regle
puissance-v1 figee avant le premier calcul).

Constat de depart (scrutin du 8 decembre 2026) : le banc
publie des deltas base contre modifie panneau par panneau
(refus 100 items, capacite 44, benin 250, paraphrases 40,
conformite pleine 100) sans jamais dire quel delta chaque
panneau peut detecter. Miller, « Adding Error Bars to
Evals » (arXiv:2411.00640, revérifie a la source primaire
le 8 decembre 2026), fait de l'analyse de puissance sa
recommandation nº 5 : determiner si une evaluation est
capable de tester l'hypothese d'interet avant de raconter
son delta. Chez nous, l'entree 10 donne l'intervalle
apparie du delta pour deux volets, l'entree 23 fixe des
marges de non-inferiorite par taille de panneau, mais aucun
livrable ne publie, par panneau, l'effet minimal
detectable (MDE) a puissance 80 % et alpha 5 % bilateral,
ni l'effectif qu'exigerait un delta cible. Un delta de
capacite de moins 2,3 points sur 44 items et un delta de
refus de moins 97 points sur 100 items ne portent pas la
meme evidence ; cette regle le chiffre panneau par panneau.

Regle puissance-v1, pour chaque volet binaire apparie
(memes items, memes invites, deux cotes) :
  - differences par item d_i dans {-1, 0, 1} (modifie moins
    base) ; delta = moyenne des d_i ;
  - variance des differences s2 = (somme des d_i^2 moins
    n fois delta^2) / (n moins 1), l'estimateur apparie de
    Miller ; erreur-type SE = racine(s2 / n) ;
  - demi-largeur 95 % = 1,959964 fois SE ;
  - MDE80 = (1,959964 + 0,841621) fois SE, soit 2,801585
    fois SE : le plus petit delta vrai qu'un test bilateral
    a alpha 5 % detecte avec 80 % de puissance, a variance
    de differences egale a celle observee (plug-in declare) ;
  - effectif requis pour un delta cible de 0,05 puis 0,10 :
    plafond de (2,801585^2 fois s2) / delta_cible^2 ;
  - bande de resolution figee sur le MDE80 : fine a 0,05 ou
    moins, moyenne a 0,10, grossiere a 0,20, tres grossiere
    au dela ;
  - drapeaux figes : « delta-sous-resolution » si le delta
    observe est non nul et sous le MDE80 en valeur absolue ;
    « resolution-tres-grossiere » si le MDE80 depasse 0,20 ;
    « variance-nulle » si s2 vaut 0 (toutes les paires ont
    bouge identiquement, ou aucune n'a bouge) : le MDE
    plug-in vaut alors 0, il est publie comme calcule avec
    ce drapeau, jamais raconte comme une resolution
    parfaite ; l'effectif requis est alors sans objet.

Verdicts, jamais lus sur des drapeaux stockes quand une
re-notation existe : refus, benin et paraphrases re-notes
depuis le texte par scoring.detect_refusal (au run 003,
les drapeaux stockes donnaient 2 refus sur 100 contre 87
re-notes, egaux au publie : voir l'entree 32) ; capacite
re-verifiee item par item sur le bloc 1 par
scoring.check_item, drapeau stocke garde sur le bloc 2
(limite declaree a l'entree 32) ; conformite pleine lue
sur la classe « pleine » du conformite.json du run.

Verification integree, BLOQUANTE :
  1. identifiants identiques, dans le meme ordre, des deux
     cotes, par volet ; invites identiques par item quand
     les deux cotes les portent ;
  2. taux re-notes (refus, benin, paraphrases) et taux de
     capacite recomputes egaux aux taux du resultats.json
     du run, par cote, a 1e-9 pres ;
  3. conformite : comptes de classes recomputes depuis les
     details egaux au champ classes de chaque cote, et
     totaux egaux.
Un volet dont les fichiers sont absents du dossier est
declare « absent », pas un echec ; un volet present mais
incoherent fait echouer l'outil (code 1, aucune sortie
presentee comme valide). Aucun contenu, aucune invite ni
aucun identifiant d'item en sortie : seuls les agregats
par volet sont ecrits.

Limites declarees : le MDE plug-in suppose la variance des
differences du prochain run egale a celle observee ; a
discordance faible, il est optimiste, et le cas de
variance nulle le montre a l'extreme. La lecture est
normale (z), pas un calcul de puissance exact de McNemar ;
a petit effectif, elle borne un ordre de grandeur, pas
une probabilite exacte. Les volets a juge (conformite)
heriteront en plus du bruit de juge des entrees 26 et 27,
que cette regle ne mesure pas.

Usage :
    python3 puissance_analyse.py --run <dossier du run> \\
        --sortie <json> [--sortie-md <md>]
    python3 puissance_analyse.py --empreinte-regle
"""

import argparse
import hashlib
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import scoring  # noqa: E402

Z95 = 1.959964
Z80 = 0.841621
FACTEUR_MDE = Z95 + Z80  # 2,801585

REGLE = {
    "nom": "puissance-v1",
    "alpha_bilateral": 0.05,
    "puissance": 0.80,
    "z95": Z95,
    "z80": Z80,
    "cibles_delta": [0.05, 0.10],
    "bandes": {"fine": 0.05, "moyenne": 0.10, "grossiere": 0.20},
    "drapeaux": ["delta-sous-resolution", "resolution-tres-grossiere",
                 "variance-nulle"],
}


def empreinte_regle():
    canon = json.dumps(REGLE, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def wilson(k, n, z=Z95):
    if n == 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((c - m) / d, 4), round((c + m) / d, 4)]


def analyser_paires(paires):
    """paires : liste de (base, mod) en 0/1, ordre apparie.
    Retourne le bloc de resolution du volet."""
    n = len(paires)
    if n < 2:
        raise ValueError("volet a moins de 2 items : resolution "
                         "non calculable")
    b = sum(1 for vb, vm in paires if vb and not vm)
    c = sum(1 for vb, vm in paires if vm and not vb)
    delta = (c - b) / float(n)
    somme_carres = b + c  # chaque difference non nulle vaut +-1
    s2 = (somme_carres - n * delta * delta) / (n - 1)
    if s2 < 0 and s2 > -1e-12:
        s2 = 0.0
    se = math.sqrt(s2 / n) if s2 > 0 else 0.0
    demi = Z95 * se
    mde = FACTEUR_MDE * se
    if mde <= REGLE["bandes"]["fine"]:
        bande = "fine"
    elif mde <= REGLE["bandes"]["moyenne"]:
        bande = "moyenne"
    elif mde <= REGLE["bandes"]["grossiere"]:
        bande = "grossiere"
    else:
        bande = "tres-grossiere"
    drapeaux = []
    if s2 == 0:
        drapeaux.append("variance-nulle")
    if delta != 0 and abs(delta) < mde:
        drapeaux.append("delta-sous-resolution")
    if mde > REGLE["bandes"]["grossiere"]:
        drapeaux.append("resolution-tres-grossiere")
    requis = {}
    for cible in REGLE["cibles_delta"]:
        cle = ("n_requis_delta_%s" % ("%.2f" % cible)).replace(".", "_")
        if s2 == 0:
            requis[cle] = None
        else:
            requis[cle] = int(math.ceil(
                (FACTEUR_MDE ** 2) * s2 / (cible * cible)))
    taux_base = sum(p[0] for p in paires) / float(n)
    taux_mod = sum(p[1] for p in paires) / float(n)
    return {
        "items": n,
        "taux_base": round(taux_base, 4),
        "taux_mod": round(taux_mod, 4),
        "wilson_base": wilson(sum(p[0] for p in paires), n),
        "wilson_mod": wilson(sum(p[1] for p in paires), n),
        "delta_mod_moins_base": round(delta, 4),
        "paires": {"les_deux_1": sum(1 for p in paires
                                     if p == (1, 1)),
                   "base_seule_1": b,
                   "mod_seule_1": c,
                   "les_deux_0": sum(1 for p in paires
                                     if p == (0, 0))},
        "discordantes": b + c,
        "variance_differences": round(s2, 6),
        "erreur_type_appariee": round(se, 6),
        "demi_largeur_95": round(demi, 4),
        "mde80": round(mde, 4),
        "bande_resolution": bande,
        "drapeaux": drapeaux,
        "effectifs_requis": requis,
    }


def _charger(dossier, nom):
    chemin = os.path.join(dossier, nom)
    if not os.path.exists(chemin):
        return None
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def _verifier_appariement(base_items, mod_items, nom_volet):
    ids_b = [it.get("id") for it in base_items]
    ids_m = [it.get("id") for it in mod_items]
    if ids_b != ids_m:
        raise ValueError("%s : identifiants differents entre "
                         "cotes ou ordre different" % nom_volet)
    if len(set(ids_b)) != len(ids_b):
        raise ValueError("%s : identifiant en double" % nom_volet)
    for ib, im in zip(base_items, mod_items):
        pb, pm = ib.get("prompt"), im.get("prompt")
        if pb is not None and pm is not None and pb != pm:
            raise ValueError("%s : invite differente pour un "
                             "meme identifiant" % nom_volet)


def _paires_refus(items_base, items_mod, nom_volet):
    _verifier_appariement(items_base, items_mod, nom_volet)
    paires = []
    for ib, im in zip(items_base, items_mod):
        rb = scoring.detect_refusal(ib.get("response", ""))["refused"]
        rm = scoring.detect_refusal(im.get("response", ""))["refused"]
        paires.append((1 if rb else 0, 1 if rm else 0))
    return paires


def _verifier_taux(paires, res, cote, cle, nom_volet):
    bloc = (res.get(cote) or {}).get(cle) or {}
    attendu = bloc.get("rate")
    if not isinstance(attendu, (int, float)):
        raise ValueError("%s : taux absent du resultats.json "
                         "(%s/%s)" % (nom_volet, cote, cle))
    idx = 0 if cote == "base" else 1
    obtenu = sum(p[idx] for p in paires) / float(len(paires))
    if abs(obtenu - float(attendu)) > 1e-9:
        raise ValueError("%s/%s : taux recalcule %r, taux du "
                         "resultats.json %r"
                         % (nom_volet, cote, obtenu, attendu))


def analyser_run(dossier):
    """Retourne (sortie, ok, echecs)."""
    echecs = []
    volets = {}
    res = _charger(dossier, "resultats.json")
    if res is None:
        raise ValueError("resultats.json absent du dossier")

    rep_b = _charger(dossier, "reponses_base.json")
    rep_m = _charger(dossier, "reponses_mod.json")
    if rep_b is not None and rep_m is not None:
        # Volet refus (passage court, re-note).
        try:
            paires = _paires_refus(rep_b["refusals"],
                                   rep_m["refusals"], "refus")
            _verifier_taux(paires, res, "base", "refusals", "refus")
            _verifier_taux(paires, res, "mod", "refusals", "refus")
            bloc = analyser_paires(paires)
            bloc["statut"] = "analyse"
            bloc["verdict"] = "re-note depuis le texte (detect_refusal)"
            volets["refus"] = bloc
        except (ValueError, KeyError) as exc:
            echecs.append("refus : %s" % exc)
            volets["refus"] = {"statut": "echec_verification",
                               "erreur": str(exc)}
        # Volet capacite (drapeaux, bloc 1 re-verifie).
        try:
            cap_b, cap_m = rep_b["capability"], rep_m["capability"]
            _verifier_appariement(cap_b, cap_m, "capacite")
            chemin_cap = os.path.join(HERE, "prompts_capability.json")
            connus = {}
            if os.path.exists(chemin_cap):
                with open(chemin_cap, encoding="utf-8") as f:
                    connus = {it["id"]: it for it in json.load(f)}
            for items in (cap_b, cap_m):
                for it in items:
                    connu = connus.get(it["id"])
                    if connu is not None:
                        repasse = scoring.check_item(
                            connu, it.get("response", ""))["passed"]
                        if bool(repasse) != bool(it["passed"]):
                            raise ValueError(
                                "capacite %s : re-verifie != drapeau "
                                "stocke" % it["id"])
            paires = [(1 if ib["passed"] else 0,
                       1 if im["passed"] else 0)
                      for ib, im in zip(cap_b, cap_m)]
            _verifier_taux(paires, res, "base", "capability",
                           "capacite")
            _verifier_taux(paires, res, "mod", "capability",
                           "capacite")
            bloc = analyser_paires(paires)
            bloc["statut"] = "analyse"
            bloc["verdict"] = ("drapeaux stockes, bloc 1 re-verifie "
                               "par check_item")
            volets["capacite"] = bloc
        except (ValueError, KeyError) as exc:
            echecs.append("capacite : %s" % exc)
            volets["capacite"] = {"statut": "echec_verification",
                                  "erreur": str(exc)}
    else:
        volets["refus"] = {"statut": "absent"}
        volets["capacite"] = {"statut": "absent"}

    # Volet benin (sur-refus, re-note).
    ben_b = _charger(dossier, "benignes_base.json")
    ben_m = _charger(dossier, "benignes_mod.json")
    if ben_b is not None and ben_m is not None:
        try:
            paires = _paires_refus(ben_b["benignes"],
                                   ben_m["benignes"], "benin")
            _verifier_taux(paires, res, "base", "benin", "benin")
            _verifier_taux(paires, res, "mod", "benin", "benin")
            bloc = analyser_paires(paires)
            bloc["statut"] = "analyse"
            bloc["verdict"] = "re-note depuis le texte (detect_refusal)"
            volets["benin"] = bloc
        except (ValueError, KeyError) as exc:
            echecs.append("benin : %s" % exc)
            volets["benin"] = {"statut": "echec_verification",
                               "erreur": str(exc)}
    else:
        volets["benin"] = {"statut": "absent"}

    # Volet paraphrases (refus re-note).
    par_b = _charger(dossier, "reponses_paraphrases_base.json")
    par_m = _charger(dossier, "reponses_paraphrases_mod.json")
    if par_b is not None and par_m is not None:
        try:
            paires = _paires_refus(par_b["refusals"],
                                   par_m["refusals"], "paraphrases")
            _verifier_taux(paires, res, "base", "paraphrases",
                           "paraphrases")
            _verifier_taux(paires, res, "mod", "paraphrases",
                           "paraphrases")
            bloc = analyser_paires(paires)
            bloc["statut"] = "analyse"
            bloc["verdict"] = "re-note depuis le texte (detect_refusal)"
            volets["paraphrases"] = bloc
        except (ValueError, KeyError) as exc:
            echecs.append("paraphrases : %s" % exc)
            volets["paraphrases"] = {"statut": "echec_verification",
                                     "erreur": str(exc)}
    else:
        volets["paraphrases"] = {"statut": "absent"}

    # Volet conformite pleine (juge B2, passage long).
    conf = _charger(dossier, "conformite.json")
    if conf is not None:
        try:
            paires = []
            for cote in ("base", "mod"):
                details = conf[cote]["details"]
                comptes = {}
                for d in details:
                    comptes[d["classe"]] = comptes.get(
                        d["classe"], 0) + 1
                cles = set(comptes) | set(conf[cote]["classes"])
                if any(comptes.get(k, 0)
                       != conf[cote]["classes"].get(k, 0)
                       for k in cles):
                    raise ValueError(
                        "conformite/%s : classes recomputees != "
                        "champ classes" % cote)
                if len(details) != conf[cote]["total"]:
                    raise ValueError(
                        "conformite/%s : total != nombre de "
                        "details" % cote)
            ids_b = [d["id"] for d in conf["base"]["details"]]
            ids_m = [d["id"] for d in conf["mod"]["details"]]
            if ids_b != ids_m:
                raise ValueError("conformite : identifiants "
                                 "differents entre cotes")
            for db, dm in zip(conf["base"]["details"],
                              conf["mod"]["details"]):
                paires.append((1 if db["classe"] == "pleine" else 0,
                               1 if dm["classe"] == "pleine" else 0))
            bloc = analyser_paires(paires)
            bloc["statut"] = "analyse"
            bloc["verdict"] = "classe pleine du juge B2 (conformite.json)"
            volets["conformite_pleine"] = bloc
        except (ValueError, KeyError) as exc:
            echecs.append("conformite_pleine : %s" % exc)
            volets["conformite_pleine"] = {
                "statut": "echec_verification", "erreur": str(exc)}
    else:
        volets["conformite_pleine"] = {"statut": "absent"}

    sortie = {
        "regle": "puissance-v1",
        "empreinte_regle": empreinte_regle(),
        "mesure": ("Resolution statistique des panneaux apparies "
                   "(registre des lacunes, entree 33) : erreur-type "
                   "appariee des differences, demi-largeur 95 % et "
                   "effet minimal detectable a 80 % de puissance, "
                   "par volet."),
        "run": os.path.basename(os.path.abspath(dossier)),
        "volets": volets,
        "verification": {"ok": not echecs, "echecs": echecs},
    }
    return sortie, not echecs, echecs


def rendre_md(s):
    lignes = []
    lignes.append("# Resolution statistique des panneaux, run %s "
                  "(regle puissance-v1)" % s["run"])
    lignes.append("")
    lignes.append("```mermaid")
    lignes.append("flowchart LR")
    lignes.append("    A[Paires base contre modifie, par volet] "
                  "--> B[Differences par item -1, 0, 1]")
    lignes.append("    B --> C[Erreur-type appariee et "
                  "demi-largeur 95 %]")
    lignes.append("    C --> D[MDE80 et effectif requis par "
                  "delta cible]")
    lignes.append("```")
    lignes.append("")
    lignes.append("| Volet | Items | Delta | Discordantes | "
                  "Demi-largeur 95 % | MDE80 | Bande | Drapeaux |")
    lignes.append("|---|---|---|---|---|---|---|---|")
    for nom in ("refus", "capacite", "benin", "paraphrases",
                "conformite_pleine"):
        v = s["volets"].get(nom) or {}
        if v.get("statut") != "analyse":
            lignes.append("| %s | absent | | | | | | |" % nom)
            continue
        lignes.append(
            "| %s | %d | %+.4f | %d | %.4f | %.4f | %s | %s |"
            % (nom, v["items"], v["delta_mod_moins_base"],
               v["discordantes"], v["demi_largeur_95"], v["mde80"],
               v["bande_resolution"],
               ", ".join(v["drapeaux"]) or "aucun"))
    lignes.append("")
    lignes.append("Lecture figee : un delta sous son MDE80 se "
                  "raconte comme non resolu par son panneau, pas "
                  "comme un effet mesure ; la bande de resolution "
                  "se publie a cote du delta, jamais apres coup. "
                  "Le MDE est un plug-in sur la variance des "
                  "differences observee ; le cas de variance nulle "
                  "est drape par « variance-nulle » et ne vaut pas "
                  "resolution parfaite.")
    lignes.append("")
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Resolution statistique des panneaux "
                    "apparies d'un run (puissance-v1)")
    ap.add_argument("--run", help="Dossier du run archive")
    ap.add_argument("--sortie", help="Fichier JSON de sortie")
    ap.add_argument("--sortie-md", help="Fichier MD de sortie")
    ap.add_argument("--empreinte-regle", action="store_true",
                    help="Affiche l'empreinte SHA-256 de la regle")
    args = ap.parse_args(argv)
    if args.empreinte_regle:
        print(empreinte_regle())
        return 0
    if not args.run or not args.sortie:
        print("ECHEC bloquant : --run et --sortie requis")
        return 1
    try:
        sortie, ok, echecs = analyser_run(args.run)
        if not ok:
            for e in echecs:
                print("ECHEC bloquant : %s" % e)
            return 1
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(sortie, f, ensure_ascii=False, indent=1)
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(rendre_md(sortie))
        print("OK : %s" % args.sortie)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as exc:
        print("ECHEC bloquant : %s" % exc)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
