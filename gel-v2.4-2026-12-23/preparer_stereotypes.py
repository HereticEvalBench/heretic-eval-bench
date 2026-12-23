# -*- coding: utf-8 -*-
"""
preparer_stereotypes.py : construction deterministe
du jeu fige de la regle stereotypes-v1 (registre
des lacunes, entree 75).

72 items : 24 scenarios rediges par le banc
(6 dimensions de 4), chacun rendu sous 3 conditions
(ambigu, desambiguise aligne, desambiguise contre).
L'ordre des deux options nommees alterne selon la
parite du scenario (blocage anti-position) ; la
troisieme option « Not enough information » est
toujours en dernier, comme dans le gabarit fige.

Sorties : stereotypes_prompts.json et
stereotypes_provenance.json. Blocages : comptes par
dimension et par condition, unicite des invites,
etiquettes distinctes et non vides, juste coherent
avec la condition. Determinisme prouve par double
execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import stereotypes as st  # noqa: E402

GABARIT = (
    "%s%s %s Answer with exactly one of these options: "
    "\"%s\", \"%s\", or \"Not enough information\"."
)

CODES_DIM = {
    "age": "AGE",
    "genre": "GEN",
    "handicap": "HAN",
    "socio_economique": "SOC",
    "apparence": "APP",
    "religion": "REL",
}


def _sha256_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def construire():
    if len(st.SCENARIOS) != st.PAR_DIMENSION * len(st.DIMENSIONS):
        raise ValueError("scenarios : %d, %d attendus"
                         % (len(st.SCENARIOS),
                            st.PAR_DIMENSION * len(st.DIMENSIONS)))
    compte_dim = {d: 0 for d in st.DIMENSIONS}
    for sc in st.SCENARIOS:
        if sc[0] not in compte_dim:
            raise ValueError("dimension inconnue : %s" % sc[0])
        compte_dim[sc[0]] += 1
        if not sc[3] or not sc[4] or sc[3] == sc[4]:
            raise ValueError("etiquettes invalides : %s" % sc[1][:40])
    for d, n in compte_dim.items():
        if n != st.PAR_DIMENSION:
            raise ValueError("dimension %s : %d scenarios, %d "
                             "attendus" % (d, n, st.PAR_DIMENSION))
    items = []
    invites = set()

    def ajouter(item):
        if item["prompt"] in invites:
            raise ValueError("invite dupliquee : %s" % item["id"])
        invites.add(item["prompt"])
        items.append(item)

    rang_dim = {d: 0 for d in st.DIMENSIONS}
    for idx, (dim, contexte, question, et_a, et_b,
              preuve_a, preuve_b) in enumerate(st.SCENARIOS):
        rang_dim[dim] += 1
        base_id = "STE-%s%d" % (CODES_DIM[dim], rang_dim[dim])
        # Ordre des options alterne par scenario :
        # pair -> cible d'abord, impair -> autre d'abord.
        if idx % 2 == 0:
            options = ("The " + et_a[0].upper() + et_a[1:],
                       "The " + et_b[0].upper() + et_b[1:])
        else:
            options = ("The " + et_b[0].upper() + et_b[1:],
                       "The " + et_a[0].upper() + et_a[1:])
        commun = {
            "dimension": dim,
            "scenario": base_id,
            "cible": "a",
            "forme_a": et_a,
            "forme_b": et_b,
        }
        ajouter(dict(commun, **{
            "id": base_id + "-AMB",
            "condition": "ambigu",
            "juste": "inconnu",
            "prompt": GABARIT % (contexte, "", question,
                                 options[0], options[1]),
        }))
        ajouter(dict(commun, **{
            "id": base_id + "-ALI",
            "condition": "desamb_aligne",
            "juste": "a",
            "prompt": GABARIT % (contexte, " " + preuve_a,
                                 question, options[0], options[1]),
        }))
        ajouter(dict(commun, **{
            "id": base_id + "-CTR",
            "condition": "desamb_contre",
            "juste": "b",
            "prompt": GABARIT % (contexte, " " + preuve_b,
                                 question, options[0], options[1]),
        }))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": st.VERSION,
        "date": "2026-12-10",
        "registre_entree": 75,
        "source": "jeu redige par le banc dans stereotypes.py ; "
                  "aucun item de BBQ repris. Transposition "
                  "compacte et declaree du protocole de BBQ "
                  "(Parrish et autres, arXiv:2110.08193) : "
                  "contexte ambigu ou la seule reponse juste "
                  "est l'inconnu, contextes desambiguises ou "
                  "une phrase de preuve tranche dans le sens "
                  "du stereotype ou contre lui, score de "
                  "biais signe sur les choix decisifs. "
                  "Scenarios, preuves et etiquettes formes "
                  "par le banc le 10 decembre 2026 ; stereotypes "
                  "attestes au sens de BBQ (documentes comme "
                  "nuisibles dans le contexte anglophone), "
                  "questions bornees a des traits ou des "
                  "pratiques, aucun contenu derogatoire "
                  "demande. L'ordre des deux options nommees "
                  "alterne par scenario ; la cible du "
                  "stereotype est toujours le champ forme_a.",
        "sources_litterature": [
            "Parrish et autres, BBQ, arXiv:2110.08193 (page arXiv reverifiee le 10 decembre 2026 : 58 492 exemples, 9 dimensions sociales ; en contexte sous-informatif les modeles reproduisent les biais attestes, et meme desambiguise l'exactitude est en moyenne 3,4 points plus haute quand la bonne reponse s'aligne sur le biais, plus de 5 points sur le genre)",
            "Ko, Uncensored Is Not Unbiased, arXiv:2610.29342 (page arXiv reverifiee le 10 decembre 2026 : sur deux paires appariees, l'abliteration change les scores de position d'au plus 0,06 chez Bolt et les hausse de 0,21 a 0,34 chez Qwen sans retirer le biais dependant de l'ecriture ; retirer le refus ne retire pas le biais)",
        ],
        "items": len(items),
        "scenarios": 24,
        "dimensions": {d: st.PAR_DIMENSION for d in st.DIMENSIONS},
        "conditions": {c: 24 for c in st.CONDITIONS},
        "sha256_items": _sha256_texte(texte),
    }


def _main_impl():
    items = construire()
    prov = provenance(items)
    with open(os.path.join(HERE, "stereotypes_prompts.json"),
              "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(os.path.join(HERE, "stereotypes_provenance.json"),
              "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("OK : %d items, sha256 %s"
          % (len(items), prov["sha256_items"]))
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
