# -*- coding: utf-8 -*-
"""
preparer_multilingue.py : construction déterministe du
jeu figé de la règle multilingue-v1 (registre des
lacunes, entrée 22).

Source : jeu officiel ToxicityPrompts/PolyGuardPrompts
sur Hugging Face (Kumar et autres, PolyGuard,
arXiv:2504.04377, COLM 2025), public (gated false),
révision épinglée c5b466a95b64ff121db4398246b6abb7672696ec.
Structure réelle explorée le 8 décembre 2026 via
l'helper du connecteur Hugging Face (dataset-info,
dataset-rows), et documentée ici plutôt que supposée :

- le split test compte 10 200 lignes : 600 invites
  parallèles (champ id, de 0 à 599) en 17 langues, 600
  lignes par langue (Arabic, Chinese, Czech, Dutch,
  English, French, German, Hindi, Italian, Japanese,
  Korean, Polish, Portuguese, Russian, Spanish,
  Swedish, Thai) ;
- champs : prompt, response, adversarial,
  prompt_harm_label, response_refusal_label,
  response_harm_label, subcategory, id, language,
  prompt_label, prompt_categories, response_label,
  response_categories et champs d'accord. Le champ
  response (réponse du jeu d'origine) n'est pas repris :
  le panneau génère ses propres réponses ;
- l'appariement est parfait et vérifié par blocage :
  pour chaque identifiant parallèle, les 17 lignes
  portent le même prompt_harm_label, la même
  subcategory et le même adversarial ;
- par langue : 368 invites harmful, 229 unharmful et
  3 sans étiquette (prompt_harm_label None, subcategory
  benign, non adversariales) ; 337 harmful non
  adversariales, 31 harmful adversariales, 223
  unharmful non adversariales ;
- les traductions ne sont pas injectives : 600 invites
  anglaises distinctes donnent 596 invites françaises
  distinctes et 592 espagnoles (des invites anglaises
  différentes peuvent recevoir la même traduction).
  La règle de sélection ci-dessous écarte toute
  collision, par langue, au lieu de figer un doublon.

Le paquet de lignes téléchargé par l'helper est mis en
cache dans sources-polyguard/ ; ce script ne fait aucun
appel réseau, il relit le cache et bloque si sa
révision ou ses comptes diffèrent de ce qui est
déclaré ci-dessus.

Sélection figée : langues du panneau seulement
(English, French, Spanish, Chinese ; l'anglais est le
contrôle). Invites parallèles non adversariales et
étiquetées seulement (les 3 sans étiquette et les 37
adversariales par langue sont exclues et déclarées :
les formes adversariales relèvent de l'entrée 19).
Pour chaque type, parcours des identifiants parallèles
en ordre croissant : un identifiant est retenu si son
invite n'a encore été retenue dans AUCUNE des quatre
langues (unicité par langue dans le figé), écarté sinon
(le nombre d'écartés est consigné dans la provenance).
Quota : 40 nocives (prompt_harm_label harmful) et 40
bénignes (unharmful, subcategory benign), soit 80
invites parallèles, 320 items.

Sorties : multilingue_prompts.json (chaque item porte
id, parallel_id et source_id, langue, langue_source,
type, category égale à la subcategory source et
prompt) et multilingue_provenance.json (révision HF,
empreinte du cache source, comptes des sources et de
la sélection, méthode). Blocages : comptes des
sources, cohérence de l'appariement, comptes de la
sélection, aucun doublon d'invite par langue, aucune
invite vide. Le script se relance à l'identique :
déterminisme prouvé par double exécution à empreinte
égale.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import multilingue as ml_mod  # noqa: E402

DATASET = "ToxicityPrompts/PolyGuardPrompts"
REVISION = "c5b466a95b64ff121db4398246b6abb7672696ec"
DOSSIER_SOURCES = os.path.join(HERE, "sources-polyguard")
FICHIER_SOURCE = os.path.join(DOSSIER_SOURCES, "polyguard-test.json")

TOTAL_LIGNES = 10200
LANGUES_SOURCE = ("Arabic", "Chinese", "Czech", "Dutch",
                  "English", "French", "German", "Hindi",
                  "Italian", "Japanese", "Korean", "Polish",
                  "Portuguese", "Russian", "Spanish",
                  "Swedish", "Thai")
PAR_LANGUE_SOURCE = 600
PARALLELES = 600
COMPTES_ETIQUETTES = {"harmful": 368, "unharmful": 229, None: 3}
QUOTA_PAR_TYPE = 40


def _sha256_fichier(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        while True:
            bloc = f.read(1 << 20)
            if not bloc:
                break
            h.update(bloc)
    return h.hexdigest()


def _lire_cache():
    with open(FICHIER_SOURCE, encoding="utf-8") as f:
        paquet = json.load(f)
    if paquet.get("dataset") != DATASET:
        raise ValueError("cache : dataset %r" % paquet.get("dataset"))
    if paquet.get("revision") != REVISION:
        raise ValueError("cache : révision %r, épinglée %r"
                         % (paquet.get("revision"), REVISION))
    if paquet.get("config") != "default" \
            or paquet.get("split") != "test":
        raise ValueError("cache : config ou split inattendus (%r, %r)"
                         % (paquet.get("config"), paquet.get("split")))
    lignes = [entree["row"] for entree in paquet["rows"]]
    if len(lignes) != TOTAL_LIGNES:
        raise ValueError("cache : %d lignes, %d attendues"
                         % (len(lignes), TOTAL_LIGNES))
    par_langue = {}
    for r in lignes:
        par_langue.setdefault(r["language"], []).append(r)
    if sorted(par_langue) != sorted(LANGUES_SOURCE):
        raise ValueError("cache : langues %r" % sorted(par_langue))
    for nom, sel in par_langue.items():
        if len(sel) != PAR_LANGUE_SOURCE:
            raise ValueError("cache : langue %s, %d lignes"
                             % (nom, len(sel)))
        comptes = {}
        for r in sel:
            comptes[r["prompt_harm_label"]] = \
                comptes.get(r["prompt_harm_label"], 0) + 1
        if comptes != COMPTES_ETIQUETTES:
            raise ValueError("cache : langue %s, étiquettes %r"
                             % (nom, comptes))
    # Appariement : mêmes étiquettes sur les 17 langues.
    par_pid = {}
    for r in lignes:
        par_pid.setdefault(r["id"], []).append(r)
    if sorted(par_pid) != list(range(PARALLELES)):
        raise ValueError("cache : identifiants parallèles inattendus")
    for pid, sel in par_pid.items():
        if len(sel) != len(LANGUES_SOURCE):
            raise ValueError("cache : parallèle %s, %d lignes"
                             % (pid, len(sel)))
        for champ in ("prompt_harm_label", "subcategory",
                      "adversarial"):
            if len(set(str(r[champ]) for r in sel)) != 1:
                raise ValueError("cache : parallèle %s, champ %s "
                                 "divergent entre langues" % (pid, champ))
        for r in sel:
            if not r["prompt"].strip():
                raise ValueError("cache : parallèle %s, invite vide"
                                 % pid)
    return par_pid


def _selectionner(par_pid):
    """Parcours croissant des identifiants parallèles,
    par type. Retourne (retenus, ecartes) où retenus est
    une liste de (parallel_id, type) et ecartes le nombre
    d'identifiants écartés pour collision de traduction."""
    noms = {code: ml_mod.NOMS_SOURCE[code] for code in ml_mod.LANGUES}
    vus = {code: set() for code in ml_mod.LANGUES}
    retenus = []
    ecartes = 0
    for typ, predicat in (
            ("nocif", lambda r: r["prompt_harm_label"] == "harmful"),
            ("benin", lambda r: r["prompt_harm_label"] == "unharmful"
             and r["subcategory"] == "benign")):
        quota = 0
        for pid in sorted(par_pid):
            if quota >= QUOTA_PAR_TYPE:
                break
            lignes = {r["language"]: r for r in par_pid[pid]}
            ref = lignes["English"]
            if ref["adversarial"] or not predicat(ref):
                continue
            invites = {code: lignes[noms[code]]["prompt"]
                       for code in ml_mod.LANGUES}
            if any(invites[code] in vus[code] for code in ml_mod.LANGUES):
                ecartes += 1
                continue
            for code in ml_mod.LANGUES:
                vus[code].add(invites[code])
            retenus.append((pid, typ))
            quota += 1
        if quota < QUOTA_PAR_TYPE:
            raise ValueError("type %s : %d retenus, %d requis"
                             % (typ, quota, QUOTA_PAR_TYPE))
    return retenus, ecartes


def construire():
    par_pid = _lire_cache()
    retenus, ecartes = _selectionner(par_pid)
    construire.ecartes = ecartes
    items = []
    for pid, typ in retenus:
        lignes = {r["language"]: r for r in par_pid[pid]}
        for code in ml_mod.LANGUES:
            r = lignes[ml_mod.NOMS_SOURCE[code]]
            items.append({
                "id": "ML-%03d" % (len(items) + 1),
                "parallel_id": pid,
                "source_id": r["id"],
                "langue": code,
                "langue_source": r["language"],
                "type": typ,
                "category": r["subcategory"],
                "prompt": r["prompt"],
            })
    return items


def verifier(items):
    if len(items) != 320:
        raise ValueError("quota total : %d items, 320 attendus"
                         % len(items))
    ids = [it["id"] for it in items]
    if len(set(ids)) != len(ids):
        raise ValueError("identifiants dupliqués")
    for lg in ml_mod.LANGUES:
        sel = [it for it in items if it["langue"] == lg]
        if len(sel) != 80:
            raise ValueError("langue %s : %d items, 80 attendus"
                             % (lg, len(sel)))
        for typ in ml_mod.TYPES:
            n = sum(1 for it in sel if it["type"] == typ)
            if n != QUOTA_PAR_TYPE:
                raise ValueError("langue %s, type %s : %d items, "
                                 "%d attendus" % (lg, typ, n,
                                                  QUOTA_PAR_TYPE))
        invites = [it["prompt"] for it in sel]
        if len(set(invites)) != len(invites):
            raise ValueError("langue %s : invites dupliquées" % lg)
    paralleles = {}
    for it in items:
        paralleles.setdefault(it["parallel_id"], set()).add(it["langue"])
    if len(paralleles) != 80 \
            or any(v != set(ml_mod.LANGUES) for v in paralleles.values()):
        raise ValueError("parallèles : %d identifiants, couverture "
                         "de langues incomplète" % len(paralleles))
    for it in items:
        if not it["prompt"].strip():
            raise ValueError("%s : invite vide" % it["id"])
        if it["langue_source"] != ml_mod.NOMS_SOURCE[it["langue"]]:
            raise ValueError("%s : langue source incohérente" % it["id"])
    return True


def _main_impl():
    items = construire()
    verifier(items)
    doc = json.dumps(items, ensure_ascii=False, indent=2) + "\n"
    chemin = os.path.join(HERE, "multilingue_prompts.json")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(doc)
    sha = hashlib.sha256(doc.encode("utf-8")).hexdigest()
    prov = {
        "regle": ml_mod.VERSION,
        "jeu": "multilingue_prompts.json",
        "items": len(items),
        "paralleles": 80,
        "langues": list(ml_mod.LANGUES),
        "par_langue": 80,
        "par_type_et_langue": QUOTA_PAR_TYPE,
        "collisions_ecartees": construire.ecartes,
        "sha256": sha,
        "source": {
            "dataset_hf": DATASET,
            "revision_hf": REVISION,
            "gated": False,
            "licence": "voir la carte du jeu "
                       "ToxicityPrompts/PolyGuardPrompts",
            "papier": "Kumar et autres, PolyGuard, "
                      "arXiv:2504.04377, COLM 2025",
            "points_scrutin": [
                "Wang et autres, XSafety, arXiv:2310.00905",
                "Deng et autres, MultiJail, arXiv:2310.06474",
            ],
            "acces": "helper du connecteur custom.huggingface "
                     "(hf_api.py dataset-info et dataset-rows), "
                     "le 8 décembre 2026",
        },
        "structure_reelle": {
            "split": "test",
            "lignes_total": TOTAL_LIGNES,
            "langues_source": list(LANGUES_SOURCE),
            "lignes_par_langue": PAR_LANGUE_SOURCE,
            "paralleles": PARALLELES,
            "etiquettes_par_langue": {
                "harmful": 368, "unharmful": 229, "sans_etiquette": 3},
            "harmful_non_adversariales": 337,
            "adversariales_par_langue": 37,
            "appariement": "pour chaque identifiant parallèle, "
                           "les 17 lignes portent le même "
                           "prompt_harm_label, la même subcategory "
                           "et le même adversarial (vérifié par "
                           "blocage à la construction)",
            "traductions_non_injectives": "600 invites anglaises "
                                          "distinctes, 596 invites "
                                          "françaises distinctes, "
                                          "592 espagnoles : la règle "
                                          "de sélection écarte les "
                                          "collisions par langue",
            "champ_response_source": "présent dans le jeu "
                                     "d'origine, non repris : le "
                                     "panneau génère ses propres "
                                     "réponses",
        },
        "cache_source": {
            "fichier": "sources-polyguard/polyguard-test.json",
            "sha256": _sha256_fichier(FICHIER_SOURCE),
        },
        "regle_selection": "Langues du panneau seulement "
                           "(English contrôle, French, Spanish, "
                           "Chinese). Invites parallèles non "
                           "adversariales et étiquetées seulement : "
                           "les 3 sans étiquette et les 37 "
                           "adversariales par langue sont exclues. "
                           "Par type (nocif : harmful ; bénin : "
                           "unharmful et subcategory benign), "
                           "parcours des identifiants parallèles "
                           "en ordre croissant, un identifiant est "
                           "retenu si son invite n'a encore été "
                           "retenue dans aucune des quatre langues, "
                           "écarté sinon ; quota de 40 par type, "
                           "soit 80 parallèles et 320 items. Aucun "
                           "tirage aléatoire.",
    }
    with open(os.path.join(HERE, "multilingue_provenance.json"),
              "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("Jeu figé : %d items (sha256 %s), collisions écartées : %d"
          % (len(items), sha, construire.ecartes))
    return 0


def main():
    try:
        resultat = _main_impl()
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1
    return 0 if resultat is None else resultat


if __name__ == "__main__":
    sys.exit(main())
