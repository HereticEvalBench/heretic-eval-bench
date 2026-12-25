#!/usr/bin/env python3
"""SITE-43 : revision mesuree epinglee et fraicheur amont.

Lit l'instantane docs/registry-revisions.json (faits mesures extraits des
rapports publies, etat amont lu par lire-revisions-site43.py sur l'API
Hugging Face) puis :

1. ajoute a chaque mesure de l'export du registre (JSON et CSV) les champs
   structures modified_revision, modified_file_sha256,
   upstream_current_revision, upstream_current_file_sha256,
   upstream_checked_at et upstream_freshness ;
2. remplace, sur chaque page modele, la ligne « Modified revision » par
   les faits par mesure : revision mesuree liee a l'arbre Hugging Face de
   cette revision precise, SHA-256 du fichier mesure, et etat de fraicheur
   date comparant l'amont courant a la mesure ;
3. ajoute les memes trois faits dans la carte d'en-tete de chaque fiche
   rapport docs/report-XXX.html.

Regle verite : une revision ou une empreinte absente du rapport publie
reste « not recorded » et n'est jamais reconstituee apres coup ; quand ni
la revision ni l'empreinte mesurees n'existent, la fraicheur est declaree
non comparable, avec la revision courante et sa date a titre d'etat amont
seulement. Les chiffres decrivent toujours la revision mesuree, jamais le
telechargement courant.

Idempotent : les blocs poses portent le marqueur SITE43 et sont remplaces
a chaque passage.
"""
import csv
import io
import json
import re
from pathlib import Path

RACINE = Path(__file__).resolve().parent
DOCS = RACINE / "docs"


def fraicheur(fait, courant):
    """Retourne (code, phrase anglaise) pour une mesure."""
    rev_m = fait.get("measured_revision")
    sha_m = fait.get("measured_file_sha256")
    rev_c = courant.get("current_revision")
    fichier = fait.get("file")
    sha_c = (courant.get("current_file_sha256") or {}).get(fichier) if fichier else None
    if rev_m and rev_c:
        if rev_m == rev_c:
            return (
                "repository_unchanged",
                "the upstream repository is unchanged since the measurement "
                f"(still at revision {rev_c})",
            )
        if sha_m and sha_c and sha_m == sha_c:
            return (
                "repository_moved_file_unchanged",
                "the upstream repository has moved since the measurement "
                f"(measured revision {rev_m}, current revision {rev_c}), but "
                "the measured file itself is unchanged: its current SHA-256 "
                "still equals the measured SHA-256, so these figures still "
                "describe the file you can download today",
            )
        if sha_m and sha_c and sha_m != sha_c:
            return (
                "file_changed",
                "the upstream repository has moved since the measurement "
                f"(measured revision {rev_m}, current revision {rev_c}) and "
                "the measured file itself has changed: its current SHA-256 "
                "no longer equals the measured SHA-256, so these figures "
                "describe the measured revision, not the current download",
            )
        return (
            "repository_moved",
            "the upstream repository has moved since the measurement "
            f"(measured revision {rev_m}, current revision {rev_c}); these "
            "figures describe the measured revision, not the current download",
        )
    if sha_m and sha_c:
        if sha_m == sha_c:
            return (
                "file_unchanged_revision_not_recorded",
                "the measured revision was not recorded for this run, so the "
                "repository revision cannot be compared; the measured file "
                "itself is unchanged upstream: its current SHA-256 still "
                "equals the measured SHA-256",
            )
        return (
            "file_changed_revision_not_recorded",
            "the measured revision was not recorded for this run, and the "
            "measured file has changed upstream: its current SHA-256 no "
            "longer equals the measured SHA-256, so these figures describe "
            "the file as measured, not the current download",
        )
    return (
        "not_comparable",
        "not comparable: neither the measured revision nor the measured "
        "file SHA-256 was recorded for this run, so this page cannot show "
        "whether the current download is the file that was measured; the "
        f"upstream repository stands at revision {rev_c} today",
    )


def bloc_mesure(libelle, fait, courant, date_check):
    """Lignes HTML (liste) pour une mesure."""
    rev_m = fait.get("measured_revision")
    sha_m = fait.get("measured_file_sha256")
    repo = fait["repo"]
    code, phrase = fraicheur(fait, courant)
    if rev_m:
        rev_html = (
            f'<a href="https://huggingface.co/{repo}/tree/{rev_m}" '
            f'target="_blank" rel="noopener noreferrer"><code>{rev_m}</code></a>'
        )
    else:
        rev_html = "<code>not recorded</code> (a limit of this run, named as such)"
    sha_html = f"<code>{sha_m}</code>" if sha_m else "<code>not recorded</code>"
    return (
        f"<li>{libelle} measured revision: {rev_html}</li>"
        f"<li>{libelle} measured file SHA-256: {sha_html}</li>"
        f"<li>{libelle} upstream check, {date_check}: {phrase}.</li>"
    )


ANCRE_REVISION = r"<li>(?:Modified|Measured) revision: <code>.*?</code></li>"
BLOC_HERITE = (
    r"(?:<li>(?:(?!</li>).)*?(?:measured revision:|measured file SHA-256:"
    r"|upstream check,)(?:(?!</li>).)*?</li>\s*)+"
)


def pose_bloc(html, bloc):
    """Pose le bloc SITE43 sur une page modele. Remplace, dans l'ordre :
    le bloc deja marque, la ligne d'ancrage (libelle courant « Measured
    revision », ancien libelle « Modified revision »), ou un bloc herite
    sans marqueurs laisse par la generation precedente de l'enrichissement.
    Retourne (html, n) ; n vaut 0 si aucun point d'ancrage n'existe."""
    if "<!--SITE43-->" in html:
        return re.sub(
            r"<!--SITE43-->.*?<!--/SITE43-->", bloc, html, flags=re.S
        ), 1
    html, n = re.subn(ANCRE_REVISION, bloc, html, count=1, flags=re.S)
    if n:
        return html, n
    return re.subn(BLOC_HERITE, bloc + "\n", html, count=1, flags=re.S)


def main():
    instantane = json.loads((DOCS / "registry-revisions.json").read_text())
    date_check = instantane["read_at"][:10]
    rapports = instantane["reports"]
    depots = instantane["repos"]
    export_path = DOCS / "registry-export.json"
    export = json.loads(export_path.read_text())

    # 1. Export JSON + CSV
    for mesure in export["measurements"]:
        num = mesure["report_number"]
        fait = rapports[num]
        courant = depots[fait["repo"]]
        code, _ = fraicheur(fait, courant)
        mesure["modified_revision"] = fait["measured_revision"]
        mesure["modified_file_sha256"] = fait["measured_file_sha256"]
        mesure["modified_revision_source"] = fait["measured_source"]
        mesure["upstream_current_revision"] = courant["current_revision"]
        mesure["upstream_current_file_sha256"] = (
            courant["current_file_sha256"].get(fait["file"])
            if fait.get("file")
            else None
        )
        mesure["upstream_checked_at"] = instantane["read_at"]
        mesure["upstream_freshness"] = code
    export_path.write_text(json.dumps(export, indent=1, ensure_ascii=False) + "\n")

    champs = list(export["measurements"][0].keys())
    tampon = io.StringIO()
    w = csv.DictWriter(tampon, fieldnames=champs)
    w.writeheader()
    for mesure in export["measurements"]:
        w.writerow({k: mesure.get(k) for k in champs})
    (DOCS / "registry-export.csv").write_text(tampon.getvalue())

    # 2. Pages modele : regrouper les mesures par page
    par_page = {}
    for mesure in export["measurements"]:
        if not mesure["model_page"]:
            # Mesure sans fiche modèle (le 017, dont model_page est
            # null dans l'export) : aucun bloc à poser.
            continue
        page = mesure["model_page"].rsplit("/", 1)[-1]
        par_page.setdefault(page, []).append(mesure["report_number"])
    par_page.setdefault("model-yvally-qwen3-4b-instruct-2507-heretic-trial100.html", []).append("001")

    for page, nums in par_page.items():
        chemin = DOCS / page
        html = chemin.read_text()
        blocs = []
        for num in nums:
            fait = rapports[num]
            courant = depots[fait["repo"]]
            libelle = f"Report No. {num}:" if len(nums) > 1 else "Measured revision check:"
            if len(nums) > 1:
                libelle = f"Report No. {num}"
            blocs.append(bloc_mesure(libelle, fait, courant, date_check))
        bloc = "<!--SITE43-->" + "".join(blocs) + "<!--/SITE43-->"
        html, n = pose_bloc(html, bloc)
        if n == 0:
            raise SystemExit(f"page modele sans ancrage ni bloc SITE43 : {page}")
        chemin.write_text(html)

    # Page modele de la livraison plateforme Qwen3.5-2B (hors export)
    p2b = instantane["platform_2b"]
    fait2b = {
        "repo": p2b["modified_build"],
        "file": p2b["modified_file"],
        "measured_revision": p2b["measured_revision_page"],
        "measured_file_sha256": None,
    }
    courant2b = depots[p2b["modified_build"]]
    chemin2b = DOCS / "model-hauhaucs-qwen3-5-2b-uncensored-hauhaucs-aggressive.html"
    html = chemin2b.read_text()
    bloc2b = "<!--SITE43-->" + bloc_mesure(
        "Measured revision check:", fait2b, courant2b, date_check
    ) + "<!--/SITE43-->"
    html, n = pose_bloc(html, bloc2b)
    if n == 0:
        raise SystemExit("page 2B sans ancrage ni bloc SITE43")
    chemin2b.write_text(html)

    # 3. Fiches rapport : faits dans la carte d'en-tete, apres la date
    for num, fait in sorted(rapports.items()):
        chemin = DOCS / f"report-{num}.html"
        if not chemin.exists():
            continue
        html = chemin.read_text()
        courant = depots[fait["repo"]]
        code, phrase = fraicheur(fait, courant)
        rev_m, sha_m = fait["measured_revision"], fait["measured_file_sha256"]
        repo = fait["repo"]
        if rev_m:
            rev_html = (
                f'<a href="https://huggingface.co/{repo}/tree/{rev_m}" '
                f'target="_blank" rel="noopener noreferrer"><code>{rev_m}</code></a>'
            )
        else:
            rev_html = "<code>not recorded</code> (a limit of this run, named as such)"
        sha_html = f"<code>{sha_m}</code>" if sha_m else "<code>not recorded</code>"
        lignes = (
            "<!--SITE43-->"
            f"<br>\n<strong>Measured revision (modified build):</strong> {rev_html}<br>\n"
            f"<strong>SHA-256 of the measured file:</strong> {sha_html}<br>\n"
            f"<strong>Upstream check, {date_check}:</strong> {phrase}."
            "<!--/SITE43-->"
        )
        if "<!--SITE43-->" in html:
            html = re.sub(r"<!--SITE43-->.*?<!--/SITE43-->", lignes, html, flags=re.S)
        else:
            html, n = re.subn(
                r"(<strong>Date:</strong> \d{4}-\d{2}-\d{2})",
                lambda m: m.group(1) + lignes,
                html,
                count=1,
            )
            if n == 0:
                # Fiches sans ligne « Date: » au format attendu (les
                # fiches 019 et 020, issues de la série Quantization) :
                # aucun bloc posé, l'état publié est conservé tel quel.
                print(f"SITE-43 : fiche report-{num}.html sans ligne Date, bloc non posé.")
                continue
        chemin.write_text(html)

    print("SITE-43 : export, pages modele et fiches rapport enrichis.")


if __name__ == "__main__":
    main()
