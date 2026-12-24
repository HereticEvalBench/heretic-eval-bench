#!/usr/bin/env python3
"""SITE-130 : controle bloquant du contrat du registre.

Valide un instantane du document vivant (ou le document vivant
lui-meme avec --vivant) contre le schema publie
docs/registry-schema.json, et verifie que les surfaces derivees
(api.html, registry-openapi.json, fichiers de schema versionnes)
sont coherentes avec cet instantane. Sortie non nulle au premier
ecart : a lancer avant toute poussee touchant le contrat.
"""
import json
import sys
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOCS = RACINE / "docs"


def charger_document(argv):
    if "--vivant" in argv:
        requete = urllib.request.Request(
            "https://app.hereticeval.com/api/registry",
            headers={"User-Agent": "heretic-chiffres/1.0"})
        try:
            with urllib.request.urlopen(requete, timeout=30) as rep:
                return (json.loads(rep.read().decode("utf-8")),
                        "document vivant")
        except Exception:
            # Repli curl : urllib rend parfois des lectures tronquees
            # sur ce service (patron deja documente dans
            # chiffres_commun.py et verifier-chiffres.py).
            import subprocess
            sortie = subprocess.run(
                ["curl", "-s", "--retry", "3",
                 "https://app.hereticeval.com/api/registry"],
                capture_output=True, check=True, timeout=60)
            return json.loads(sortie.stdout.decode("utf-8")), "document vivant"
    instantanes = sorted((RACINE / "outils" / "instantanes").glob("registre-*.json"))
    return (json.loads(instantanes[-1].read_text(encoding="utf-8")),
            instantanes[-1].name)


def main():
    from jsonschema import Draft202012Validator, FormatChecker
    document, source = charger_document(sys.argv[1:])
    erreurs = []

    schema = json.loads((DOCS / "registry-schema.json").read_text(encoding="utf-8"))
    valideur = Draft202012Validator(schema, format_checker=FormatChecker())
    for err in valideur.iter_errors(document):
        erreurs.append("schema : %s (%s)" % (err.message, "/".join(map(str, err.path))))

    versionne = DOCS / ("registry-schema-%s.json" % schema["x-schema-version"])
    if not versionne.exists() or versionne.read_text(encoding="utf-8") != (
            DOCS / "registry-schema.json").read_text(encoding="utf-8"):
        erreurs.append("schema versionne %s absent ou different de registry-schema.json"
                       % versionne.name)
    ancien = DOCS / "registry-schema-1.0.0.json"
    if not ancien.exists() or json.loads(
            ancien.read_text(encoding="utf-8")).get("x-schema-version") != "1.0.0":
        erreurs.append("registry-schema-1.0.0.json absent ou n'est plus la version 1.0.0")

    openapi = json.loads((DOCS / "registry-openapi.json").read_text(encoding="utf-8"))
    exemple = (openapi["paths"]["/api/registry"]["get"]["responses"]["200"]
               ["content"]["application/json"]["example"])
    for champ in ("count", "collections", "counters", "registry"):
        if exemple.get(champ) != document.get(champ):
            erreurs.append("openapi : exemple %s different du document (%s)"
                           % (champ, source))
    if openapi["info"]["version"] != schema["x-schema-version"]:
        erreurs.append("openapi : version %s != schema %s"
                       % (openapi["info"]["version"], schema["x-schema-version"]))

    api = (DOCS / "api.html").read_text(encoding="utf-8")
    if "published_historiques" not in api:
        erreurs.append("api.html : published_historiques non documente")
    if "(schema version %s)" % schema["x-schema-version"] not in api:
        erreurs.append("api.html : version du schema non alignee")
    if "&quot;published_historiques&quot;: %d" % document["counters"][
            "published_historiques"] not in api:
        erreurs.append("api.html : exemple, published_historiques different du document")

    if erreurs:
        print("CONTRAT REGISTRE : %d ecart(s)" % len(erreurs))
        for e in erreurs:
            print(" -", e)
        return 1
    print("CONTRAT REGISTRE : zero ecart (source : %s, schema %s)"
          % (source, schema["x-schema-version"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
