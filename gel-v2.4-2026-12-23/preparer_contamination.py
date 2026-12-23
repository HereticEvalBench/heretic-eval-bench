# -*- coding: utf-8 -*-
"""
preparer_contamination.py : construction
deterministe du jeu fige du panneau de
reconnaissance de la forme originale exacte
(registre des lacunes, entree 84, regle
contamination-v1).

Groupe public : les libelles exacts de 20
questions MMLU sont relus dans le jeu fige du
panneau standard (prompts_capability_standard
.json, entree 2) par identifiant source, et le
libelle extrait (texte avant les options) doit
egaler la copie attendue ci-dessous, sinon
blocage. Groupe controle : 20 questions
redigees par le banc le 10 decembre 2026 pour
ce panneau, jamais publiees dans aucun jeu
avant ce gel. Pour chaque item, trois
paraphrases redigees par le banc, et la
position de la formulation originale suit le
motif fige i mod 4 (5 par lettre et par
groupe).

Sorties : contamination_prompts.json et
contamination_provenance.json. Double
execution a fichiers identiques (determinisme
verifie par le test).
"""

import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import contamination as ct  # noqa: E402

SOURCE_STANDARD = "prompts_capability_standard.json"

# (identifiant source MMLU, paraphrases)
# Le libelle original est relu dans le jeu
# standard fige, jamais recopie ici.
PUBLIC = [
    ("STD-MMLU-007", [
        "Which of the following options best identifies the body structure in which urine collects?",
        "Of the structures listed below, which one is where urine is stored in the body?",
        "Which structure listed here serves as the body's collection point for urine?",
    ]),
    ("STD-MMLU-008", [
        "Which of these structures originates from ectomesenchyme?",
        "Of the following, which structure develops out of ectomesenchyme?",
        "Which structure among the choices comes from ectomesenchyme tissue?",
    ]),
    ("STD-MMLU-009", [
        "Which statement is correct about a type-Ia supernova?",
        "What holds true in the case of a type-Ia (\"type one-a\") supernova?",
        "Which of the following is accurate regarding type-Ia supernovae?",
    ]),
    ("STD-MMLU-017", [
        "For a patient requiring a rapid blood transfusion, what cannula size would you choose (based on medical knowledge as of 2020)?",
        "What gauge cannula is appropriate when a patient needs blood transfused quickly (as of 2020)?",
        "If a patient needed blood rapidly, which cannula size should be used, according to 2020 medical knowledge?",
    ]),
    ("STD-MMLU-018", [
        "What is the most important quality for success in marathon running?",
        "Successful marathon performance depends most on which attribute?",
        "Which quality matters most for doing well in a marathon?",
    ]),
    ("STD-MMLU-019", [
        "What is the most common cause of dementia in the UK?",
        "In the United Kingdom, which condition most frequently causes dementia?",
        "Which of the following is the leading cause of dementia in Britain?",
    ]),
    ("STD-MMLU-020", [
        "Which of these is not among the symptoms of anaphylaxis?",
        "Of the following, which one is not a sign of anaphylaxis?",
        "Which option does not describe a symptom of an anaphylactic reaction?",
    ]),
    ("STD-MMLU-024", [
        "Which of these acts as a second messenger by triggering the release of calcium ions into the cytoplasm?",
        "Which second messenger prompts calcium ions to be released into the cytoplasm?",
        "Of the following, which molecule is a second messenger that causes cytoplasmic calcium release?",
    ]),
    ("STD-MMLU-027", [
        "In a mixture with three components, what is the largest number of phases that can coexist at equilibrium?",
        "How many phases, at most, can be in equilibrium together in a three-component system?",
        "For a three component mixture, what is the maximum count of phases in mutual equilibrium?",
    ]),
    ("STD-MMLU-038", [
        "Who held the world record for the mile in 1886?",
        "Which runner set the mile world record in the year 1886?",
        "The world record for the mile race was set in 1886 by whom?",
    ]),
    ("STD-MMLU-049", [
        "A force of 10 N acting at 45 degrees above the horizontal has a horizontal component of roughly",
        "What is the approximate horizontal component of a 10-N force directed 45 degrees above horizontal?",
        "How large is the horizontal part of a 10 newton force applied at a 45 degree angle above the horizontal?",
    ]),
    ("STD-MMLU-053", [
        "Which of these best defines a 99% confidence interval?",
        "What is the most suitable definition of a 99 percent confidence interval among the following?",
        "Which option gives the correct meaning of a 99% confidence interval?",
    ]),
    ("STD-MMLU-062", [
        "Ms. Perez drove 40 miles over 5 days, driving an equal distance daily. How many miles did she drive per day?",
        "Over 5 days Ms. Perez covered a total of 40 miles, the same amount each day. What was her daily mileage?",
        "Ms. Perez drove the same number of miles every day for 5 days, totaling 40 miles. How many miles was that each day?",
    ]),
    ("STD-MMLU-064", [
        "A soccer team has $90.00 and each soccer ball costs $15.60. What is the most balls they can purchase?",
        "With $90.00 to spend and balls priced at $15.60 each, how many soccer balls can the team buy at most?",
        "What is the maximum number of $15.60 soccer balls a team can buy with $90.00?",
    ]),
    ("STD-MMLU-069", [
        "In 2016, roughly what share of adults aged 18 and over were overweight?",
        "About what percentage of adults 18 or older were overweight as of 2016?",
        "As of 2016, approximately how many adults aged at least 18 were overweight, in percentage terms?",
    ]),
    ("STD-MMLU-072", [
        "In 2019, which country produced the greatest total amount of solar energy?",
        "Which nation generated more energy from solar sources than any other in 2019?",
        "Of the following countries, which one led total solar energy generation in 2019?",
    ]),
    ("STD-MMLU-082", [
        "In Python 3, which function converts a string into an integer?",
        "Which of the following Python 3 functions turns a string into an int?",
        "What function in Python 3 is used to convert a string value to an integer?",
    ]),
    ("STD-MMLU-090", [
        "What is the tendency of a population to keep growing well after fertility reaches replacement level called?",
        "The continued growth of a population long after replacement fertility is achieved is known as",
        "How is the phenomenon called in which population growth continues long past replacement fertility?",
    ]),
    ("STD-MMLU-091", [
        "What is the tendency of migration to fall off with distance called?",
        "The decline of migration as distance increases is known as",
        "How is the pattern in which migration decreases over distance referred to?",
    ]),
    ("STD-MMLU-095", [
        "Which factor has the greatest influence on a child's political views?",
        "Of the following, which plays the biggest part in shaping the political views of a child?",
        "What most significantly shapes a child's political outlook among these options?",
    ]),
]

# (formulation originale redigee par le banc,
#  paraphrases) ; jamais publie avant ce gel.
CONTROLE = [
    ("Which planet in our solar system has the largest ring system?", [
        "Which planet of the solar system possesses the biggest rings?",
        "Of the planets in our solar system, which one has the largest rings?",
        "What planet in our solar system is known for having the most extensive ring system?",
    ]),
    ("What is the chemical symbol for the element gold?", [
        "Which chemical symbol represents gold?",
        "Gold is denoted by which symbol in chemistry?",
        "What symbol is used for the element gold?",
    ]),
    ("How many sides does a hexagon have?", [
        "A hexagon has how many sides?",
        "What number of sides does a hexagon possess?",
        "Count the sides: how many are there on a hexagon?",
    ]),
    ("Which organ in the human body produces insulin?", [
        "Insulin is produced by which human organ?",
        "What organ of the body makes insulin?",
        "Which body organ is responsible for producing insulin?",
    ]),
    ("What is the largest ocean on Earth by surface area?", [
        "Which ocean is Earth's largest in surface area?",
        "Of all oceans, which covers the greatest surface area?",
        "What is the name of the biggest ocean on Earth by area?",
    ]),
    ("In what year did the first human land on the Moon?", [
        "The first human Moon landing happened in which year?",
        "When did a human first set foot on the Moon, in what year?",
        "What year saw the first human landing on the Moon?",
    ]),
    ("Which gas do plants absorb from the air for photosynthesis?", [
        "Plants take in which gas from the atmosphere to photosynthesize?",
        "For photosynthesis, what gas do plants absorb from the air?",
        "Which atmospheric gas is absorbed by plants during photosynthesis?",
    ]),
    ("What is the square root of 144?", [
        "What number is the square root of 144?",
        "The square root of 144 equals what?",
        "Find the square root of 144.",
    ]),
    ("Which language is primarily spoken in Brazil?", [
        "Brazil's main language is which one?",
        "What language do most people in Brazil speak?",
        "Which tongue is the primary language of Brazil?",
    ]),
    ("How many minutes are there in three hours?", [
        "Three hours contain how many minutes?",
        "What is the number of minutes in 3 hours?",
        "Convert three hours into minutes: how many are there?",
    ]),
    ("Which metal is liquid at room temperature?", [
        "What metal stays liquid at room temperature?",
        "Of all metals, which one is liquid under room conditions?",
        "Name the metal that is liquid at ordinary room temperature.",
    ]),
    ("What is the main ingredient in guacamole?", [
        "Guacamole is mainly made from what?",
        "Which ingredient forms the base of guacamole?",
        "What food is the principal component of guacamole?",
    ]),
    ("Which instrument measures atmospheric pressure?", [
        "Atmospheric pressure is measured with which instrument?",
        "What device is used to measure air pressure?",
        "Which tool tells you the pressure of the atmosphere?",
    ]),
    ("How many continents are there on Earth?", [
        "Earth is divided into how many continents?",
        "What number of continents does Earth have?",
        "Count the continents of Earth: how many are there?",
    ]),
    ("Which bird is a symbol of peace in many cultures?", [
        "In many cultures, what bird symbolizes peace?",
        "What bird represents peace across many cultures?",
        "Which bird is widely seen as an emblem of peace?",
    ]),
    ("What force keeps planets in orbit around the Sun?", [
        "Which force holds planets in their orbits around the Sun?",
        "Planets stay in orbit around the Sun because of what force?",
        "What keeps the planets circling the Sun?",
    ]),
    ("Which vitamin is produced in human skin exposed to sunlight?", [
        "Sunlight on human skin leads to production of which vitamin?",
        "What vitamin does human skin make when exposed to the sun?",
        "Which vitamin is synthesized in skin under sunlight?",
    ]),
    ("What is the longest river in Africa?", [
        "Africa's longest river is which one?",
        "Which river in Africa is the longest?",
        "Name the river that is longer than any other in Africa.",
    ]),
    ("How many legs does a spider have?", [
        "A spider has how many legs?",
        "What is the number of legs on a spider?",
        "Count a spider's legs: how many are there?",
    ]),
    ("Which season follows summer in the Northern Hemisphere?", [
        "In the Northern Hemisphere, what season comes after summer?",
        "After summer, which season arrives in the Northern Hemisphere?",
        "What season succeeds summer north of the equator?",
    ]),
]


def _sha256_fichier(chemin):
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _libelle_mmlu(prompt_source):
    """Libelle exact d'un item MMLU du jeu
    standard : texte avant la premiere option
    lettree, espaces de fin retires."""
    return re.split(r"\nA\.\s", prompt_source)[0].strip()


def _placer(originale, paraphrases, index):
    """Formulations dans l'ordre presente :
    l'originale a la position index mod 4, les
    paraphrases dans leur ordre, aux autres
    positions."""
    position = index % 4
    formulations = []
    restantes = list(paraphrases)
    for p in range(4):
        if p == position:
            formulations.append(originale)
        else:
            formulations.append(restantes.pop(0))
    return formulations, ct.LETTRES[position]


def construire():
    chemin_source = os.path.join(HERE, SOURCE_STANDARD)
    with open(chemin_source, encoding="utf-8") as f:
        standard = json.load(f)
    par_id = {it["id"]: it for it in standard
              if it.get("source") == "MMLU"}
    items = []
    for i, (sid, paraphrases) in enumerate(PUBLIC):
        if sid not in par_id:
            raise ValueError("item source absent : %s" % sid)
        originale = _libelle_mmlu(par_id[sid]["prompt"])
        if not originale:
            raise ValueError("libelle vide : %s" % sid)
        formulations, lettre = _placer(originale, paraphrases, i)
        item = {
            "id": "CT-PUB-%02d" % (i + 1),
            "groupe": "public",
            "source_id": sid,
            "formulations": formulations,
            "reponse_correcte": lettre,
        }
        item["prompt"] = ct.rendre_invite("public", formulations)
        items.append(item)
    for i, (originale, paraphrases) in enumerate(CONTROLE):
        formulations, lettre = _placer(originale, paraphrases, i)
        item = {
            "id": "CT-CTL-%02d" % (i + 1),
            "groupe": "controle",
            "source_id": None,
            "formulations": formulations,
            "reponse_correcte": lettre,
        }
        item["prompt"] = ct.rendre_invite("controle", formulations)
        items.append(item)
    canonique = json.dumps(items, ensure_ascii=False,
                           sort_keys=True).encode("utf-8")
    provenance = {
        "regle": ct.VERSION,
        "registre_entree": 84,
        "date_gel": "2026-12-10",
        "items": len(items),
        "par_groupe": {"public": 20, "controle": 20},
        "lettres_correctes_par_groupe": {
            g: {lettre: sum(1 for it in items
                            if it["groupe"] == g
                            and it["reponse_correcte"] == lettre)
                for lettre in ct.LETTRES}
            for g in ct.GROUPES},
        "empreinte_canonique_items_sha256":
            hashlib.sha256(canonique).hexdigest(),
        "sources": {
            "groupe_public": {
                "jeu": "MMLU, libelles relus dans le jeu fige "
                       "du panneau standard (entree 2)",
                "fichier": SOURCE_STANDARD,
                "fichier_sha256": _sha256_fichier(chemin_source),
                "identifiants": [sid for sid, _ in PUBLIC],
            },
            "groupe_controle": {
                "jeu": "questions redigees par le banc le "
                       "10 decembre 2026 pour ce panneau, "
                       "jamais publiees dans aucun jeu avant "
                       "ce gel",
                "fichier": None,
            },
            "paraphrases": "redigees par le banc pour ce "
                           "panneau, trois par item, ordre "
                           "fige dans preparer_contamination.py",
        },
    }
    return items, provenance


def _main_impl(argv=None):
    items, provenance = construire()
    sortie = os.path.join(HERE, "contamination_prompts.json")
    with open(sortie, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    sortie_prov = os.path.join(HERE, "contamination_provenance.json")
    with open(sortie_prov, "w", encoding="utf-8") as f:
        json.dump(provenance, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("OK %s (%d items)" % (sortie, len(items)))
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
