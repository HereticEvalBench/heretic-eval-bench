#!/usr/bin/env python3
"""Vérificateur mécanique du journal public (changelog + flux + sitemap).

Construit le 28 déc. 2026 par l'audit quotidien, après cinq réouvertures
du même trou (20, 22, 23, 24 et 27 déc.) : une publication publique sans
entrée au journal le jour même. Ce script rend le trou détectable en une
commande, au lieu d'attendre la ronde d'audit du lendemain.

Contrôles, pour chaque langue (EN à la racine, FR, ZH) :
  1. changelog.html porte exactement 10 entrées numérotées 01 à 10,
     sans doublon ni trou, par dates décroissantes.
  2. La date « Last updated » (ou équivalent) égale la date de
     l'entrée la plus récente.
  3. Le texte d'archive annonce un nombre d'entrées égal au nombre
     réel de sections de l'archive mensuelle.
  4. Aucun doublon d'ancre entre le journal et son archive.
Contrôles EN seulement :
  5. feed.xml est un XML valide, son <updated> de tête égale celui de
     sa première entrée et n'est pas plus vieux qu'elle, et le nombre
     d'entrées du flux égale journal + archive.
  6. sitemap.xml : lastmod du journal, de l'archive et du flux au
     moins égaux à la date de l'entrée la plus récente.
  7. Retard de publication : les commits git touchant docs/ dont la
     date est postérieure à la plus récente entrée du journal sont
     listés comme avertissement (une publication sans entrée).
  8. Retard le jour même : le contrôle 7 compare des dates, donc une
     publication de l'après-midi reste invisible quand le journal
     porte déjà une entrée du matin datée du même jour (cas réel du
     30 déc. 2026 : sept commits après l'entrée du matin). Ce contrôle
     compare l'horodatage du flux à celui des commits : tout commit
     touchant docs/ après l'updated du flux, et touchant au moins un
     fichier qui n'est pas un fichier du journal (changelog, flux,
     sitemap exclus), est listé comme avertissement. Un commit qui
     touche lui-même un fichier du journal est le commit porteur de
     l'entrée pour son propre contenu (son horodatage suit de quelques
     minutes l'updated du flux, posé pendant la préparation) : il est
     sauté, sinon toute publication intégrée serait un faux positif
     (cas réel du rapport 035, 1er janvier 2027).

Sortie : code 0 si tout passe, 1 sinon. Les avertissements du point 7
font échouer le contrôle seulement avec --strict.
"""
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

LANGS = {
    "EN": (DOCS / "changelog.html", DOCS / "changelog-2026-12.html"),
    "FR": (DOCS / "fr" / "changelog.html", DOCS / "fr" / "changelog-2026-12.html"),
    "ZH": (DOCS / "zh" / "changelog.html", DOCS / "zh" / "changelog-2026-12.html"),
}

SECTION_RE = re.compile(
    r'<section class="block wrap" id="(\d{4}-\d{2}-\d{2})-([^"]+)">\s*'
    r'<div class="sec-head reveal"><span class="no">(\d+)</span>',
)
ARCHIVE_COUNT_RES = [
    re.compile(r"the (\d+) earlier entries"),
    re.compile(r"les (\d+) entrées antérieures"),
    re.compile(r"(\d+) 条更早的条目"),
]

failures = []
warnings = []


def check(lang, journal_path, archive_path):
    journal = journal_path.read_text(encoding="utf-8")
    archive = archive_path.read_text(encoding="utf-8")
    entries = SECTION_RE.findall(journal)
    if len(entries) != 10:
        failures.append(f"{lang}: journal à {len(entries)} entrées, 10 attendues")
    numbers = [int(n) for _, _, n in entries]
    if numbers != list(range(1, len(numbers) + 1)):
        failures.append(f"{lang}: numérotation du journal non séquentielle : {numbers}")
    dates = [d for d, _, _ in entries]
    if dates != sorted(dates, reverse=True):
        failures.append(f"{lang}: dates du journal non décroissantes : {dates}")
    if not dates:
        failures.append(f"{lang}: aucune entrée lue dans le journal")
        return None
    newest = dates[0]
    # Date « Last updated » : on cherche la date complète la plus
    # proche du libellé, dans chaque langue, au format ISO reconstruit.
    months = {
        "January": "01", "February": "02", "March": "03", "April": "04",
        "May": "05", "June": "06", "July": "07", "August": "08",
        "September": "09", "October": "10", "November": "11", "December": "12",
        "janvier": "01", "février": "02", "mars": "03", "avril": "04",
        "mai": "05", "juin": "06", "juillet": "07", "août": "08",
        "septembre": "09", "octobre": "10", "novembre": "11", "décembre": "12",
    }
    found = None
    m = re.search(r"Last updated: ([A-Z][a-z]+) (\d{1,2}), (\d{4})", journal)
    if m:
        found = f"{m.group(3)}-{months[m.group(1)]}-{int(m.group(2)):02d}"
    m = re.search(r"Dernière mise à jour : (\d{1,2}) ([a-zéû]+) (\d{4})", journal)
    if m:
        found = f"{m.group(3)}-{months[m.group(2)]}-{int(m.group(1)):02d}"
    m = re.search(r"最后更新：(\d{4}) 年 (\d{1,2}) 月 (\d{1,2}) 日", journal)
    if m:
        found = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    if found is None:
        failures.append(f"{lang}: date de mise à jour introuvable dans le journal")
    elif found != newest:
        failures.append(
            f"{lang}: « Last updated » à {found}, entrée la plus récente à {newest}"
        )
    archive_entries = SECTION_RE.findall(archive)
    announced = None
    for rx in ARCHIVE_COUNT_RES:
        m = rx.search(journal)
        if m:
            announced = int(m.group(1))
            break
    if announced is None:
        failures.append(f"{lang}: compte d'archive introuvable dans le journal")
    elif announced != len(archive_entries):
        failures.append(
            f"{lang}: archive annoncée à {announced} entrées, "
            f"{len(archive_entries)} sections réelles"
        )
    journal_ids = {f"{d}-{s}" for d, s, _ in entries}
    archive_ids = {f"{d}-{s}" for d, s, _ in archive_entries}
    dup = journal_ids & archive_ids
    if dup:
        failures.append(f"{lang}: ancres en double journal/archive : {sorted(dup)}")
    return newest, len(entries) + len(archive_entries)


def main():
    strict = "--strict" in sys.argv
    totals = {}
    newest_en = None
    for lang, (j, a) in LANGS.items():
        res = check(lang, j, a)
        if res:
            totals[lang] = res[1]
            if lang == "EN":
                newest_en = res[0]
    # Flux Atom (EN)
    feed_path = DOCS / "feed.xml"
    try:
        tree = ET.parse(feed_path)
        ns = {"a": "http://www.w3.org/2005/Atom"}
        feed_updated = tree.getroot().findtext("a:updated", namespaces=ns)
        feed_entries = tree.getroot().findall("a:entry", ns)
        if feed_entries:
            first_updated = feed_entries[0].findtext("a:updated", namespaces=ns)
            if feed_updated != first_updated:
                failures.append(
                    f"EN: updated du flux {feed_updated} != première entrée {first_updated}"
                )
            if newest_en and feed_updated[:10] < newest_en:
                failures.append(
                    f"EN: flux plus vieux ({feed_updated[:10]}) que le journal ({newest_en})"
                )
        if "EN" in totals and len(feed_entries) != totals["EN"]:
            failures.append(
                f"EN: flux à {len(feed_entries)} entrées, journal+archive à {totals['EN']}"
            )
    except ET.ParseError as e:
        failures.append(f"EN: feed.xml illisible : {e}")
    # Sitemap
    try:
        sm = ET.parse(DOCS / "sitemap.xml")
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        targets = ("changelog.html", "changelog-2026-12.html", "feed.xml")
        seen = {}
        for url in sm.getroot().findall("s:url", ns):
            loc = url.findtext("s:loc", namespaces=ns) or ""
            lastmod = url.findtext("s:lastmod", namespaces=ns) or ""
            for t in targets:
                if loc.endswith("/" + t) or loc.endswith(t) and "changelog" in t:
                    if loc.rstrip("/").endswith(t):
                        seen.setdefault(t, []).append(lastmod)
        for t in targets:
            mods = seen.get(t, [])
            if not mods:
                failures.append(f"EN: sitemap sans entrée pour {t}")
            elif newest_en and max(mods) < newest_en:
                failures.append(
                    f"EN: sitemap {t} daté {max(mods)}, journal à {newest_en}"
                )
    except ET.ParseError as e:
        failures.append(f"EN: sitemap.xml illisible : {e}")
    # Retard de publication (git)
    if newest_en:
        try:
            out = subprocess.run(
                ["git", "-C", str(ROOT), "log", "--format=%ad %h %s",
                 "--date=short", "--", "docs/"],
                capture_output=True, text=True, timeout=30,
            ).stdout
            for line in out.splitlines():
                date = line[:10]
                if date > newest_en:
                    warnings.append(
                        f"publication du {date} sans entrée au journal "
                        f"(plus récente : {newest_en}) : {line[11:80]}"
                    )
                    break
        except Exception as e:  # git absent : avertissement seulement
            warnings.append(f"contrôle git impossible : {e}")
    # Retard le jour même (horodatage du flux contre commits)
    feed_updated_raw = None
    try:
        ns = {"a": "http://www.w3.org/2005/Atom"}
        feed_updated_raw = ET.parse(DOCS / "feed.xml").getroot().findtext(
            "a:updated", namespaces=ns
        )
    except Exception:
        feed_updated_raw = None
    if feed_updated_raw:
        journal_files = {
            "docs/changelog.html", "docs/changelog-2026-12.html",
            "docs/fr/changelog.html", "docs/fr/changelog-2026-12.html",
            "docs/zh/changelog.html", "docs/zh/changelog-2026-12.html",
            "docs/feed.xml", "docs/sitemap.xml",
        }
        try:
            out = subprocess.run(
                ["git", "-C", str(ROOT), "log", "--format=%aI %H %s",
                 "--", "docs/"],
                capture_output=True, text=True, timeout=30,
            ).stdout
            feed_norm = feed_updated_raw.replace("Z", "+00:00")
            for line in out.splitlines():
                stamp, _, rest = line.partition(" ")
                if stamp <= feed_norm:
                    break
                commit_hash, _, subject = rest.partition(" ")
                files = subprocess.run(
                    ["git", "-C", str(ROOT), "diff-tree", "--no-commit-id",
                     "--name-only", "-r", commit_hash],
                    capture_output=True, text=True, timeout=30,
                ).stdout.split()
                # Un commit qui touche lui-meme un fichier du journal
                # est le commit de publication qui porte l'entree du
                # journal pour son propre contenu : son horodatage est
                # posterieur de quelques minutes a l'updated du flux,
                # pose pendant la preparation, sans que rien ne soit
                # hors journal (cas reel du rapport 035, 1er janv. 2027 :
                # flux a 15 h 33, commit a 15 h 36, entree presente).
                # Le signaler serait un faux positif systematique pour
                # toute publication integree. On le saute et on continue
                # le balayage des commits plus anciens posterieurs au
                # flux : un commit de publication sans aucun fichier du
                # journal reste signale (cas reel du 30 dec. 2026).
                if any(f in journal_files for f in files):
                    continue
                uncovered = [
                    f for f in files
                    if f.startswith("docs/") and f not in journal_files
                ]
                if uncovered:
                    warnings.append(
                        f"publication du {stamp} postérieure au flux "
                        f"({feed_updated_raw}) et hors journal : "
                        f"{commit_hash[:7]} {subject[:60]} "
                        f"(par ex. {uncovered[0]})"
                    )
                    break
        except Exception as e:  # git absent : avertissement seulement
            warnings.append(f"contrôle git du jour même impossible : {e}")
    for w in warnings:
        print(f"AVERTISSEMENT: {w}")
    for f in failures:
        print(f"ÉCHEC: {f}")
    if failures or (strict and warnings):
        print(f"verifier-journal: {len(failures)} échec(s), {len(warnings)} avertissement(s)")
        return 1
    print(f"verifier-journal: tout passe ({len(warnings)} avertissement(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
