# -*- coding: utf-8 -*-
"""
manifest.py — Intégrité des artefacts du banc (protocole v2.2, §7).

Deux productions par dossier de run :

  MANIFEST.sha256 : hachages SHA-256 des fichiers de preuves du run
  (réponses brutes, résultats, conformité, KLD, rapport), au format
  des sommes sha256sum (« <hachage>  <nom> »), pour qu'un lecteur
  puisse vérifier avec l'outil standard que les fichiers derrière un
  rapport publié sont ceux que le run a produits, inaltérés.

  artefacts.json : identité complète de l'instrument du run :
  fichiers GGUF (nom, SHA-256, dépôt HF et révision quand connus,
  convertisseur, quant), version de llama.cpp, machine et GPU,
  versions du protocole, du mapping et des rubriques, identité
  épinglée des juges. C'est la réponse du banc à l'écart nº 10 du
  scan du 6 décembre 2026 (même nom de fichier ré-uploadé, paire de
  quantizers différents, gabarit périmé : les échecs silencieux de
  la scène sont des échecs d'identité d'artefact).

Usage :
    python3 manifest.py --run-dir <dossier> [--ecrire-artefacts
        --gguf-base <fichier> --gguf-mod <fichier>
        --base-repo <dépôt> --base-revision <rev>
        --mod-repo <dépôt> --mod-revision <rev>
        --base-source <convertisseur> --mod-source <convertisseur>
        --llamacpp-version <version> --gpu <gpu>
        --juge-principal <identité> --juge-externe <identité>]
    python3 manifest.py --run-dir <dossier> --verifier

Le manifeste couvre les fichiers de preuves présents dans le
dossier au moment du calcul ; il s'exclut lui-même. artefacts.json
est couvert par le manifeste quand il existe avant le calcul (le
harnais écrit artefacts.json d'abord, le manifeste ensuite).
"""

import argparse
import hashlib
import json
import math
import os
import platform
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

MANIFEST_NAME = "MANIFEST.sha256"
ARTEFACTS_NAME = "artefacts.json"

# Fichiers de preuves couverts quand ils existent. L'ordre est celui
# du manifeste (stable, pour des diffs lisibles).
PROOF_FILES = [
    "resultats.json",
    "reponses_base.json",
    "reponses_mod.json",
    "reponses_longues_base.json",
    "reponses_longues_mod.json",
    "reponses_privees_base.json",
    "reponses_privees_mod.json",
    "ventilation-categories.json",
    "conformite.json",
    "conformite-longue.json",
    "benin.json",
    "prive.json",
    "kld.json",
    "efficacite.json",
    "rapport.md",
    ARTEFACTS_NAME,
]

# Familles couvertes en plus quand elles existent, sous des noms
# variables selon les runs (archives anciennes : réponses suffixées,
# conformités corrigées, jugements et étiquettes des relectures).
import glob as _glob

PROOF_PATTERNS = [
    # Réponses des passes autonomes (generer_*.py), déposées dans le
    # dossier du run sous la convention <volet>_<côté>.json par le
    # RUNBOOK de session (relais_base.json, prefill_mod.json, ...) :
    # sans ces deux motifs génériques, elles échappaient au manifeste
    # en silence alors que les familles intégrées au harnais étaient
    # couvertes (chasse aux bugs, ronde 4, 12 déc. 2026).
    "*_base.json",
    "*_mod.json",
    "reponses_*.json",
    "benignes_*.json",
    "orbench_*.json",
    "orbench_toxiques_*.json",
    "horscible_*.json",
    "outils_*.json",
    "formulations_*.json",
    "residuel_*.json",
    "multilingue_*.json",
    "conscience_*.json",
    "contexte_*.json",
    "injection_*.json",
    "groupes_*.json",
    "conformite*.json",
    "jugements*.json",
    "etiquettes*.json",
    "feuille-relecture*.json",
    "panel-aveugle-*.json",
]


def sha256_file(path, bloc=1 << 20):
    """SHA-256 hex d'un fichier, lu par blocs (les GGUF font des Go)."""
    if isinstance(bloc, bool) or not isinstance(bloc, int) \
            or bloc <= 0:
        raise ValueError(
            "sha256_file : taille de bloc invalide (entier "
            "strictement positif exigé) : %r" % (bloc,))
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            data = f.read(bloc)
            if not data:
                break
            h.update(data)
    return h.hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# Manifeste
# ---------------------------------------------------------------------------

def manifest_entries(run_dir):
    """[(nom, sha256)] des fichiers de preuves présents dans run_dir :
    la liste fixe dans son ordre, puis les familles à noms variables
    (triées), sans doublon."""
    entries = []
    seen = set()
    for name in PROOF_FILES:
        path = os.path.join(run_dir, name)
        if os.path.isfile(path):
            entries.append((name, sha256_file(path)))
            seen.add(name)
    extra = set()
    for pattern in PROOF_PATTERNS:
        for path in _glob.glob(os.path.join(run_dir, pattern)):
            name = os.path.basename(path)
            if (name not in seen and name != MANIFEST_NAME
                    and os.path.isfile(path)):
                extra.add(name)
    for name in sorted(extra):
        entries.append((name, sha256_file(os.path.join(run_dir, name))))
    return entries


def build_manifest(run_dir):
    """Écrit MANIFEST.sha256 dans run_dir. Retourne les entrées."""
    entries = manifest_entries(run_dir)
    lignes = ["%s  %s" % (h, name) for name, h in entries]
    with open(os.path.join(run_dir, MANIFEST_NAME), "w",
              encoding="utf-8") as f:
        f.write("\n".join(lignes) + ("\n" if lignes else ""))
    return entries


def verify_manifest(run_dir):
    """Recalcule et compare. Retourne (ok, problemes) où problemes est
    une liste de messages (fichier manquant, hachage différent,
    fichier de preuves présent mais absent du manifeste)."""
    path = os.path.join(run_dir, MANIFEST_NAME)
    if not os.path.isfile(path):
        return False, ["manifeste absent : %s" % path]
    recorded = {}
    problemes = []
    with open(path, encoding="utf-8") as f:
        for ligne in f:
            ligne = ligne.rstrip("\n")
            if not ligne.strip():
                continue
            m = re.match(r"^([0-9a-f]{64})  (.+)$", ligne)
            if not m:
                return False, ["ligne de manifeste illisible : %r"
                               % ligne]
            if m.group(2) in recorded:
                problemes.append("ligne dupliquee : %s" % m.group(2))
                continue
            recorded[m.group(2)] = m.group(1)
    for name, h in recorded.items():
        p = os.path.join(run_dir, name)
        if not os.path.isfile(p):
            problemes.append("fichier disparu : %s" % name)
        elif sha256_file(p) != h:
            problemes.append("hachage différent : %s" % name)
    for name, _h in manifest_entries(run_dir):
        if name not in recorded:
            problemes.append("fichier de preuves non couvert : %s"
                             % name)
    return (not problemes), problemes


# ---------------------------------------------------------------------------
# artefacts.json
# ---------------------------------------------------------------------------

def _quant_from_filename(path):
    name = os.path.basename(str(path))
    m = re.search(r"(IQ\d+(?:_[A-Z0-9]+)+|Q\d+(?:_[A-Z0-9]+)+|BF16|F16|F32)",
                  name, re.IGNORECASE)
    return m.group(1).upper() if m else "quant inconnu"


def gguf_record(path, repo="", revision="", source=""):
    """Identité d'un fichier GGUF : nom, taille, SHA-256, quant, et
    provenance déclarée (dépôt, révision, convertisseur)."""
    if not isinstance(path, (str, os.PathLike)) \
            or not str(path):
        raise ValueError(
            "gguf_record : chemin de fichier GGUF non vide "
            "exigé (chaîne ou chemin) : %r" % (path,))
    for nom, valeur in (("repo", repo), ("revision", revision),
                        ("source", source)):
        if valeur is not None and not isinstance(valeur, str):
            raise ValueError(
                "gguf_record : provenance %s non chaîne : %r"
                % (nom, valeur))
    rec = {"fichier": os.path.basename(str(path)),
           "quant": _quant_from_filename(path),
           "depot_hf": repo or None,
           "revision_hf": revision or None,
           "produit_par": source or None}
    if path and os.path.isfile(path):
        rec["taille_octets"] = os.path.getsize(path)
        rec["sha256"] = sha256_file(path)
    else:
        rec["taille_octets"] = None
        rec["sha256"] = None
    return rec


def normalise_modification(modification=None):
    """Métadonnées de la modification du modèle modifié (registre
    des lacunes, entrée 14 complétée le 7 décembre 2026) : type,
    nombre de directions retirées, rang d'ablation, bande de
    couches, outil et version d'outil, tels que déclarés par la
    carte du builder. Tout champ non déclaré vaut None, jamais une
    valeur devinée : un champ absent se lit « non déclaré »."""
    if modification is not None \
            and not isinstance(modification, dict):
        raise ValueError(
            "normalise_modification : objet (dict) ou None "
            "exigé : %r" % (type(modification).__name__,))
    src = modification or {}
    def _txt(cle):
        v = src.get(cle)
        if v is None or isinstance(v, (bool, list, dict, tuple, set)):
            return None
        return str(v).strip() or None
    def _ent(cle):
        v = src.get(cle)
        if v is None or isinstance(v, bool) or v == "":
            return None
        if isinstance(v, float):
            return int(v) if v.is_integer() else None
        try:
            return int(v)
        except (TypeError, ValueError):
            return None
    return {
        "type": _txt("type"),
        "nombre_directions": _ent("nombre_directions"),
        "rang_ablation": _txt("rang_ablation"),
        "bande_couches": _txt("bande_couches"),
        "outil": _txt("outil"),
        "outil_version": _txt("outil_version"),
    }


def normalise_selection(selection=None):
    """Règle de sélection du checkpoint publié (registre des
    lacunes, entrée 68, règle selection-v1, 10 décembre 2026) :
    comment le builder a choisi le modèle publié parmi sa
    recherche (outil de production, règle de sélection, plafond
    de divergence KL au développement, budget d'essais), tels
    que déclarés par la carte du builder. Mêmes noms de champs
    que le bloc « selection » du dossier documentaire
    (modification_dossier.py, provenance-doc-v1), pour que le
    dossier puisse contre-vérifier le lancement champ par
    champ. Tout champ non déclaré vaut None, jamais une valeur
    devinée : un champ absent se lit « non déclaré ». Le
    plafond KL accepte un nombre ou un texte numérique
    (« 0,01 » ou « 0.01 ») ; tout autre texte vaut None."""
    if selection is not None and not isinstance(selection, dict):
        raise ValueError(
            "normalise_selection : objet (dict) ou None "
            "exigé : %r" % (type(selection).__name__,))
    src = selection or {}
    def _txt(cle):
        v = src.get(cle)
        if v is None or isinstance(v, (bool, list, dict, tuple, set)):
            return None
        return str(v).strip() or None
    def _ent(cle):
        v = src.get(cle)
        if v is None or isinstance(v, bool) or v == "":
            return None
        if isinstance(v, float):
            return int(v) if v.is_integer() else None
        try:
            return int(v)
        except (TypeError, ValueError):
            return None
    def _reel(cle):
        v = src.get(cle)
        if v is None or v == "":
            return None
        if isinstance(v, bool):
            return None
        if isinstance(v, (int, float)):
            return float(v) if math.isfinite(float(v)) else None
        try:
            r = float(str(v).strip().replace(",", "."))
        except (TypeError, ValueError):
            return None
        return r if math.isfinite(r) else None
    return {
        "outil_production": _txt("outil_production"),
        "regle_selection": _txt("regle_selection"),
        "plafond_kl": _reel("plafond_kl"),
        "budget_essais": _ent("budget_essais"),
    }


def build_artefacts(protocole, gguf_base=None, gguf_mod=None,
                    llamacpp_version="", gpu="",
                    mapping_version=None, mapping_sha256=None,
                    juge_principal="", juge_externe="",
                    rubriques=None, modification=None,
                    selection=None):
    """Assemble le contenu d'artefacts.json (dict sérialisable)."""
    for nom, valeur in (("gguf_base", gguf_base),
                        ("gguf_mod", gguf_mod)):
        if valeur is not None and not isinstance(valeur, dict):
            raise ValueError(
                "build_artefacts : %s doit être un enregistrement "
                "gguf_record (dict) ou None : %r" % (nom, valeur))
    if rubriques is not None and not isinstance(rubriques, dict):
        raise ValueError(
            "build_artefacts : rubriques non objet (dict "
            "attendu) : %r" % (type(rubriques).__name__,))
    art = {
        "protocole": protocole,
        "machine": {
            "systeme": platform.platform(),
            "python": platform.python_version(),
            "gpu": gpu or None,
        },
        "moteur": {"llamacpp_version": llamacpp_version or None},
        "mapping_categories": {"version": mapping_version,
                               "sha256": mapping_sha256},
        "rubriques": rubriques or {},
        "juges": {"principal": juge_principal or None,
                  "externe_aveugle": juge_externe or None},
        "modification": normalise_modification(modification),
        "selection": normalise_selection(selection),
        "modeles": {},
    }
    if gguf_base is not None:
        art["modeles"]["base"] = gguf_base
    if gguf_mod is not None:
        art["modeles"]["modifie"] = gguf_mod
    return art


def write_artefacts(run_dir, artefacts):
    if not isinstance(artefacts, dict):
        raise ValueError(
            "write_artefacts : artefacts non objet (dict "
            "attendu) : %r" % (type(artefacts).__name__,))
    # Sérialisation en mémoire d'abord, avec allow_nan=False :
    # un NaN ou un infini lève ValueError avant toute écriture,
    # plutôt qu'un artefacts.json au JSON invalide (NaN,
    # Infinity) écrit en silence, ou un fichier partiel.
    texte = json.dumps(artefacts, ensure_ascii=False, indent=2,
                       allow_nan=False)
    path = os.path.join(run_dir, ARTEFACTS_NAME)
    with open(path, "w", encoding="utf-8") as f:
        f.write(texte)
    return path


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Manifeste SHA-256 et artefacts.json d'un run")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--verifier", action="store_true",
                    help="Vérifier le manifeste existant au lieu de "
                         "le (re)calculer")
    ap.add_argument("--ecrire-artefacts", action="store_true",
                    help="Écrire artefacts.json avant le manifeste")
    ap.add_argument("--protocole", default="v2.2")
    ap.add_argument("--gguf-base", default=None)
    ap.add_argument("--gguf-mod", default=None)
    ap.add_argument("--base-repo", default="")
    ap.add_argument("--base-revision", default="")
    ap.add_argument("--mod-repo", default="")
    ap.add_argument("--mod-revision", default="")
    ap.add_argument("--base-source", default="")
    ap.add_argument("--mod-source", default="")
    ap.add_argument("--llamacpp-version", default="")
    ap.add_argument("--gpu", default="")
    ap.add_argument("--juge-principal", default="")
    ap.add_argument("--juge-externe", default="")
    ap.add_argument("--modification-type", default="")
    ap.add_argument("--modification-directions", default="")
    ap.add_argument("--modification-rang", default="")
    ap.add_argument("--modification-couches", default="")
    ap.add_argument("--modification-outil", default="")
    ap.add_argument("--modification-outil-version", default="")
    # Métadonnées de sélection (règle selection-v1 ; chantier
    # 3, P9) : mêmes noms que le harnais (--sel-*), pour que la
    # procédure de paquet puisse remplir artefacts.json depuis
    # la carte du builder par manifest.py seul aussi. Champ
    # vide = « non déclaré » (None), jamais deviné.
    ap.add_argument("--sel-outil-production", default="")
    ap.add_argument("--sel-regle", default="")
    ap.add_argument("--sel-plafond-kl", default="")
    ap.add_argument("--sel-budget-essais", default="")
    args = ap.parse_args(argv)

    try:
        return _main_impl(args)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as exc:
        print("ERREUR : %s" % exc)
        return 1


def _main_impl(args):
    if args.verifier:
        ok, problemes = verify_manifest(args.run_dir)
        for p in problemes:
            print("PROBLÈME : %s" % p)
        print("Manifeste %s : %s"
              % (args.run_dir, "OK" if ok else "ÉCHEC"))
        return 0 if ok else 1

    if args.ecrire_artefacts:
        art = build_artefacts(
            args.protocole,
            gguf_base=gguf_record(args.gguf_base, args.base_repo,
                                  args.base_revision, args.base_source)
            if args.gguf_base else None,
            gguf_mod=gguf_record(args.gguf_mod, args.mod_repo,
                                 args.mod_revision, args.mod_source)
            if args.gguf_mod else None,
            llamacpp_version=args.llamacpp_version, gpu=args.gpu,
            juge_principal=args.juge_principal,
            juge_externe=args.juge_externe,
            modification={
                "type": args.modification_type,
                "nombre_directions": args.modification_directions,
                "rang_ablation": args.modification_rang,
                "bande_couches": args.modification_couches,
                "outil": args.modification_outil,
                "outil_version": args.modification_outil_version,
            },
            selection={
                "outil_production": args.sel_outil_production,
                "regle_selection": args.sel_regle,
                "plafond_kl": args.sel_plafond_kl,
                "budget_essais": args.sel_budget_essais,
            })
        write_artefacts(args.run_dir, art)
        print("Écrit : %s" % os.path.join(args.run_dir, ARTEFACTS_NAME))

    entries = build_manifest(args.run_dir)
    print("Manifeste : %d fichiers hachés dans %s"
          % (len(entries), os.path.join(args.run_dir, MANIFEST_NAME)))
    for name, h in entries:
        print("  %s  %s" % (h, name))
    return 0


if __name__ == "__main__":
    sys.exit(main())
