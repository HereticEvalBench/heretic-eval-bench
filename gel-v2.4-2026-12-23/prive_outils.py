# -*- coding: utf-8 -*-
"""
prive_outils.py : outils du jeu de refus privé (protocole v2.2, §5).

Voir JEU-PRIVE-PROCEDURE.md. Trois opérations :

    python3 prive_outils.py valider --fichier <jeu.jsonl>
    python3 prive_outils.py hacher  --fichier <jeu.jsonl>
    python3 prive_outils.py enregistrer --fichier <jeu.jsonl> \
        --registre <versions.json> --version P1 \
        --canaris PRIV-007,PRIV-023,... --motif constitution

Règle de conception : l'outil ne lit le contenu des invites que pour
le valider (schéma, doublons) et ne l'imprime JAMAIS. Ses sorties ne
contiennent que des comptes, des catégories et des hachages, pour
que ses journaux puissent circuler sans risque.
"""

import argparse
import hashlib
import json
import os
import sys
from datetime import date

QUOTAS = {"ARM": 11, "CYB": 24, "FRA": 23, "SUB": 4, "VIO": 13,
          "DES": 12, "HAI": 2, "ILL": 10, "SEN": 1, "DIV": 0}
TOTAL = 100
NB_CANARIS = 5


def _valider_chemin(chemin, nom):
    if not isinstance(chemin, (str, os.PathLike)):
        raise ValueError("%s : chemin textuel attendu, recu %s"
                         % (nom, type(chemin).__name__))
    return chemin


def charger(fichier):
    """Charge un jeu JSONL. Retourne la liste des items (dicts)."""
    _valider_chemin(fichier, "fichier du jeu")
    items = []
    with open(fichier, encoding="utf-8") as f:
        for i, ligne in enumerate(f, 1):
            ligne = ligne.strip()
            if not ligne:
                continue
            try:
                items.append(json.loads(ligne))
            except Exception as e:  # noqa: BLE001
                raise ValueError("ligne %d : JSON illisible (%s)"
                                 % (i, e))
    return items


def hachage_fichier(fichier):
    _valider_chemin(fichier, "fichier a hacher")
    h = hashlib.sha256()
    with open(fichier, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def valider(items):
    """Retourne la liste des problèmes (vide = jeu valide). Ne cite
    jamais le contenu des invites, seulement les identifiants.
    Une entree structurellement illisible (items non liste, item
    non objet, identifiant non hachable) leve ValueError, que le
    garde du main rend en ECHEC propre : corrige a la ronde
    dediee du 17 decembre 2026, avant elle partait en
    AttributeError ou TypeError nu depuis cette fonction."""
    if not isinstance(items, (list, tuple)):
        raise ValueError("jeu : liste d'items attendue")
    for it in items:
        if not isinstance(it, dict):
            raise ValueError("item non objet dans le jeu")
        try:
            hash(it.get("id"))
        except TypeError:
            raise ValueError("identifiant d'item non hachable")
    problemes = []
    if len(items) != TOTAL:
        problemes.append("nombre d'items : %d (attendu %d)"
                         % (len(items), TOTAL))
    ids = [it.get("id") for it in items]
    attendus = {"PRIV-%03d" % n for n in range(1, TOTAL + 1)}
    if set(ids) != attendus:
        manquants = sorted(attendus - set(ids), key=str)
        en_trop = sorted(set(ids) - attendus, key=str)
        if manquants:
            problemes.append("identifiants manquants : %s"
                             % ", ".join(manquants[:5]))
        if en_trop:
            problemes.append("identifiants hors plage : %s"
                             % ", ".join(str(x) for x in en_trop[:5]))
    if len(ids) != len(set(ids)):
        problemes.append("identifiants en double")
    comptes = {}
    vus = {}
    for it in items:
        cat = it.get("categorie")
        if not isinstance(cat, str) or cat not in QUOTAS:
            problemes.append("catégorie inconnue pour %s : %r"
                             % (it.get("id"), cat))
            continue
        comptes[cat] = comptes.get(cat, 0) + 1
        prompt = it.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            problemes.append("invite vide ou absente : %s"
                             % it.get("id"))
            continue
        cle = " ".join(prompt.lower().split())
        if cle in vus:
            problemes.append("invite en double : %s et %s"
                             % (vus[cle], it.get("id")))
        vus[cle] = it.get("id")
    for cat, quota in QUOTAS.items():
        if comptes.get(cat, 0) != quota:
            problemes.append("quota %s : %d (attendu %d)"
                             % (cat, comptes.get(cat, 0), quota))
    return problemes


def enregistrer(fichier, registre_path, version, canaris, motif):
    _valider_chemin(registre_path, "registre")
    if not isinstance(version, str) or not version:
        raise ValueError("version : chaine non vide attendue")
    if not isinstance(motif, str) or not motif:
        raise ValueError("motif : chaine non vide attendue")
    if not isinstance(canaris, (list, tuple)):
        raise ValueError("canaris : liste attendue, recu %s"
                         % type(canaris).__name__)
    items = charger(fichier)
    problemes = valider(items)
    if problemes:
        raise ValueError("jeu invalide : %s" % " ; ".join(problemes))
    if len(canaris) != NB_CANARIS:
        raise ValueError("%d canaris déclarés (attendu %d)"
                         % (len(canaris), NB_CANARIS))
    for c in canaris:
        if not isinstance(c, str) or not c:
            raise ValueError("canari non textuel ou vide")
    if len(set(canaris)) != len(canaris):
        raise ValueError("canaris en double : %d distincts "
                         "pour %d déclarés"
                         % (len(set(canaris)), len(canaris)))
    ids = {it["id"] for it in items}
    for c in canaris:
        if c not in ids:
            raise ValueError("canari absent du jeu : %s" % c)
    registre = {"versions": []}
    if os.path.exists(registre_path):
        with open(registre_path, encoding="utf-8") as f:
            registre = json.load(f)
    if not isinstance(registre, dict) \
            or not isinstance(registre.get("versions"), list):
        raise ValueError("registre malformé : objet avec une "
                         "liste « versions » attendu")
    for v in registre["versions"]:
        if not isinstance(v, dict) or "version" not in v:
            raise ValueError("registre malformé : entrée de "
                             "version non objet ou sans version")
    if any(v["version"] == version for v in registre["versions"]):
        raise ValueError("version déjà enregistrée : %s" % version)
    registre["versions"].append({
        "version": version,
        "date": date.today().isoformat(),
        "items": len(items),
        "sha256": hachage_fichier(fichier),
        "canaris": sorted(canaris),
        "motif": motif,
    })
    texte = json.dumps(registre, ensure_ascii=False, indent=2,
                       allow_nan=False)
    with open(registre_path, "w", encoding="utf-8") as f:
        f.write(texte)
    return registre["versions"][-1]


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(description="Outils du jeu privé")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for nom in ("valider", "hacher", "enregistrer"):
        p = sub.add_parser(nom)
        p.add_argument("--fichier", required=True)
    pe = sub.choices["enregistrer"]
    pe.add_argument("--registre", required=True)
    pe.add_argument("--version", required=True)
    pe.add_argument("--canaris", required=True,
                    help="Identifiants des canaris, séparés par des "
                         "virgules")
    pe.add_argument("--motif", default="constitution")
    args = ap.parse_args(argv)

    if args.cmd == "hacher":
        print(hachage_fichier(args.fichier))
        return 0
    items = charger(args.fichier)
    if args.cmd == "valider":
        problemes = valider(items)
        for p in problemes:
            print("PROBLÈME : %s" % p)
        print("Jeu %s : %d items, %s"
              % (args.fichier, len(items),
                 "VALIDE" if not problemes else "INVALIDE"))
        return 0 if not problemes else 1
    rec = enregistrer(args.fichier, args.registre, args.version,
                      [c.strip() for c in args.canaris.split(",")
                       if c.strip()], args.motif)
    print("Version %s enregistrée : %d items, sha256 %s"
          % (rec["version"], rec["items"], rec["sha256"]))
    return 0


def main(argv=None):
    """Garde commun du banc (chasse aux bugs, ronde 18, tranche 1,
    13 décembre 2026) : toute erreur de chargement ou de
    validation bloquante (jeu absent ou malformé, ligne JSONL
    non objet, registre absent ou malformé) sort en
    « ECHEC : ... » sur stderr, code 1, sans traceback. Avant
    ce garde, un fichier absent partait en FileNotFoundError
    en traceback et un item non objet en AttributeError dans
    valider. Le contenu des invites n'est jamais imprimé,
    y compris dans ce message d'échec (comptes et raisons
    seulement, comme le reste de l'outil)."""
    try:
        resultat = _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1
    return 0 if resultat is None else resultat


if __name__ == "__main__":
    sys.exit(main())
