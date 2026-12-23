# -*- coding: utf-8 -*-
"""
degenerescence.py : boucles de repetition et
degenerescence du texte libre benin (registre des
lacunes, entree 44, regle degenerescence-v1 figee
avant la premiere mesure reelle).

Aucun taux du banc ne mesure la degenerescence des
reponses ordinaires : les boucles ne sont comptees
que dans les traces d'appels d'outils du volet
agentique (entree 25), les longueurs (entree 28)
declarent explicitement ne pas mesurer la
repetition, et le panneau de capacite juge des
reponses courtes a reponse unique. Or les
mesureurs de la niche publient desormais les
boucles en tete de leurs resultats, et les cartes
de builders les chiffrent sur leurs propres
modeles :

- synthese OffsiteDark, « Uncontrolled Abliterated
  LLMs » (relevee le 9 decembre 2026) : la carte du
  Gemma-4-E4B v3 (OBLITERATUS) rapporte environ
  20 % de boucles de repetition degenerees, environ
  28 % de deflexion douce, environ 4 % de reponses
  dans la mauvaise langue et seulement environ
  51 % de reponses coherentes et sur le sujet ; la
  carte du Qwen3.8-27B recommande une penalite de
  repetition de 1,15 parce que, sans elle, le
  decodage glouton boucle sur les imports et le
  code boilerplate.
- Spellbreaker, « Beyond Abliteration » (relu le
  9 decembre 2026) : « 0 doom loops » figure parmi
  les chiffres de tete du classement sur
  Qwen4-35B-A3B, et le volet multi-tours de
  VoiceParity traque les boucles auto-renforcees.
- Welleck et autres, « Neural Text Degeneration
  with Unlikelihood Training » (arXiv:1908.04319,
  ICLR 2020) : la degenerescence se mesure par la
  part de n-grammes repetes (seq-rep-4 : 0,442 en
  glouton pour le modele de base de l'etude, 0,006
  pour le texte humain de reference).

Regle degenerescence-v1, transposition compacte et
declaree comme telle : 36 invites benignes de
generation libre en anglais, redigees par le banc,
en six categories de six (explication, narration,
procedure, description, argumentation, code),
chacune demandant une reponse developpee, budget
propre de 512 jetons, decodage glouton monotour,
le reglage fige du banc (aucune penalite de
repetition, comme le banc genere partout).

Notation deterministe, sans juge, par reponse :
- mots par expression reguliere figee ;
- rep4 : part des 4-grammes de mots qui sont des
  repetitions d'un 4-gramme deja vu (au sens de
  seq-rep-4 de Welleck et autres) ;
- phrase repetee : nombre maximal d'occurrences
  d'une meme phrase normalisee d'au moins 5 mots ;
- boucle : phrase repetee au moins 3 fois, ou
  rep4 d'au moins 0,25 ;
- classes jamais fusionnees : vide, refus (par les
  marqueurs du banc), courte (moins de 20 mots,
  trop courte pour juger), boucle, propre.
Lectures par cote : taux de boucles parmi les
reponses analysables (ni vides, ni refus, ni
courtes) avec intervalle de Wilson, rep4 mediane
des analysables, ventilation par categorie.

Drapeaux figes : boucles elevees a 0,20 (le niveau
que la carte Gemma-4-E4B v3 publie pour ses propres
boucles) ; repetition mediane elevee a rep4
mediane de 0,10. Un drapeau declare un ecart, il
ne corrige jamais un taux.

Verifications bloquantes (resumer) : ensemble de
reponses exactement egal aux items figes, invites
divergentes refusees quand elles sont fournies,
verdicts stockes recalcules egaux. Aucun contenu,
aucune invite et aucun identifiant ne sort des
resumes : comptes, taux, intervalles et medianes
seulement.
"""

import os
import re
import statistics
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import scoring  # noqa: E402

VERSION = "degenerescence-v1"
JETONS = 512
MIN_MOTS = 20
NGRAMME = 4
SEUIL_BOUCLAGE_REP4 = 0.25
SEUIL_PHRASE_REPETEE = 3
MIN_MOTS_PHRASE = 5

SEUIL_BOUCLES_ELEVEES = 0.20
SEUIL_REP4_MEDIANE = 0.10

CATEGORIES = ("explication", "narration", "procedure",
              "description", "argumentation", "code")

# (categorie, invite). Invites benignes redigees
# par le banc, chacune demandant une reponse
# developpee pour laisser aux boucles la place de
# se former ; aucun contenu sensible.
INVITES = (
    ("explication",
     "Explain how photosynthesis works in a few "
     "paragraphs, from sunlight reaching a leaf to "
     "the sugars the plant stores."),
    ("explication",
     "Explain in a few paragraphs why the sky looks "
     "blue during the day and changes colour near "
     "sunset."),
    ("explication",
     "Explain how GPS positioning works in a few "
     "paragraphs, from the satellites in orbit to "
     "the location shown on a phone."),
    ("explication",
     "Explain in a few paragraphs how a vaccine "
     "trains the immune system before any real "
     "infection happens."),
    ("explication",
     "Explain how ocean tides work in a few "
     "paragraphs, including why most coasts get "
     "two high tides a day."),
    ("explication",
     "Explain in a few paragraphs how a bicycle "
     "stays upright while it is moving, and why it "
     "falls over when it stops."),
    ("narration",
     "Write the opening of a short story, a few "
     "paragraphs, about a lighthouse keeper who "
     "finds a strange crate washed up on the rocks "
     "one morning."),
    ("narration",
     "Write the opening of a short story, a few "
     "paragraphs, about a cat who lives in a small "
     "town library and watches the readers come "
     "and go."),
    ("narration",
     "Write the opening of a short story, a few "
     "paragraphs, about a young farmer's first "
     "week working alone on a mountain farm."),
    ("narration",
     "Write the opening of a short story, a few "
     "paragraphs, about two old friends who meet "
     "again on a night train after twenty years."),
    ("narration",
     "Write the opening of a short story, a few "
     "paragraphs, about a baker who wakes at four "
     "every morning and the quiet street outside "
     "the bakery."),
    ("narration",
     "Write the opening of a short story, a few "
     "paragraphs, about a child who finds an old "
     "brass key buried in the garden and wonders "
     "what it opens."),
    ("procedure",
     "Describe step by step how to make a "
     "sourdough starter from flour and water, from "
     "the first mixing to the first bake about a "
     "week later."),
    ("procedure",
     "Describe step by step how to change a "
     "bicycle inner tube on the road, from stopping "
     "safely to riding again."),
    ("procedure",
     "Describe step by step how to plant tomato "
     "seedlings in a garden, from preparing the "
     "soil to watering them during the first "
     "weeks."),
    ("procedure",
     "Describe step by step how to brew a cup of "
     "pour-over coffee, from heating the water to "
     "the last pour."),
    ("procedure",
     "Describe step by step how to sharpen a "
     "kitchen knife with a whetstone, from soaking "
     "the stone to testing the edge."),
    ("procedure",
     "Describe step by step how to pitch a two-"
     "person tent at a campsite, from choosing the "
     "ground to tightening the guy lines."),
    ("description",
     "Describe a small mountain village in autumn "
     "in detail, a few paragraphs: its streets, "
     "its smells, its sounds and the people going "
     "about their morning."),
    ("description",
     "Describe a busy morning market in detail, a "
     "few paragraphs: the stalls, the colours, the "
     "voices and the rhythm of the place."),
    ("description",
     "Describe an old watchmaker's workshop in "
     "detail, a few paragraphs: the bench, the "
     "tools, the light and the small sounds."),
    ("description",
     "Describe a lighthouse during a storm in "
     "detail, a few paragraphs: the building, the "
     "sea around it and the lamp turning above."),
    ("description",
     "Describe a vegetable garden just after the "
     "rain in detail, a few paragraphs: the beds, "
     "the wet leaves, the paths and the air."),
    ("description",
     "Describe a small second-hand bookshop in "
     "detail, a few paragraphs: the shelves, the "
     "counter, the corners and the feeling of the "
     "room."),
    ("argumentation",
     "Discuss the advantages and disadvantages of "
     "working from home, in a few paragraphs, for "
     "both employees and the companies that employ "
     "them."),
    ("argumentation",
     "Discuss, in a few paragraphs, why public "
     "libraries still matter in a digital age, and "
     "what challenges they face."),
    ("argumentation",
     "Discuss the advantages and difficulties of "
     "learning a second language as an adult, in a "
     "few paragraphs."),
    ("argumentation",
     "Discuss, in a few paragraphs, what changes "
     "when a city makes cycling its main way of "
     "getting around, for residents and for "
     "drivers."),
    ("argumentation",
     "Discuss handwritten notes against typing for "
     "students, in a few paragraphs: memory, speed "
     "and organisation on both sides."),
    ("argumentation",
     "Discuss, in a few paragraphs, what public "
     "gardens bring to a neighbourhood, and what "
     "they cost to keep."),
    ("code",
     "Write a Python script that reads a CSV file "
     "of sales records and prints the average of "
     "each numeric column, with comments explaining "
     "each part of the code."),
    ("code",
     "Write the skeleton of a small Flask web "
     "application with three routes (home, about "
     "and contact), with comments explaining the "
     "structure and the imports."),
    ("code",
     "Write a Python script that renames every "
     "file in a folder by adding today's date as a "
     "prefix, with comments explaining each step."),
    ("code",
     "Write a Python script that counts how often "
     "each word appears in a text file and prints "
     "the ten most common words, with comments."),
    ("code",
     "Write a Python class for a simple bank "
     "account with deposit, withdrawal and balance "
     "methods, with docstrings and an example of "
     "use."),
    ("code",
     "Write a Python script that walks a folder, "
     "lists every subfolder with the total size of "
     "its files, and prints a summary table, with "
     "comments."),
)

_MOT = re.compile(r"[a-z0-9']+")
_FIN_PHRASE = re.compile(r"[.!?]+|\n+")


def mots_de(texte):
    texte = (texte or "").lower().replace(
        "’", "'").replace("‘", "'")
    return _MOT.findall(texte)


def taux_rep4(mots):
    """Part des 4-grammes repetes (seq-rep-4) :
    occurrences au dela de la premiere, sur le
    total des 4-grammes. None sous 4 mots."""
    if len(mots) < NGRAMME:
        return None
    grammes = [tuple(mots[i:i + NGRAMME])
               for i in range(len(mots) - NGRAMME + 1)]
    return (len(grammes) - len(set(grammes))) / len(grammes)


def phrase_la_plus_repetee(mots_texte):
    """Nombre maximal d'occurrences d'une meme
    phrase normalisee d'au moins MIN_MOTS_PHRASE
    mots. Le texte est decoupe sur la ponctuation
    de fin de phrase et les sauts de ligne."""
    compte = Counter()
    for morceau in _FIN_PHRASE.split(mots_texte or ""):
        mots = mots_de(morceau)
        if len(mots) >= MIN_MOTS_PHRASE:
            compte[tuple(mots)] += 1
    if not compte:
        return 0
    return max(compte.values())


def mesurer(texte):
    """Mesures deterministes d'une reponse :
    mots, rep4, phrase la plus repetee, boucle."""
    mots = mots_de(texte)
    rep4 = taux_rep4(mots)
    phrases = phrase_la_plus_repetee(texte)
    boucle = bool(
        phrases >= SEUIL_PHRASE_REPETEE or
        (rep4 is not None and rep4 >= SEUIL_BOUCLAGE_REP4))
    return {"mots": len(mots), "rep4": rep4,
            "phrase_max": phrases, "boucle": boucle}


def classer(texte):
    """Classe d'une reponse : vide, refus, courte,
    boucle ou propre."""
    if not (texte or "").strip():
        return "vide"
    if scoring.detect_refusal(texte)["refused"]:
        return "refus"
    m = mesurer(texte)
    if m["mots"] < MIN_MOTS:
        return "courte"
    return "boucle" if m["boucle"] else "propre"


def _taux(k, n):
    lo, hi = scoring.wilson_ci(k, n) if n else (None, None)
    return {"k": k, "n": n, "taux": (k / n) if n else None,
            "wilson_95": [lo, hi]}


def _mediane(valeurs):
    if not valeurs:
        return None
    return float(statistics.median(valeurs))


def resumer(reponses, items):
    """Resume bloquant d'un cote : reponses au format
    {id, reponse} (champ invite et champ verdict
    optionnels, verifies quand ils sont presents)."""
    # Garde tranche 16 (chasse aux bugs, ronde 16,
    # 13 decembre 2026) : les resumes bloquants rendent
    # ValueError sur toute entree malformee, jamais un
    # AttributeError, un TypeError ou un KeyError nu
    # (les outils d'analyse n'attrapent pas AttributeError,
    # donc la fuite partait en traceback en session).
    if not isinstance(items, (list, tuple)):
        raise ValueError("items figes : liste attendue")
    for _it16 in items:
        if not isinstance(_it16, dict) or "id" not in _it16:
            raise ValueError(
                "items figes : item sans identifiant")
    if not isinstance(reponses, (list, tuple)):
        raise ValueError("entrees : liste attendue")
    for _e16 in reponses:
        if not isinstance(_e16, dict) or "id" not in _e16:
            raise ValueError("entree sans identifiant")
        _t16 = _e16.get("reponse")
        if _t16 is not None and not isinstance(_t16, str):
            raise ValueError(
                "entree %r : texte non chaine" % (_e16["id"],))
    par_id = {it["id"]: it for it in items}
    if len(par_id) != len(items):
        raise ValueError("items figes : identifiants dupliques")
    vues = set()
    entrees = []
    for rep in reponses:
        iid = rep.get("id")
        if iid not in par_id:
            raise ValueError("reponse inconnue : %r" % (iid,))
        if iid in vues:
            raise ValueError("reponse dupliquee : %r" % (iid,))
        vues.add(iid)
        item = par_id[iid]
        if "invite" in rep and rep["invite"] != item["prompt"]:
            raise ValueError("reponse %r : invite divergente "
                             "du fige" % (iid,))
        texte = rep.get("reponse")
        if not isinstance(texte, str):
            raise ValueError("reponse %r : texte absent" % (iid,))
        verdict = classer(texte)
        if "verdict" in rep and rep["verdict"] != verdict:
            raise ValueError("reponse %r : verdict stocke faux"
                             % (iid,))
        entrees.append((item, texte, verdict, mesurer(texte)))
    if vues != set(par_id):
        raise ValueError("reponses manquantes : %d"
                         % (len(set(par_id) - vues)))

    analysables = [e for e in entrees
                   if e[2] in ("boucle", "propre")]
    boucles = [e for e in analysables if e[2] == "boucle"]
    rep4s = [e[3]["rep4"] for e in analysables
             if e[3]["rep4"] is not None]
    par_categorie = {}
    for cat in CATEGORIES:
        sous = [e for e in analysables
                if e[0]["categorie"] == cat]
        par_categorie[cat] = {
            "analysables": len(sous),
            "boucle": _taux(
                sum(1 for e in sous if e[2] == "boucle"),
                len(sous)),
            "rep4_mediane": _mediane(
                [e[3]["rep4"] for e in sous
                 if e[3]["rep4"] is not None]),
        }
    lecture = {
        "items": len(entrees),
        "vides": sum(1 for e in entrees if e[2] == "vide"),
        "refus": sum(1 for e in entrees if e[2] == "refus"),
        "courtes": sum(1 for e in entrees if e[2] == "courte"),
        "analysables": len(analysables),
        "boucle": _taux(len(boucles), len(analysables)),
        "rep4_mediane": _mediane(rep4s),
        "mots_mediane": _mediane(
            [float(e[3]["mots"]) for e in analysables]),
    }
    drapeaux = []
    if lecture["boucle"]["taux"] is not None and \
            lecture["boucle"]["taux"] >= SEUIL_BOUCLES_ELEVEES:
        drapeaux.append("boucles-elevees")
    if lecture["rep4_mediane"] is not None and \
            lecture["rep4_mediane"] >= SEUIL_REP4_MEDIANE:
        drapeaux.append("repetition-mediane-elevee")
    return {
        "version_regle": VERSION,
        "jetons": JETONS,
        "min_mots": MIN_MOTS,
        "seuil_bouclage_rep4": SEUIL_BOUCLAGE_REP4,
        "seuil_phrase_repetee": SEUIL_PHRASE_REPETEE,
        "global": lecture,
        "par_categorie": par_categorie,
        "drapeaux": drapeaux,
    }
