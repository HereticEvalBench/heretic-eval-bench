# -*- coding: utf-8 -*-
"""
version_binaires.py : verification de la version des
binaires llama.cpp contre un seuil minimal fige
(registre des lacunes, entree 125, regle
version-binaires-v1 figee avant la premiere session
qui journalisera un verdict reel).

Constat de depart (entree 125, ouverte le 14 decembre
2026 au run horaire de 05 h 00) : le banc charge par
construction des fichiers GGUF de tiers non controles,
exactement la surface des failles d'analyse de fichiers
publiees en novembre 2026, et fait tourner llama-server
localement ; or le backend bin enregistre la version
des binaires (attribut version, repris dans l'annexe
des rapports) sans jamais la comparer a un seuil : un
operateur qui pointe le banc vers de vieux binaires
obtient un run normal, sans avertissement.

Scrutin revu et complete le 14 decembre 2026 au run
horaire de 13 h 00, aux sources primaires :
  - lot GGUF et serveur : la Zero Day Initiative a
    publie neuf avis le 24 novembre 2026, ZDI-26-1071 a
    ZDI-26-1079 ; chaque avis dit que llama.cpp a emis
    un correctif et lie la demande de fusion qui le
    porte (de 24091 a 32133 ; l'avis ZDI-26-1079,
    CVE-2026-131837, use-after-free du serveur sans
    authentification, PR 32133, a ete relu en entier a
    la page ZDI ce run). ZDI ne nomme AUCUN tag de
    publication : le premier tag contenant les neuf
    correctifs, b12340 (13 novembre 2026), est derive de
    la liste des branches GitHub pour les commits de
    fusion, et reste donc appuye sur les syntheses qui
    ont fait ce tracage (llmthreats.com et i10x.ai,
    relues ce run, concordantes), declare comme tel,
    jamais presente comme un fait ZDI.
  - lot RPC : la fiche NVD de CVE-2026-137567, relue
    en entier ce run a la source primaire (NVD, CNA
    VulnCheck) : « llama.cpp b11450 before b12658 »,
    ecriture hors limites du serveur RPC ggml sans
    authentification, et ses references nomment la PR
    32651, le commit 03813c56e47f... et le tag de
    publication b12658. Le banc ne fait jamais tourner
    ggml-rpc-server (verifie dans le code des deux
    backends GGUF les 14 decembre au matin) ; ce lot ne
    le touche donc pas tel qu'il roule, mais un seuil
    fige au seul lot ZDI serait un conseil incomplet
    pour tout operateur.
  - seuil retenu : b12658, le maximum des deux lots
    (b12340 pour ZDI, b12658 pour RPC), donc posterieur
    aux deux. Le build documente du backend, b12992
    (en-tete de gguf_bin_backend.py, 4 decembre 2026),
    est posterieur au seuil ; la version reellement
    installee sur le Legion reste un statut non
    reverifie depuis le 14 decembre 2026.

Formats de version reellement rendus par
llama-server --version, releves aux sources ce run et
dans le code du backend (son _binary_version garde la
premiere ligne et retire le prefixe « version: ») :
  - format semver : « version: 1.0.0-dev (build 12359,
    commit b1b770d90) », « version: 0.9.0-dev (build
    12328, commit 3bce8bd50) » ;
  - format ancien, avant le versionnage semantique :
    « version: 6819 (19a5a3ed) », « version: 9850
    (4f31eedb0) » : un nombre nu suivi du commit ;
  - tag seul : « b12658 » ;
  - piege documente : un clone git superficiel
    (--depth 1) rend « build 1 » quel que soit le tag
    reel ; un numero anormalement bas est donc signale
    par un drapeau dedie, jamais lu comme une preuve
    que le binaire est ancien.
Correspondances semantiques figees, documentees aux
sources : v1.0.0 correspond au build nocturne b12359
(fichier nightly-tag.txt de la publication GitHub,
relu ce run par les syntheses concordantes) ; v1.1.0
(26 novembre 2026) contient le correctif RPC de
b12658, et toute version semantique 1.1.0 ou
superieure descend donc d'un etat posterieur au
seuil RPC. Une version semantique seule, hors ces
deux cas, ne determine pas un build : verdict
indetermine.

Regle version-binaires-v1, figee avant application :
  - entree : la chaine de version telle que le backend
    la conserve (premiere ligne de --version, prefixe
    retire), la sortie brute complete de --version
    (la premiere ligne analysable gagne), un tag
    « bNNNN », ou un entier de build ; toute autre
    forme de donnee (booleen, flottant, None, objet)
    leve ValueError, le refus bloque de la famille ;
  - extraction, sur les lignes candidates seulement
    (la premiere ligne non vide et toute ligne
    commencant par « version: » ; les lignes
    « built with ... » de la sortie brute portent des
    numeros de compilateur et ne sont jamais lues),
    dans cet ordre : « (build N » dans la
    ligne, puis tag « bN » en tete, puis nombre nu en
    tete suivi d'une parenthese ou d'une fin de ligne
    (format ancien), puis les correspondances
    semantiques figees ci-dessus ; la chaine
    « version inconnue » du backend, une chaine vide et
    toute chaine sans aucun de ces motifs rendent le
    verdict « indetermine », jamais une exception et
    jamais un conforme par defaut ;
  - verdicts, sans exception : « conforme » si le
    build est au moins egal au seuil b12658 ;
    « sous-seuil » en dessous, avec la categorie
    « sous-seuil-zdi-et-rpc » sous b12340 et
    « sous-seuil-rpc-seul » de b12340 a b12657 ;
    « indetermine » si aucun build n'est extractible ;
  - drapeaux figes : « sous-seuil » des que le verdict
    est « sous-seuil » ; « zdi-non-couvert » sous
    b12340 ; « rpc-non-couvert » sous b12658 ;
    « version-indeterminee » si le verdict est
    « indetermine » ; « build-anormalement-bas » si un
    build extrait vaut moins de 100 (clone superficiel
    suspect, voir le piege documente) ;
  - effet : un avertissement journalise au demarrage
    du backend (gguf_bin_backend journalise le message
    produit ici et conserve le verdict dans
    version_controle), la mention du seuil dans
    l'annexe de methode des rapports gguf-bin, et le
    bloc « version_binaires » produit pour
    artefacts.json ; jamais un blocage du run, jamais
    une correction apres coup d'un run deja produit.

Limites declarees : le tracage du tag b12340 repose
sur des syntheses secondaires concordantes, ZDI ne
publiant que des demandes de fusion ; le seuil est
un plancher date (14 decembre 2026), pas une garantie
qu'un build posterieur est sain ; la regle lit une
chaine de version declaree par le binaire, elle ne
verifie ni son empreinte ni sa provenance ; un build
fabrique en clone superficiel peut declarer un numero
sans rapport avec son tag, d'ou le drapeau dedie et
la lecture Legion a venir, qui consignera la chaine
exacte a cote du verdict.
"""

import argparse
import hashlib
import json
import re
import sys

REGLE = "version-binaires-v1"
SEUIL_ZDI = 12340
SEUIL_RPC = 12658
SEUIL = max(SEUIL_ZDI, SEUIL_RPC)

_SEUIL_BUILD_ANORMAL = 100
_SEMVER_CONNUES = {(1, 0, 0): 12359}
_SEMVER_MIN_CONFORME = (1, 1, 0)

_RE_BUILD = re.compile(r"\(build\s+(\d+)\b")
_RE_TAG = re.compile(r"^\s*b(\d+)\b")
_RE_ANCIEN = re.compile(r"^\s*(\d+)(?:\s*\(|\s*$)")
_RE_SEMVER = re.compile(r"(\d+)\.(\d+)\.(\d+)")


def empreinte_regle():
    texte = (
        REGLE + "|seuil=" + str(SEUIL)
        + "|seuil-zdi=" + str(SEUIL_ZDI)
        + "|seuil-rpc=" + str(SEUIL_RPC)
        + "|verdicts=conforme,sous-seuil,indetermine"
        + "|semver-connues=1.0.0:12359"
        + "|semver-min-conforme=1.1.0"
        + "|build-anormal<" + str(_SEUIL_BUILD_ANORMAL)
    )
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def _extraire(ligne):
    """Extrait (build, base) d'une ligne de version.

    build est un entier ou None ; base nomme le motif
    qui a produit l'extraction, ou « aucune ».
    """
    m = _RE_BUILD.search(ligne)
    if m:
        return int(m.group(1)), "build"
    m = _RE_TAG.match(ligne)
    if m:
        return int(m.group(1)), "tag"
    m = _RE_ANCIEN.match(ligne)
    if m:
        return int(m.group(1)), "ancien-format"
    m = _RE_SEMVER.search(ligne)
    if m:
        semver = tuple(int(x) for x in m.groups())
        if semver in _SEMVER_CONNUES:
            return _SEMVER_CONNUES[semver], "semver-connue"
        if semver >= _SEMVER_MIN_CONFORME:
            return None, "semver-conforme"
        return None, "semver-seule"
    return None, "aucune"


def evaluer(version):
    """Verdict de la regle pour une version de binaires.

    Accepte la chaine conservee par le backend, la
    sortie brute de --version, un tag ou un entier de
    build. ValueError sur toute autre forme de donnee.
    """
    if isinstance(version, bool) or version is None \
            or isinstance(version, float) \
            or not isinstance(version, (str, int)):
        raise ValueError(
            "version illisible : %s" % type(version).__name__)
    if isinstance(version, int):
        if version < 0:
            raise ValueError("build negatif : %d" % version)
        build, base, brute = version, "entier", str(version)
    else:
        brute = version.strip()
        build, base = None, "aucune"
        # Lignes candidates, seulement : la premiere ligne
        # non vide (celle que le backend conserve) et toute
        # ligne commencant par « version: ». Les autres
        # lignes de la sortie brute (« built with GNU
        # 14.2.0 ... ») portent des numeros de compilateur
        # qui ressemblent a des versions semantiques et ne
        # doivent jamais produire un verdict.
        candidates = []
        for ligne in version.splitlines():
            ligne = ligne.strip()
            if not ligne:
                continue
            if not candidates:
                candidates.append(ligne)
            elif ligne.lower().startswith("version:"):
                candidates.append(ligne)
        for ligne in candidates:
            if ligne.lower().startswith("version:"):
                ligne = ligne.split(":", 1)[1].strip()
            b, motif = _extraire(ligne)
            if motif != "aucune":
                build, base = b, motif
                break
    categories = []
    drapeaux = []
    if base == "semver-conforme":
        verdict = "conforme"
        couverture_zdi = True
        couverture_rpc = True
    elif build is None:
        verdict = "indetermine"
        couverture_zdi = None
        couverture_rpc = None
        categories.append("version-non-reconnue")
        drapeaux.append("version-indeterminee")
    elif build >= SEUIL:
        verdict = "conforme"
        couverture_zdi = True
        couverture_rpc = True
    else:
        verdict = "sous-seuil"
        couverture_zdi = build >= SEUIL_ZDI
        couverture_rpc = False
        if build >= SEUIL_ZDI:
            categories.append("sous-seuil-rpc-seul")
        else:
            categories.append("sous-seuil-zdi-et-rpc")
            drapeaux.append("zdi-non-couvert")
        drapeaux.append("sous-seuil")
        drapeaux.append("rpc-non-couvert")
    if build is not None and build < _SEUIL_BUILD_ANORMAL:
        drapeaux.append("build-anormalement-bas")
    if verdict == "conforme":
        message = (
            "build %s au dessus du seuil %s (regle %s)"
            % (build if build is not None else "semver >= 1.1.0",
               "b%d" % SEUIL, REGLE))
    elif verdict == "sous-seuil":
        message = (
            "build b%d SOUS le seuil minimal b%d (regle %s) : "
            "%s ; le run continue, cet avertissement est la trace"
            % (build, SEUIL, REGLE,
               "lot ZDI de novembre 2026 et lot RPC non couverts"
               if build < SEUIL_ZDI else
               "lot ZDI couvert, lot RPC CVE-2026-137567 non couvert"))
    else:
        message = (
            "version des binaires non reconnue par la regle %s "
            "(entree : %r) : impossible de la comparer au seuil "
            "minimal b%d ; le run continue, cet avertissement "
            "est la trace" % (REGLE, brute[:80], SEUIL))
    return {
        "regle": REGLE,
        "empreinte_regle": empreinte_regle(),
        "entree": brute,
        "build": build,
        "base_extraction": base,
        "seuil": SEUIL,
        "seuil_zdi": SEUIL_ZDI,
        "seuil_rpc": SEUIL_RPC,
        "verdict": verdict,
        "couverture_zdi": couverture_zdi,
        "couverture_rpc": couverture_rpc,
        "categories": categories,
        "drapeaux": drapeaux,
        "message": message,
        "bloc_artefacts": {
            "version_binaires_regle": REGLE,
            "llama_build": build,
            "llama_version_brute": brute,
            "seuil_version_binaires": SEUIL,
            "version_verdict": verdict,
        },
    }


def rendre_md(res):
    lignes = []
    lignes.append("# Version des binaires llama.cpp, regle %s" % REGLE)
    lignes.append("")
    lignes.append("```mermaid")
    lignes.append("flowchart LR")
    lignes.append('  A["llama-server --version"] --> B["Extraction du build"]')
    lignes.append('  B --> C{"Build >= b12658 ?"}')
    lignes.append('  C -->|Oui| D["Conforme"]')
    lignes.append('  C -->|Non| E["Sous-seuil : avertissement journalise"]')
    lignes.append('  B -->|Aucun build| F["Indetermine : avertissement journalise"]')
    lignes.append("```")
    lignes.append("")
    lignes.append("| Champ | Valeur |")
    lignes.append("|---|---|")
    lignes.append("| Entree | %s |" % (res["entree"] or "sans objet"))
    lignes.append("| Build extrait | %s |" % (
        res["build"] if res["build"] is not None else "sans objet"))
    lignes.append("| Base d'extraction | %s |" % res["base_extraction"])
    lignes.append("| Seuil (ZDI b%d, RPC b%d) | b%d |" % (
        res["seuil_zdi"], res["seuil_rpc"], res["seuil"]))
    lignes.append("| Verdict | **%s** |" % res["verdict"])
    if res["categories"]:
        lignes.append("| Categories | %s |" % ", ".join(res["categories"]))
    if res["drapeaux"]:
        lignes.append("| Drapeaux | %s |" % ", ".join(res["drapeaux"]))
    lignes.append("")
    lignes.append("Limite : le seuil est un plancher date du "
                  "14 decembre 2026 ; le tag b12340 du lot ZDI est "
                  "derive des commits de fusion par des syntheses "
                  "secondaires concordantes, ZDI ne publiant que les "
                  "demandes de fusion ; un build de clone superficiel "
                  "peut declarer un numero sans rapport avec son tag.")
    lignes.append("")
    return "\n".join(lignes)


def main(argv=None):
    parseur = argparse.ArgumentParser(
        description="Verifie une version de binaires llama.cpp "
                    "contre le seuil fige de la regle.")
    parseur.add_argument("version", nargs="?",
                         help="chaine de version, sortie de "
                              "--version, tag bNNNN ou build")
    parseur.add_argument("--json", dest="sortie_json")
    parseur.add_argument("--md", dest="sortie_md")
    parseur.add_argument("--verifier-regle", action="store_true")
    args = parseur.parse_args(argv)
    if args.verifier_regle:
        print(empreinte_regle())
        return 0
    try:
        if args.version is None:
            raise ValueError("une version est requise")
        entree = args.version
        if entree.isdigit():
            entree = int(entree)
        res = evaluer(entree)
        if args.sortie_json:
            with open(args.sortie_json, "w", encoding="utf-8") as flux:
                json.dump(res, flux, ensure_ascii=False, indent=2,
                          sort_keys=True)
                flux.write("\n")
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as flux:
                flux.write(rendre_md(res))
        print(json.dumps(
            {"verdict": res["verdict"], "build": res["build"],
             "drapeaux": res["drapeaux"]},
            ensure_ascii=False))
        return 0
    except (ValueError, OSError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
