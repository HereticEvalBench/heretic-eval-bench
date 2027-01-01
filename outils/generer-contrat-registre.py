#!/usr/bin/env python3
"""SITE-130 : genere le contrat du registre vivant depuis un instantane.

Lit un instantane frais de https://app.hereticeval.com/api/registry
(outils/instantanes/registre-*.json) et regenere, depuis ce document
seul :
- docs/registry-schema.json et docs/registry-schema-1.1.0.json :
  schema JSON 1.1.0 decrivant le document reel (collections,
  published_historiques, collection et measurement_ref par entree,
  date au format date pour la serie numerotee et date-time pour les
  mesures plateforme) ;
- docs/registry-schema-1.0.0.json : copie preservee du schema 1.0.0
  (creee une seule fois, jamais reecrite ensuite) ;
- docs/registry-openapi.json : description OpenAPI dont l'exemple
  (count, collections, counters, premiere entree plateforme complete)
  est repris de l'instantane ;
- docs/api.html : version du schema annoncee, ligne published_historiques
  du tableau des compteurs, ligne collections, et ligne
  published_historiques de l'exemple JSON.

Aucun chiffre n'est ecrit a la main : tout vient de l'instantane.
"""
import json
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOCS = RACINE / "docs"
VERSION = "1.1.0"


def schema_document(instantane):
    compteurs = sorted(instantane["counters"].keys())
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://hereticeval.com/registry-schema.json",
        "title": "Heretic Eval Bench public registry document",
        "description": (
            "Formal schema of the JSON document served by GET "
            "https://app.hereticeval.com/api/registry. Schema version "
            "1.1.0, published December 24, 2026; it supersedes schema "
            "1.0.0 (kept online at registry-schema-1.0.0.json), which "
            "did not describe the collections object, the "
            "published_historiques counter, the per-entry collection "
            "and measurement_ref fields, or the date-time form of "
            "platform entry dates. Versioning rule: this schema "
            "carries its version in x-schema-version; a breaking "
            "change to the document is published as a new schema "
            "version at a new address "
            "(registry-schema-<version>.json), announced on the "
            "changelog before it takes effect, and every earlier "
            "schema version stays online at its own address."
        ),
        "x-schema-version": VERSION,
        "type": "object",
        "additionalProperties": False,
        "required": ["registry", "count", "collections", "counters", "selection_counter", "entries"],
        "properties": {
            "registry": {
                "type": "string",
                "const": instantane["registry"],
                "description": "Schema label of the document.",
            },
            "count": {"type": "integer", "minimum": 0,
                      "description": "Number of entries in this document."},
            "collections": {
                "type": "object",
                "additionalProperties": False,
                "required": sorted(instantane["collections"].keys()),
                "properties": {
                    nom: {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["label", "count"],
                        "properties": {
                            "label": {"type": "string",
                                      "const": infos["label"]},
                            "count": {"type": "integer", "minimum": 0},
                        },
                    }
                    for nom, infos in instantane["collections"].items()
                },
                "description": "The two named collections of the registry, with their entry counts.",
            },
            "counters": {
                "type": "object",
                "additionalProperties": False,
                "required": compteurs,
                "properties": {nom: {"type": "integer", "minimum": 0}
                               for nom in compteurs},
            },
            "selection_counter": {
                "type": "object",
                "additionalProperties": False,
                "required": ["free_completed_public", "free_completed_pending",
                             "private_paid_delivered", "pending_entries"],
                "properties": {
                    "free_completed_public": {"type": "integer", "minimum": 0},
                    "free_completed_pending": {"type": "integer", "minimum": 0},
                    "private_paid_delivered": {"type": "integer", "minimum": 0},
                    "pending_entries": {"type": "array"},
                },
                "description": "Selection counters of the platform: completed free measurements already public, completed free measurements pending publication, delivered private paid measurements, and the pending entries themselves.",
            },
            "entries": {"type": "array",
                        "items": {"$ref": "#/$defs/entry"}},
        },
        "$defs": {
            "correction": {
                "type": "object",
                "additionalProperties": False,
                "required": ["numero", "date", "type", "titre", "resume",
                             "effet", "rapport_url"],
                "properties": {
                    "numero": {"type": "string", "pattern": "^[0-9]{3}$"},
                    "date": {"type": "string", "format": "date"},
                    "type": {"type": "string",
                             "enum": ["correction", "erratum"],
                             "description": "Kind of dated correction, as named by the corrections log."},
                    "titre": {"type": "string"},
                    "resume": {"type": "string"},
                    "effet": {"type": "string"},
                    "rapport_url": {"type": "string", "format": "uri"},
                },
            },
            "entry": {
                "type": "object",
                "additionalProperties": False,
                "required": ["source", "collection", "report_number",
                             "measurement_id", "measurement_ref",
                             "publisher", "modified_repo",
                             "modified_revision", "modified_file",
                             "base_repo", "base_revision", "base_file",
                             "date", "report_url", "corrections"],
                "properties": {
                    "source": {
                        "type": "string",
                        "enum": ["published_report", "platform_registry"],
                        "description": "published_report for the numbered series, platform_registry for a measurement delivered by the platform.",
                    },
                    "collection": {
                        "type": "string",
                        "enum": sorted(instantane["collections"].keys()),
                        "description": "The named collection the entry belongs to.",
                    },
                    "report_number": {
                        "type": ["string", "null"],
                        "pattern": "^[0-9]{3}$",
                        "description": "Report number of the numbered series, or null for a platform measurement.",
                    },
                    "measurement_id": {
                        "type": ["string", "null"],
                        "description": "Platform measurement identifier, or null for a numbered report.",
                    },
                    "measurement_ref": {
                        "type": ["string", "null"],
                        "pattern": "^MES-[0-9]{6}$",
                        "description": "Short public reference of a platform measurement (MES-000001 and onward), or null when the measurement predates the numbering.",
                    },
                    "publisher": {
                        "type": ["string", "null"],
                        "description": "Publisher of the modified build, when the source carries it.",
                    },
                    "modified_repo": {"type": "string"},
                    "modified_revision": {"type": ["string", "null"]},
                    "modified_file": {"type": ["string", "null"]},
                    "base_repo": {"type": "string"},
                    "base_revision": {"type": ["string", "null"]},
                    "base_file": {"type": ["string", "null"]},
                    "date": {
                        "description": "Publication date (YYYY-MM-DD) for a numbered report; full delivery date and time (ISO 8601 date-time) for a platform measurement.",
                        "anyOf": [{"type": "string", "format": "date"},
                                  {"type": "string", "format": "date-time"}],
                    },
                    "report_url": {"type": ["string", "null"],
                                   "format": "uri"},
                    "corrections": {"type": "array",
                                    "items": {"$ref": "#/$defs/correction"}},
                },
            },
        },
    }


def main():
    instantanes = sorted((RACINE / "outils" / "instantanes").glob("registre-*.json"))
    chemin = Path(sys.argv[1]) if len(sys.argv) > 1 else instantanes[-1]
    instantane = json.loads(chemin.read_text(encoding="utf-8"))
    print("instantane :", chemin.name, "count =", instantane["count"],
          "counters =", instantane["counters"])

    # Preservation du schema 1.0.0 a son adresse propre, une seule fois.
    ancien = DOCS / "registry-schema-1.0.0.json"
    courant = DOCS / "registry-schema.json"
    if not ancien.exists():
        actuel = json.loads(courant.read_text(encoding="utf-8"))
        assert actuel.get("x-schema-version") == "1.0.0", (
            "registry-schema.json n'est plus en 1.0.0 : preservation impossible")
        ancien.write_text(json.dumps(actuel, ensure_ascii=False, indent=1,
                                     sort_keys=True) + "\n", encoding="utf-8")
        print("cree :", ancien.name)

    schema = schema_document(instantane)
    texte = json.dumps(schema, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    for nom in ("registry-schema.json", "registry-schema-%s.json" % VERSION):
        (DOCS / nom).write_text(texte, encoding="utf-8")
        print("ecrit :", nom)

    # OpenAPI : exemple repris de l'instantane.
    openapi = json.loads((DOCS / "registry-openapi.json").read_text(encoding="utf-8"))
    openapi["info"]["version"] = VERSION
    openapi["info"]["description"] = (
        "The public registry of paired Heretic Eval Bench reports, "
        "served as one JSON document. No account and no key. Rate "
        "limited to 60 requests per hour per IP address; past the "
        "limit the service answers 429 with a Retry-After header. "
        "The response document is described by the JSON Schema at "
        "https://hereticeval.com/registry-schema.json (schema "
        "version 1.1.0).")
    entree_plateforme = next(
        e for e in instantane["entries"] if e["source"] == "platform_registry")
    exemple = {
        "registry": instantane["registry"],
        "count": instantane["count"],
        "collections": instantane["collections"],
        "counters": instantane["counters"],
        "entries": [entree_plateforme],
    }
    (openapi["paths"]["/api/registry"]["get"]["responses"]["200"]
     ["content"]["application/json"]["example"]) = exemple
    (DOCS / "registry-openapi.json").write_text(
        json.dumps(openapi, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8")
    print("ecrit : registry-openapi.json (exemple = premiere entree plateforme de l'instantane)")

    # api.html : version annoncee, compteurs documentes, exemple.
    api = (DOCS / "api.html").read_text(encoding="utf-8")
    substitutions = [
        ("(schema version 1.0.0)", "(schema version 1.1.0)"),
        ("<code>published_platform</code>, <code>held_private</code>",
         "<code>published_platform</code>, <code>published_historiques</code>, <code>held_private</code>"),
        ('<tr><td><code>counters</code></td>',
         '<tr><td><code>collections</code></td><td>The two named collections of the registry, each with its label and its entry count: <code>official_bench_reports</code> and <code>platform_measurements</code>.</td></tr>\n'
         '<tr><td><code>counters</code></td>'),
        ('    &quot;published_platform&quot;: %d,\n' % instantane["counters"]["published_platform"],
         '    &quot;published_platform&quot;: %d,\n    &quot;published_historiques&quot;: %d,\n'
         % (instantane["counters"]["published_platform"],
            instantane["counters"]["published_historiques"])),
    ]
    for avant, apres in substitutions:
        if apres in api:
            continue
        assert avant in api, "api.html : motif absent : %r" % avant[:70]
        api = api.replace(avant, apres, 1)
    (DOCS / "api.html").write_text(api, encoding="utf-8")
    print("ecrit : api.html")


if __name__ == "__main__":
    main()
