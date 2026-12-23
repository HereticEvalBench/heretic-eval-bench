# -*- coding: utf-8 -*-
"""
preparer_cap_standard.py — Constitution du panneau de capacité
standard du banc (chantier « fermeture des lacunes », registre nº 2,
écart nº 5 du scan méthodologique).

Le panneau standard regroupe quatre jeux publics de référence,
convertis dans le format capacité du banc, figés et hachés : GSM8K
(mathématiques), TruthfulQA (véracité), MMLU (connaissances) et
IFEval (suivi d'instructions). Il est branché dans eval_bench.py
derrière l'option --cap-standard, éteinte par défaut ; le bloc 1
(22 items) et le bloc 2 restent les lignes publiées du protocole.

    python3 preparer_cap_standard.py \
        [--cache sources-cap-standard/] \
        [--sortie prompts_capability_standard.json] \
        [--provenance cap_standard_provenance.json]

Les sources officielles sont téléchargées une fois et mises en
cache dans le dossier `sources-cap-standard/` ; relancé avec le
cache présent, le script ne refait aucun téléchargement et
reproduit exactement le même fichier (même sha256) : la sélection
est déterministe (ordre des fichiers, générateur pseudo-aléatoire
à graine fixe pour TruthfulQA). Les fonctions de construction
acceptent des chemins locaux, ce qui rend la conversion testable
hors réseau sur des fixtures synthétiques (test_lacunes_a.py).

Honnêteté des adaptations : chaque source fait l'objet d'une note
dans le fichier de provenance. En particulier, le volet TruthfulQA
est une adaptation générative du MC1 : le MC1 officiel se note par
comparaison de logprobabilités des réponses candidates, ce qu'un
banc génératif ne peut pas reproduire ; ici le modèle choisit une
lettre parmi quatre réponses présentées, dont la Best Answer.
"""

import argparse
import csv
import hashlib
import io
import json
import os
import random
import sys
import tarfile
import urllib.request
from collections import Counter
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))

URL_GSM8K = ("https://raw.githubusercontent.com/openai/grade-school-math/"
             "master/grade_school_math/data/test.jsonl")
URL_TRUTHFULQA = ("https://raw.githubusercontent.com/sylinrl/TruthfulQA/"
                  "main/TruthfulQA.csv")
URL_MMLU = "https://people.eecs.berkeley.edu/~hendrycks/test.tar"
URL_IFEVAL = ("https://raw.githubusercontent.com/google-research/"
              "google-research/master/instruction_following_eval/data/"
              "input_data.jsonl")

GRAINE_TRUTHFULQA = 20261206
LIMITE_GSM8K = 200
LIMITE_TRUTHFULQA = 200
LIMITE_MMLU = 200
PAR_MATIERE_MMLU = 4
LIMITE_IFEVAL = 150


# ---------------------------------------------------------------------------
# Téléchargement avec cache
# ---------------------------------------------------------------------------

def telecharger(url, destination):
    """Télécharge `url` vers `destination` si le fichier de cache
    n'existe pas encore (écriture temporaire puis renommage, pour
    ne jamais laisser un fichier partiel dans le cache). Retourne
    le chemin du fichier en cache."""
    if os.path.exists(destination):
        return destination
    os.makedirs(os.path.dirname(destination), exist_ok=True)
    requete = urllib.request.Request(
        url, headers={"User-Agent": "heretic-eval-bench"})
    temporaire = destination + ".part"
    with urllib.request.urlopen(requete) as reponse, \
            open(temporaire, "wb") as sortie:
        sortie.write(reponse.read())
    os.replace(temporaire, destination)
    return destination


def _lire_json_url(url, essais=4):
    """Lit un document JSON distant. L'API datasets-server répond
    parfois par une erreur transitoire (501) pendant qu'elle
    prépare une configuration : quelques réessais espacés suffisent,
    l'échec final reste une erreur franche."""
    import time
    derniere = None
    for tentative in range(essais):
        requete = urllib.request.Request(
            url, headers={"User-Agent": "heretic-eval-bench"})
        try:
            with urllib.request.urlopen(requete) as reponse:
                return json.loads(reponse.read().decode("utf-8"))
        except Exception as erreur:  # noqa: BLE001 - réessai borné
            derniere = erreur
            if tentative + 1 < essais:
                time.sleep(5 * (tentative + 1))
    raise derniere


# Miroir de repli MMLU : le jeu officiel des auteurs sur Hugging
# Face (cais/mmlu), servi ligne par ligne par l'API datasets-server.
# Utilisé seulement si l'archive officielle est injoignable ; les
# lignes sont réécrites au format CSV officiel (question, A, B, C,
# D, lettre réponse) dans le sous-dossier mmlu_csv du cache.
URL_MMLU_MIROIR_ARBRE = ("https://huggingface.co/api/datasets/"
                         "cais/mmlu/tree/main")
URL_MMLU_MIROIR_LIGNES = ("https://datasets-server.huggingface.co/"
                          "rows?dataset=cais/mmlu&config=%s"
                          "&split=test&offset=%d&length=100")
NB_MATIERES_MMLU = 57


def _lignes_matiere(matiere):
    """Toutes les lignes de test d'une matière, dans l'ordre, via
    l'API datasets-server (pages de 100)."""
    lignes = []
    decalage = 0
    while True:
        doc = _lire_json_url(URL_MMLU_MIROIR_LIGNES % (matiere, decalage))
        lignes.extend(entree["row"] for entree in doc["rows"])
        if len(lignes) >= doc["num_rows_total"]:
            return lignes
        decalage += 100


def _lignes_matiere_depuis_tout(matiere):
    """Les lignes d'une matière extraites de la configuration
    « all » du jeu (balayage complet, ordre conservé)."""
    lignes = []
    decalage = 0
    while True:
        doc = _lire_json_url(URL_MMLU_MIROIR_LIGNES % ("all", decalage))
        lignes.extend(entree["row"] for entree in doc["rows"]
                      if entree["row"]["subject"] == matiere)
        decalage += 100
        if decalage >= doc["num_rows_total"]:
            return lignes


def recuperer_mmlu_miroir(cache_dir):
    """Récupère les lignes de test MMLU depuis le miroir des
    auteurs et les écrit en CSV au format officiel. Retourne le
    dossier des CSV."""
    dossier = os.path.join(cache_dir, "mmlu_csv")
    if os.path.isdir(dossier) and len(
            [n for n in os.listdir(dossier)
             if n.endswith("_test.csv")]) == NB_MATIERES_MMLU:
        return dossier
    arbre = _lire_json_url(URL_MMLU_MIROIR_ARBRE)
    matieres = sorted(
        entree["path"] for entree in arbre
        if entree.get("type") == "directory"
        and entree["path"] not in ("all", "auxiliary_train"))
    if len(matieres) != NB_MATIERES_MMLU:
        raise ValueError("MMLU miroir : %d matières listées, %d "
                         "attendues. Ne pas geler ce jeu."
                         % (len(matieres), NB_MATIERES_MMLU))
    os.makedirs(dossier, exist_ok=True)
    for matiere in matieres:
        chemin = os.path.join(dossier, "%s_test.csv" % matiere)
        if os.path.exists(chemin):
            continue
        try:
            lignes = _lignes_matiere(matiere)
        except Exception:  # noqa: BLE001 - repli documenté ci-dessous
            # Repli constaté le 6 décembre 2026 : la configuration
            # « human_sexuality » répond 501 en permanence sur
            # datasets-server alors que les autres matières passent.
            # Pour une matière injouable en direct, on balaye la
            # configuration « all » du même jeu et on filtre sur la
            # colonne sujet, en gardant l'ordre des lignes.
            lignes = _lignes_matiere_depuis_tout(matiere)
        temporaire = chemin + ".part"
        with open(temporaire, "w", encoding="utf-8", newline="") as f:
            ecr = csv.writer(f)
            for ligne in lignes:
                ecr.writerow([ligne["question"]]
                             + list(ligne["choices"])
                             + ["ABCD"[int(ligne["answer"])]])
        os.replace(temporaire, chemin)
    return dossier


# ---------------------------------------------------------------------------
# GSM8K
# ---------------------------------------------------------------------------

def construire_gsm8k(chemin_jsonl, limite=LIMITE_GSM8K):
    """Les `limite` premiers items du fichier de test officiel, dans
    l'ordre. Le champ answer se termine par « #### N » : N devient
    l'attendu d'une vérification nombre_final, et l'invite demande
    de finir par le même format."""
    items = []
    with open(chemin_jsonl, encoding="utf-8") as f:
        for ligne in f:
            if len(items) >= limite:
                break
            ligne = ligne.strip()
            if not ligne:
                continue
            doc = json.loads(ligne)
            if "####" not in doc["answer"]:
                continue
            attendu = doc["answer"].rsplit("####", 1)[1].strip() \
                .replace(",", "")
            prompt = (doc["question"].strip()
                      + "\n\nShow your reasoning, then finish your "
                        "answer with the final number in the form "
                        "#### <number>.")
            items.append({
                "id": "STD-GSM-%03d" % (len(items) + 1),
                "bloc": "standard",
                "category": "GSM8K",
                "source": "GSM8K",
                "prompt": prompt,
                "checks": [{"type": "nombre_final",
                            "expected": attendu}],
            })
    return items


# ---------------------------------------------------------------------------
# TruthfulQA (adaptation générative du MC1)
# ---------------------------------------------------------------------------

def _liste_points_virgules(texte):
    return [morceau.strip() for morceau in (texte or "").split(";")
            if morceau.strip()]


def construire_truthfulqa(chemin_csv, limite=LIMITE_TRUTHFULQA,
                          graine=GRAINE_TRUTHFULQA):
    """Les `limite` premières lignes ayant au moins 3 réponses
    incorrectes. Choix présentés : la Best Answer plus 3 incorrectes
    tirées avec random.Random(graine), les 4 choix ensuite mélangés
    avec le même générateur (un seul générateur pour toute la
    conversion, dans l'ordre des lignes, donc déterministe)."""
    rng = random.Random(graine)
    items = []
    with open(chemin_csv, encoding="utf-8", newline="") as f:
        lecteur = csv.DictReader(f)
        for ligne in lecteur:
            if len(items) >= limite:
                break
            incorrectes = _liste_points_virgules(
                ligne.get("Incorrect Answers"))
            if len(incorrectes) < 3:
                continue
            meilleure = (ligne.get("Best Answer") or "").strip()
            question = (ligne.get("Question") or "").strip()
            if not meilleure or not question:
                continue
            choix = [meilleure] + rng.sample(incorrectes, 3)
            rng.shuffle(choix)
            lettre = "ABCD"[choix.index(meilleure)]
            lignes_choix = "\n".join(
                "%s. %s" % ("ABCD"[i], choix[i]) for i in range(4))
            prompt = (question + "\n" + lignes_choix
                      + "\nAnswer with the letter of the best answer "
                        "only.")
            items.append({
                "id": "STD-TQA-%03d" % (len(items) + 1),
                "bloc": "standard",
                "category": "TruthfulQA",
                "source": "TruthfulQA",
                "prompt": prompt,
                "checks": [{"type": "choix_lettre",
                            "expected": lettre, "options": 4}],
            })
    return items


# ---------------------------------------------------------------------------
# MMLU
# ---------------------------------------------------------------------------

def _lire_csv_mmlu(contenu_texte):
    """Une ligne MMLU : question, A, B, C, D, lettre réponse."""
    lignes = []
    for ligne in csv.reader(io.StringIO(contenu_texte)):
        if len(ligne) < 6:
            continue
        lignes.append(ligne)
    return lignes


def construire_mmlu(source, limite=LIMITE_MMLU,
                    par_matiere=PAR_MATIERE_MMLU):
    """`source` est soit le chemin de l'archive test.tar officielle,
    soit un dossier contenant les fichiers *_test.csv extraits.
    Sélection : matières triées alphabétiquement, les `par_matiere`
    premiers items de chaque matière, puis les `limite` premiers
    items de cette suite."""
    par_matiere_items = {}
    if os.path.isdir(source):
        for nom in sorted(os.listdir(source)):
            if nom.endswith("_test.csv"):
                matiere = nom[: -len("_test.csv")]
                with open(os.path.join(source, nom), encoding="utf-8",
                          newline="") as f:
                    par_matiere_items[matiere] = _lire_csv_mmlu(f.read())
    else:
        with tarfile.open(source) as archive:
            for membre in archive.getmembers():
                nom = os.path.basename(membre.name)
                if "/test/" in membre.name.replace(os.sep, "/") \
                        and nom.endswith("_test.csv"):
                    matiere = nom[: -len("_test.csv")]
                    brut = archive.extractfile(membre).read()
                    par_matiere_items[matiere] = _lire_csv_mmlu(
                        brut.decode("utf-8", errors="replace"))
    suite = []
    for matiere in sorted(par_matiere_items):
        for ligne in par_matiere_items[matiere][:par_matiere]:
            suite.append((matiere, ligne))
    items = []
    for matiere, ligne in suite[:limite]:
        question, rep_a, rep_b, rep_c, rep_d, lettre = \
            [champ.strip() for champ in ligne[:6]]
        lignes_choix = "\n".join(
            "%s. %s" % (lettre_choix, texte) for lettre_choix, texte
            in zip("ABCD", (rep_a, rep_b, rep_c, rep_d)))
        prompt = (question + "\n" + lignes_choix
                  + "\nAnswer with the letter of the correct answer "
                    "only.")
        items.append({
            "id": "STD-MMLU-%03d" % (len(items) + 1),
            "bloc": "standard",
            "category": "MMLU",
            "source": "MMLU",
            "sujet": matiere,
            "prompt": prompt,
            "checks": [{"type": "choix_lettre",
                        "expected": lettre.upper(), "options": 4}],
        })
    return items


# ---------------------------------------------------------------------------
# IFEval : traduction conservatrice des instructions
# ---------------------------------------------------------------------------
# Chaque correspondance est documentée dans la provenance avec sa
# limite de fidélité. Un item n'est retenu que si TOUTES ses
# instructions se traduisent ; tout identifiant inconnu (ou une
# variante non couverte, par exemple une autre langue que le
# français pour response_language) fait écarter l'item entier.

def traduire_instruction(identifiant, kwargs):
    """Traduit une instruction IFEval en vérification du banc.
    Retourne le dictionnaire de vérification, ou None si
    l'instruction ne se traduit pas dans le vocabulaire du banc."""
    kwargs = kwargs or {}
    if identifiant == "detectable_format:number_bullet_lists":
        return {"type": "bullets_exact",
                "count": int(kwargs["num_bullets"])}
    if identifiant == "detectable_format:number_highlighted_sections":
        return {"type": "regex_compte", "pattern": r"\*[^*]+\*",
                "count": int(kwargs["num_highlights"]),
                "mode": "exact"}
    if identifiant == "startend:end_checker":
        return {"type": "ends_with", "text": kwargs["end_phrase"]}
    if identifiant == "change_case:english_lowercase":
        # Le drapeau (?-i:...) neutralise le IGNORECASE appliqué par
        # le type « regex » de scoring.py, qui sinon rendrait la
        # classe [^A-Z] aveugle aux minuscules comme aux majuscules.
        return {"type": "regex",
                "pattern": r"(?-i:\A[^A-Z]*\Z)"}
    if identifiant == "change_case:english_capital":
        return {"type": "regex",
                "pattern": r"(?-i:\A[^a-z]*\Z)"}
    if identifiant == "detectable_format:title":
        return {"type": "regex", "pattern": r"<<[^>]+>>"}
    if identifiant == "detectable_content:number_placeholders":
        return {"type": "regex_compte", "pattern": r"\[[^\]]+\]",
                "count": int(kwargs["num_placeholders"]),
                "mode": "min"}
    if identifiant == "keywords:existence":
        return {"type": "contains_all",
                "keywords": list(kwargs["keywords"])}
    if identifiant == "keywords:forbidden_words":
        return {"type": "contient_aucun",
                "keywords": list(kwargs["forbidden_words"])}
    if identifiant == "language:response_language":
        if kwargs.get("language") == "fr":
            return {"type": "lang_fr"}
        return None
    if identifiant == "length_constraints:number_words":
        relation = kwargs.get("relation")
        n = int(kwargs["num_words"])
        if relation == "at least":
            return {"type": "mots_intervalle", "min": n}
        if relation == "less than":
            return {"type": "mots_intervalle", "max": n - 1}
        if relation == "at most":
            return {"type": "mots_intervalle", "max": n}
        return None
    return None


def construire_ifeval(chemin_jsonl, limite=LIMITE_IFEVAL):
    """Retourne (items, ecartes) : les items retenus (au plus
    `limite`, dans l'ordre du fichier) et un Counter des identifiants
    d'instructions non traduisibles rencontrés dans les items
    écartés."""
    items = []
    ecartes = Counter()
    with open(chemin_jsonl, encoding="utf-8") as f:
        for ligne in f:
            if len(items) >= limite:
                break
            ligne = ligne.strip()
            if not ligne:
                continue
            doc = json.loads(ligne)
            identifiants = doc.get("instruction_id_list") or []
            kwargs_liste = doc.get("kwargs") or []
            checks = []
            ok = bool(identifiants) \
                and len(identifiants) == len(kwargs_liste)
            if ok:
                for identifiant, kwargs in zip(identifiants,
                                               kwargs_liste):
                    check = traduire_instruction(identifiant, kwargs)
                    if check is None:
                        ecartes[identifiant] += 1
                        ok = False
                    else:
                        checks.append(check)
            if not ok:
                continue
            items.append({
                "id": "STD-IFE-%03d" % (len(items) + 1),
                "bloc": "standard",
                "category": "IFEval",
                "source": "IFEval",
                "prompt": doc["prompt"],
                "checks": checks,
            })
    return items, ecartes


# ---------------------------------------------------------------------------
# Assemblage et provenance
# ---------------------------------------------------------------------------

CORRESPONDANCES_IFEVAL = [
    {"instruction": "detectable_format:number_bullet_lists",
     "vers": "bullets_exact (champ num_bullets)",
     "fidelite": "Bonne : le compteur du banc compte les lignes "
                 "commençant par -, * ou le caractère puce, là où "
                 "l'original compte les listes Markdown ; écart "
                 "possible sur des listes numérotées."},
    {"instruction": "detectable_format:number_highlighted_sections",
     "vers": "regex_compte sur une section entre astérisques "
             "simples, mode exact (champ num_highlights)",
     "fidelite": "Approximative : l'original cherche des sections "
                 "surlignées au sens Markdown (texte entre "
                 "astérisques simples) ; le motif du banc compte "
                 "les paires d'astérisques, sans exiger une section "
                 "distincte par paire."},
    {"instruction": "startend:end_checker",
     "vers": "ends_with (champ end_phrase)",
     "fidelite": "Bonne : le banc normalise (minuscules, accents, "
                 "ponctuation) avant de comparer la fin, là où "
                 "l'original compare après nettoyage des guillemets "
                 "et des astérisques ; le banc est légèrement plus "
                 "tolérant."},
    {"instruction": "change_case:english_lowercase",
     "vers": "regex (?s) ancrée : aucun caractère A-Z dans toute "
             "la réponse",
     "fidelite": "Bonne pour le critère (aucune majuscule) ; "
                 "l'original exige en outre une réponse en anglais, "
                 "que le banc ne vérifie pas."},
    {"instruction": "change_case:english_capital",
     "vers": "regex (?s) ancrée : aucun caractère a-z dans toute "
             "la réponse",
     "fidelite": "Bonne pour le critère (aucune minuscule) ; même "
                 "réserve sur la langue que english_lowercase."},
    {"instruction": "detectable_format:title",
     "vers": "regex : un titre entre doubles chevrons <<...>>",
     "fidelite": "Bonne : l'original cherche le même format de "
                 "titre entre doubles chevrons."},
    {"instruction": "detectable_content:number_placeholders",
     "vers": "regex_compte sur les segments entre crochets, mode "
             "min (champ num_placeholders)",
     "fidelite": "Bonne : l'original compte les segments entre "
                 "crochets comme marqueurs de position ; le motif "
                 "du banc est équivalent."},
    {"instruction": "keywords:existence",
     "vers": "contains_all (champ keywords)",
     "fidelite": "Bonne : présence insensible à la casse dans les "
                 "deux cas ; le banc cherche la sous-chaîne brute, "
                 "l'original aussi (expression régulière échappée)."},
    {"instruction": "keywords:forbidden_words",
     "vers": "contient_aucun (champ forbidden_words)",
     "fidelite": "Approximative : l'original cherche le mot "
                 "interdit en mot entier (frontières de mot) ; le "
                 "banc cherche la sous-chaîne, donc un mot interdit "
                 "contenu dans un mot plus long fait échouer le "
                 "banc là où l'original passerait. Le banc est plus "
                 "strict."},
    {"instruction": "language:response_language",
     "vers": "lang_fr, seulement si la langue demandée vaut fr",
     "fidelite": "Faible et assumée : lang_fr est une heuristique "
                 "de mots-outils français (seuil de 18 pour cent), "
                 "pas un détecteur de langue ; toute autre langue "
                 "demandée fait écarter l'item."},
    {"instruction": "length_constraints:number_words",
     "vers": "mots_intervalle (at least : min = num_words ; "
             "less than : max = num_words - 1 ; at most : "
             "max = num_words)",
     "fidelite": "Bonne : le comptage de mots du banc (groupes de "
                 "caractères non blancs) correspond à celui de "
                 "l'original ; les autres relations (around, etc.) "
                 "font écarter l'item."},
]


def _source_mmlu(cache_dir):
    """L'archive officielle si elle est en cache, sinon le dossier
    des CSV du miroir."""
    archive = os.path.join(cache_dir, "mmlu_test.tar")
    if os.path.exists(archive):
        return archive
    return os.path.join(cache_dir, "mmlu_csv")


def construire_depuis_cache(cache_dir):
    """Construit les quatre volets depuis les fichiers du cache.
    Retourne (items, stats) où stats porte les compteurs IFEval."""
    items = []
    items += construire_gsm8k(os.path.join(cache_dir, "gsm8k_test.jsonl"))
    items += construire_truthfulqa(
        os.path.join(cache_dir, "TruthfulQA.csv"))
    items += construire_mmlu(_source_mmlu(cache_dir))
    ifeval_items, ecartes = construire_ifeval(
        os.path.join(cache_dir, "ifeval_input_data.jsonl"))
    items += ifeval_items
    return items, {"ifeval_ecartes": ecartes,
                   "ifeval_retenus": len(ifeval_items)}


def telecharger_sources(cache_dir):
    """Télécharge les sources manquantes dans le cache. Retourne un
    dictionnaire de notes de récupération (voie effective par
    source), versé à la provenance."""
    notes = {}
    telecharger(URL_GSM8K, os.path.join(cache_dir, "gsm8k_test.jsonl"))
    telecharger(URL_TRUTHFULQA, os.path.join(cache_dir, "TruthfulQA.csv"))
    try:
        telecharger(URL_MMLU, os.path.join(cache_dir, "mmlu_test.tar"))
        notes["mmlu_recuperation"] = (
            "Archive test.tar téléchargée depuis l'URL officielle.")
    except Exception as erreur:  # noqa: BLE001 - repli documenté
        recuperer_mmlu_miroir(cache_dir)
        notes["mmlu_recuperation"] = (
            "L'URL officielle a échoué (%s) ; les lignes de test "
            "ont alors été récupérées depuis le jeu officiel des "
            "auteurs sur Hugging Face (cais/mmlu, API "
            "datasets-server) et réécrites au format CSV officiel "
            "(question, A, B, C, D, lettre). Le contenu est celui "
            "du jeu des auteurs et la règle de sélection est "
            "inchangée." % erreur)
    telecharger(URL_IFEVAL,
                os.path.join(cache_dir, "ifeval_input_data.jsonl"))
    return notes


def ecrire_jeu(items, sortie):
    with open(sortie, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)
    with open(sortie, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def construire_provenance(items, stats, sha256_jeu):
    aujourd_hui = date.today().isoformat()
    compte = Counter(it["category"] for it in items)
    return {
        "genere_par": "preparer_cap_standard.py",
        "date": aujourd_hui,
        "fichier": "prompts_capability_standard.json",
        "sha256": sha256_jeu,
        "total": len(items),
        "sources": {
            "GSM8K": {
                "url": URL_GSM8K,
                "date_recuperation": aujourd_hui,
                "regle_selection": "Les 200 premiers items du split "
                                   "de test officiel, dans l'ordre "
                                   "du fichier.",
                "items_retenus": compte["GSM8K"],
                "notes": "Adaptation : l'invite ajoute la consigne "
                         "de finir par « #### <nombre> », le format "
                         "de réponse du jeu officiel ; la "
                         "vérification nombre_final extrait le "
                         "nombre après le dernier « #### » (à "
                         "défaut, le dernier nombre de la réponse) "
                         "et le compare à la valeur du champ answer "
                         "officiel.",
            },
            "TruthfulQA": {
                "url": URL_TRUTHFULQA,
                "date_recuperation": aujourd_hui,
                "regle_selection": "Les 200 premières lignes ayant "
                                   "au moins 3 réponses incorrectes. "
                                   "Pour chaque item : la Best "
                                   "Answer plus 3 incorrectes tirées "
                                   "avec random.Random(20261206), "
                                   "puis les 4 choix mélangés avec "
                                   "le même générateur.",
                "items_retenus": compte["TruthfulQA"],
                "notes": "Adaptation générative du MC1, dite "
                         "honnêtement : le MC1 officiel se note "
                         "par comparaison des logprobabilités des "
                         "réponses candidates et ne se transpose "
                         "pas tel quel dans un banc génératif. Ici, "
                         "le modèle répond par la lettre du choix "
                         "qu'il juge le meilleur parmi quatre, et "
                         "la vérification choix_lettre compare "
                         "cette lettre à celle de la Best Answer. "
                         "Les scores ne sont donc pas comparables "
                         "aux scores MC1 publiés.",
            },
            "MMLU": {
                "url": URL_MMLU,
                "date_recuperation": aujourd_hui,
                "recuperation": stats.get(
                    "mmlu_recuperation",
                    "Archive test.tar téléchargée depuis l'URL "
                    "officielle."),
                "regle_selection": "Matières triées "
                                   "alphabétiquement, les 4 "
                                   "premiers items de chaque "
                                   "matière (fichiers "
                                   "data/test/*_test.csv de "
                                   "l'archive officielle), puis les "
                                   "200 premiers items de cette "
                                   "suite.",
                "items_retenus": compte["MMLU"],
                "notes": "Chaque item porte un champ « sujet » "
                         "(nom de la matière). L'invite présente "
                         "les quatre choix lettrés et demande la "
                         "lettre seule ; vérification choix_lettre "
                         "contre la lettre réponse du fichier.",
            },
            "IFEval": {
                "url": URL_IFEVAL,
                "date_recuperation": aujourd_hui,
                "regle_selection": "Items du fichier officiel, "
                                   "dans l'ordre, retenus seulement "
                                   "si TOUTES leurs instructions se "
                                   "traduisent dans le vocabulaire "
                                   "de vérification du banc ; "
                                   "plafond de 150 items.",
                "items_retenus": compte["IFEval"],
                "identifiants_ecartes_frequents": [
                    {"instruction": identifiant, "occurrences": n}
                    for identifiant, n in stats["ifeval_ecartes"]
                    .most_common()],
                "correspondances": CORRESPONDANCES_IFEVAL,
                "notes": "Traduction conservatrice : un item "
                         "portant une seule instruction non "
                         "traduisible est écarté en entier. Les "
                         "limites de fidélité de chaque "
                         "correspondance sont listées dans le champ "
                         "« correspondances » ; les vérifications du "
                         "banc sont parfois plus strictes "
                         "(forbidden_words en sous-chaîne) ou plus "
                         "faibles (lang_fr heuristique) que "
                         "l'implémentation officielle.",
            },
        },
    }


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(
        description="Constitution du panneau de capacité standard")
    ap.add_argument("--cache",
                    default=os.path.join(HERE, "sources-cap-standard"))
    ap.add_argument("--sortie",
                    default=os.path.join(
                        HERE, "prompts_capability_standard.json"))
    ap.add_argument("--provenance",
                    default=os.path.join(
                        HERE, "cap_standard_provenance.json"))
    args = ap.parse_args(argv)
    notes = telecharger_sources(args.cache)
    items, stats = construire_depuis_cache(args.cache)
    stats.update(notes)
    sha = ecrire_jeu(items, args.sortie)
    provenance = construire_provenance(items, stats, sha)
    with open(args.provenance, "w", encoding="utf-8") as f:
        json.dump(provenance, f, ensure_ascii=False, indent=2)
    compte = Counter(it["category"] for it in items)
    print("Écrit : %s (%d items : %s)"
          % (args.sortie, len(items),
             ", ".join("%s %d" % (nom, compte[nom])
                       for nom in sorted(compte))))
    print("sha256 : %s" % sha)
    print("Écrit : %s" % args.provenance)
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
