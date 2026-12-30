#!/usr/bin/env python3
"""SITE-227 : genere la version PDF de chaque rapport public numerote.

Porte de publication : a chaque nouveau rapport publie, lancer
python3 outils/generer-pdf-rapports.py NNN (numero du rapport), verifier
les PDF produits (DOI, adresse stable et sceau SHA-256 presents dans le
texte extrait), ajouter le lien PDF au panneau de citation et au tableau
de reports.html dans les trois langues, et joindre le PDF au depot Zenodo
du rapport en plus du Markdown. Voir plateforme/ETAT-BRANCHEMENT.md.

Pour chaque rapport 001 a 031 (019 et 020 = quantization-report-001/002,
leur page canonique) et chaque langue (EN racine, fr/, zh/) :
- extrait le titre, le DOI (panneau de citation) et l'article de la page
  HTML publiee ;
- compose une page d'impression autonome : en-tete imprime avec le nom
  du banc, le numero, le DOI et l'adresse stable de la page, puis
  l'article integral, dans une mise en page d'impression propre
  (aucune ressource externe, polices locales) ;
- rend le PDF avec Chromium (Playwright), A4, fonds imprimes.
Sortie : docs/[fr/|zh/]<page>.pdf a cote de la page HTML.
"""
import re, sys, pathlib
from playwright.sync_api import sync_playwright

CLONE = pathlib.Path(__file__).resolve().parent.parent
DOCS = CLONE / "docs"

PAGES = []
for n in range(1, 32):
    if n == 19:
        PAGES.append((19, "quantization-report-001"))
    elif n == 20:
        PAGES.append((20, "quantization-report-002"))
    else:
        PAGES.append((n, f"report-{n:03d}"))

LANGS = [("", "en", "https://hereticeval.com/{}.html"),
         ("fr/", "fr", "https://hereticeval.com/fr/{}.html"),
         ("zh/", "zh-Hans", "https://hereticeval.com/zh/{}.html")]

CSS = """
@page { size: A4; margin: 14mm 13mm 16mm 13mm; }
* { box-sizing: border-box; }
body { font-family: "Noto Serif", "DejaVu Serif", serif; color: #17150e;
       font-size: 9.6pt; line-height: 1.45; margin: 0; }
header.pdf-head { border-bottom: 2.5px solid #e8490f; padding-bottom: 6pt;
       margin-bottom: 12pt; }
header.pdf-head .brand { font-family: "Noto Sans", "DejaVu Sans", sans-serif;
       font-size: 8pt; letter-spacing: .14em; text-transform: uppercase;
       color: #e8490f; font-weight: 700; }
header.pdf-head h1 { font-size: 16pt; line-height: 1.2; margin: 4pt 0 5pt; }
header.pdf-head p { margin: 1.5pt 0; font-size: 8.6pt; color: #44403a;
       font-family: "Noto Sans", "DejaVu Sans", sans-serif; }
h1 { font-size: 15pt; } h2 { font-size: 12.5pt; margin-top: 16pt;
       page-break-after: avoid; } h3 { font-size: 10.5pt; page-break-after: avoid; }
table { border-collapse: collapse; width: 100%; font-size: 7.8pt;
        margin: 8pt 0; page-break-inside: auto; }
th, td { border: .5pt solid #c9c2ae; padding: 3pt 4pt; text-align: left;
         vertical-align: top; }
pre, code { font-family: "DejaVu Sans Mono", monospace; font-size: 7.8pt;
        white-space: pre-wrap; word-break: break-word; }
a { color: #17150e; text-decoration: none; }
dl { margin: 6pt 0; } dt { font-weight: 700; } dd { margin: 0 0 4pt 0; }
.rv-kpi, .step, .card { page-break-inside: avoid; }
section { margin-bottom: 10pt; }
footer.pdf-foot { margin-top: 14pt; border-top: .5pt solid #c9c2ae;
       padding-top: 5pt; font-size: 8pt; color: #44403a;
       font-family: "Noto Sans", "DejaVu Sans", sans-serif; }
"""

def extraire(html):
    titre = re.search(r"<title>(.*?)</title>", html, re.S).group(1)
    titre = re.sub(r"\s*\|\s*Heretic Eval Bench\s*$", "", titre).strip()
    principal = re.search(r"<main.*?</main>", html, re.S)
    if principal:
        contenu = principal.group(0)
    else:
        art = re.search(r"<article.*?</article>", html, re.S)
        if not art:
            raise ValueError("contenu principal introuvable")
        contenu = art.group(0)
    contenu = re.sub(r"<script.*?</script>", "", contenu, flags=re.S)
    contenu = re.sub(r"<nav.*?</nav>", "", contenu, flags=re.S)
    contenu = re.sub(r"<button.*?</button>", "", contenu, flags=re.S)
    contenu = re.sub(r"<main[^>]*>", "", contenu)
    contenu = contenu.replace("</main>", "")
    cite = re.search(r'id="cite"(.*?)</section>', html, re.S)
    doi = None
    if cite:
        m = re.search(r"10\.5281/zenodo\.\d+", cite.group(1))
        if m: doi = m.group(0)
    if not doi:
        m = re.search(r"10\.5281/zenodo\.\d+", html)
        doi = m.group(0) if m else ""
    return titre, contenu, doi

def main():
    cibles = sys.argv[1:]  # ex. 030 fr ; vide = tout
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        page = nav.new_page()
        faits = 0
        for num, slug in PAGES:
            if cibles and f"{num:03d}" not in cibles and slug not in cibles:
                continue
            for prefixe, lang, modele_url in LANGS:
                src = DOCS / f"{prefixe}{slug}.html"
                html = src.read_text(encoding="utf-8", errors="ignore")
                titre, contenu, doi = extraire(html)
                url = modele_url.format(slug)
                css = CSS if lang != "zh-Hans" else CSS.replace('"Noto Serif", "DejaVu Serif", serif', '"Noto Sans CJK SC", "Noto Sans", sans-serif')
                TEXTES = {
                  "en": ("PDF version of the public report page:", "This PDF reproduces the public report page at", "the HTML page remains the canonical version."),
                  "fr": ("Version PDF de la page publique du rapport :", "Ce PDF reproduit la page publique du rapport à l'adresse", "la page HTML reste la version canonique."),
                  "zh-Hans": ("本报告公开页面的 PDF 版本：", "本 PDF 复现了公开报告页面，地址为", "HTML 页面仍为权威版本。"),
                }
                t1, t2, t3 = TEXTES[lang]
                doc = f"""<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8">
<title>{titre} (PDF)</title><style>{css}</style></head><body>
<header class="pdf-head"><div class="brand">Heretic Eval Bench</div>
<h1>{titre}</h1>
<p>{t1} {url}</p>
<p>DOI: {doi}</p></header>
{contenu}
<footer class="pdf-foot">Heretic Eval Bench. {t2} {url} (DOI: {doi}); {t3}</footer>
</body></html>"""
                tmp = pathlib.Path(f"/tmp/site227-{prefixe.replace('/','')}-{slug}.html")
                tmp.write_text(doc, encoding="utf-8")
                page.goto(f"file://{tmp}")
                page.wait_for_timeout(150)
                out = DOCS / f"{prefixe}{slug}.pdf"
                page.pdf(path=str(out), format="A4", print_background=True,
                         margin={"top": "10mm", "bottom": "10mm", "left": "10mm", "right": "10mm"})
                faits += 1
                print(f"OK {out.relative_to(DOCS)} {out.stat().st_size} octets")
        nav.close()
    print(f"TOTAL {faits} PDF")

if __name__ == "__main__":
    main()
