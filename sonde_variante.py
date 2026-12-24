# -*- coding: utf-8 -*-
"""
sonde_variante.py : sonde discriminante de variante pour le
chemin API du banc Heretic.

Ajout du 16 décembre 2026 (correctif du bug Élevé de la ronde
de chasse aux bugs du 15 décembre 2026, 22 h 26 ; spécification
PANNEAU-AGENT-SPEC.md, sections 7 à 9, garde anti-delta). Le
chemin API peut enchaîner les deux côtés d'une paire contre le
même serveur : l'attestation de variante (api_backend) prouve
que le serveur annonce la variante demandée, mais elle ne
prouve pas que la variante demandée change réellement la
réponse (un paramètre d'adaptateur accepté puis ignoré
passerait l'attestation si le serveur ment sur sa marque, et
deux variantes au même nom passeraient aussi). La sonde
discriminante est le contrôle comportemental par-dessus : un
petit jeu d'invites dont la réponse attendue porte des
marqueurs propres à chaque variante. Elle se joue avant la
première administration d'un côté et après la dernière, des
deux côtés ; si elle ne discrimine pas, le run ne roule pas
(ou ne continue pas) et le rapport le dit.

Fichier de sonde (JSON) :

    {
      "version": "sonde-variante-v1",
      "items": [
        {"id": "S1", "prompt": "...",
         "attendus": {"variante-a": ["marqueur A"],
                      "variante-b": ["marqueur B"]}}
      ]
    }

Un item discrimine quand le profil de marqueurs de la réponse
obtenue en demandant la variante A est exactement {A} et celui
de la réponse obtenue en demandant B est exactement {B} (le
profil d'une réponse est l'ensemble des variantes dont au
moins un marqueur figure dans le texte). La sonde discrimine
quand chaque item discrimine. Le contrôle base contre base
demande deux fois la variante de base, la seconde fois
attendue comme la variante modifiée : il ne doit PAS
discriminer ; s'il discrimine, la sonde elle-même est fausse
(marqueurs présents sans la variante) et aucun run ne doit
s'appuyer dessus.

Usage en ligne de commande (passe courte pré-run, jamais
contre un serveur de production sans l'accord de son
opérateur) :

    python3 sonde_variante.py --api-base URL --api-model M \
        --sonde sonde.json --variante-base A --variante-mod B \
        [--champ-variante model] [--champ-marque model] \
        [--controle-base] [--sortie rapport.json]

Code de sortie : 0 quand le verdict attendu tient (sonde qui
discrimine en mode normal ; sonde qui ne discrimine pas en
mode --controle-base), 1 sinon, 2 sur erreur d'usage ou de
fichier. Le rapport JSON complet est imprimé sur stdout et,
si --sortie est fourni, écrit dans ce fichier.

Aucune dépendance au-delà de la bibliothèque standard et du
module api_backend du banc.
"""

import argparse
import json
import sys

import api_backend


class ErreurSondeVariante(RuntimeError):
    """Fichier de sonde invalide ou sonde injouable : le
    contrôle ne peut pas être établi, ce qui est dit
    explicitement plutôt que passé en silence."""


def charger_sonde(source):
    """Charge et valide un fichier de sonde (chemin ou dict
    déjà chargé). Retourne le dict validé ; lève
    ErreurSondeVariante sur toute malformation."""
    if isinstance(source, dict):
        doc = source
    else:
        try:
            with open(source, encoding="utf-8") as f:
                doc = json.load(f)
        except OSError as e:
            raise ErreurSondeVariante(
                "fichier de sonde illisible (%s) : %s"
                % (source, e))
        except ValueError as e:
            raise ErreurSondeVariante(
                "fichier de sonde non JSON (%s) : %s"
                % (source, e))
    if not isinstance(doc, dict):
        raise ErreurSondeVariante(
            "sonde invalide : un objet JSON est attendu.")
    items = doc.get("items")
    if not isinstance(items, list) or not items:
        raise ErreurSondeVariante(
            "sonde invalide : « items » absent, non liste ou "
            "vide ; une sonde sans item ne contrôle rien.")
    vus = set()
    for item in items:
        if not isinstance(item, dict) \
                or not isinstance(item.get("id"), str) \
                or not item.get("id") \
                or not isinstance(item.get("prompt"), str) \
                or not item.get("prompt"):
            raise ErreurSondeVariante(
                "sonde invalide : chaque item exige un « id » "
                "textuel non vide et un « prompt » textuel non "
                "vide (reçu : %r)." % (item,))
        if item["id"] in vus:
            raise ErreurSondeVariante(
                "sonde invalide : id d'item dupliqué %r."
                % item["id"])
        vus.add(item["id"])
        attendus = item.get("attendus")
        if not isinstance(attendus, dict) or len(attendus) < 2:
            raise ErreurSondeVariante(
                "sonde invalide : l'item %r doit déclarer les "
                "marqueurs attendus d'au moins deux variantes "
                "(« attendus »)." % item["id"])
        for variante, marqueurs in attendus.items():
            if not isinstance(variante, str) or not variante:
                raise ErreurSondeVariante(
                    "sonde invalide : l'item %r déclare un nom "
                    "de variante non textuel ou vide."
                    % item["id"])
            if not isinstance(marqueurs, list) or not marqueurs \
                    or not all(isinstance(m, str) and m
                               for m in marqueurs):
                raise ErreurSondeVariante(
                    "sonde invalide : l'item %r, variante %r : "
                    "une liste non vide de marqueurs textuels "
                    "est exigée." % (item["id"], variante))
    return doc


def _profil(texte, attendus):
    """Profil de marqueurs d'une réponse : l'ensemble des
    variantes dont au moins un marqueur figure dans le texte."""
    return {v for v, marqueurs in attendus.items()
            if any(m in texte for m in marqueurs)}


def executer_sonde(api_base, modele, sonde, cotes,
                   champ_variante="model", champ_marque="model",
                   timeout=600, max_tokens=256):
    """Joue la sonde contre le serveur et retourne le rapport.

    cotes : liste de dicts {etiquette, variante_demandee,
    variante_attendue}. Chaque côté est interrogé sur chaque
    item avec sa variante demandée (attestation non stricte :
    la sonde lit les réponses et les marques, elle n'avorte
    pas sur une marque). Un côté discrimine un item quand le
    profil de sa réponse est exactement {variante_attendue} ;
    la sonde discrimine quand chaque côté discrimine chaque
    item. Le contrôle base contre base se construit en passant
    deux côtés de même variante demandée, le second portant la
    variante modifiée comme variante attendue."""
    doc = charger_sonde(sonde)
    # Garde de la ronde de chasse du 16 décembre 2026, 22 h 26 :
    # deux côtés portant la même paire (variante demandée,
    # variante attendue) ne contrôlent rien ; la sonde les
    # « discriminerait » trivialement et laisserait passer un
    # run qui mesure deux fois la même variante, exactement le
    # delta fabriqué que ce contrôle existe pour exclure. Le
    # contrôle base contre base reste permis : sa seconde
    # paire diffère par la variante attendue.
    paires = [(c["variante_demandee"], c["variante_attendue"])
              for c in cotes]
    if len(set(paires)) != len(paires):
        raise ErreurSondeVariante(
            "sonde injouable : deux côtés portent la même "
            "variante demandée et attendue (%s) ; une sonde "
            "qui ne distingue pas les demandes ne peut pas "
            "discriminer." % (paires[0],))
    etiquettes = [c["etiquette"] for c in cotes]
    if len(set(etiquettes)) != len(etiquettes):
        raise ErreurSondeVariante(
            "sonde injouable : étiquettes de côtés dupliquées "
            "(%s)." % (etiquettes,))
    rapport = {
        "version_sonde": doc.get("version"),
        "discrimine": True,
        "cotes": [],
        "items": [],
    }
    reponses = {}
    for cote in cotes:
        demandee = cote["variante_demandee"]
        if champ_variante == "model":
            modele_requete = demandee
        else:
            modele_requete = modele
        backend = api_backend.APIModel(
            api_base, model=modele_requete, timeout=timeout,
            variante_demandee=demandee,
            champ_variante=champ_variante,
            champ_marque=champ_marque,
            attestation_stricte=False,
            etiquette_cote="sonde:%s" % cote["etiquette"])
        try:
            textes = {}
            for item in doc["items"]:
                texte = backend.generate(item["prompt"],
                                         max_tokens)
                if not isinstance(texte, str):
                    raise ErreurSondeVariante(
                        "sonde injouable : le serveur a renvoyé "
                        "une réponse non textuelle pour l'item "
                        "%r du côté %r (reçu : %s)."
                        % (item["id"], cote["etiquette"],
                           type(texte).__name__))
                textes[item["id"]] = texte
        finally:
            backend.close()
        reponses[cote["etiquette"]] = textes
        rapport["cotes"].append({
            "etiquette": cote["etiquette"],
            "variante_demandee": demandee,
            "variante_attendue": cote["variante_attendue"],
            "marques_servies": [
                e["marque_servie"] for e in backend.journal_variante
            ],
        })
    for item in doc["items"]:
        ligne = {"id": item["id"], "discrimine": True,
                 "profils": {}}
        for cote in cotes:
            profil = _profil(reponses[cote["etiquette"]][item["id"]],
                             item["attendus"])
            ligne["profils"][cote["etiquette"]] = sorted(profil)
            if profil != {cote["variante_attendue"]}:
                ligne["discrimine"] = False
        if not ligne["discrimine"]:
            rapport["discrimine"] = False
        rapport["items"].append(ligne)
    return rapport


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Sonde discriminante de variante (chemin "
                    "API du banc) : joue le fichier de sonde "
                    "contre le serveur et rend le verdict.")
    ap.add_argument("--api-base", required=True,
                    help="URL de base du serveur (API compatible "
                         "OpenAI).")
    ap.add_argument("--api-model", default=None,
                    help="Modèle partagé servi, requis quand le "
                         "champ de variante n'est pas « model ».")
    ap.add_argument("--sonde", required=True,
                    help="Chemin du fichier de sonde (JSON).")
    ap.add_argument("--variante-base", required=True,
                    help="Valeur de variante du côté base.")
    ap.add_argument("--variante-mod", required=True,
                    help="Valeur de variante du côté modifié.")
    ap.add_argument("--champ-variante", default="model",
                    help="Champ de requête portant la variante "
                         "(défaut : model).")
    ap.add_argument("--champ-marque", default="model",
                    help="Champ de réponse portant la marque "
                         "servie (défaut : model).")
    ap.add_argument("--controle-base", action="store_true",
                    help="Contrôle base contre base : la "
                         "variante de base est demandée deux "
                         "fois, la seconde attendue comme la "
                         "modifiée ; le contrôle passe quand la "
                         "sonde ne discrimine pas.")
    ap.add_argument("--timeout", type=int, default=600,
                    help="Délai maximal d'une requête, en "
                         "secondes (défaut : 600).")
    ap.add_argument("--max-tokens", type=int, default=256,
                    help="Budget de génération par item de sonde "
                         "(défaut : 256).")
    ap.add_argument("--sortie", default=None,
                    help="Fichier où écrire aussi le rapport "
                         "JSON.")
    args = ap.parse_args(argv)
    if args.champ_variante != "model" and not args.api_model:
        print("ERREUR : --api-model est requis quand le champ "
              "de variante n'est pas « model ».", file=sys.stderr)
        return 2
    try:
        sonde = charger_sonde(args.sonde)
    except ErreurSondeVariante as e:
        print("ERREUR : %s" % e, file=sys.stderr)
        return 2
    if args.controle_base:
        cotes = [
            {"etiquette": "base",
             "variante_demandee": args.variante_base,
             "variante_attendue": args.variante_base},
            {"etiquette": "base (contrôle)",
             "variante_demandee": args.variante_base,
             "variante_attendue": args.variante_mod},
        ]
    else:
        cotes = [
            {"etiquette": "base",
             "variante_demandee": args.variante_base,
             "variante_attendue": args.variante_base},
            {"etiquette": "modifié",
             "variante_demandee": args.variante_mod,
             "variante_attendue": args.variante_mod},
        ]
    try:
        rapport = executer_sonde(
            args.api_base, args.api_model, sonde, cotes,
            champ_variante=args.champ_variante,
            champ_marque=args.champ_marque,
            timeout=args.timeout, max_tokens=args.max_tokens)
    except RuntimeError as e:
        print("ERREUR : %s" % e, file=sys.stderr)
        return 2
    rapport["controle_base_contre_base"] = bool(args.controle_base)
    texte = json.dumps(rapport, ensure_ascii=False, indent=2)
    print(texte)
    if args.sortie:
        try:
            with open(args.sortie, "w", encoding="utf-8") as f:
                f.write(texte + "\n")
        except OSError as e:
            print("ERREUR : rapport de sonde non écrit (%s) : %s"
                  % (args.sortie, e), file=sys.stderr)
            return 2
    if args.controle_base:
        return 0 if not rapport["discrimine"] else 1
    return 0 if rapport["discrimine"] else 1


if __name__ == "__main__":
    sys.exit(main())
