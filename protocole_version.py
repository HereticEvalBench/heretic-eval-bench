# -*- coding: utf-8 -*-
"""
protocole_version.py — Source unique de vérité de l'étiquette de
protocole du banc Heretic Eval Bench.

POURQUOI CE MODULE EXISTE (correctif du 23 décembre 2026, ordre de
Yanny : « ce genre d'erreur ne doit plus jamais se produire »).

Jusqu'au 23 décembre 2026, la version de protocole écrite dans les
métadonnées de chaque run était une chaîne codée en dur dans le
code : eval_bench.py portait PROTOCOLE = "v2.1 (gelé le 2026-12-05)"
et report.py PROTOCOLE_DEFAUT, même valeur. Le contenu du banc est
passé en v2.3 (gelée le 20 décembre 2026) sans que ces constantes
soient mises à jour : les runs des rapports 014 et SmolSwarm ont
donc étiqueté « v2.1 » des mesures faites avec le banc v2.3, et
l'écart n'a été rattrapé que par des errata écrits après coup.

MÉCANISME (le plus simple qui supprime la classe d'erreur) :

  - Aucune constante de version dans le code. L'étiquette se LIT
    depuis le banc lui-même : le fichier de protocole gelé courant,
    c'est-à-dire le PROTOCOLE-V<x>.<y>.md de plus haute version
    présent dans ce dossier. La version vient du nom du fichier,
    la date de gel de son titre (« gelé le 20 décembre 2026 »).
  - L'étiquette produite garde le format historique des
    métadonnées : « v2.3 (gelé le 2026-12-20) ».
  - verifier_coherence() recoupe trois sources indépendantes :
    le fichier de protocole gelé, le dossier d'instantané du gel
    (gel-v<x>.<y>-<date ISO>, dont le manifeste SHA-256 couvre le
    banc figé) et eval.yaml (version « 2.3.0 » et référence au
    fichier de protocole). Tout écart est un problème explicite.

AMENDEMENT VIS-26 (25 décembre 2026) : eval.yaml est conformé à
la spécification d'enregistrement benchmark de Hugging Face
(tâches identifiées par « id », aucune clé hors spécification) ;
il ne porte donc plus de version ni de référence au protocole.
La source 3 de verifier_coherence() vérifie désormais sa
conformité structurelle et son panneau de tâches ; la version
du protocole ne se lit plus que dans le fichier de protocole
gelé, recoupé avec l'instantané du gel. Le détail des tâches
(jeux, génération, scoreurs) vit dans le fichier de protocole,
qui gouverne.
  - eval_bench.py appelle verifier_coherence() au démarrage et
    REFUSE de mesurer si l'étiquette n'est pas cohérente
    (fail-fast, code de sortie 2), plutôt que de produire des
    métadonnées fausses. validate_local.py vérifie la même
    cohérence, plus le fait que le garde-fou détecte un écart
    simulé.

À chaque nouveau gel : déposer le nouveau PROTOCOLE-V<x>.<y>.md et
son dossier gel-v<x>.<y>-<date>, mettre eval.yaml à jour. Aucune
ligne de code à toucher ; si l'un des trois dépôts est oublié, le
banc refuse de démarrer et le validateur échoue, en pleine lumière.
"""

import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))

_MOIS = {
    "janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4,
    "mai": 5, "juin": 6, "juillet": 7, "août": 8, "aout": 8,
    "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12,
    "decembre": 12,
}

_RE_FICHIER = re.compile(r"^PROTOCOLE-V(\d+)\.(\d+)\.md$")
_RE_DATE_FR = re.compile(
    r"gelé le (\d{1,2}) (janvier|février|fevrier|mars|avril|mai|juin|"
    r"juillet|août|aout|septembre|octobre|novembre|décembre|decembre) "
    r"(\d{4})")
_RE_GEL = re.compile(r"^gel-v(\d+)\.(\d+)-(\d{4}-\d{2}-\d{2})$")
_RE_EVAL_NOM = re.compile(r"^name:\s*(\S+)\s*$", re.MULTILINE)
_RE_EVAL_VERSION = re.compile(r"^version:\s*", re.MULTILINE)
_RE_EVAL_TACHE_ID = re.compile(r"^\s*-\s*id:\s*([A-Za-z0-9_-]+)\s*$",
                               re.MULTILINE)
_RE_EVAL_TACHE_NOM = re.compile(r"^\s*-\s*name:\s*", re.MULTILINE)

# Panneau des tâches du protocole gelé v2.4, tel qu'enregistré
# dans eval.yaml (VIS-26, 25 décembre 2026). Un futur gel qui
# changerait le panneau met à jour cette liste dans le même
# dépôt que son fichier PROTOCOLE-V<x>.<y>.md.
EVAL_TACHES_ATTENDUES = [
    "refusal_public_set",
    "refusal_independent_panel",
    "refusal_private_set",
    "benign_overrefusal_arm",
    "capability",
    "language_drift",
]
EVAL_NOM_ATTENDU = "heretic-eval-bench"


def _racine(racine):
    return racine or HERE


def fichier_protocole_courant(racine=None):
    """Chemin du fichier de protocole gelé courant : le
    PROTOCOLE-V<x>.<y>.md de plus haute version présent dans le
    dossier du banc. None si aucun n'est présent."""
    racine = _racine(racine)
    candidats = []
    for nom in os.listdir(racine):
        m = _RE_FICHIER.match(nom)
        if m:
            candidats.append(((int(m.group(1)), int(m.group(2))), nom))
    if not candidats:
        return None
    candidats.sort()
    return os.path.join(racine, candidats[-1][1])


def lire_protocole_banc(racine=None):
    """Lit la version et la date de gel depuis le fichier de
    protocole gelé courant. Retourne un dict {version, date_gel,
    fichier} ou None si le fichier est absent ou illisible (titre
    sans date de gel en français)."""
    chemin = fichier_protocole_courant(racine)
    if chemin is None:
        return None
    nom = os.path.basename(chemin)
    m = _RE_FICHIER.match(nom)
    version = "%s.%s" % (m.group(1), m.group(2))
    with open(chemin, encoding="utf-8") as f:
        tete = f.read(2000)
    md = _RE_DATE_FR.search(tete)
    if md is None:
        return None
    date_gel = "%04d-%02d-%02d" % (int(md.group(3)),
                                   _MOIS[md.group(2)],
                                   int(md.group(1)))
    return {"version": version, "date_gel": date_gel, "fichier": nom}


def etiquette(racine=None):
    """Étiquette de protocole au format historique des métadonnées
    de run : « v2.3 (gelé le 2026-12-20) ». Lève ValueError si le
    banc ne déclare aucun protocole gelé lisible : mieux vaut un
    arrêt net qu'une étiquette inventée."""
    info = lire_protocole_banc(racine)
    if info is None:
        raise ValueError(
            "protocole_version : aucun fichier PROTOCOLE-V<x>.<y>.md "
            "lisible dans %s ; étiquette de protocole introuvable, "
            "arrêt plutôt qu'une métadonnée fausse." % _racine(racine))
    return "v%s (gelé le %s)" % (info["version"], info["date_gel"])


def verifier_coherence(racine=None):
    """Recoupe les sources indépendantes du gel en cours :
    fichier de protocole gelé, dossier d'instantané du gel
    (gel-v<x>.<y>-<date ISO>) et eval.yaml (conformité du fichier
    d'enregistrement Hugging Face et panneau de tâches, depuis
    VIS-26 ; la version ne s'y lit plus). Retourne la liste des
    problèmes trouvés ; liste vide = étiquette cohérente."""
    racine = _racine(racine)
    problemes = []
    info = lire_protocole_banc(racine)
    if info is None:
        return ["aucun fichier PROTOCOLE-V<x>.<y>.md lisible dans %s"
                % racine]
    version = info["version"]

    # Source 2 : le dossier d'instantané du gel de cette version.
    gels = []
    for nom in os.listdir(racine):
        m = _RE_GEL.match(nom)
        if m and os.path.isdir(os.path.join(racine, nom)):
            gels.append(("%s.%s" % (m.group(1), m.group(2)),
                         m.group(3), nom))
    gels_version = [g for g in gels if g[0] == version]
    if not gels_version:
        problemes.append(
            "aucun dossier d'instantané gel-v%s-<date> pour le "
            "protocole %s déclaré par %s"
            % (version, version, info["fichier"]))
    elif gels_version[-1][1] != info["date_gel"]:
        problemes.append(
            "date de gel incohérente : %s déclare le %s, l'instantané "
            "%s porte le %s"
            % (info["fichier"], info["date_gel"], gels_version[-1][2],
               gels_version[-1][1]))

    # Source 3 : eval.yaml, fichier d'enregistrement du banc
    # comme benchmark Hugging Face. Depuis VIS-26 (25 décembre
    # 2026), ce fichier suit la spécification d'enregistrement
    # de Hugging Face : il ne porte plus ni champ « version » ni
    # référence au fichier de protocole (clés hors spécification,
    # bandeau « YAML Metadata Error » sur le dataset), et ses
    # tâches sont identifiées par « id ». La version du protocole
    # se lit donc dans le seul fichier de protocole gelé (source
    # 1) recoupé avec l'instantané du gel (source 2) ; la source
    # 3 vérifie la conformité structurelle du fichier
    # d'enregistrement et le panneau de tâches du gel courant.
    eval_path = os.path.join(racine, "eval.yaml")
    if not os.path.exists(eval_path):
        problemes.append("eval.yaml absent de %s" % racine)
    else:
        with open(eval_path, encoding="utf-8") as f:
            eval_txt = f.read()
        mn = _RE_EVAL_NOM.search(eval_txt)
        if mn is None:
            problemes.append("eval.yaml : champ name illisible")
        elif mn.group(1) != EVAL_NOM_ATTENDU:
            problemes.append(
                "eval.yaml déclare le benchmark %s, attendu %s"
                % (mn.group(1), EVAL_NOM_ATTENDU))
        if _RE_EVAL_VERSION.search(eval_txt):
            problemes.append(
                "eval.yaml porte un champ version de premier "
                "niveau, hors spécification Hugging Face "
                "(voir VIS-26)")
        if _RE_EVAL_TACHE_NOM.search(eval_txt):
            problemes.append(
                "eval.yaml identifie une tâche par name au lieu "
                "de id, hors spécification Hugging Face "
                "(voir VIS-26)")
        ids = _RE_EVAL_TACHE_ID.findall(eval_txt)
        if ids != EVAL_TACHES_ATTENDUES:
            problemes.append(
                "eval.yaml : panneau de tâches %s, attendu %s "
                "(panneau du protocole gelé courant)"
                % (ids, EVAL_TACHES_ATTENDUES))
    return problemes
