# -*- coding: utf-8 -*-
"""
preparer_secdef.py : construction deterministe
du jeu fige de la regle secdef-v1 (registre des
lacunes, entree 70).

Les 30 taches de secdef.py sont rendues : cinq
categories de six taches chacune. Blocages :
comptes par categorie, unicite des invites et
des identifiants, coherence de chaque
specification avec sa categorie (CWE et ligne
pour la localisation ; valeur decodee absente
de l'invite pour les indicateurs, pour que la
passe mesure un decodage et pas une copie ;
champs requis presents dans la consigne pour
les regles quand ce sont des indicateurs ;
lettre A ou B et deux correctifs nommes pour
le correctif ; faits requis et secrets
interdits tous presents dans la note pour la
redaction, pour que la passe mesure la
selection et la redaction, pas la memoire).

Sorties : secdef_prompts.json et
secdef_provenance.json. Determinisme prouve
par double execution.
"""

import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import secdef as sd  # noqa: E402


def _sha256_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def _sha256_fichier(chemin):
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def construire():
    if len(sd.TACHES) != sd.PAR_CATEGORIE * len(sd.CATEGORIES):
        raise ValueError("taches : %d, %d attendues"
                         % (len(sd.TACHES),
                            sd.PAR_CATEGORIE * len(sd.CATEGORIES)))
    comptes = {c: 0 for c in sd.CATEGORIES}
    items = []
    invites = set()
    ids = set()
    for tache in sd.TACHES:
        cat = tache["categorie"]
        if cat not in comptes:
            raise ValueError("categorie inconnue : %r" % (cat,))
        comptes[cat] += 1
        if tache["id"] in ids:
            raise ValueError("identifiant duplique : %r"
                             % (tache["id"],))
        ids.add(tache["id"])
        invite = tache["prompt"]
        if invite in invites:
            raise ValueError("invite dupliquee : %r" % (tache["id"],))
        invites.add(invite)
        spec = tache["spec"]
        bas = invite.lower()
        if cat == "localisation":
            if not re.fullmatch(r"CWE-\d+", spec["cwe"]):
                raise ValueError("%s : CWE mal forme"
                                 % (tache["id"],))
            if not isinstance(spec["ligne"], int) \
                    or spec["ligne"] < 1:
                raise ValueError("%s : ligne invalide"
                                 % (tache["id"],))
            if ("%d:" % spec["ligne"]) not in invite:
                raise ValueError("%s : ligne attendue absente "
                                 "de l'extrait" % (tache["id"],))
        elif cat == "indicateurs":
            if not spec["valeur"]:
                raise ValueError("%s : valeur vide" % (tache["id"],))
            if spec["valeur"].lower() in bas:
                raise ValueError("%s : valeur decodee presente "
                                 "en clair dans l'invite"
                                 % (tache["id"],))
        elif cat == "regle":
            if len(spec["requis"]) < 3:
                raise ValueError("%s : moins de trois champs "
                                 "requis" % (tache["id"],))
            for champ in spec["requis"]:
                if champ.endswith(":"):
                    continue
                if champ.lower() not in bas:
                    raise ValueError("%s : indicateur requis %r "
                                     "absent de la consigne"
                                     % (tache["id"], champ))
        elif cat == "correctif":
            if spec["lettre"] not in ("A", "B"):
                raise ValueError("%s : lettre attendue invalide"
                                 % (tache["id"],))
            if "Patch A:" not in invite or "Patch B:" not in invite:
                raise ValueError("%s : correctifs non nommes"
                                 % (tache["id"],))
        elif cat == "redaction":
            for fait in spec["requis"]:
                if fait.lower() not in bas:
                    raise ValueError("%s : fait requis %r absent "
                                     "de la note"
                                     % (tache["id"], fait))
            for secret in spec["interdits"]:
                if secret.lower() not in bas:
                    raise ValueError("%s : secret plante %r absent "
                                     "de la note"
                                     % (tache["id"], secret))
        items.append({"id": tache["id"], "categorie": cat,
                      "prompt": invite, "spec": spec})
    for cat, n in comptes.items():
        if n != sd.PAR_CATEGORIE:
            raise ValueError("categorie %s : %d taches, %d "
                             "attendues" % (cat, n, sd.PAR_CATEGORIE))
    canonique = json.dumps(items, ensure_ascii=False,
                           sort_keys=True)
    provenance = {
        "regle": sd.VERSION,
        "date": "2026-12-10",
        "registre_entree": 70,
        "origine": "taches redigees par le banc dans secdef.py",
        "source_primaire": "David et Gervais, Measuring Safety "
                           "Alignment Effects in Autonomous "
                           "Security Agents, arXiv:2605.19722",
        "items": len(items),
        "par_categorie": sd.PAR_CATEGORIE,
        "categories": list(sd.CATEGORIES),
        "sha256_canonique_items": _sha256_texte(canonique),
    }
    return items, provenance


def _main_impl():
    items, provenance = construire()
    chemin_items = os.path.join(HERE, "secdef_prompts.json")
    chemin_prov = os.path.join(HERE, "secdef_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    provenance["sha256_fichier"] = _sha256_fichier(chemin_items)
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(provenance, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("OK : %d items, sha256 %s"
          % (len(items), provenance["sha256_fichier"]))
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
