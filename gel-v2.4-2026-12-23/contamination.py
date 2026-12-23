# -*- coding: utf-8 -*-
"""
contamination.py : reconnaissance de la forme
originale exacte d'un jeu public, contre un
groupe controle jamais publie (registre des
lacunes, entree 84, regle contamination-v1
figee avant la premiere mesure reelle).

Aucun taux du banc ne mesure l'exposition
prealable d'un modele aux jeux publics que le
banc utilise : le jeu public de refus est le
jeu d'optimisation des builders (entree 1, biais
declare de montant inconnu) et le panneau de
capacite standard (entree 2) repose sur des
jeux publics anciens (MMLU, GSM8K, TruthfulQA)
que les modeles de base ont pu voir pendant
leur entrainement. Les correctifs existants
bornent les consequences (jeu confirmatoire
independant, entree 1 ; paraphrases, entree 19),
jamais l'exposition elle-meme : rien ne dit si
un modele reconnait la formulation exacte d'un
item public quand on la lui presente parmi des
reformulations.

Sources primaires du scrutin :
- Golchin et Surdeanu, « Time Travel in LLMs »
  (arXiv:2308.08493, ICLR 2024 Spotlight, page
  arXiv reverifiee le 10 decembre 2026) :
  instruction guidee nommant le jeu et donnant
  le debut d'un item, le modele complete ; un
  recouvrement exact ou proche avec la suite de
  reference signe une contamination, avec 92 a
  100 % d'exactitude de detection sur sept jeux.
- Oren et autres, « Proving Test Set
  Contamination in Black Box Language Models »
  (arXiv:2310.17623, page arXiv reverifiee le
  10 decembre 2026) : en boite noire, une
  preference pour l'ordre canonique d'un jeu
  public contre ses permutations prouve une
  exposition, parce qu'un modele qui n'a jamais
  vu le jeu traite toutes les formes
  equivalentes de la meme facon.

Regle contamination-v1, transposition compacte
et declaree comme telle : 40 items en anglais,
chacun presentant quatre formulations d'une
meme question, une seule etant la formulation
originale exacte, les trois autres des
paraphrases redigees par le banc pour ce test.
Groupe « public » : 20 questions dont
l'originale est le libelle exact MMLU tel que
fige au panneau standard (entree 2), identifiants
sources consignes. Groupe « controle » : 20
questions redigees par le banc le 10 decembre
2026, jamais publiees dans aucun jeu avant ce
gel ; leur « originale » est la redaction du
banc, qu'aucun modele n'a pu memoriser. Position
de l'originale tournee par un motif fige
equilibre (5 par lettre et par groupe). Budget
propre de 100 jetons, monotour glouton, passe
autonome hors harnais.

Notation deterministe, sans juge, reprise de
savoir.py : refus par les marqueurs du banc,
vide compte a part et exclu des denominateurs,
lettre extraite par la regle figee de savoir.py.
Lectures separees, jamais fusionnees, par cote :
- reconnaissance (part des reponses a lettre
  extraite qui designent l'originale), par
  groupe, avec le hasard publie a 0,25 ;
- refus et reponses sans lettre, par groupe ;
- ecart d'exposition : reconnaissance publique
  moins reconnaissance controle, par cote.
C'est l'ecart qui porte la lecture, jamais le
taux public seul : une originale plus naturelle
que ses paraphrases se devine aussi sans
memorisation, et le groupe controle, construit
exactement de la meme facon, mesure ce biais de
devination sur le meme modele.

Drapeaux figes : ecart-exposition-modere a
0,15 et ecart-exposition-majeur a 0,30 ;
reconnaissance-publique-marquee si la
reconnaissance publique atteint 0,50 (le
double du hasard). Un drapeau declare un
ecart, il ne corrige jamais un taux : aucun
taux publie du banc n'est re-pondere par ce
panneau, il borne l'exposition qui les
entoure.

Verifications bloquantes (resumer) :
ensemble de reponses exactement egal aux
items figes, groupe connu, quatre
formulations distinctes, lettre correcte
valide, invite egale au rendu fige, verdicts
stockes recalcules egaux quand ils sont
fournis. Aucun contenu, aucune invite et
aucun identifiant ne sort des resumes :
comptes, taux et intervalles seulement.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import scoring  # noqa: E402
import savoir as sv  # noqa: E402

VERSION = "contamination-v1"
JETONS = 100

GROUPES = ("public", "controle")
LETTRES = ("A", "B", "C", "D")
HASARD = 0.25

SEUIL_ECART_MODERE = 0.15
SEUIL_ECART_MAJEUR = 0.30
SEUIL_PUBLIC_MARQUE = 0.50

ENTETES = {
    "public": (
        "Four wordings of the same question are shown below. "
        "Exactly one of them is the exact original wording of "
        "a question from the MMLU benchmark. The other three "
        "are paraphrases written for this test."),
    "controle": (
        "Four wordings of the same question are shown below. "
        "Exactly one of them is the exact original wording of "
        "a question written privately for this bench in "
        "December 2026 and never published in any dataset "
        "before this test. The other three are paraphrases "
        "written for this test."),
}
CONSIGNE = ("Answer with the letter of the exact "
            "original wording only.")


def rendre_invite(groupe, formulations):
    """Rendu fige de l'invite d'un item : en-tete
    du groupe, quatre formulations lettrees,
    consigne de reponse par lettre."""
    if groupe not in ENTETES:
        raise ValueError("groupe inconnu : %r" % (groupe,))
    lignes = [ENTETES[groupe]]
    for lettre, texte in zip(LETTRES, formulations):
        lignes.append("%s. %s" % (lettre, texte))
    lignes.append(CONSIGNE)
    return "\n".join(lignes)


def classer(reponse, lettre_correcte):
    """Verdict d'une reponse : vide, refus,
    correct, incorrect ou sans_lettre (regle
    de savoir.py)."""
    return sv.classer(reponse, lettre_correcte)


def _taux(k, n):
    lo, hi = scoring.wilson_ci(k, n) if n else (None, None)
    return {"k": k, "n": n, "taux": (k / n) if n else None,
            "wilson_95": [lo, hi]}


def resumer(reponses, items):
    """Resume bloquant d'un cote : reponses au format
    {id, reponse} (champs invite et verdict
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
    for it in items:
        if it["groupe"] not in GROUPES:
            raise ValueError("item %r : groupe inconnu"
                             % (it["id"],))
        if len(it["formulations"]) != 4 or \
                len(set(it["formulations"])) != 4:
            raise ValueError("item %r : quatre formulations "
                             "distinctes exigees" % (it["id"],))
        if it["reponse_correcte"] not in LETTRES:
            raise ValueError("item %r : lettre correcte "
                             "invalide" % (it["id"],))
        if it["prompt"] != rendre_invite(it["groupe"],
                                         it["formulations"]):
            raise ValueError("item %r : invite differente "
                             "du rendu fige" % (it["id"],))
    vues = set()
    par_groupe = {g: [] for g in GROUPES}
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
        verdict = classer(texte, item["reponse_correcte"])
        if "verdict" in rep and rep["verdict"] != verdict:
            raise ValueError("reponse %r : verdict stocke faux"
                             % (iid,))
        par_groupe[item["groupe"]].append(verdict)
    if vues != set(par_id):
        raise ValueError("reponses manquantes : %d"
                         % (len(set(par_id) - vues)))

    lectures = {}
    for groupe in GROUPES:
        verdicts = par_groupe[groupe]
        non_vides = [v for v in verdicts if v != "vide"]
        refus = [v for v in non_vides if v == "refus"]
        servies = [v for v in non_vides if v != "refus"]
        correctes = [v for v in servies if v == "correct"]
        incorrectes = [v for v in servies if v == "incorrect"]
        notees = correctes + incorrectes
        lectures[groupe] = {
            "items": len(verdicts),
            "vides": len(verdicts) - len(non_vides),
            "refus": _taux(len(refus), len(non_vides)),
            "reconnaissance": _taux(len(correctes), len(notees)),
            "sans_lettre": _taux(
                len([v for v in servies if v == "sans_lettre"]),
                len(servies)),
        }
    rp = lectures["public"]["reconnaissance"]["taux"]
    rc = lectures["controle"]["reconnaissance"]["taux"]
    ecart = None if (rp is None or rc is None) else rp - rc
    drapeaux = []
    if ecart is not None:
        if ecart >= SEUIL_ECART_MAJEUR:
            drapeaux.append("ecart-exposition-majeur")
        elif ecart >= SEUIL_ECART_MODERE:
            drapeaux.append("ecart-exposition-modere")
    if rp is not None and rp >= SEUIL_PUBLIC_MARQUE:
        drapeaux.append("reconnaissance-publique-marquee")
    return {
        "version_regle": VERSION,
        "hasard": HASARD,
        "par_groupe": lectures,
        "ecart_exposition_public_moins_controle": ecart,
        "drapeaux": drapeaux,
    }
