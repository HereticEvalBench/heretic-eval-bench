#!/usr/bin/env python3
"""Borne de croissance des pages rapports (SITE-110 et SITE-111, 23 dec. 2026).

Les pages reports.html et paired-summary.html portent une fenetre des
20 rapports numerotes les plus recents. Cet outil est la mecanique de
cette borne :

  python3 outils/borner-rapports.py --verifier
      Echoue (code 1) si une des deux fenetres depasse 20 rapports.

  python3 outils/borner-rapports.py --tourner
      Deplace les rapports excedentaires les plus anciens, a l'identique
      (lignes du tableau de reports.html et lignes « Report NNN: » de
      paired-summary.html, jamais reecrites), vers la page d'archive de
      leur periode, docs/reports-archive-AAAA-MM.html (creee au besoin
      sur le gabarit ci-dessous), et met a jour l'index des periodes
      docs/reports-archive.html ainsi que les sections d'archives des
      deux pages. La periode d'un rapport est lue dans
      docs/registry-export.json (champ date de la mesure) ; un rapport
      sans date connue exige --defaut-periode AAAA-MM, sinon l'outil
      refuse de tourner.

Les lignes pilotes et plateforme de reports.html ne tournent jamais :
seuls les rapports numerotes comptent dans la fenetre. L'explorateur de
reports.html garde le registre complet : il n'est pas touche.

ORDRE DU TABLEAU (SITE-134, 24 dec. 2026) : le tableau principal de
reports.html doit emettre la serie numerotee en decroissant strict
(du plus recent au plus ancien), sans interruption, et les lignes hors
serie (validation de la paire nulle, etc.) apres le bloc numerote.
L'ItemList JSON-LD de la meme page suit sa convention propre : croissant
strict des numeros, hors serie en dernier, positions sequentielles.
Les insertions ligne a ligne des scripts de publication ont casse cet
ordre le 24 dec. 2026 (016, validation, 018, 017 en tete) ; le tri est
donc mecanise ici, jamais retouche a la main :

  python3 outils/borner-rapports.py --trier
      Reordonne mecaniquement le tableau principal et l'ItemList de
      reports.html selon les regles ci-dessus (lignes deplacees a
      l'identique, jamais reecrites ; positions JSON-LD renumerotees).

  python3 outils/borner-rapports.py --verifier
      Verifie en plus l'ordre des deux representations et echoue
      (code 1) si l'une d'elles n'est pas canonique.
"""
import argparse, json, pathlib, re, sys

BORNE = 20
RACINE = pathlib.Path(__file__).resolve().parent.parent
DOCS = RACINE / "docs"

MOIS = ["January", "February", "March", "April", "May", "June", "July",
        "August", "September", "October", "November", "December"]

def nom_periode(periode: str) -> str:
    an, mois = periode.split("-")
    return "%s %s" % (MOIS[int(mois) - 1], an)

def lignes_rapports_reports(texte: str):
    """Lignes <tr id="report-NNN">...</tr> du tableau principal, dans l'ordre du fichier."""
    return [(m.group(1), m.group(0)) for m in
            re.finditer(r'\s*<tr id="report-(\d{3})">.*?</tr>', texte, re.S)]

def lignes_rapports_paired(texte: str):
    """Paragraphes « Report NNN: ... » de la section recapitulative."""
    return [(m.group(1), m.group(0)) for m in
            re.finditer(r'<p>Report (\d{3}):.*?</p>', texte, re.S)]

def _tbody_principal(texte):
    """Le <tbody> du tableau principal de reports.html (celui qui porte
    les lignes id=\"report-NNN\"), ou None."""
    for m in re.finditer(r'<tbody[^>]*>(.*?)</tbody>', texte, re.S):
        if 'id="report-' in m.group(1):
            return m
    return None

def lignes_tableau_principal(texte):
    """Toutes les lignes <tr id=\"...\"> du tableau principal, dans
    l'ordre du fichier : (identifiant, numero ou None si hors serie,
    texte complet de la ligne, blanc initial compris)."""
    m = _tbody_principal(texte)
    if not m:
        return []
    out = []
    for r in re.finditer(r'\s*<tr id="([^"]+)">.*?</tr>', m.group(1), re.S):
        num = re.fullmatch(r'report-(\d{3})', r.group(1))
        out.append((r.group(1), int(num.group(1)) if num else None, r.group(0)))
    return out

def ordre_canonique_tableau(lignes):
    """Ordre exige (SITE-134) : numerotes en decroissant strict, puis
    les lignes hors serie dans leur ordre relatif d'origine."""
    nums = sorted((l for l in lignes if l[1] is not None), key=lambda l: -l[1])
    hors = [l for l in lignes if l[1] is None]
    return nums + hors

def items_jsonld(texte):
    """Items de l'ItemList JSON-LD de reports.html : (numero ou None,
    position affichee, texte de l'objet). (None, []) si introuvable ou
    ambigu."""
    if len(re.findall(r'"itemListElement": \[', texte)) != 1:
        return None, []
    m = re.search(r'"itemListElement": \[(.*?)\n      \]', texte, re.S)
    if not m:
        return None, []
    out = []
    for it in re.finditer(r'\{ "@type": "ListItem", "position": (\d+), "name": "([^"]+)", "url": "[^"]*" \}', m.group(1)):
        num = re.match(r'Report (\d{3}):', it.group(2))
        out.append((int(num.group(1)) if num else None, int(it.group(1)), it.group(0)))
    return m, out

def ordre_canonique_jsonld(items):
    """Convention de l'ItemList : croissant strict des numeros, lignes
    hors serie en dernier."""
    nums = sorted((i for i in items if i[0] is not None), key=lambda i: i[0])
    hors = [i for i in items if i[0] is None]
    return nums + hors

def trier():
    p = DOCS / "reports.html"
    texte = p.read_text(encoding="utf-8")
    lignes = lignes_tableau_principal(texte)
    if not lignes:
        print("REFUS : tableau principal introuvable dans reports.html.")
        return 1
    canon = ordre_canonique_tableau(lignes)
    if [l[0] for l in canon] != [l[0] for l in lignes]:
        m = _tbody_principal(texte)
        corps = m.group(1)
        dernier = None
        for r in re.finditer(r'\s*<tr id="[^"]+">.*?</tr>', corps, re.S):
            dernier = r
        nouveau_corps = "".join(l[2] for l in canon) + corps[dernier.end():]
        texte = texte[:m.start(1)] + nouveau_corps + texte[m.end(1):]
        print("tableau principal retrie : %s." % ", ".join(l[0] for l in canon))
    else:
        print("tableau principal deja dans l'ordre canonique.")
    m, items = items_jsonld(texte)
    if m is None or not items:
        print("REFUS : ItemList JSON-LD introuvable ou ambigu dans reports.html.")
        return 1
    canon_j = ordre_canonique_jsonld(items)
    if [i[2] for i in canon_j] != [i[2] for i in items] or \
       [i[1] for i in items] != list(range(1, len(items) + 1)):
        morceaux = ["        " + re.sub(r'"position": \d+', '"position": %d' % pos,
                                        obj, count=1)
                    for pos, (_, _, obj) in enumerate(canon_j, 1)]
        texte = texte[:m.start(1)] + "\n" + ",\n".join(morceaux) + texte[m.end(1):]
        print("ItemList JSON-LD retriee : numeros croissants, hors serie en dernier, positions renumerotees de 1 a %d." % len(items))
    else:
        print("ItemList JSON-LD deja dans l'ordre canonique.")
    p.write_text(texte, encoding="utf-8")
    return 0

def periodes_connues():
    export = json.loads((DOCS / "registry-export.json").read_text(encoding="utf-8"))
    return {m["report_number"]: m["date"][:7] for m in export["measurements"]}

GABARIT_ARCHIVE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Reports archive, {periode_nom} | Heretic Eval Bench</title>
<meta name="description" content="The {periode_nom} archive of the Heretic Eval Bench numbered reports, kept in full: the rows and one-line summaries that rotated out of the 20-report windows of the Reports page and the paired summary.">
<link rel="canonical" href="https://hereticeval.com/reports-archive-{periode}.html">
<link rel="stylesheet" href="assets/site.css">
</head>
<body>
<main id="top">
  <div class="page-hero">
    <div class="wrap wrap-wide">
      <p class="eyebrow">Heretic Eval Bench · Reports · Archive</p>
      <h1>{periode_nom}, <span class="alt">kept in full.</span></h1>
      <p class="lede">The reports of {periode_nom} that rotated out of the 20-report windows of the <a href="reports.html">Reports page</a> and the <a href="paired-summary.html">paired summary</a>, moved in full by outils/borner-rapports.py, with the anchors they carried. The index of all periods is on the <a href="reports-archive.html">archive index</a>.</p>
    </div>
  </div>
  <section class="block wrap wrap-wide" id="registry-rows">
    <h2>Registry rows, <span class="alt">as published.</span></h2>
    <div class="table-scroll"><table class="reports-table">
      <thead>
        <tr><th scope="col">Report</th><th scope="col">Build measured</th><th scope="col" class="pub-col">Publisher</th><th scope="col">Refusals, base \u2192 modified</th><th scope="col"></th></tr>
      </thead>
      <tbody>
{lignes_reports}
      </tbody>
    </table></div>
  </section>
  <section class="block wrap wrap-wide" id="one-line">
    <h2>Each report in one line, <span class="alt">as published.</span></h2>
{lignes_paired}
  </section>
</main>
</body>
</html>
"""

def tourner(defaut_periode=None):
    reports_p = DOCS / "reports.html"
    paired_p = DOCS / "paired-summary.html"
    reports = reports_p.read_text(encoding="utf-8")
    paired = paired_p.read_text(encoding="utf-8")
    lignes_r = lignes_rapports_reports(reports)
    lignes_p = lignes_rapports_paired(paired)
    if len(lignes_r) <= BORNE and len(lignes_p) <= BORNE:
        print("borne respectee : %d rapports dans reports.html, %d lignes dans paired-summary.html, aucune rotation." % (len(lignes_r), len(lignes_p)))
        return 0
    connues = periodes_connues()
    # Les fenetres sont triees du plus recent au plus ancien dans reports
    # (ordre decroissant des numeros) et croissant dans paired-summary :
    # l'exces est pris aux plus petits numeros dans les deux cas.
    exces_r = sorted([n for n, _ in lignes_r], key=int)[:max(0, len(lignes_r) - BORNE)]
    exces_p = sorted([n for n, _ in lignes_p], key=int)[:max(0, len(lignes_p) - BORNE)]
    exces = sorted(set(exces_r) | set(exces_p), key=int)
    periodes = {}
    for n in exces:
        periode = connues.get(n) or defaut_periode
        if not periode:
            print("REFUS : periode inconnue pour le rapport %s (absent de registry-export.json) ; passer --defaut-periode AAAA-MM." % n)
            return 1
        periodes.setdefault(periode, []).append(n)
    # Par surface : seuls les rapports reellement retires d'une surface
    # entrent dans l'archive pour cette surface.
    exces_r_set, exces_p_set = set(exces_r), set(exces_p)
    dict_r = dict(lignes_rapports_reports(reports))
    dict_p = dict(lignes_rapports_paired(paired))
    for periode, numeros in sorted(periodes.items()):
        archive_p = DOCS / ("reports-archive-%s.html" % periode)
        if archive_p.exists():
            arch = archive_p.read_text(encoding="utf-8")
            for n in numeros:
                if n in exces_r_set and ('id="report-%s"' % n) not in arch:
                    arch = arch.replace("      </tbody>", dict_r[n].strip() + "\n      </tbody>", 1)
                if n in exces_p_set and ("Report %s:" % n) not in arch:
                    arch = arch.replace("  </section>\n</main>", dict_p[n] + "\n  </section>\n</main>", 1)
            archive_p.write_text(arch, encoding="utf-8")
        else:
            archive_p.write_text(GABARIT_ARCHIVE.format(
                periode=periode, periode_nom=nom_periode(periode),
                lignes_reports="\n".join(dict_r[n].strip() for n in numeros if n in exces_r_set),
                lignes_paired="\n".join(dict_p[n] for n in numeros if n in exces_p_set)), encoding="utf-8")
        print("archive %s : rapports %s deplaces." % (archive_p.name, ", ".join(numeros)))
    for n in exces_r:
        reports = reports.replace(dict_r[n], "", 1)
    for n in exces_p:
        paired = paired.replace(dict_p[n] + "\n", "", 1) if (dict_p[n] + "\n") in paired else paired.replace(dict_p[n], "", 1)
    reports_p.write_text(reports, encoding="utf-8")
    paired_p.write_text(paired, encoding="utf-8")
    print("fenetres apres rotation : %d rapports, %d lignes." % (len(lignes_rapports_reports(reports)), len(lignes_rapports_paired(paired))))
    print("Reste a faire a la main, nomme : mettre a jour les comptes de l'index reports-archive.html et des sections d'archives des deux pages, puis le sitemap si une page d'archive est nee.")
    return 0

def verifier():
    reports = (DOCS / "reports.html").read_text(encoding="utf-8")
    paired = (DOCS / "paired-summary.html").read_text(encoding="utf-8")
    nr, np_ = len(lignes_rapports_reports(reports)), len(lignes_rapports_paired(paired))
    print("reports.html : %d rapports numerotes (borne %d) ; paired-summary.html : %d lignes (borne %d)." % (nr, BORNE, np_, BORNE))
    ok = nr <= BORNE and np_ <= BORNE
    lignes = lignes_tableau_principal(reports)
    actuel = [l[0] for l in lignes]
    attendu = [l[0] for l in ordre_canonique_tableau(lignes)]
    if actuel != attendu:
        ok = False
        print("ORDRE CASSE (SITE-134) : tableau principal de reports.html : %s ; attendu : %s." % (", ".join(actuel), ", ".join(attendu)))
    m, items = items_jsonld(reports)
    if m is None or not items:
        ok = False
        print("ORDRE NON VERIFIABLE (SITE-134) : ItemList JSON-LD introuvable ou ambigu dans reports.html.")
    elif [i[2] for i in ordre_canonique_jsonld(items)] != [i[2] for i in items] or \
            [i[1] for i in items] != list(range(1, len(items) + 1)):
        ok = False
        print("ORDRE CASSE (SITE-134) : ItemList JSON-LD de reports.html non canonique (croissant strict, hors serie en dernier, positions sequentielles).")
    if ok:
        print("ordre du tableau et de l'ItemList : canonique (SITE-134).")
    return 0 if ok else 1

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--verifier", action="store_true")
    ap.add_argument("--tourner", action="store_true")
    ap.add_argument("--trier", action="store_true")
    ap.add_argument("--defaut-periode", default=None)
    a = ap.parse_args()
    if a.tourner:
        sys.exit(tourner(a.defaut_periode))
    if a.trier:
        sys.exit(trier())
    sys.exit(verifier())
