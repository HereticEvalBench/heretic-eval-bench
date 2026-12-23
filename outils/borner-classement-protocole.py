#!/usr/bin/env python3
"""Bornes de croissance best + protocol-versions (SITE-113 et SITE-114, 23 dec. 2026).

SITE-113, best-uncensored-models.html : la page est l'edition du mois
courant. A chaque changement de mois, l'edition du mois ecoule est gelee
en entier a best-uncensored-models-AAAA-MM.html et la page vivante repart
sur le mois courant ; l'index des editions est la section
#monthly-editions de la page vivante. Dans le mois, le tableau reste le
classement complet du registre, sa croissance est celle du mois seul.

SITE-114, protocol-versions.html : la page garde en entier la version en
vigueur et la precedente ; au-dela de 8 versions au total, les plus
anciennes passent en une ligne chacune (version, date de gel, rapports
gouvernes, lien vers le document depose) et le detail part en page
d'archive par annee si le volume le justifie.

Usage :
  python3 outils/borner-classement-protocole.py --verifier [--docs DOSSIER]
      Echoue (code 1) si une borne ecrite manque, si protocol-versions
      porte plus de 8 blocs complets, ou si une edition gelee existe
      sans etre listee dans l'index de la page vivante.
  python3 outils/borner-classement-protocole.py --geler AAAA-MM [--docs DOSSIER]
      Gele l'edition du mois AAAA-MM : copie la page vivante vers
      best-uncensored-models-AAAA-MM.html avec un bandeau d'edition
      gelee, et met a jour l'index des editions de la page vivante.
      Refuse si la periode ne correspond pas au mois affiche par la
      page, ou si l'archive existe deja.
"""
import argparse, pathlib, re, sys

MOIS = ["January", "February", "March", "April", "May", "June", "July",
        "August", "September", "October", "November", "December"]
BORNE_VERSIONS = 8

def mois_de_page(best: str):
    m = re.search(r"Best uncensored models, ([A-Z][a-z]+) (\d{4})", best)
    if not m:
        return None
    return "%s-%02d" % (m.group(2), MOIS.index(m.group(1)) + 1), "%s %s" % (m.group(1), m.group(2))

def blocs_versions(protocol: str):
    """Versions du tableau du registre (une ligne par version)."""
    return re.findall(r'<tr><td class="no">(v\d+\.\d+)</td>', protocol)

def verifier(docs: pathlib.Path):
    erreurs = []
    best = (docs / "best-uncensored-models.html").read_text(encoding="utf-8")
    protocol = (docs / "protocol-versions.html").read_text(encoding="utf-8")
    if 'id="monthly-editions"' not in best:
        erreurs.append("best : section #monthly-editions absente (borne SITE-113 non ecrite)")
    if "At each month change" not in best:
        erreurs.append("best : regle de gel mensuel absente")
    if 'id="edition-index"' not in best:
        erreurs.append("best : index des editions absent")
    if 'id="growth-bound"' not in protocol:
        erreurs.append("protocol : section #growth-bound absente (borne SITE-114 non ecrite)")
    blocs = blocs_versions(protocol)
    if len(blocs) > BORNE_VERSIONS:
        erreurs.append("protocol : %d versions au registre, borne %d depassee" % (len(blocs), BORNE_VERSIONS))
    for archive in sorted(docs.glob("best-uncensored-models-????-??.html")):
        if archive.name not in best:
            erreurs.append("best : edition gelee %s non listee dans l'index" % archive.name)
    if erreurs:
        for e in erreurs:
            print("ECART :", e)
        return 1
    print("bornes respectees : best = edition mensuelle avec index (%s), protocol = %d versions au registre (borne %d)."
          % (mois_de_page(best)[1] if mois_de_page(best) else "mois illisible", len(blocs), BORNE_VERSIONS))
    return 0

def geler(docs: pathlib.Path, periode: str):
    best_p = docs / "best-uncensored-models.html"
    best = best_p.read_text(encoding="utf-8")
    info = mois_de_page(best)
    if not info or info[0] != periode:
        print("REFUS : la page affiche %s, periode demandee %s." % (info[1] if info else "aucun mois", periode))
        return 1
    dest = docs / ("best-uncensored-models-%s.html" % periode)
    if dest.exists():
        print("REFUS : %s existe deja, une edition gelee ne se reecrit pas." % dest.name)
        return 1
    bandeau = ('<p class="updated-line"><strong>Frozen edition.</strong> This is the %s edition, '
               'frozen in full when the month closed. It does not change, except by a dated correction '
               'that keeps the original visible. The live edition is on '
               '<a href="best-uncensored-models.html">Best uncensored models</a>.</p>' % info[1])
    gele, n = re.subn(r'(<p class="updated-line[^>]*>.*?</p>)', r'\1\n      ' + bandeau, best, count=1, flags=re.S)
    if n != 1:
        print("REFUS : ligne de mise a jour introuvable dans la page vivante.")
        return 1
    dest.write_text(gele, encoding="utf-8")
    ligne_archive = ('<li><strong>%s</strong>: frozen edition, <a href="%s">best-uncensored-models-%s.html</a>.</li>'
                     % (info[1], dest.name, periode))
    ligne_courante = ('<li><strong>%s</strong>: the current edition, this page.</li>' % info[1])
    if ligne_courante not in best:
        print("REFUS : ligne d'index de l'edition courante introuvable ; archive ecrite mais index non mis a jour.")
        return 1
    best_p.write_text(best.replace(ligne_courante, ligne_archive), encoding="utf-8")
    print("edition %s gelee : %s cree, index mis a jour." % (periode, dest.name))
    return 0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verifier", action="store_true")
    ap.add_argument("--geler", metavar="AAAA-MM")
    ap.add_argument("--docs", type=pathlib.Path,
                    default=pathlib.Path(__file__).resolve().parent.parent / "docs")
    a = ap.parse_args()
    if a.verifier:
        return verifier(a.docs)
    if a.geler:
        return geler(a.docs, a.geler)
    ap.print_help()
    return 2

if __name__ == "__main__":
    sys.exit(main())
