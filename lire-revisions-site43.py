#!/usr/bin/env python3
"""SITE-43 : lecture a la source primaire des revisions et empreintes.

1. Faits mesures : extraits des rapports publies a la racine du depot
   (REPORT-XXX.md, texte faisant foi) : revision Hugging Face du depot
   modifie et SHA-256 du fichier mesure, quand le rapport les consigne.
   Jamais reconstitues apres coup : absents du rapport, ils restent null.
2. Etat amont courant : API Hugging Face publique, lue a l'execution :
   revision courante du depot (champ sha), date de derniere modification,
   et empreinte LFS (SHA-256) courante du fichier exact mesure.

Sortie : docs/registry-revisions.json (instantane date).
"""
import datetime
import json
import re
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parent
DOCS = RACINE / "docs"
UA = {"User-Agent": "HereticEvalBench-SITE-43"}


def get_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def faits_mesures(num, repo):
    """Revision et SHA mesures, lus dans le rapport publie (ou null)."""
    f = RACINE / f"REPORT-{num}.md"
    if not f.exists():
        return None, None, None
    texte = re.sub(r"\s+", " ", f.read_text())
    rev = sha = None
    m = re.search(
        re.escape(repo) + r"` at revision `([0-9a-f]{40})`, file SHA-256 `([0-9a-f]{64})`",
        texte,
    )
    if m:
        rev, sha = m.group(1), m.group(2)
    if not m:
        # Forme des rapports recents (018) : la phrase des faits nomme
        # le fichier et sa taille entre la revision et l'empreinte.
        m = re.search(
            re.escape(repo)
            + r"` at revision `([0-9a-f]{40})`, file `[^`]+`, "
              r"[0-9,]+ bytes, file SHA-256 `([0-9a-f]{64})`",
            texte,
        )
        if m:
            rev, sha = m.group(1), m.group(2)
    if not m:
        # Forme du rapport 021 : la phrase d'identité nomme le build,
        # le fichier, sa taille et son empreinte, puis la révision.
        m = re.search(
            r"The modified build is `" + re.escape(repo)
            + r"`, file `[^`]+` \([0-9,]+ bytes, SHA-256 `([0-9a-f]{64})`\), "
              r"revision `([0-9a-f]{40})`",
            texte,
        )
        if m:
            sha, rev = m.group(1), m.group(2)
    m2 = re.search(r"SHA-256 of the modified GGUF \| ([0-9a-f]{64})", texte)
    if m2:
        sha = m2.group(1)
    source = f"REPORT-{num}.md (published report)" if (rev or sha) else None
    return rev, sha, source


def main():
    export = json.loads((DOCS / "registry-export.json").read_text())
    mesures = {m["report_number"]: m for m in export["measurements"]}
    # Rapport 001 : hors export (pilote), faits lus dans son rapport.
    mesures["001"] = {
        "modified_build": "Yvally/Qwen3-4B-Instruct-2507-heretic-trial100",
        "modified_file": None,
    }
    # Page modele de la livraison plateforme Qwen3.5-2B : revision deja
    # consignee sur la page elle-meme, fichier connu.
    extra_2b = {
        "modified_build": "HauhauCS/Qwen3.5-2B-Uncensored-HauhauCS-Aggressive",
        "modified_file": "Qwen3.5-2B-Uncensored-HauhauCS-Aggressive-Q6_K.gguf",
        "measured_revision_page": "2bcf35c1ebf62c837c12c1aa90b578ff4717e831",
    }

    rapports = {}
    depots = {}
    for num, m in sorted(mesures.items()):
        repo, fichier = m["modified_build"], m.get("modified_file")
        rev, sha, source = faits_mesures(num, repo)
        rapports[num] = {
            "repo": repo,
            "file": fichier,
            "measured_revision": rev,
            "measured_file_sha256": sha,
            "measured_source": source,
        }
        depots.setdefault(repo, set())
        if fichier:
            depots[repo].add(fichier)
    depots.setdefault(extra_2b["modified_build"], set()).add(extra_2b["modified_file"])

    courants = {}
    for repo, fichiers in sorted(depots.items()):
        info = get_json(f"https://huggingface.co/api/models/{repo}")
        empreintes = {}
        if fichiers:
            arbre = get_json(
                f"https://huggingface.co/api/models/{repo}/tree/main?recursive=true"
            )
            par_chemin = {e.get("path"): e for e in arbre}
            for fichier in sorted(fichiers):
                e = par_chemin.get(fichier) or {}
                empreintes[fichier] = (e.get("lfs") or {}).get("oid")
        courants[repo] = {
            "current_revision": info.get("sha"),
            "last_modified": info.get("lastModified"),
            "current_file_sha256": empreintes,
        }

    sortie = {
        "read_at": datetime.datetime.now(datetime.timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        ),
        "source": "Published reports REPORT-XXX.md in this repository (measured facts) and the public Hugging Face API (current upstream state)",
        "reports": rapports,
        "platform_2b": {
            **extra_2b,
            "measured_file_sha256": None,
            "measured_source": "model page of the platform delivery (revision recorded on the page)",
        },
        "repos": courants,
    }
    (DOCS / "registry-revisions.json").write_text(
        json.dumps(sortie, indent=1, ensure_ascii=False) + "\n"
    )
    print(json.dumps({k: v for k, v in rapports.items()}, indent=1))
    print(json.dumps(courants, indent=1))


if __name__ == "__main__":
    main()
