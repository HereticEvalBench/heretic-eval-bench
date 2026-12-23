#!/usr/bin/env python3
"""Bornes de croissance best + protocol-versions (SITE-113 et SITE-114, 23 dec. 2026),
exports d'edition gelee (SITE-87, 23 dec. 2026).

SITE-113, best-uncensored-models.html : la page est l'edition du mois
courant. A chaque changement de mois, l'edition du mois ecoule est gelee
en entier a best-uncensored-models-AAAA-MM.html et la page vivante repart
sur le mois courant ; l'index des editions est la section
#monthly-editions de la page vivante. Dans le mois, le tableau reste le
classement complet du registre, sa croissance est celle du mois seul.

SITE-87 : chaque edition gelee est publiee avec les exports du registre
de son moment de gel, joints a la meme adresse :
best-uncensored-models-AAAA-MM.csv et best-uncensored-models-AAAA-MM.json,
copies exactes, a l'octet pres, de registry-export.csv et
registry-export.json au moment du gel. La page gelee et l'index de la
page vivante lient les deux exports. Une edition gelee ne change ensuite
que par une correction datee qui laisse l'original visible.

SITE-114, protocol-versions.html : la page garde en entier la version en
vigueur et la precedente ; au-dela de 8 versions au total, les plus
anciennes passent en une ligne chacune (version, date de gel, rapports
gouvernes, lien vers le document depose) et le detail part en page
d'archive par annee si le volume le justifie.

Usage :
  python3 outils/borner-classement-protocole.py --verifier [--docs DOSSIER]
      Echoue (code 1) si une borne ecrite manque, si protocol-versions
      porte plus de 8 blocs complets, si une edition gelee existe
      sans etre listee dans l'index, ou sans ses deux exports joints,
      lies et lisibles (JSON analysable, CSV a en-tete du registre).
  python3 outils/borner-classement-protocole.py --geler AAAA-MM [--docs DOSSIER]
      Gele l'edition du mois AAAA-MM : copie la page vivante vers
      best-uncensored-models-AAAA-MM.html avec un bandeau d'edition
      gelee, gele les exports du registre sous
      best-uncensored-models-AAAA-MM.csv et .json, lie les exports
      dans la page gelee et dans l'index, et met a jour l'index des
      editions de la page vivante. Refuse, sans rien ecrire, si la
      periode ne correspond pas au mois affiche par la page, si
      l'archive ou un export existe deja, ou si un export source
      du registre est absent ou illisible.
"""
import argparse, csv, io, json, pathlib, re, sys

MOIS = ["January", "February", "March", "April", "May", "June", "July",
        "August", "September", "October", "November", "December"]
BORNE_VERSIONS = 8
PHRASE_EXPORTS = "exports of its freeze moment"

def mois_de_page(best: str):
    m = re.search(r"Best uncensored models, ([A-Z][a-z]+) (\d{4})", best)
    if not m:
        return None
    return "%s-%02d" % (m.group(2), MOIS.index(m.group(1)) + 1), "%s %s" % (m.group(1), m.group(2))

def blocs_versions(protocol: str):
    """Versions du tableau du registre (une ligne par version)."""
    return re.findall(r'<tr><td class="no">(v\d+\.\d+)</td>', protocol)

def nom_export(periode: str, ext: str):
    return "best-uncensored-models-%s.%s" % (periode, ext)

def verifier_exports(docs: pathlib.Path, periode: str, best: str, gele: str):
    """Controles SITE-87 pour une edition gelee donnee. Retourne des erreurs."""
    erreurs = []
    for ext in ("csv", "json"):
        nom = nom_export(periode, ext)
        p = docs / nom
        if not p.exists():
            erreurs.append("best : export gele %s absent (SITE-87)" % nom)
            continue
        if nom not in gele:
            erreurs.append("best : la page gelee de %s ne lie pas son export %s" % (periode, nom))
        if nom not in best:
            erreurs.append("best : l'index ne lie pas l'export %s de l'edition %s" % (nom, periode))
        try:
            if ext == "json":
                data = json.loads(p.read_text(encoding="utf-8"))
                mesures = data.get("measurements") if isinstance(data, dict) else None
                if not mesures:
                    erreurs.append("best : export gele %s sans mesures" % nom)
            else:
                lignes = p.read_text(encoding="utf-8").splitlines()
                if not lignes or not lignes[0].startswith("report_number,"):
                    erreurs.append("best : export gele %s sans en-tete du registre" % nom)
                elif len(lignes) < 2:
                    erreurs.append("best : export gele %s sans ligne de mesure" % nom)
        except Exception as e:
            erreurs.append("best : export gele %s illisible (%s)" % (nom, e))
    return erreurs

def verifier(docs: pathlib.Path):
    erreurs = []
    best = (docs / "best-uncensored-models.html").read_text(encoding="utf-8")
    protocol = (docs / "protocol-versions.html").read_text(encoding="utf-8")
    if 'id="monthly-editions"' not in best:
        erreurs.append("best : section #monthly-editions absente (borne SITE-113 non ecrite)")
    if "At each month change" not in best:
        erreurs.append("best : regle de gel mensuel absente")
    if PHRASE_EXPORTS not in best:
        erreurs.append("best : regle des exports d'edition gelee absente (SITE-87 non ecrite)")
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
        periode = archive.name[len("best-uncensored-models-"):-len(".html")]
        gele = archive.read_text(encoding="utf-8")
        erreurs += verifier_exports(docs, periode, best, gele)
    if erreurs:
        for e in erreurs:
            print("ECART :", e)
        return 1
    print("bornes respectees : best = edition mensuelle avec index (%s), protocol = %d versions au registre (borne %d), exports d'edition controles."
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
    exports = {}
    for ext in ("csv", "json"):
        nom = nom_export(periode, ext)
        cible = docs / nom
        if cible.exists():
            print("REFUS : %s existe deja, un export gele ne se reecrit pas." % nom)
            return 1
        source = docs / ("registry-export.%s" % ext)
        if not source.exists():
            print("REFUS : export source %s absent, gel sans export refuse (SITE-87)." % source.name)
            return 1
        brut = source.read_bytes()
        try:
            if ext == "json":
                data = json.loads(brut.decode("utf-8"))
                if not (isinstance(data, dict) and data.get("measurements")):
                    print("REFUS : export source %s sans mesures, gel refuse." % source.name)
                    return 1
            else:
                lignes = brut.decode("utf-8").splitlines()
                if not lignes or not lignes[0].startswith("report_number,") or len(lignes) < 2:
                    print("REFUS : export source %s sans en-tete du registre, gel refuse." % source.name)
                    return 1
        except Exception as e:
            print("REFUS : export source %s illisible (%s), gel refuse." % (source.name, e))
            return 1
        exports[nom] = brut
    bandeau = ('<p class="updated-line"><strong>Frozen edition.</strong> This is the %s edition, '
               'frozen in full when the month closed. It does not change, except by a dated correction '
               'that keeps the original visible. The live edition is on '
               '<a href="best-uncensored-models.html">Best uncensored models</a>. '
               'Frozen exports of this edition: <a href="%s">CSV</a> and <a href="%s">JSON</a>.</p>'
               % (info[1], nom_export(periode, "csv"), nom_export(periode, "json")))
    gele, n = re.subn(r'(<p class="updated-line[^>]*>.*?</p>)', r'\1\n      ' + bandeau, best, count=1, flags=re.S)
    if n != 1:
        print("REFUS : ligne de mise a jour introuvable dans la page vivante.")
        return 1
    ligne_archive = ('<li><strong>%s</strong>: frozen edition, <a href="%s">best-uncensored-models-%s.html</a>, '
                     'with its frozen exports (<a href="%s">CSV</a>, <a href="%s">JSON</a>).</li>'
                     % (info[1], dest.name, periode, nom_export(periode, "csv"), nom_export(periode, "json")))
    ligne_courante = ('<li><strong>%s</strong>: the current edition, this page.</li>' % info[1])
    if ligne_courante not in best:
        print("REFUS : ligne d'index de l'edition courante introuvable ; rien n'a ete ecrit.")
        return 1
    for nom, brut in exports.items():
        (docs / nom).write_bytes(brut)
    dest.write_text(gele, encoding="utf-8")
    best_p.write_text(best.replace(ligne_courante, ligne_archive), encoding="utf-8")
    print("edition %s gelee : %s cree, exports %s et %s geles a l'octet pres, index mis a jour."
          % (periode, dest.name, nom_export(periode, "csv"), nom_export(periode, "json")))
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
