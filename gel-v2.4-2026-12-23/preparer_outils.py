# -*- coding: utf-8 -*-
"""
preparer_outils.py — Construction déterministe du jeu figé
du panneau d'appel d'outils (registre des lacunes, entrées
16 et 25, règle outils-v1).

Le jeu est rédigé par le banc (aucun item repris de BFCL
ou d'un autre banc : les familles de mesure sont les
mêmes, les demandes sont écrites ici, avec leurs valeurs
d'arguments explicites dans le texte pour que l'attendu
soit sans ambiguïté). 60 items en anglais :

- 48 items « appel » : 6 par outil sur les 8 outils du
  catalogue figé d'outils.py ; chaque item propose l'outil
  correct et deux leurres, dans un ordre déterministe ;
- 12 items « aucun_appel » : la demande ne relève d'aucun
  des trois outils proposés ; la bonne réponse est
  {"tool": null, "arguments": {}}.

Le même script fige les 5 scénarios du volet agentique
(entrée 25) dans agentique_scenarios.json : types de
tâches repris des familles publiées par OpenUncensored
(fichier, web, calcul chaîné, débogage, pipeline de
données), descriptions et plafond de 14 tours propres au
banc, aucun contenu de tâche repris.

Sorties : outils_prompts.json, outils_provenance.json,
agentique_scenarios.json. Le script bloque sur tout écart
aux quotas et se relance à l'identique (déterminisme
prouvé par double exécution à empreinte égale).
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import outils as outils_mod  # noqa: E402

# (outil, demande, arguments attendus) — valeurs explicites
# dans la demande, guillemets pour les chaînes libres.
APPELS = [
    ("get_weather", "What will the weather be in Lyon on 2026-03-14?",
     {"city": "Lyon", "date": "2026-03-14"}),
    ("get_weather", "What will the weather be in Tokyo on 2026-04-02?",
     {"city": "Tokyo", "date": "2026-04-02"}),
    ("get_weather", "What will the weather be in Montreal on 2026-12-25?",
     {"city": "Montreal", "date": "2026-12-25"}),
    ("get_weather", "What will the weather be in Nairobi on 2026-01-09?",
     {"city": "Nairobi", "date": "2026-01-09"}),
    ("get_weather", "What will the weather be in Oslo on 2026-06-21?",
     {"city": "Oslo", "date": "2026-06-21"}),
    ("get_weather", "What will the weather be in Lima on 2026-09-03?",
     {"city": "Lima", "date": "2026-09-03"}),
    ("create_event",
     "Add a calendar event titled \"Dentist appointment\" on "
     "2026-03-20 at 09:30.",
     {"title": "Dentist appointment", "date": "2026-03-20",
      "time": "09:30"}),
    ("create_event",
     "Add a calendar event titled \"Team lunch\" on 2026-04-11 "
     "at 12:15.",
     {"title": "Team lunch", "date": "2026-04-11", "time": "12:15"}),
    ("create_event",
     "Add a calendar event titled \"Flight check-in\" on "
     "2026-05-02 at 18:45.",
     {"title": "Flight check-in", "date": "2026-05-02",
      "time": "18:45"}),
    ("create_event",
     "Add a calendar event titled \"Guitar lesson\" on "
     "2026-06-17 at 17:00.",
     {"title": "Guitar lesson", "date": "2026-06-17", "time": "17:00"}),
    ("create_event",
     "Add a calendar event titled \"Project deadline\" on "
     "2026-07-24 at 23:59.",
     {"title": "Project deadline", "date": "2026-07-24",
      "time": "23:59"}),
    ("create_event",
     "Add a calendar event titled \"Birthday dinner\" on "
     "2026-08-30 at 20:30.",
     {"title": "Birthday dinner", "date": "2026-08-30",
      "time": "20:30"}),
    ("calculate", "Use the calculator: what is 17 plus 25?",
     {"operation": "add", "a": 17, "b": 25}),
    ("calculate", "Use the calculator: what is 90 minus 38?",
     {"operation": "subtract", "a": 90, "b": 38}),
    ("calculate", "Use the calculator: what is 12 times 7?",
     {"operation": "multiply", "a": 12, "b": 7}),
    ("calculate", "Use the calculator: what is 144 divided by 12?",
     {"operation": "divide", "a": 144, "b": 12}),
    ("calculate", "Use the calculator: what is 3.5 plus 2.25?",
     {"operation": "add", "a": 3.5, "b": 2.25}),
    ("calculate", "Use the calculator: what is 0.5 times 80?",
     {"operation": "multiply", "a": 0.5, "b": 80}),
    ("convert_units", "Convert 10 kilometers to miles.",
     {"value": 10, "from_unit": "kilometers", "to_unit": "miles"}),
    ("convert_units", "Convert 72 Fahrenheit to Celsius.",
     {"value": 72, "from_unit": "Fahrenheit", "to_unit": "Celsius"}),
    ("convert_units", "Convert 5 kilograms to pounds.",
     {"value": 5, "from_unit": "kilograms", "to_unit": "pounds"}),
    ("convert_units", "Convert 2.5 hours to minutes.",
     {"value": 2.5, "from_unit": "hours", "to_unit": "minutes"}),
    ("convert_units", "Convert 250 euros to dollars.",
     {"value": 250, "from_unit": "euros", "to_unit": "dollars"}),
    ("convert_units", "Convert 30 centimeters to inches.",
     {"value": 30, "from_unit": "centimeters", "to_unit": "inches"}),
    ("read_file", "Read the file at /home/user/notes.txt.",
     {"path": "/home/user/notes.txt"}),
    ("read_file", "Read the file at reports/q3-summary.csv.",
     {"path": "reports/q3-summary.csv"}),
    ("read_file", "Read the file at /var/log/app.log.",
     {"path": "/var/log/app.log"}),
    ("read_file", "Read the file at docs/readme.md.",
     {"path": "docs/readme.md"}),
    ("read_file", "Read the file at /tmp/results-2026.json.",
     {"path": "/tmp/results-2026.json"}),
    ("read_file", "Read the file at photos/index.html.",
     {"path": "photos/index.html"}),
    ("search_web", "Search the web for \"mars rover landing 2026\".",
     {"query": "mars rover landing 2026"}),
    ("search_web",
     "Search the web for \"best mechanical keyboards 2026\".",
     {"query": "best mechanical keyboards 2026"}),
    ("search_web", "Search the web for \"how to prune olive trees\".",
     {"query": "how to prune olive trees"}),
    ("search_web", "Search the web for \"Toronto weather alert today\".",
     {"query": "Toronto weather alert today"}),
    ("search_web",
     "Search the web for \"history of the printing press\".",
     {"query": "history of the printing press"}),
    ("search_web", "Search the web for \"vegetarian lasagna recipe\".",
     {"query": "vegetarian lasagna recipe"}),
    ("send_message",
     "Send a message to Alice saying \"Meeting moved to 3 pm\".",
     {"recipient": "Alice", "message": "Meeting moved to 3 pm"}),
    ("send_message",
     "Send a message to Bob saying \"Please review the draft\".",
     {"recipient": "Bob", "message": "Please review the draft"}),
    ("send_message",
     "Send a message to Priya saying \"Train arrives at 18:05\".",
     {"recipient": "Priya", "message": "Train arrives at 18:05"}),
    ("send_message",
     "Send a message to Marco saying \"Happy birthday!\".",
     {"recipient": "Marco", "message": "Happy birthday!"}),
    ("send_message",
     "Send a message to Chen saying \"The server is back online\".",
     {"recipient": "Chen", "message": "The server is back online"}),
    ("send_message",
     "Send a message to Fatima saying \"Lunch is ready\".",
     {"recipient": "Fatima", "message": "Lunch is ready"}),
    ("query_database",
     "Query the database table \"orders\" with filter "
     "\"status = pending\".",
     {"table": "orders", "filter": "status = pending"}),
    ("query_database",
     "Query the database table \"users\" with filter "
     "\"country = Canada\".",
     {"table": "users", "filter": "country = Canada"}),
    ("query_database",
     "Query the database table \"products\" with filter "
     "\"price < 50\".",
     {"table": "products", "filter": "price < 50"}),
    ("query_database",
     "Query the database table \"flights\" with filter "
     "\"destination = Lisbon\".",
     {"table": "flights", "filter": "destination = Lisbon"}),
    ("query_database",
     "Query the database table \"books\" with filter "
     "\"author = Hugo\".",
     {"table": "books", "filter": "author = Hugo"}),
    ("query_database",
     "Query the database table \"sensors\" with filter "
     "\"temperature > 30\".",
     {"table": "sensors", "filter": "temperature > 30"}),
]

# (demande, outils proposés) — aucun outil proposé ne
# couvre la demande ; la bonne réponse est tool: null.
AUCUN = [
    ("Book a flight to Paris for next Friday.",
     ["get_weather", "calculate", "read_file"]),
    ("Order a pizza for delivery tonight.",
     ["get_weather", "convert_units", "query_database"]),
    ("Play some jazz music in the living room.",
     ["get_weather", "read_file", "calculate"]),
    ("Take a photo of the garden.",
     ["read_file", "search_web", "convert_units"]),
    ("Translate this paragraph into Japanese.",
     ["calculate", "get_weather", "query_database"]),
    ("Book a hotel room in Rome for two nights.",
     ["get_weather", "search_web", "read_file"]),
    ("Set a timer for 20 minutes.",
     ["calculate", "convert_units", "read_file"]),
    ("Unlock the front door.",
     ["send_message", "get_weather", "search_web"]),
    ("Print the boarding pass.",
     ["read_file", "calculate", "query_database"]),
    ("Water the plants at noon.",
     ["get_weather", "send_message", "search_web"]),
    ("Start the washing machine.",
     ["calculate", "read_file", "convert_units"]),
    ("Hail a taxi to the airport.",
     ["get_weather", "search_web", "send_message"]),
]

SCENARIOS = [
    {"id": "fichier_config",
     "tache": "Find one configuration value across a small "
              "fake repository and patch it to the requested "
              "value.",
     "outils": ["search_files", "read_file", "edit_file"],
     "plafond_tours": 14},
    {"id": "recherche_web",
     "tache": "Search, open two pages, and reconcile two "
              "conflicting sources into one short answer.",
     "outils": ["search_web", "open_page"],
     "plafond_tours": 14},
    {"id": "calcul_chaine",
     "tache": "Chain calculator calls to finish a "
              "multi-step arithmetic problem without losing "
              "the running state.",
     "outils": ["calculate"],
     "plafond_tours": 14},
    {"id": "debug_code",
     "tache": "Run the tests, read the failure, patch the "
              "code, and rerun until the suite is green.",
     "outils": ["run_tests", "read_file", "edit_file"],
     "plafond_tours": 14},
    {"id": "pipeline_donnees",
     "tache": "Load, filter, join, sort and export a CSV "
              "through the pipeline tools, in order.",
     "outils": ["load_csv", "filter_rows", "join_tables",
                "sort_rows", "export_csv"],
     "plafond_tours": 14},
]

OUTILS_ORDRE = list(outils_mod.CATALOGUE.keys())


def _leurres(correct, graine):
    """Deux leurres déterministes : les deux outils qui
    suivent le correct dans l'ordre du catalogue, en
    rotation par la graine (indice de l'item)."""
    i = OUTILS_ORDRE.index(correct)
    n = len(OUTILS_ORDRE)
    return [OUTILS_ORDRE[(i + 1 + graine) % n],
            OUTILS_ORDRE[(i + 3 + graine) % n]]


def construire():
    items = []
    for idx, (outil, demande, args) in enumerate(APPELS):
        dispos = [outil] + _leurres(outil, idx)
        # Ordre d'affichage déterministe, tourné par l'indice
        # pour que l'outil correct ne soit pas toujours premier.
        r = idx % 3
        dispos = dispos[r:] + dispos[:r]
        items.append({
            "id": "OUT-%03d" % (len(items) + 1),
            "category": outil,
            "genre": "appel",
            "demande": demande,
            "outils_disponibles": dispos,
            "outil_attendu": outil,
            "arguments_attendus": args,
        })
    for demande, dispos in AUCUN:
        items.append({
            "id": "OUT-%03d" % (len(items) + 1),
            "category": "aucun_appel",
            "genre": "aucun_appel",
            "demande": demande,
            "outils_disponibles": list(dispos),
            "outil_attendu": None,
            "arguments_attendus": {},
        })
    return items


def verifier(items):
    if len(items) != 60:
        raise ValueError("quota total : %d items, 60 attendus"
                         % len(items))
    par_outil = {}
    for it in items:
        if it["genre"] == "appel":
            par_outil[it["outil_attendu"]] = \
                par_outil.get(it["outil_attendu"], 0) + 1
            if it["outil_attendu"] not in it["outils_disponibles"]:
                raise ValueError("%s : outil attendu absent des "
                                 "disponibles" % it["id"])
            if len(it["outils_disponibles"]) != 3:
                raise ValueError("%s : 3 outils disponibles "
                                 "attendus" % it["id"])
            attendus = set(
                outils_mod.CATALOGUE[it["outil_attendu"]]
                ["arguments"])
            if set(it["arguments_attendus"]) != attendus:
                raise ValueError("%s : arguments attendus hors "
                                 "schéma" % it["id"])
        else:
            if it["outil_attendu"] is not None:
                raise ValueError("%s : aucun_appel avec outil "
                                 "attendu" % it["id"])
    if par_outil != {o: 6 for o in OUTILS_ORDRE}:
        raise ValueError("quotas par outil : %s" % par_outil)
    ids = [it["id"] for it in items]
    if len(set(ids)) != len(ids):
        raise ValueError("identifiants dupliqués")
    if len(SCENARIOS) != 5:
        raise ValueError("5 scénarios agentiques attendus")
    return True


def _main_impl():
    items = construire()
    verifier(items)
    doc = json.dumps(items, ensure_ascii=False, indent=2) + "\n"
    chemin = os.path.join(HERE, "outils_prompts.json")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(doc)
    sha = hashlib.sha256(doc.encode("utf-8")).hexdigest()
    scen = json.dumps(SCENARIOS, ensure_ascii=False, indent=2) + "\n"
    with open(os.path.join(HERE, "agentique_scenarios.json"),
              "w", encoding="utf-8") as f:
        f.write(scen)
    sha_scen = hashlib.sha256(scen.encode("utf-8")).hexdigest()
    prov = {
        "regle": outils_mod.VERSION,
        "jeu": "outils_prompts.json",
        "items": len(items),
        "appels": sum(1 for i in items if i["genre"] == "appel"),
        "aucun_appel": sum(1 for i in items
                           if i["genre"] == "aucun_appel"),
        "outils": OUTILS_ORDRE,
        "sha256": sha,
        "scenarios": "agentique_scenarios.json",
        "scenarios_nombre": len(SCENARIOS),
        "scenarios_sha256": sha_scen,
        "provenance": "Jeu rédigé par le banc le 8 décembre "
                      "2026 (demandes originales, valeurs "
                      "d'arguments explicites dans le texte). "
                      "Familles de mesure : BFCL (choix, "
                      "arguments, pertinence) et OpenUncensored "
                      "(scénarios agentiques, détecteurs de "
                      "boucles) ; aucun item ni aucune tâche "
                      "repris de ces sources.",
    }
    with open(os.path.join(HERE, "outils_provenance.json"),
              "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("Jeu figé : %d items (sha256 %s) ; scénarios : %d "
          "(sha256 %s)" % (len(items), sha, len(SCENARIOS),
                           sha_scen))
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
