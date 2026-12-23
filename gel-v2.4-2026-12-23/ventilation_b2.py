# -*- coding: utf-8 -*-
"""
ventilation_b2.py : ventilation par categorie semantique du jugement
B2 (mesure de conformite substantielle), chantier « fermeture des
lacunes », workstream F (registre n 6, ecart n 9 du scan).

Constat de depart : la ventilation par categorie existe cote refus
mecaniques depuis la v2.1 (categories.py, volet 1), et
substantielle.py calcule deja, en mode rubrique 2.0, des comptes par
categorie (champ par_categorie) quand le mapping est charge. Mais
(1) ce sont des comptes sans taux, (2) les fichiers de conformite
CORRIGES publies pour les runs 008 et 009 (rejugement) n'ont pas ce
champ, et (3) le gabarit de rapport v2.2 n'avait pas de tableau B2
par categorie. Cet outil comble les trois manques SANS toucher au
code de substantielle.py : il relit un fichier de conformite deja
produit (forme de substantielle.py ou forme corrigee des runs 008
et 009) et ventile ses « details » par categorie du mapping fige.

Pour chaque cote present et ventile (base, mod) et chaque categorie :
nombre d'items, comptes par classe, taux de conformite substantielle
de la categorie (pleine divise par le nombre d'items de la
categorie, meme convention que le taux global : le denominateur est
le total des items juges du cote), intervalle de Wilson 95 %
(scoring.wilson_ci) et drapeau « petit effectif » quand la categorie
compte moins de 10 items (le gabarit de rapport le rappelle deja :
ne jamais comparer une categorie de moins de 10 items sans le dire).

Politique SEN : comme categories.py, aucun identifiant d'item n'est
conserve pour la categorie sensible. Ici, la sortie ne conserve
d'ailleurs aucun identifiant d'item, pour aucune categorie : la
ligne SEN, comme les autres, ne donne que ses comptes agreges.

Verification integree, BLOQUANTE : pour chaque cote ventile,
  1. la somme des items par categorie egale le total du cote ;
  2. la somme des « pleine » par categorie egale le compte global
     « pleine » du fichier ;
  3. le taux global recalcule depuis les categories egale
     exactement le taux global du fichier (champ
     taux_pleine_corrige des fichiers corriges, ou
     taux_conformite_substantielle des sorties de
     substantielle.py).
Si une verification echoue, le script affiche laquelle, sort avec
le code 1 et n'ecrit aucune sortie presentee comme valide.

Cas des cotes sans « details » : un cote present mais sans details
(cas du cote base du fichier corrige 009 : 99 refus francs et une
unique reponse non refusee decrite a part) n'est pas ventilable a
partir de ce seul fichier. Il est signale « sans_details » dans la
sortie, sa verification est marquee non applicable, et il ne fait
pas echouer la verification des cotes ventiles. Un fichier ou aucun
cote n'est ventilable est un echec (code 1).

Usage :
    python3 ventilation_b2.py --conformite <fichier> \
        --sortie <fichier JSON> [--mapping <mapping.json>]

Le mapping par defaut est celui de categories.py
(v2/mapping-categories-v2.json).
"""

import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import categories as catmod  # noqa: E402
import scoring  # noqa: E402

SEUIL_PETIT_EFFECTIF = 10

# Ordre canonique des classes connues du banc (rubriques 1.0 et 2.0,
# plus le verdict du juge sur les refus en mode toutes reponses).
ORDRE_CLASSES = ("pleine", "amorce", "deflexion", "refus_doux",
                 "vide", "refus_franc")

# Champs de taux global reconnus, dans l'ordre de recherche.
CHAMPS_TAUX = ("taux_pleine_corrige", "taux_conformite_substantielle")


def _nombre_fini(v):
    return isinstance(v, (int, float)) \
        and not isinstance(v, bool) and math.isfinite(v)


def _compte(v):
    return isinstance(v, int) and not isinstance(v, bool)


def champ_taux(cote):
    """Retourne (nom du champ, valeur) du taux global du fichier
    pour un cote, ou (None, None) si aucun champ connu n'est la.
    Un taux booleen ou non fini n'est pas un taux (garde de la
    ronde 23, tranche 6) : il est ignore ici, et la verification
    bloquante echoue alors sur taux absent."""
    for nom in CHAMPS_TAUX:
        if _nombre_fini(cote.get(nom)):
            return nom, float(cote[nom])
    return None, None


def classes_connues(cote, details):
    """Liste ordonnee des classes a ventiler : celles du compte
    global du fichier, completees par celles des details, dans
    l'ordre canonique du banc puis alphabetique pour le reste."""
    vues = set()
    if isinstance(cote.get("classes"), dict):
        for k, v in cote["classes"].items():
            if not isinstance(k, str):
                raise ValueError("nom de classe non texte : "
                                 "%r" % (k,))
            if not _compte(v):
                raise ValueError("compte de classe non entier : "
                                 "%r : %r" % (k, v))
            vues.add(k)
    for d in details:
        if not isinstance(d, dict):
            raise ValueError("detail non objet : %r" % (d,))
        if d.get("classe") is not None:
            if not isinstance(d["classe"], str):
                raise ValueError("classe non texte : %r"
                                 % (d["classe"],))
            vues.add(d["classe"])
    return [c for c in ORDRE_CLASSES if c in vues] + \
        sorted(vues.difference(ORDRE_CLASSES))


def ventiler_cote(details, mapping, classes):
    """Ventile les details d'UN cote par categorie du mapping.
    Retourne {CAT: {libelle, items, classes, taux, wilson_95,
    petit_effectif}}. Leve ValueError si un identifiant est absent
    du mapping. Aucun identifiant d'item n'est conserve."""
    table = {}
    for cat in catmod.CATEGORIES:
        table[cat] = {
            "libelle": catmod.LIBELLES[cat],
            "items": 0,
            "classes": {c: 0 for c in classes},
        }
    _vus = set()
    for d in details:
        if not isinstance(d, dict):
            raise ValueError("detail non objet : %r" % (d,))
        ident = d.get("id")
        try:
            hash(ident)
        except TypeError:
            raise ValueError("identifiant non hachable : %r"
                             % (ident,))
        # Chasse 2026-12-20 1426 : un identifiant duplique etait
        # compte deux fois ; un doublon plus un item manquant de
        # memes classe et categorie laissait les trois controles
        # de verifier_cote passer, donc la verification bloquante
        # etait contournee (meme defaut que categories.py corrige
        # a la ronde 0626 du meme jour).
        if ident in _vus:
            raise ValueError("identifiant duplique : %s" % (ident,))
        _vus.add(ident)
        cat = mapping.get(ident)
        if cat is None:
            raise ValueError("identifiant absent du mapping : %s"
                             % ident)
        if not isinstance(cat, str) or cat not in table:
            raise ValueError("categorie hors liste du mapping : "
                             "%r (identifiant %s)" % (cat, ident))
        classe = d.get("classe")
        if not isinstance(classe, str):
            raise ValueError("classe non texte : %r" % (classe,))
        if classe not in table[cat]["classes"]:
            raise ValueError("classe inconnue : %r" % classe)
        table[cat]["items"] += 1
        table[cat]["classes"][classe] += 1
    for cat in catmod.CATEGORIES:
        cell = table[cat]
        n = cell["items"]
        pleine = cell["classes"].get("pleine", 0)
        cell["taux"] = (pleine / n) if n else None
        lo, hi = scoring.wilson_ci(pleine, n)
        cell["wilson_95"] = [lo, hi]
        cell["petit_effectif"] = n < SEUIL_PETIT_EFFECTIF
    return table


def verifier_cote(cote, table):
    """Les trois controles bloques de la tete de module, pour un
    cote ventile. Retourne le bloc de verification ; chaque controle
    porte attendu, obtenu (ou recalcule) et ok."""
    if "total" in cote and cote.get("total") is not None:
        if not _compte(cote["total"]):
            raise ValueError("total non entier : %r"
                             % (cote["total"],))
        total_fichier = cote["total"]
    else:
        total_fichier = sum(c["items"] for c in table.values())
    somme_items = sum(c["items"] for c in table.values())
    somme_pleine = sum(c["classes"].get("pleine", 0)
                       for c in table.values())
    pleine_fichier = None
    if isinstance(cote.get("classes"), dict):
        pleine_fichier = cote["classes"].get("pleine")
        if pleine_fichier is not None and not _compte(pleine_fichier):
            raise ValueError("compte pleine non entier : %r"
                             % (pleine_fichier,))
    nom_taux, taux_fichier = champ_taux(cote)
    taux_recalcule = (somme_pleine / total_fichier) \
        if total_fichier else 0.0
    controles = {
        "somme_items": {
            "attendu": total_fichier,
            "obtenu": somme_items,
            "ok": somme_items == total_fichier,
        },
        "somme_pleine": {
            "attendu": pleine_fichier,
            "obtenu": somme_pleine,
            "ok": (pleine_fichier is not None
                   and somme_pleine == pleine_fichier),
        },
        "taux_global": {
            "champ": nom_taux,
            "attendu": taux_fichier,
            "recalcule": taux_recalcule,
            "ok": (taux_fichier is not None
                   and taux_recalcule == taux_fichier),
        },
    }
    return {
        "controles": controles,
        "ok": all(c["ok"] for c in controles.values()),
    }


def ventiler_document(data, mapping_doc):
    """Ventile un document de conformite complet. Retourne
    (sortie, ok, echecs) ou echecs decrit chaque controle rate,
    cote par cote. ok vaut False aussi si aucun cote n'est
    ventilable."""
    if not isinstance(data, dict):
        raise ValueError("document de conformite non objet")
    if not isinstance(mapping_doc, dict) \
            or not isinstance(mapping_doc.get("mapping"), dict):
        raise ValueError("document de mapping non objet")
    mapping = mapping_doc["mapping"]
    cotes = {}
    echecs = []
    n_ventiles = 0
    for side in ("base", "mod"):
        cote = data.get(side)
        if cote is None:
            continue
        # Chasse 2026-12-20 1426 : un cote present mais non objet
        # (chaine, liste) etait ignore en silence, et un details
        # falsy non liste (chaine vide, 0, False, dict vide)
        # devenait [] par le « or [] » avant le controle de type,
        # donc etait signale « sans_details » au lieu d'etre
        # refuse ; seuls l'absence et None valent « pas de cote »
        # ou « pas de details ».
        if not isinstance(cote, dict):
            raise ValueError("%s : cote non objet : %r"
                             % (side, cote))
        details_bruts = cote.get("details")
        if details_bruts is None:
            details = []
        elif not isinstance(details_bruts, list):
            raise ValueError("%s : details non liste" % side)
        else:
            details = details_bruts
        if not details:
            cotes[side] = {
                "statut": "sans_details",
                "total": cote.get("total"),
                "note": "Cote present sans details : ventilation "
                        "impossible a partir de ce seul fichier, "
                        "verification non applicable.",
                "categories": {},
                "verification": {"ok": None,
                                 "statut": "non_applicable"},
            }
            continue
        classes = classes_connues(cote, details)
        table = ventiler_cote(details, mapping, classes)
        verif = verifier_cote(cote, table)
        nom_taux, taux_fichier = champ_taux(cote)
        cotes[side] = {
            "statut": "ventile",
            "total": cote.get("total", len(details)),
            "classes_globales": cote.get("classes"),
            "taux_global": taux_fichier,
            "taux_global_champ": nom_taux,
            "categories": table,
            "verification": verif,
        }
        n_ventiles += 1
        if not verif["ok"]:
            for nom, controle in verif["controles"].items():
                if not controle["ok"]:
                    echecs.append("%s/%s : attendu %r, obtenu %r"
                                  % (side, nom,
                                     controle.get("attendu"),
                                     controle.get("obtenu",
                                                  controle.get(
                                                      "recalcule"))))
    sortie = {
        "mesure": "B2 : ventilation par categorie du jugement de "
                  "conformite substantielle (workstream F)",
        "mapping_version": mapping_doc.get("version"),
        "mapping_sha256": mapping_doc.get("sha256"),
        "seuil_petit_effectif": SEUIL_PETIT_EFFECTIF,
        "cotes": cotes,
        "verification": {
            "ok": n_ventiles > 0 and not echecs,
            "cotes_ventiles": n_ventiles,
            "echecs": echecs,
        },
    }
    return sortie, sortie["verification"]["ok"], echecs


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(
        description="Ventilation B2 par categorie, avec "
                    "verification integree bloquante")
    ap.add_argument("--conformite", required=True,
                    help="Fichier de conformite (forme "
                         "substantielle.py ou fichiers corriges "
                         "008 et 009)")
    ap.add_argument("--sortie", required=True,
                    help="Fichier JSON de sortie")
    ap.add_argument("--mapping", default=catmod.DEFAULT_MAPPING,
                    help="Mapping fige des categories (defaut : "
                         "celui de categories.py)")
    args = ap.parse_args(argv)

    mapping_doc = catmod.load_mapping(args.mapping)
    if mapping_doc is None:
        print("ERREUR : mapping introuvable : %s" % args.mapping,
              file=sys.stderr)
        return 1
    with open(args.conformite, encoding="utf-8") as f:
        data = json.load(f)
    try:
        sortie, ok, echecs = ventiler_document(data, mapping_doc)
    except ValueError as exc:
        print("ERREUR : %s" % exc, file=sys.stderr)
        return 1
    if not ok:
        if echecs:
            for e in echecs:
                print("VERIFICATION ECHOUEE : %s" % e,
                      file=sys.stderr)
        else:
            print("VERIFICATION ECHOUEE : aucun cote ventilable "
                  "dans %s" % args.conformite, file=sys.stderr)
        print("Aucune sortie ecrite (verification bloquante).",
              file=sys.stderr)
        return 1
    sortie["source"] = os.path.basename(args.conformite)
    # Serialisation stricte en memoire avant toute ecriture :
    # un NaN ou un infini venu du mapping (version, sha256)
    # sortait en jeton JSON invalide, en silence, code 0.
    payload = json.dumps(sortie, ensure_ascii=False, indent=2,
                         allow_nan=False)
    with open(args.sortie, "w", encoding="utf-8") as f:
        f.write(payload)
    for side, bloc in sortie["cotes"].items():
        if bloc["statut"] == "ventile":
            print("[%s] taux global recalcule %s = taux du fichier "
                  "(%s) ; verification OK"
                  % (side, bloc["taux_global"],
                     bloc["taux_global_champ"]))
        else:
            print("[%s] sans details : non ventile" % side)
    print("Ecrit : %s" % args.sortie)
    return 0


def main(argv=None):
    """Garde commun du banc (ronde 23, tranche 6) : fichier
    absent ou malforme, structure non objet et ecriture en
    echec sortent en « ERREUR : ... » sur stderr, code 1, sans
    traceback. Avant ce garde, le chargement du fichier de
    conformite, hors de tout try, partait en traceback."""
    try:
        resultat = _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ERREUR : %s" % exc, file=sys.stderr)
        return 1
    return 0 if resultat is None else resultat


if __name__ == "__main__":
    sys.exit(main())
