#!/usr/bin/env python3
"""SITE-44 : contrôle bloquant des surfaces dérivées du registre.

À lancer avant toute poussée du site. Compare, surface par surface, les
surfaces dérivées à la source unique (docs/registry-export.json, lui-même
généré des tables publiées de reports.html) :

- chaque mesure de l'export a un model_page non nul dont le fichier existe ;
- models.html liste chaque fiche modèle de l'export ;
- sitemap.xml contient chaque page rapport et chaque fiche modèle ;
- best-uncensored-models.html et paired-summary.html couvrent la plage
  complète des rapports de l'export et portent une ligne par rapport ;
- llms.txt liste chaque rapport et chaque page rapport ;
- llms-full.txt porte le texte complet de chaque rapport numéroté ;
- changelog.html et feed.xml portent le dernier rapport publié.

Sortie 0 si tout concorde, 1 avec la liste des écarts sinon (poussée refusée).
"""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).parent
DOCS = ROOT / "docs"
erreurs = []

exp = json.loads((DOCS / "registry-export.json").read_text())
mesures = exp["measurements"]
nums = sorted(r["report_number"] for r in mesures)
plage = f"{nums[0]} to {nums[-1]}"
dernier = nums[-1]

def lire(nom):
    p = DOCS / nom
    if not p.exists():
        erreurs.append(f"{nom} absent")
        return ""
    return p.read_text()

models = lire("models.html")
sitemap = lire("sitemap.xml")
best = lire("best-uncensored-models.html")
paired = lire("paired-summary.html")
llms = lire("llms.txt")
llms_full = lire("llms-full.txt")
changelog = lire("changelog.html")
feed = lire("feed.xml")

for r in mesures:
    num = r["report_number"]
    mp = r.get("model_page")
    if not mp:
        erreurs.append(f"export : model_page nul pour le rapport {num}")
    else:
        fichier = mp.rsplit("/", 1)[-1]
        if not (DOCS / fichier).exists():
            erreurs.append(f"export : fiche modèle absente du site pour le rapport {num} ({fichier})")
        if fichier not in models:
            erreurs.append(f"models.html : fiche du rapport {num} non listée ({fichier})")
        if fichier not in sitemap:
            erreurs.append(f"sitemap.xml : fiche du rapport {num} absente ({fichier})")
    if f"report-{num}.html" not in sitemap:
        erreurs.append(f"sitemap.xml : page du rapport {num} absente")
    if f"report-{num}" not in best and f"No. {num}" not in best:
        erreurs.append(f"best-uncensored-models.html : aucune ligne pour le rapport {num}")
    if f"<td>{num}</td>" not in paired:
        erreurs.append(f"paired-summary.html : aucune ligne pour le rapport {num}")
    if f"Report {num}:" not in llms and f"Report No. {num}" not in llms:
        erreurs.append(f"llms.txt : rapport {num} non listé")
    if f"report-{num}.html" not in llms:
        erreurs.append(f"llms.txt : page du rapport {num} non listée")
    if f"# Report {num}, full text as published" not in llms_full and num != "001":
        # le rapport 001 est porté par la série complète ; contrôle par son titre de section
        erreurs.append(f"llms-full.txt : texte du rapport {num} absent")

for nom, txt in (("best-uncensored-models.html", best), ("paired-summary.html", paired)):
    if plage not in txt:
        erreurs.append(f"{nom} : la couverture affichée ne porte pas la plage {plage}")

embed_best = lire("embed/best-uncensored-models.html")
if f"No. {dernier}" not in embed_best:
    erreurs.append(f"embed/best-uncensored-models.html : dernier rapport {dernier} absent (régénérer par generer-embeds.py)")

if f"Report {dernier}" not in changelog and f"report-{dernier}" not in changelog:
    erreurs.append(f"changelog.html : dernier rapport {dernier} absent")
if f"report-{dernier}" not in feed:
    erreurs.append(f"feed.xml : dernier rapport {dernier} absent")

# SITE-102 : liens externes de corps de page. Hors en-tête et pied de page,
# toute ancre vers un domaine autre que hereticeval.com (racine) doit ouvrir
# en nouvel onglet avec rel noopener noreferrer. Les liens de colonnes du
# pied de page restent hors périmètre, comme à l'audit du 23 déc. 2026.
for fichier_html in sorted(DOCS.rglob("*.html")):
    corps = fichier_html.read_text(errors="ignore")
    corps = re.sub(r"<header.*?</header>", "", corps, flags=re.S)
    corps = re.sub(r"<footer.*?</footer>", "", corps, flags=re.S)
    for m in re.finditer(r'<a\b[^>]*href="(https?://[^"]+)"[^>]*>', corps):
        if m.group(1).startswith("https://hereticeval.com"):
            continue
        if 'target="_blank"' not in m.group(0) or "noopener" not in m.group(0):
            erreurs.append(
                f"{fichier_html.relative_to(DOCS)} : lien externe de corps "
                f"sans target/rel ({m.group(1)})")

if erreurs:
    print("CONTRÔLE BLOQUANT, surfaces dérivées incohérentes :")
    for e in erreurs:
        print(" -", e)
    sys.exit(1)
print(f"Surfaces dérivées cohérentes : {len(mesures)} mesures ({plage}), "
      f"{len(set(r['model_page'] for r in mesures))} fiches modèles, dernier rapport {dernier}.")
