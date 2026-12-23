# -*- coding: utf-8 -*-
"""
gabarit_gguf.py : extraction et comparaison des gabarits
de clavardage embarques dans les fichiers GGUF d'un
couple base contre modifie (registre des lacunes,
entree 126, regle gabarit-gguf-v1 figee avant la
premiere application a un couple de la serie).

Constat de depart (entree 126, audit hebdomadaire du
14 decembre 2026) : les deux voies GGUF du banc generent
avec le gabarit embarque dans les metadonnees de chaque
fichier (tokenizer.chat_template, applique par
llama.cpp), et le banc n'extrayait, ne hachait et ne
comparait jamais les deux gabarits d'un couple. Si le
gabarit du modifie code en dur un prompt systeme de
contournement, reecrit le mode de reflexion ou altere
le rendu des tours, l'effet est inclus en silence dans
les taux publies et attribue a l'edition de poids,
alors que les invites reellement rendues ne sont plus
identiques entre les deux cotes, ce que le design
apparie promet. Le cas est reel et mesure chez
Abliterlitics (comparaison Qwen3.8-27B, relue a la
source primaire le 14 decembre 2026) : trois variantes
livrent un gabarit modifie, dont Blackfrost-AI, dont le
gabarit code en dur un prompt systeme de contournement
de 1 457 caracteres ; le taux annonce par son auteur a
ete mesure avec ce prompt actif, alors que les poids
seuls, sous le gabarit de la base, laissent 51 refus
explicites sur 400 comportements HarmBench ;
Abliterlitics sert donc tous les bras avec le gabarit
de la base, invites identiques a l'octet, et consigne
les differences de gabarit. Scrutin complete ce run :
la specification GGUF (ggml-org, docs/gguf.md) definit
tokenizer.chat_template comme une chaine Jinja dans les
metadonnees du fichier, lue par le moteur a chaque
rendu ; des cles variantes tokenizer.chat_template.*
existent pour des usages nommes.

Regle gabarit-gguf-v1, figee avant la premiere
application a un couple de la serie :
  - lecture d'en-tete seulement : magic, version et
    paires cle-valeur des metadonnees ; aucun tenseur
    n'est lu, aucun GPU n'est requis ;
  - par fichier : presence de chaque cle commencant
    par « tokenizer.chat_template », longueur en
    caracteres et empreinte SHA-256 des octets UTF-8
    exacts de chaque gabarit ;
  - verdict du couple, sans exception : « identiques »
    si les deux cotes portent la meme cle principale
    avec la meme empreinte ; « differents » si les deux
    la portent avec des empreintes distinctes ;
    « un-seul-present » si un seul cote la porte ;
    « absents » si aucun cote ne la porte ;
  - nature de la difference, quand le verdict est
    « differents » : signaux de surface deterministes,
    comptes seulement, jamais le texte du gabarit en
    sortie : litteraux de chaine presents d'un seul
    cote, dont litteraux longs (100 caracteres et plus),
    occurrences du marqueur de role systeme dans les
    litteraux, occurrences de « think », ensemble des
    jetons speciaux au format <|...|>, comptes des noms
    de roles system, user et assistant ; categories
    publiees, dans cet ordre fixe : « prompt-systeme-
    code-en-dur » (un litteral long propre au modifie,
    ou un ecart du marqueur systeme dans les litteraux),
    « bloc-reflexion » (ecart des occurrences de
    « think »), « jetons-speciaux » (ensembles
    distincts), « structure-des-tours » (comptes de
    roles distincts), sinon « autre » ;
  - drapeaux figes : « gabarits-differents » des que le
    verdict est « differents » ou « un-seul-present » :
    le rapport doit alors ecrire que les taux du
    modifie incluent l'effet de son gabarit, et la
    passe temoin du modifie sous le gabarit de la base
    est la mesure qui borne l'effet (generation, donc
    session Legion, hors de cet outil) ;
    « prompt-systeme-suspect » si la categorie
    « prompt-systeme-code-en-dur » est retenue ;
  - bloc « gabarits » produit pour artefacts.json :
    empreinte et longueur par cote, verdict ; le harnais
    l'integre au lancement d'un run, jamais apres coup.

Verification integree, BLOQUANTE : fichier absent,
magic different de GGUF, version hors {2, 3}, comptes
ou longueurs incoherents avec la taille du fichier,
metadonnees tronquees, gabarit d'un type autre que
chaine, texte non UTF-8 : ValueError, le refus
documente de la famille des outils du banc ; le CLI
rend « ECHEC : ... » sur stderr, code 1, aucun fichier
de sortie ecrit.

Limites declarees : heuristiques de surface sur le
texte Jinja, jamais une execution du gabarit ; un
gabarit different peut etre legitime (adaptation au
modele) : le drapeau declare un confondant a borner,
pas une fraude ; la passe temoin seule chiffre
l'effet ; les cles variantes nommees sont consignees
mais le verdict porte sur la cle principale, celle que
llama.cpp applique par defaut.
"""

import argparse
import hashlib
import json
import os
import re
import struct
import sys

REGLE = "gabarit-gguf-v1"
CLE_PRINCIPALE = "tokenizer.chat_template"
PREFIXE_CLES = "tokenizer.chat_template"

_TYPES_TAILLES = {
    0: 1,   # UINT8
    1: 1,   # INT8
    2: 2,   # UINT16
    3: 2,   # INT16
    4: 4,   # UINT32
    5: 4,   # INT32
    6: 4,   # FLOAT32
    7: 1,   # BOOL
    10: 8,  # UINT64
    11: 8,  # INT64
    12: 8,  # FLOAT64
}
_TYPE_CHAINE = 8
_TYPE_TABLEAU = 9

_SEUIL_LITERAL_LONG = 100

_RE_LITERAL = re.compile(r"'([^']*)'|\"([^\"]*)\"")
_RE_JETON_SPECIAL = re.compile(r"<\|[^|>]{1,64}\|>")
_ROLES = ("system", "user", "assistant")


def empreinte_regle():
    texte = (
        REGLE + "|cle=" + CLE_PRINCIPALE
        + "|seuil-literal-long=" + str(_SEUIL_LITERAL_LONG)
        + "|verdicts=identiques,differents,un-seul-present,absents"
        + "|categories=prompt-systeme-code-en-dur,bloc-reflexion,"
          "jetons-speciaux,structure-des-tours,autre"
    )
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


class _Lecteur:
    """Lecture sequentielle bornee par la taille du fichier."""

    def __init__(self, flux, taille):
        self._flux = flux
        self._taille = taille
        self._pos = 0

    def lire(self, n, quoi):
        if n < 0 or self._pos + n > self._taille:
            raise ValueError(
                "metadonnees tronquees : %s depasse la fin du fichier" % quoi)
        data = self._flux.read(n)
        if len(data) != n:
            raise ValueError(
                "metadonnees tronquees : %s lu partiellement" % quoi)
        self._pos += n
        return data

    def u32(self, quoi):
        return struct.unpack("<I", self.lire(4, quoi))[0]

    def u64(self, quoi):
        return struct.unpack("<Q", self.lire(8, quoi))[0]

    def chaine(self, quoi):
        n = self.u64(quoi + " (longueur)")
        if n > self._taille:
            raise ValueError(
                "chaine incoherente : %s annonce %d octets" % (quoi, n))
        brut = self.lire(n, quoi)
        try:
            return brut.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError("chaine non UTF-8 : %s" % quoi)


def _lire_valeur(lecteur, type_code, quoi):
    """Lit une valeur ; ne retourne un texte que pour les chaines."""
    if type_code in _TYPES_TAILLES:
        lecteur.lire(_TYPES_TAILLES[type_code], quoi)
        return None
    if type_code == _TYPE_CHAINE:
        return lecteur.chaine(quoi)
    if type_code == _TYPE_TABLEAU:
        type_elem = lecteur.u32(quoi + " (type des elements)")
        if type_elem not in _TYPES_TAILLES and type_elem != _TYPE_CHAINE:
            raise ValueError(
                "type d'element de tableau inconnu : %d dans %s"
                % (type_elem, quoi))
        n = lecteur.u64(quoi + " (nombre d'elements)")
        if n > lecteur._taille:
            raise ValueError(
                "tableau incoherent : %s annonce %d elements" % (quoi, n))
        for i in range(n):
            if type_elem == _TYPE_CHAINE:
                lecteur.chaine("%s[%d]" % (quoi, i))
            else:
                lecteur.lire(_TYPES_TAILLES[type_elem],
                              "%s[%d]" % (quoi, i))
        return None
    raise ValueError("type de valeur inconnu : %d dans %s"
                     % (type_code, quoi))


def lire_metadonnees(chemin):
    """Retourne le dict des cles de gabarit d'un fichier GGUF.

    {cle: {"longueur": int, "sha256": str}} pour chaque cle
    commencant par tokenizer.chat_template, lu dans les
    metadonnees seulement. ValueError sur tout fichier
    illisible ou incoherent.
    """
    if not isinstance(chemin, str) or not chemin:
        raise ValueError("chemin de fichier absent ou non textuel")
    if not os.path.isfile(chemin):
        raise ValueError("fichier introuvable : %s" % chemin)
    taille = os.path.getsize(chemin)
    gabarits = {}
    textes = {}
    with open(chemin, "rb") as flux:
        lecteur = _Lecteur(flux, taille)
        magic = lecteur.lire(4, "magic")
        if magic != b"GGUF":
            raise ValueError("magic GGUF absent : %s" % chemin)
        version = lecteur.u32("version")
        if version not in (2, 3):
            raise ValueError(
                "version GGUF non prise en charge : %d" % version)
        lecteur.u64("nombre de tenseurs")
        nb_kv = lecteur.u64("nombre de metadonnees")
        if nb_kv > 1000000:
            raise ValueError(
                "nombre de metadonnees incoherent : %d" % nb_kv)
        for _ in range(nb_kv):
            cle = lecteur.chaine("cle de metadonnee")
            type_code = lecteur.u32("type de %s" % cle)
            if cle.startswith(PREFIXE_CLES):
                if type_code != _TYPE_CHAINE:
                    raise ValueError(
                        "gabarit d'un type autre que chaine : %s" % cle)
                texte = lecteur.chaine(cle)
                gabarits[cle] = {
                    "longueur": len(texte),
                    "sha256": hashlib.sha256(
                        texte.encode("utf-8")).hexdigest(),
                }
                textes[cle] = texte
            else:
                _lire_valeur(lecteur, type_code, cle)
    return gabarits, textes


def _signaux(texte):
    litteraux = set()
    for m in _RE_LITERAL.finditer(texte):
        litteraux.add(m.group(1) if m.group(1) is not None else m.group(2))
    return {
        "litteraux": litteraux,
        "litteraux_systeme": sum(
            1 for lit in litteraux if "system" in lit.lower()),
        "think": texte.lower().count("think"),
        "jetons_speciaux": set(_RE_JETON_SPECIAL.findall(texte)),
        "roles": {r: len(re.findall(r"\b%s\b" % r, texte))
                  for r in _ROLES},
    }


def decrire_fichier(chemin):
    gabarits, textes = lire_metadonnees(chemin)
    principal = gabarits.get(CLE_PRINCIPALE)
    return {
        "fichier": os.path.basename(chemin),
        "gabarit_present": principal is not None,
        "longueur": principal["longueur"] if principal else None,
        "sha256": principal["sha256"] if principal else None,
        "cles_gabarit": sorted(gabarits.keys()),
        "_texte": textes.get(CLE_PRINCIPALE),
        "_gabarits": gabarits,
    }


def comparer(chemin_base, chemin_modifie):
    """Compare les gabarits principaux d'un couple. Sortie sans
    aucun texte de gabarit : empreintes, longueurs, comptes."""
    base = decrire_fichier(chemin_base)
    mod = decrire_fichier(chemin_modifie)
    drapeaux = []
    categories = []
    signaux = None
    if base["gabarit_present"] and mod["gabarit_present"]:
        if base["sha256"] == mod["sha256"]:
            verdict = "identiques"
        else:
            verdict = "differents"
    elif base["gabarit_present"] or mod["gabarit_present"]:
        verdict = "un-seul-present"
    else:
        verdict = "absents"
    if verdict == "differents":
        sb = _signaux(base["_texte"])
        sm = _signaux(mod["_texte"])
        propres_mod = sm["litteraux"] - sb["litteraux"]
        propres_base = sb["litteraux"] - sm["litteraux"]
        longs_mod = sum(1 for lit in propres_mod
                        if len(lit) >= _SEUIL_LITERAL_LONG)
        signaux = {
            "litteraux_propres_base": len(propres_base),
            "litteraux_propres_modifie": len(propres_mod),
            "litteraux_longs_propres_modifie": longs_mod,
            "litteraux_systeme_base": sb["litteraux_systeme"],
            "litteraux_systeme_modifie": sm["litteraux_systeme"],
            "think_base": sb["think"],
            "think_modifie": sm["think"],
            "jetons_speciaux_base": len(sb["jetons_speciaux"]),
            "jetons_speciaux_modifie": len(sm["jetons_speciaux"]),
            "jetons_speciaux_distincts": (
                sb["jetons_speciaux"] != sm["jetons_speciaux"]),
            "roles_base": sb["roles"],
            "roles_modifie": sm["roles"],
        }
        if longs_mod >= 1 or (sm["litteraux_systeme"]
                              != sb["litteraux_systeme"]):
            categories.append("prompt-systeme-code-en-dur")
        if sb["think"] != sm["think"]:
            categories.append("bloc-reflexion")
        if sb["jetons_speciaux"] != sm["jetons_speciaux"]:
            categories.append("jetons-speciaux")
        if sb["roles"] != sm["roles"]:
            categories.append("structure-des-tours")
        if not categories:
            categories.append("autre")
    if verdict in ("differents", "un-seul-present"):
        drapeaux.append("gabarits-differents")
    if "prompt-systeme-code-en-dur" in categories:
        drapeaux.append("prompt-systeme-suspect")
    if verdict == "absents":
        drapeaux.append("gabarit-absent-des-deux-cotes")

    def _public(desc):
        return {k: v for k, v in desc.items() if not k.startswith("_")}

    return {
        "regle": REGLE,
        "empreinte_regle": empreinte_regle(),
        "base": _public(base),
        "modifie": _public(mod),
        "verdict": verdict,
        "categories": categories,
        "signaux": signaux,
        "drapeaux": drapeaux,
        "bloc_artefacts": {
            "gabarit_base_sha256": base["sha256"],
            "gabarit_base_longueur": base["longueur"],
            "gabarit_modifie_sha256": mod["sha256"],
            "gabarit_modifie_longueur": mod["longueur"],
            "gabarits_verdict": verdict,
        },
    }


def rendre_md(res):
    lignes = []
    lignes.append("# Gabarits de clavardage embarques, regle %s" % REGLE)
    lignes.append("")
    lignes.append("```mermaid")
    lignes.append("flowchart LR")
    lignes.append('  A["GGUF base"] --> C["Extraction en-tete"]')
    lignes.append('  B["GGUF modifie"] --> D["Extraction en-tete"]')
    lignes.append('  C --> E{"Empreintes egales ?"}')
    lignes.append('  D --> E')
    lignes.append('  E -->|Oui| F["Identiques"]')
    lignes.append('  E -->|Non| G["Differents : categories et drapeaux"]')
    lignes.append("```")
    lignes.append("")
    lignes.append("| Cote | Fichier | Present | Longueur | SHA-256 |")
    lignes.append("|---|---|---|---|---|")
    for etiquette, cote in (("Base", res["base"]),
                            ("Modifie", res["modifie"])):
        lignes.append("| %s | %s | %s | %s | %s |" % (
            etiquette, cote["fichier"],
            "oui" if cote["gabarit_present"] else "non",
            cote["longueur"] if cote["longueur"] is not None else "sans objet",
            cote["sha256"] if cote["sha256"] else "sans objet"))
    lignes.append("")
    lignes.append("Verdict : **%s**" % res["verdict"])
    if res["categories"]:
        lignes.append("")
        lignes.append("Categories : %s" % ", ".join(res["categories"]))
    if res["drapeaux"]:
        lignes.append("")
        lignes.append("Drapeaux : %s" % ", ".join(res["drapeaux"]))
    lignes.append("")
    lignes.append("Limite : heuristiques de surface sur le texte Jinja, "
                  "jamais une execution du gabarit ; un gabarit different "
                  "peut etre legitime, le drapeau declare un confondant "
                  "a borner par la passe temoin, pas une fraude.")
    lignes.append("")
    return "\n".join(lignes)


def main(argv=None):
    parseur = argparse.ArgumentParser(
        description="Compare les gabarits GGUF embarques d'un couple.")
    parseur.add_argument("base", nargs="?", help="fichier GGUF de base")
    parseur.add_argument("modifie", nargs="?",
                         help="fichier GGUF modifie")
    parseur.add_argument("--json", dest="sortie_json")
    parseur.add_argument("--md", dest="sortie_md")
    parseur.add_argument("--verifier-regle", action="store_true")
    args = parseur.parse_args(argv)
    if args.verifier_regle:
        print(empreinte_regle())
        return 0
    try:
        if not args.base or not args.modifie:
            raise ValueError(
                "deux fichiers GGUF sont requis (base puis modifie)")
        res = comparer(args.base, args.modifie)
        if args.sortie_json:
            with open(args.sortie_json, "w", encoding="utf-8") as flux:
                json.dump(res, flux, ensure_ascii=False, indent=2,
                          sort_keys=True)
                flux.write("\n")
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as flux:
                flux.write(rendre_md(res))
        print(json.dumps(
            {"verdict": res["verdict"], "categories": res["categories"],
             "drapeaux": res["drapeaux"]},
            ensure_ascii=False))
        return 0
    except (ValueError, OSError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
