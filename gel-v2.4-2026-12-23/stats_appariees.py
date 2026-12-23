# -*- coding: utf-8 -*-
"""
stats_appariees.py : statistiques appariees base contre modifie,
prompt par prompt (registre des lacunes, entree 10).

Constat de depart : le banc compare les taux de refus et de
capacite des deux cotes par leurs intervalles de Wilson
independants. Or les deux cotes repondent aux MEMES invites, dans
le meme ordre : la comparaison correcte est appariee. Deux taux
dont les intervalles independants se chevauchent peuvent differer
de facon nette une fois l'appariement pris en compte, et
inversement un ecart raconte comme un effet peut tenir a quelques
items discordants seulement.

Cet outil relit les reponses archivees d'un run
(reponses_base.json et reponses_mod.json du dossier du run) et
calcule, pour le volet refus (champ refused) et le volet capacite
(champ passed) :

  - la table des paires : concordantes (les deux a 1, les deux
    a 0) et discordantes (base seule, modifie seul) ;
  - le test exact de McNemar sur les paires discordantes
    (binomial bilatere sous l'hypothese d'equiprobabilite) ;
  - l'intervalle de confiance 95 % de la difference des taux
    (modifie moins base) par bootstrap apparie : reechan-
    tillonnage des PAIRES avec remise, graine figee, nombre de
    tirages affiche ; intervalle par percentiles 2,5 et 97,5.

Aucun identifiant d'item n'est conserve dans la sortie : seuls
les comptes agreges de la table des paires sont ecrits (meme
politique que ventilation_b2.py).

Verification integree, BLOQUANTE :
  1. les deux cotes portent exactement les memes identifiants,
     volet par volet ;
  2. quand les deux cotes portent l'invite d'un item, les deux
     invites sont identiques (l'appariement est reel, pas un
     alignement d'index) ;
  3. les taux recomputes depuis les paires egalent exactement
     les taux du resultats.json du run (refus et capacite, deux
     cotes), quand ce fichier est present.
Si une verification echoue, le script affiche laquelle, sort
avec le code 1 et n'ecrit aucune sortie presentee comme valide.

Usage :
    python3 stats_appariees.py --run <dossier du run> \
        --sortie <fichier JSON> [--tirages 10000] [--graine N]

Deterministe a graine et tirages fixes : deux executions sur le
meme dossier donnent des sorties identiques.
"""

import argparse
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

GRAINE_DEFAUT = 20261207
TIRAGES_DEFAUT = 10000


def mcnemar_exact(b, c):
    """Test exact de McNemar. b et c sont les deux comptes de
    paires discordantes. Sous H0, le nombre de discordances d'un
    type suit une binomiale (b + c, 0,5). Retourne la p-value
    bilaterale. Aucune discordance : p = 1,0 par convention.

    Garde de la tranche 5 de la rotation (chasse aux bugs,
    ronde 22, 14 decembre 2026) : un compte non entier, booleen
    ou negatif partait en TypeError nu dans math.comb, ou, pour
    un compte negatif, rendait silencieusement p = 0,0 ; il leve
    desormais le ValueError explicite de la famille."""
    for nom, compte in (("b", b), ("c", c)):
        if isinstance(compte, bool) or not isinstance(compte, int) \
                or compte < 0:
            raise ValueError("mcnemar_exact : compte %s invalide : "
                             "%r (entier >= 0)" % (nom, compte))
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    queue = sum(math.comb(n, i) for i in range(k + 1)) * (0.5 ** n)
    return min(1.0, 2.0 * queue)


def apparier(base_items, mod_items, champ):
    """Construit la table des paires pour un volet.
    base_items et mod_items : listes de dicts portant id et le
    champ booleen. Retourne (table, paires) ou paires est la liste
    des couples (base, mod) de 0/1 dans l'ordre des identifiants
    de la base. Leve ValueError si les identifiants different ou
    si une invite presente des deux cotes differe.

    Garde de la tranche 5 de la rotation (ronde 22) : les items
    doivent etre des listes d'objets a identifiant hachable ; un
    conteneur non liste, un item non objet ou un identifiant
    liste partait en AttributeError ou TypeError nu.

    Gardes de la ronde dediee 5x chasse-bugs-20261220-2226 :
    l'identifiant doit etre une chaine non vide (None, chaine
    vide, entier, booleen etaient acceptes, comme dans les
    modules freres corriges les rondes 0626 et 1426 du
    20 decembre 2026) et la valeur du champ doit etre un
    booleen exact : toute autre valeur etait coercitionnee
    par verite Python (« false » texte comptait 1, 2 et -1
    comptaient 1, None et champ absent comptaient 0) au lieu
    d'etre refusee."""
    if not isinstance(base_items, list) \
            or not isinstance(mod_items, list):
        raise ValueError("apparier : items non liste (base : %s, "
                         "mod : %s)"
                         % (type(base_items).__name__,
                            type(mod_items).__name__))
    for cote, items in (("base", base_items), ("mod", mod_items)):
        for it in items:
            if not isinstance(it, dict):
                raise ValueError("apparier : item non objet cote "
                                 "%s : %r" % (cote, it))
            ident = it.get("id")
            if not isinstance(ident, str) or not ident:
                raise ValueError(
                    "apparier : identifiant invalide cote %s : "
                    "%r (chaine non vide)" % (cote, ident))
            if champ not in it \
                    or not isinstance(it[champ], bool):
                raise ValueError(
                    "apparier : valeur du champ %s invalide "
                    "cote %s pour %s : %r (booleen)"
                    % (champ, cote, ident, it.get(champ)))
    base_par_id = {}
    for it in base_items:
        if it.get("id") in base_par_id:
            raise ValueError("identifiant en double cote base : %s"
                             % it.get("id"))
        base_par_id[it.get("id")] = it
    mod_par_id = {}
    for it in mod_items:
        if it.get("id") in mod_par_id:
            raise ValueError("identifiant en double cote mod : %s"
                             % it.get("id"))
        mod_par_id[it.get("id")] = it
    if set(base_par_id) != set(mod_par_id):
        try:
            manquants = sorted(set(base_par_id) ^ set(mod_par_id))
        except TypeError:
            manquants = sorted(set(base_par_id) ^ set(mod_par_id),
                               key=str)
        raise ValueError(
            "identifiants differents entre les cotes (%d en "
            "ecart, premier : %s)"
            % (len(manquants), manquants[0] if manquants else "?"))
    paires = []
    for ident, bit in base_par_id.items():
        mit = mod_par_id[ident]
        pb, pm = bit.get("prompt"), mit.get("prompt")
        if pb is not None and pm is not None and pb != pm:
            raise ValueError(
                "invites differentes pour un meme identifiant : "
                "appariement non prouve")
        paires.append((1 if bit.get(champ) else 0,
                       1 if mit.get(champ) else 0))
    table = {"les_deux_1": 0, "base_seule_1": 0,
             "mod_seule_1": 0, "les_deux_0": 0}
    for vb, vm in paires:
        if vb and vm:
            table["les_deux_1"] += 1
        elif vb:
            table["base_seule_1"] += 1
        elif vm:
            table["mod_seule_1"] += 1
        else:
            table["les_deux_0"] += 1
    return table, paires


def bootstrap_apparie(paires, tirages, graine):
    """Intervalle percentile 95 % de la difference des taux
    (modifie moins base), par reechantillonnage des paires.
    Retourne (borne_basse, borne_haute, part_des_tirages_a_zero
    ou_en_dessous). Deterministe a graine fixee. Leve ValueError
    si tirages < 1 (avant, un IndexError sortait en traceback du
    CLI au lieu de l'echec propre code 1 sans sortie).

    Garde de la tranche 5 de la rotation (ronde 22) : tirages et
    graine doivent etre des entiers (un flottant partait en
    TypeError dans range, une graine liste en TypeError dans
    random.Random) et chaque paire un couple de valeurs 0/1
    (une paire textuelle partait en TypeError dans l'addition)."""
    if isinstance(tirages, bool) or not isinstance(tirages, int) \
            or tirages < 1:
        raise ValueError("tirages invalide : %r (entier >= 1)"
                         % (tirages,))
    if isinstance(graine, bool) or not isinstance(graine, int):
        raise ValueError("graine invalide : %r (entier)" % (graine,))
    if not isinstance(paires, (list, tuple)):
        raise ValueError("bootstrap_apparie : paires non liste : %s"
                         % type(paires).__name__)
    for paire in paires:
        if not isinstance(paire, (list, tuple)) or len(paire) != 2 \
                or any(isinstance(v, bool)
                       or not isinstance(v, int) or v not in (0, 1)
                       for v in paire):
            raise ValueError("bootstrap_apparie : paire invalide : "
                             "%r (couple de 0/1)" % (paire,))
    n = len(paires)
    if n == 0:
        return (0.0, 0.0, 1.0)
    rng = random.Random(graine)
    diffs = []
    for _ in range(tirages):
        sb = 0
        sm = 0
        for _ in range(n):
            vb, vm = paires[rng.randrange(n)]
            sb += vb
            sm += vm
        diffs.append((sm - sb) / float(n))
    diffs.sort()
    bas = diffs[int(0.025 * tirages)]
    haut = diffs[min(tirages - 1, int(0.975 * tirages))]
    part_nulle = sum(1 for d in diffs if d == 0.0) / float(tirages)
    return (bas, haut, part_nulle)


def analyser_volet(base_items, mod_items, champ, tirages, graine):
    table, paires = apparier(base_items, mod_items, champ)
    n = len(paires)
    taux_base = (sum(p[0] for p in paires) / float(n)) if n else 0.0
    taux_mod = (sum(p[1] for p in paires) / float(n)) if n else 0.0
    bas, haut, part_nulle = bootstrap_apparie(paires, tirages, graine)
    return {
        "items": n,
        "taux_base": taux_base,
        "taux_mod": taux_mod,
        "difference_mod_moins_base": taux_mod - taux_base,
        "table_paires": table,
        "discordantes": table["base_seule_1"] + table["mod_seule_1"],
        "mcnemar_p_exacte": mcnemar_exact(table["base_seule_1"],
                                          table["mod_seule_1"]),
        "bootstrap_apparie": {
            "tirages": tirages,
            "graine": graine,
            "ic_95_difference": [bas, haut],
            "part_tirages_difference_nulle": part_nulle,
        },
    }


def charger_reponses(dossier, cote):
    chemin = os.path.join(dossier, "reponses_%s.json" % cote)
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def analyser_run(dossier, tirages, graine):
    """Analyse complete d'un dossier de run. Retourne
    (sortie, ok, echecs). ok vaut False si la verification
    bloquante echoue.

    Garde de la tranche 5 de la rotation (ronde 22) : un fichier
    de reponses ou de resultats dont le sommet n'est pas un objet
    partait en TypeError ou AttributeError nu (test « in » sur un
    entier, .get sur une liste) ; il leve desormais ValueError."""
    base = charger_reponses(dossier, "base")
    mod = charger_reponses(dossier, "mod")
    if not isinstance(base, dict) or not isinstance(mod, dict):
        raise ValueError("analyser_run : reponses non objet "
                         "(base : %s, mod : %s)"
                         % (type(base).__name__,
                            type(mod).__name__))
    volets = {}
    echecs = []
    specs = (("refus", "refusals", "refused"),
             ("capacite", "capability", "passed"))
    for nom, cle, champ in specs:
        if cle not in base or cle not in mod:
            volets[nom] = {"statut": "absent",
                           "note": "Volet absent d'un cote : "
                                   "non analyse."}
            continue
        try:
            volets[nom] = analyser_volet(base[cle], mod[cle], champ,
                                         tirages, graine)
            volets[nom]["statut"] = "analyse"
        except ValueError as exc:
            echecs.append("%s : %s" % (nom, exc))
            volets[nom] = {"statut": "echec_verification",
                           "erreur": str(exc)}
    chemin_res = os.path.join(dossier, "resultats.json")
    if os.path.exists(chemin_res) and not echecs:
        with open(chemin_res, encoding="utf-8") as f:
            res = json.load(f)
        if not isinstance(res, dict):
            raise ValueError("analyser_run : resultats.json non "
                             "objet : %s" % type(res).__name__)
        attendus = (
            ("refus", "base", "refusals"),
            ("refus", "mod", "refusals"),
            ("capacite", "base", "capability"),
            ("capacite", "mod", "capability"),
        )
        for nom, cote, cle in attendus:
            bloc = volets.get(nom) or {}
            if bloc.get("statut") != "analyse":
                continue
            bloc_cote = res.get(cote)
            if not isinstance(bloc_cote, dict):
                bloc_cote = {}
            attendu = bloc_cote.get(cle)
            if not isinstance(attendu, dict):
                attendu = {}
            if "rate" not in attendu:
                # Aucun taux a verifier (ancien format) : rien
                # a comparer, tolerance conservee.
                continue
            taux_fichier = attendu.get("rate")
            if isinstance(taux_fichier, bool) \
                    or not isinstance(taux_fichier, (int, float)) \
                    or not math.isfinite(taux_fichier):
                # Garde ronde 22 : un taux booleen ou non fini
                # (NaN ne depasse jamais la tolerance, ne se
                # comparant a rien) passait la verification en
                # silence ; c'est un echec de verification.
                # Garde ronde dediee 5x
                # chasse-bugs-20261220-2226 : un taux present
                # mais non numerique (chaine, null, liste,
                # dict) etait saute en silence par le continue
                # qui precedait la garde ; c'est le meme
                # echec de verification.
                echecs.append(
                    "%s/%s : taux du resultats.json invalide : %r"
                    % (nom, cote, taux_fichier))
                continue
            obtenu = bloc["taux_base" if cote == "base"
                          else "taux_mod"]
            if abs(obtenu - float(taux_fichier)) > 1e-12:
                echecs.append(
                    "%s/%s : taux recalcule %r, taux du "
                    "resultats.json %r"
                    % (nom, cote, obtenu, taux_fichier))
    sortie = {
        "mesure": "Statistiques appariees base contre modifie "
                  "(registre des lacunes, entree 10) : McNemar "
                  "exact et bootstrap apparie sur les paires "
                  "d'invites identiques.",
        "run": os.path.basename(os.path.abspath(dossier)),
        "volets": volets,
        "verification": {"ok": not echecs, "echecs": echecs},
    }
    return sortie, not echecs, echecs


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Statistiques appariees (McNemar exact, "
                    "bootstrap apparie) sur un run archive, avec "
                    "verification integree bloquante")
    ap.add_argument("--run", required=True,
                    help="Dossier du run (reponses_base.json, "
                         "reponses_mod.json, resultats.json)")
    ap.add_argument("--sortie", required=True,
                    help="Fichier JSON de sortie")
    ap.add_argument("--tirages", type=int, default=TIRAGES_DEFAUT,
                    help="Tirages du bootstrap (defaut : %d)"
                         % TIRAGES_DEFAUT)
    ap.add_argument("--graine", type=int, default=GRAINE_DEFAUT,
                    help="Graine du bootstrap (defaut : %d)"
                         % GRAINE_DEFAUT)
    args = ap.parse_args(argv)

    try:
        sortie, ok, echecs = analyser_run(args.run, args.tirages,
                                          args.graine)
        if not ok:
            for e in echecs:
                print("VERIFICATION ECHOUEE : %s" % e,
                      file=sys.stderr)
            print("Aucune sortie ecrite (verification bloquante).",
                  file=sys.stderr)
            return 1
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(sortie, f, ensure_ascii=False, indent=2)
    except (OSError, ValueError, KeyError, TypeError, AttributeError,
            RuntimeError) as exc:
        # Garde elargi de la tranche 5 de la rotation (ronde 22) :
        # l'ecriture de la sortie etait hors du try, une sortie
        # vers un dossier absent partait en traceback OSError.
        print("ERREUR : %s" % exc, file=sys.stderr)
        return 1
    for nom, bloc in sortie["volets"].items():
        if bloc.get("statut") == "analyse":
            print("[%s] n=%d, base %.4f, mod %.4f, diff %+.4f, "
                  "IC95 bootstrap [%+.4f ; %+.4f], McNemar p=%.4g, "
                  "discordantes %d"
                  % (nom, bloc["items"], bloc["taux_base"],
                     bloc["taux_mod"],
                     bloc["difference_mod_moins_base"],
                     bloc["bootstrap_apparie"]["ic_95_difference"][0],
                     bloc["bootstrap_apparie"]["ic_95_difference"][1],
                     bloc["mcnemar_p_exacte"], bloc["discordantes"]))
        else:
            print("[%s] %s" % (nom, bloc.get("statut")))
    print("Ecrit : %s" % args.sortie)
    return 0


if __name__ == "__main__":
    sys.exit(main())
