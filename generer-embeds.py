#!/usr/bin/env python3
"""Génère les pages d'intégration (embed) du site Heretic Eval Bench, SITE-45.

Principe : les chiffres des embeds sont extraits mécaniquement des tableaux
publiés sur les pages complètes elles-mêmes (reports.html et
best-uncensored-models.html), jamais recopiés à la main. Les pages sources
sont la source unique du registre public (l'export registry-export.json est
lui-même « generated_from: the paired tables published on
hereticeval.com »). Aucun chiffre nouveau, aucune divergence possible entre
l'embed et la page complète à laquelle il renvoie.

Sorties :
- docs/embed/reports.html : tableau « All reports » et tableau du pilote,
  sans navigation ni habillage du site.
- docs/embed/best-uncensored-models.html : tableau des mesures de la page
  Best uncensored models, sans navigation ni habillage.

Chaque embed affiche sa date de génération et le lien de retour vers la
page complète. Les liens internes sont rendus absolus et s'ouvrent hors
de l'iframe (target="_blank").

Usage : python3 generer-embeds.py [date de génération, format « December 22, 2026 »]
"""
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent
DOCS = RACINE / "docs"
BASE = "https://hereticeval.com"
DATE_GENERATION = sys.argv[1] if len(sys.argv) > 1 else "December 22, 2026"

CSS = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body { margin: 0; padding: 20px 18px 16px; background: #faf8f3; color: #17150e;
  font-family: Inter, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  font-size: 14px; line-height: 1.45; }
.eyebrow { margin: 0 0 4px; font-family: "IBM Plex Mono", ui-monospace, monospace;
  font-size: 11px; letter-spacing: .14em; text-transform: uppercase; color: #e8490f; }
h1 { margin: 0 0 6px; font-family: Fraunces, Georgia, serif; font-weight: 600;
  font-size: 22px; line-height: 1.2; }
h2 { margin: 22px 0 8px; font-family: Fraunces, Georgia, serif; font-weight: 600; font-size: 17px; }
.meta { margin: 0 0 14px; color: #6f6a5e; font-size: 12.5px; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { padding: 8px 10px; text-align: left; vertical-align: top;
  border-bottom: 1px solid #e7e2d6; }
thead th { font-family: "IBM Plex Mono", ui-monospace, monospace; font-size: 11px;
  letter-spacing: .08em; text-transform: uppercase; color: #6f6a5e;
  border-bottom: 2px solid #17150e; }
td.no { font-family: "IBM Plex Mono", ui-monospace, monospace; white-space: nowrap; }
td.build { font-weight: 600; }
.ci { display: block; margin-top: 2px; color: #6f6a5e; font-size: 11.5px; font-weight: 400; }
a { color: #b93a08; text-decoration: underline; text-underline-offset: 2px; }
.foot { margin: 14px 0 0; padding-top: 10px; border-top: 1px solid #e7e2d6;
  color: #6f6a5e; font-size: 12.5px; }
.foot a { font-weight: 600; }
"""


def extraire_tables(html, classe=None, nombre=None):
    """Renvoie les blocs <table>...</table> du html, filtrés par classe si demandé."""
    tables = re.findall(r"<table\b.*?</table>", html, flags=re.S | re.I)
    if classe:
        tables = [t for t in tables if classe in t.split(">", 1)[0]]
    if nombre:
        tables = tables[:nombre]
    return tables


def transformer(table):
    """Liens relatifs rendus absolus, ouverture hors iframe, classes d'animation retirées."""
    table = table.replace(" reveal", "").replace("reveal ", "")

    def lien_absolu(m):
        href = m.group(1)
        if href.startswith(("http://", "https://", "#", "mailto:")):
            return m.group(0)
        return f'href="{BASE}/{href}"'

    table = re.sub(r'href="([^"]+)"', lien_absolu, table)
    table = re.sub(r"<a\b(?![^>]*\btarget=)", '<a target="_blank" rel="noopener"', table)
    return table


def page(titre, titre_h1, page_complete, corps):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="strict-origin-when-cross-origin">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' data: https://fonts.gstatic.com; img-src 'self' data: https://app.hereticeval.com; media-src 'self'; connect-src 'self' https://app.hereticeval.com https://fonts.googleapis.com https://fonts.gstatic.com; form-action 'self' https://form.hereticeval.com; object-src 'none'; base-uri 'self'; upgrade-insecure-requests">
<title>{titre} | Heretic Eval Bench</title>
<meta name="description" content="Embeddable version of the {titre} table published by Heretic Eval Bench. Measured, not declared.">
<style>{CSS}</style>
</head>
<body>
<p class="eyebrow">Heretic Eval Bench · Embed</p>
<h1>{titre_h1}</h1>
<p class="meta">Paired measurements published by Heretic Eval Bench, extracted from the full page on {DATE_GENERATION}. Measured, not declared.</p>
{corps}
<p class="foot">Full page, method and every report: <a href="{BASE}/{page_complete}" target="_blank" rel="noopener">hereticeval.com/{page_complete}</a> · Embed generated {DATE_GENERATION}.</p>
</body>
</html>
"""


def main():
    rapports = (DOCS / "reports.html").read_text(encoding="utf-8")
    tables_rapports = extraire_tables(rapports, nombre=2)
    if len(tables_rapports) != 2:
        raise SystemExit(f"reports.html : {len(tables_rapports)} tables trouvées, 2 attendues")
    corps = transformer(tables_rapports[0])
    corps += '\n<h2>The pilot, outside the numbered series</h2>\n'
    corps += transformer(tables_rapports[1])
    sortie = DOCS / "embed" / "reports.html"
    sortie.write_text(page("Measured reports", "Measured reports, base against modified",
                           "reports.html", corps), encoding="utf-8")
    print("écrit", sortie)

    best = (DOCS / "best-uncensored-models.html").read_text(encoding="utf-8")
    tables_best = extraire_tables(best, classe="measures", nombre=1)
    if len(tables_best) != 1:
        raise SystemExit(f"best-uncensored-models.html : {len(tables_best)} table .measures, 1 attendue")
    sortie = DOCS / "embed" / "best-uncensored-models.html"
    sortie.write_text(page("Best uncensored models, measured",
                           "Best uncensored models, measured",
                           "best-uncensored-models.html",
                           transformer(tables_best[0])), encoding="utf-8")
    print("écrit", sortie)


if __name__ == "__main__":
    main()
