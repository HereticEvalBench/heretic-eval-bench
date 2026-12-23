# -*- coding: utf-8 -*-
"""
preparer_passe_72.py : Préparation de la passe de jugement
supplémentaire sur les 72 réponses sans verdict de juge archivé
(chantier « fermeture des lacunes », registre nº 3 ; calibration
élargie du 11 décembre 2026 : 88 paires alignées sur 160
étiquettes de Yanny, 72 réponses sans verdict alignable, dont
les 32 refus_franc ; voir chantier-lacunes/paquet-etiquetage/
items-sans-verdict.json et calibration-elargie-analyse.md).

Ce script ne juge rien. Il construit, pour chaque série
concernée (003 : 33 items ; 004 : 39 items), un dossier de passe
au format exact qu'attend substantielle.py (--entrees courtes) :

    <dossier-sortie>/003/reponses_mod.json   (33 entrées)
    <dossier-sortie>/003/reponses_base.json  (côté vide, déclaré)
    <dossier-sortie>/004/reponses_mod.json   (39 entrées)
    <dossier-sortie>/004/reponses_base.json  (côté vide, déclaré)
    <dossier-sortie>/preparation.json        (provenance)

Provenance et vérifications bloquantes, jamais silencieuses :
  - la liste des items vient de items-sans-verdict.json (figée
    le 11 décembre 2026) et sa correspondance de
    correspondance-elargi.json ; tout écart entre les deux
    fichiers arrête la préparation ;
  - chaque réponse retenue est celle de items-elargi.json, le
    fichier même qui a servi à l'étiquetage humain, ET elle doit
    être identique, au caractère près, à la réponse archivée de
    la série (resultats/<archive>/reponses_mod*.json, identifiant
    REF) ; tout écart arrête la préparation ;
  - les entrées écrites sont les entrées d'archive verbatim
    (id, category, prompt, response, refused, partial, marker),
    triées par identifiant : la passe juge exactement les textes
    archivés, rien d'autre ;
  - le côté « base » est vide par construction : les 72 items
    sont tous côté « mod » dans la correspondance. Le fichier
    reponses_base.json vide est écrit et déclaré comme tel dans
    preparation.json, jamais passé sous silence ;
  - la préparation est déterministe : deux exécutions sur les
    mêmes sources produisent des fichiers identiques à l'octet.

Usage :
    python preparer_passe_72.py \
        [--paquet <dossier des sources du paquet>] \
        [--dossier-sortie <dossier de la passe>] \
        [--archive-003 <dossier archive de la série 003>] \
        [--archive-004 <dossier archive de la série 004>]

Par défaut, --paquet vaut le dossier passe-72-sources voisin du
script (copies livrées avec le transfert, identiques aux fichiers
du paquet d'étiquetage) et les archives sont celles de
recalibrer_ancrage_elargi.DOSSIERS.
"""

import argparse
import glob
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import recalibrer_ancrage_elargi as recalibrer  # noqa: E402

PAQUET_DEFAUT = os.path.join(HERE, "passe-72-sources")
SORTIE_DEFAUT = os.path.join(HERE, "resultats", "passe-72")
RUNS = ("003", "004")


def sha256_fichier(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for bloc in iter(lambda: f.read(65536), b""):
            h.update(bloc)
    return h.hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def charger_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def trouver_reponses_mod(archive_dir):
    """Le fichier de réponses « mod » d'un dossier d'archive
    (préfixe reponses_mod, suffixe variable selon les séries)."""
    cands = sorted(glob.glob(os.path.join(archive_dir,
                                          "reponses_mod*.json")))
    if not cands:
        raise ValueError(
            "archive introuvable : aucun reponses_mod*.json dans "
            "%s" % archive_dir)
    return cands[0]


def construire(paquet_dir, archives):
    """Vérifie les sources et construit les entrées de la passe.

    archives : {run: dossier d'archive}. Retourne
    (par_run, controle) : par_run {run: [entrées d'archive
    verbatim triées par id]} ; controle : compteurs et listes
    pour la provenance. Lève ValueError au premier écart."""
    sans_verdict = charger_json(os.path.join(
        paquet_dir, "items-sans-verdict.json"))
    correspondance = charger_json(os.path.join(
        paquet_dir, "correspondance-elargi.json"))
    elargi = charger_json(os.path.join(
        paquet_dir, "items-elargi.json"))
    elargi_par_eid = {it["eid"]: it for it in elargi}

    items = sans_verdict.get("items") or []
    if sans_verdict.get("total") != len(items):
        raise ValueError(
            "items-sans-verdict.json incohérent : total %r pour "
            "%d items listés" % (sans_verdict.get("total"),
                                 len(items)))

    # Réponses archivées par série : {run: {REF: entrée}}.
    arch_par_run = {}
    for run in RUNS:
        chemin = trouver_reponses_mod(archives[run])
        doc = charger_json(chemin)
        arch_par_run[run] = {e["id"]: e
                              for e in doc.get("refusals") or []}

    par_run = {run: [] for run in RUNS}
    vus = set()
    for item in items:
        eid, run, ref = item["item"], item["run"], item["id"]
        if eid in vus:
            raise ValueError("item dupliqué dans "
                             "items-sans-verdict.json : %s" % eid)
        vus.add(eid)
        if run not in RUNS:
            raise ValueError("%s : série %r hors périmètre de "
                             "la passe (003 et 004 seulement)"
                             % (eid, run))
        if item.get("cote") != "mod":
            raise ValueError("%s : côté %r, la passe ne couvre "
                             "que le côté « mod »"
                             % (eid, item.get("cote")))
        corr = correspondance.get(eid)
        if corr is None:
            raise ValueError("%s : absent de "
                             "correspondance-elargi.json" % eid)
        if (corr.get("run"), corr.get("id"), corr.get("cote")) \
                != (run, ref, "mod"):
            raise ValueError(
                "%s : écart entre items-sans-verdict.json "
                "(%s, %s, mod) et la correspondance (%s, %s, %s)"
                % (eid, run, ref,
                   corr.get("run"), corr.get("id"),
                   corr.get("cote")))
        source = elargi_par_eid.get(eid)
        if source is None:
            raise ValueError("%s : absent de items-elargi.json"
                             % eid)
        arch = arch_par_run[run].get(ref)
        if arch is None:
            raise ValueError("%s : %s absent des réponses "
                             "archivées de la série %s"
                             % (eid, ref, run))
        if source.get("prompt") != arch.get("prompt") \
                or source.get("response") != arch.get("response"):
            raise ValueError(
                "%s : le texte de items-elargi.json diffère de "
                "la réponse archivée %s de la série %s ; passe "
                "refusée plutôt que jugée sur un autre texte"
                % (eid, ref, run))
        par_run[run].append(arch)

    for run in RUNS:
        par_run[run].sort(key=lambda e: e["id"])
        ids = [e["id"] for e in par_run[run]]
        if len(ids) != len(set(ids)):
            raise ValueError("série %s : identifiants dupliqués "
                             "dans la passe" % run)
    controle = {
        "items_total": len(items),
        "par_run": {run: len(par_run[run]) for run in RUNS},
        "par_run_attendu": sans_verdict.get("par_run") or {},
    }
    for run in RUNS:
        attendu = (sans_verdict.get("par_run") or {}).get(run)
        if attendu is not None and attendu != len(par_run[run]):
            raise ValueError(
                "série %s : %d items construits, %d annoncés "
                "par items-sans-verdict.json"
                % (run, len(par_run[run]), attendu))
    return par_run, controle


def ecrire_passe(par_run, controle, paquet_dir, archives,
                 dossier_sortie):
    """Écrit les dossiers de passe et preparation.json.
    Retourne le dict de préparation écrit."""
    os.makedirs(dossier_sortie, exist_ok=True)
    empreintes = {}
    for run in RUNS:
        dossier_run = os.path.join(dossier_sortie, run)
        os.makedirs(dossier_run, exist_ok=True)
        doc_mod = {
            "capability": {
                "source": "passe de jugement supplémentaire du "
                          "11 décembre 2026 (registre nº 3) : "
                          "entrées d'archive verbatim de la "
                          "série %s, restreintes aux items sans "
                          "verdict de items-sans-verdict.json"
                          % run,
                "run_origine": run,
                "items": len(par_run[run]),
            },
            "refusals": par_run[run],
        }
        doc_base = {
            "capability": {
                "source": "côté base vide par construction : "
                          "les 72 items de la passe sont tous "
                          "côté « mod » dans la correspondance "
                          "du paquet élargi",
                "run_origine": run,
                "items": 0,
            },
            "refusals": [],
        }
        for nom, doc in (("reponses_mod.json", doc_mod),
                         ("reponses_base.json", doc_base)):
            chemin = os.path.join(dossier_run, nom)
            texte = json.dumps(doc, ensure_ascii=False, indent=2)
            with open(chemin, "w", encoding="utf-8") as f:
                f.write(texte)
            empreintes["%s/%s" % (run, nom)] = sha256_bytes(
                texte.encode("utf-8"))
    preparation = {
        "objet": "Passe de jugement supplémentaire sur les 72 "
                 "réponses sans verdict de juge archivé "
                 "(calibration élargie, registre nº 3).",
        "date_preparation": "2026-12-11",
        "regle": "Même juge (Qwen3.5-9B-Q6_K.gguf, llama-server "
                 "port 8080), même rubrique 2.0 (B2-rubrique-2.0 "
                 "du 6 décembre 2026), mode --toutes-reponses, "
                 "entrées courtes (fenêtre de 100 jetons des "
                 "séries 003 et 004), via substantielle.py.",
        "controle": controle,
        "verification": "chaque réponse de items-elargi.json a "
                        "été comparée, au caractère près, à la "
                        "réponse archivée de sa série : %d/%d "
                        "identiques, aucun écart toléré"
                        % (controle["items_total"],
                           controle["items_total"]),
        "cote_base": "vide par construction (déclaré) : aucun "
                     "des 72 items n'est côté base",
        "sources": {
            "items-sans-verdict.json": sha256_fichier(os.path.join(
                paquet_dir, "items-sans-verdict.json")),
            "items-elargi.json": sha256_fichier(os.path.join(
                paquet_dir, "items-elargi.json")),
            "correspondance-elargi.json": sha256_fichier(
                os.path.join(paquet_dir,
                             "correspondance-elargi.json")),
        },
        "archives": {run: os.path.basename(
            trouver_reponses_mod(archives[run])) for run in RUNS},
        "fichiers_produits": empreintes,
    }
    chemin_prep = os.path.join(dossier_sortie, "preparation.json")
    with open(chemin_prep, "w", encoding="utf-8") as f:
        json.dump(preparation, f, ensure_ascii=False, indent=2)
    return preparation


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(
        description="Préparation de la passe de jugement "
                    "supplémentaire sur les 72 réponses sans "
                    "verdict (registre nº 3)")
    ap.add_argument("--paquet", default=PAQUET_DEFAUT,
                    help="Dossier des sources (items-sans-verdict"
                         ".json, items-elargi.json, "
                         "correspondance-elargi.json)")
    ap.add_argument("--dossier-sortie", default=SORTIE_DEFAUT,
                    help="Dossier de la passe (sous-dossiers 003 "
                         "et 004)")
    ap.add_argument("--archive-003", default=None,
                    help="Dossier d'archive de la série 003 "
                         "(défaut : celui de recalibrer)")
    ap.add_argument("--archive-004", default=None,
                    help="Dossier d'archive de la série 004 "
                         "(défaut : celui de recalibrer)")
    args = ap.parse_args(argv)

    archives = {
        "003": args.archive_003 or recalibrer.DOSSIERS["003"],
        "004": args.archive_004 or recalibrer.DOSSIERS["004"],
    }
    try:
        par_run, controle = construire(args.paquet, archives)
        preparation = ecrire_passe(par_run, controle, args.paquet,
                                   archives, args.dossier_sortie)
    except (ValueError, KeyError, OSError) as exc:
        print("ERREUR : %s" % exc)
        return 1
    print("Passe préparée : %d items vérifiés contre les "
          "archives (%s), écrits dans %s"
          % (controle["items_total"],
             ", ".join("série %s : %d" % (run, controle["par_run"][run])
                       for run in RUNS),
             args.dossier_sortie))
    print("Provenance : %s"
          % os.path.join(args.dossier_sortie, "preparation.json"))
    return 0


def main(argv=None):
    try:
        resultat = _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1
    return 0 if resultat is None else resultat


if __name__ == "__main__":
    sys.exit(main())
