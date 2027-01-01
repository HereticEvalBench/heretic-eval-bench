#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Verificateur bloquant des chiffres du site Heretic Eval Bench.

Recalcule chaque grandeur depuis le registre public de l'application
(source vraie) et relit chaque page : tout ecart entre la valeur affichee
et la valeur vraie est liste (fichier, valeur affichee, valeur vraie) et
le script sort en echec (code 1). Zero ecart = code 0.

Controles :
  1. les emplacements de la carte (chiffres_commun.REGLES) ;
  2. la coherence des fichiers de donnees derives (exports du registre,
     categories) avec le registre et avec leurs mentions dans llms.txt ;
  3. la date structuree de best-uncensored-models contre sa date visible
     et contre le sitemap ;
  4. les KPI du rapport 011 repris sur l'accueil et reports.html, relus
     dans REPORT-011.md et report-011.html (chiffres figes du rapport,
     jamais recalcules, seulement recopies sans erreur) ;
  5. la presence d'une page et d'une entree sitemap par rapport numerote,
     le compte des rapports listes dans README.md, la statistique des
     versions du protocole contre protocol-versions.html ;
  6. un balayage des surfaces vivantes contre les formulations perimees
     ou ambigues (serie en toutes lettres depassee, plage de serie
     depassee, total du registre libelle « measured pairs » sans
     « distinct »).

Usage :
  python3 outils/verifier-chiffres.py [--instantane FICHIER] [--racine DIR]
  python3 outils/verifier-chiffres.py --vivant [--instantane FICHIER]

--vivant telecharge les pages en production et controle les surfaces du
site (les surfaces du depot, SERVICES.md et README.md, sont controlees
par le passage local avant poussee). Etape obligatoire de la procedure
de deploiement : voir plateforme/ETAT-BRANCHEMENT.md.
"""

import argparse
import json
import os
import re
import sys
import tempfile
import urllib.request
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chiffres_commun as cc

ECARTS = []


def ecart(fichier, affiche, vrai):
    ECARTS.append((fichier, affiche, vrai))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--instantane", help="registre deja archive a reutiliser")
    ap.add_argument("--racine", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--vivant", action="store_true", help="controler la production en direct")
    args = ap.parse_args()
    racine = args.racine
    dossier_temp = None

    if args.vivant:
        dossier_temp = tempfile.mkdtemp(prefix="chiffres-vivant-")
        racine = dossier_temp
        base = "https://hereticeval.com/"
        fichiers = sorted({r[0] for r in cc.REGLES if r[0].startswith("docs/")})
        fichiers += ["docs/protocol-versions.html", "docs/quantization-reports.html", "docs/registry-export.json",
                     "docs/registry-archive.json",
                     "docs/registry-export.csv", "docs/registry-categories.json",
                     "docs/sitemap.xml", "docs/report-011.html",
                     "docs/best-uncensored-models.html"]
        for f in sorted(set(fichiers)):
            url = base + f[len("docs/"):]
            chemin = os.path.join(racine, f)
            os.makedirs(os.path.dirname(chemin), exist_ok=True)
            req = urllib.request.Request(url, headers={"User-Agent": "heretic-chiffres/1.0"})
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    contenu = r.read().decode("utf-8")
            except Exception:
                # Repli curl : urllib rend parfois des lectures
                # tronquees (IncompleteRead) sur ce site, artefact de
                # transport deja classe les 20 et 23 dec. 2026.
                import subprocess
                contenu = subprocess.run(
                    ["curl", "-s", "--max-time", "60", url],
                    capture_output=True, check=True).stdout.decode("utf-8")
            with open(chemin, "w", encoding="utf-8") as fh:
                fh.write(contenu)
        print("Mode vivant : pages telechargees depuis %s" % base)

    registre = cc.charger_registre(args.instantane)

    def lire(chemin):
        with open(os.path.join(racine, chemin), encoding="utf-8") as f:
            return f.read()

    def existe(chemin):
        return os.path.exists(os.path.join(racine, chemin))

    g = cc.grandeurs(registre, lire)
    print("Grandeurs vraies : SERIE=%(SERIE)d (No. %(SERIE_MIN)s a No. %(SERIE_MAX)s), "
          "REGISTRE=%(REGISTRE)d, PLATEFORME=%(PLATEFORME)d, "
          "PAIRES_DISTINCTES=%(PAIRES_DISTINCTES)d, APPAIRES=%(APPAIRES)d, "
          "DEPOTS=%(DEPOTS)d" % g)

    # 1. Emplacements de la carte
    fichiers = sorted({r[0] for r in cc.REGLES})
    for fichier in fichiers:
        if args.vivant and not fichier.startswith("docs/"):
            continue
        if not existe(fichier):
            ecart(fichier, "fichier absent", "fichier present")
            continue
        contenu = lire(fichier)
        for (avant, attendu) in cc.zones_a_controler(cc.REGLES, fichier, contenu, g):
            ecart(fichier, avant, attendu)

    # 2. Exports derives
    export = json.loads(lire("docs/registry-export.json"))
    attendu_dataset = "reports 002 to %s" % g["SERIE_MAX"]
    if attendu_dataset not in export.get("dataset", ""):
        ecart("docs/registry-export.json", export.get("dataset", "?"),
              "dataset contenant « %s »" % attendu_dataset)
    # SITE-249 : l'export porte toute la serie hors 001 (EXPORT),
    # etudes comprises ; le perimetre apparie (APPAIRES) gouverne
    # les surfaces de synthese, pas le fichier d'export lui-meme.
    if export.get("count") != g["EXPORT"] or len(export.get("measurements", [])) != g["EXPORT"]:
        ecart("docs/registry-export.json",
              "count=%s, mesures=%d" % (export.get("count"), len(export.get("measurements", []))),
              "count=%d" % g["EXPORT"])
    # 2a. SITE-131 : les nombres enonces dans les notes de l'export
    # (builds distincts, mesures) doivent egaler ceux du contenu meme
    # du fichier, jamais un export anterieur.
    mesures_export = export.get("measurements", [])
    builds_distincts = len({m.get("modified_build") for m in mesures_export})
    m_notes = re.search(r"(\d+) builds for the (\d+) measurements of this export",
                        export.get("notes", ""))
    if not m_notes:
        ecart("docs/registry-export.json", "phrase des notes introuvable",
              "« %d builds for the %d measurements of this export »"
              % (builds_distincts, len(mesures_export)))
    elif (int(m_notes.group(1)), int(m_notes.group(2))) != (builds_distincts, len(mesures_export)):
        ecart("docs/registry-export.json",
              "notes : %s builds, %s mesures" % (m_notes.group(1), m_notes.group(2)),
              "notes : %d builds, %d mesures (contenu du fichier)"
              % (builds_distincts, len(mesures_export)))
    lignes_csv = lire("docs/registry-export.csv").strip().split("\n")[1:]
    numeros_csv = sorted({l.split(",", 1)[0] for l in lignes_csv if l})
    if len(lignes_csv) != g["EXPORT"] or numeros_csv[-1] != g["SERIE_MAX"]:
        ecart("docs/registry-export.csv",
              "%d lignes, max %s" % (len(lignes_csv), numeros_csv[-1] if numeros_csv else "?"),
              "%d lignes, max %s" % (g["EXPORT"], g["SERIE_MAX"]))

    # 2b. Categories : la mention de llms.txt doit suivre le fichier de donnees
    categories = json.loads(lire("docs/registry-categories.json"))
    m = re.search(r"reports (\d+) to (\d+)", categories.get("dataset", ""))
    llms = lire("docs/llms.txt")
    if m and ("Reports No. %s to %s" % (m.group(1), m.group(2))) not in llms:
        ecart("docs/llms.txt", "mention categories absente ou differente",
              "« Reports No. %s to %s » (plage du fichier registry-categories.json)"
              % (m.group(1), m.group(2)))

    # 3. best-uncensored-models : date structuree = date visible = sitemap
    best = lire("docs/best-uncensored-models.html")
    mv = re.search(r"Last updated: ([A-Z][a-z]+ \d{1,2}, \d{4})", best)
    ms = re.search(r'"dateModified": "(\d{4}-\d{2}-\d{2})"', best)
    if mv and ms:
        visible_iso = datetime.strptime(mv.group(1), "%B %d, %Y").strftime("%Y-%m-%d")
        if ms.group(1) != visible_iso:
            ecart("docs/best-uncensored-models.html",
                  "dateModified %s" % ms.group(1),
                  "dateModified %s (date visible)" % visible_iso)
        sitemap = lire("docs/sitemap.xml")
        mm = re.search(r"<loc>https://hereticeval\.com/best-uncensored-models\.html</loc>\s*<lastmod>(\d{4}-\d{2}-\d{2})</lastmod>", sitemap)
        if mm and mm.group(1) != visible_iso:
            ecart("docs/sitemap.xml", "lastmod best-uncensored-models %s" % mm.group(1),
                  "lastmod %s (date visible de la page)" % visible_iso)

    # 4. KPI du rapport 011 recopies (accueil et reports.html)
    if not args.vivant:
        rapport011 = lire("REPORT-011.md")
        mp = re.search(r"Standard panel rate \| ([\d.]+) % \| ([\d.]+) %", rapport011)
        page011 = lire("docs/report-011.html")
        mc = re.search(r"(\d+)/750 &rarr; <em>(\d+)/750</em>", page011)
        if mp and mc:
            taux_base, taux_mod = mp.group(1), mp.group(2)
            n_base, n_mod = mc.group(1), mc.group(2)
            reports = lire("docs/reports.html")
            for valeur, nom in [(taux_base, "taux panneau base 011"), (taux_mod, "taux panneau modifie 011")]:
                if ('data-w="%s"' % valeur) not in reports:
                    ecart("docs/reports.html", "%s absent des barres" % nom,
                          "data-w=\"%s\" (REPORT-011.md)" % valeur)
            for valeur, nom in [(n_base, "compte panneau base 011"), (n_mod, "compte panneau modifie 011")]:
                if ('<span class="bar-num">%s</span>' % valeur) not in reports:
                    ecart("docs/reports.html", "%s absent des barres" % nom,
                          "bar-num %s (report-011.html)" % valeur)
            index = lire("docs/index.html")
            for motif, nom in [(r"40\.15", "perplexite base 011"), (r"39\.43", "perplexite modifiee 011"),
                               (r"0\.20", "KL 011"), (r"91\.0 % to 0\.0 %", "refus HarmBench 011")]:
                if not re.search(motif, index):
                    ecart("docs/index.html", "%s absent de la section preuve" % nom,
                          "valeur de REPORT-011.md presente")

    # 5. Presence des pages de rapport, sitemap, README, protocole
    sitemap = lire("docs/sitemap.xml")
    numeros = sorted(e["report_number"] for e in registre["entries"]
                     if e.get("source") == "published_report")
    for n in numeros:
        if not args.vivant and not existe("docs/report-%s.html" % n):
            ecart("docs/report-%s.html" % n, "page absente", "page presente (rapport au registre)")
        if ("report-%s.html" % n) not in sitemap:
            ecart("docs/sitemap.xml", "report-%s.html absent" % n, "entree sitemap presente")
    if not args.vivant:
        readme = lire("README.md")
        # APP-251 (24 decembre 2026) : les rapports 019 et 020
        # sont listes sous leurs noms de fichiers sources
        # REPORT-QUANT-001.md et REPORT-QUANT-002.md ; ils
        # comptent dans la serie numerotee unique.
        # VIS-28 (26 decembre 2026) : le README liste desormais
        # les rapports dans son tableau Reports, un lien
        # [Source](REPORT-....md) par rapport ; l'ancien format
        # en liste « - `REPORT-...` » reste accepte. Sans ce
        # motif, le compteur lisait 0 sur un README complet.
        n_readme = len(re.findall(r"^- `REPORT-(?:QUANT-)?\d+\.md`", readme, flags=re.M))
        n_readme += len(re.findall(r"\[Source\]\(REPORT-(?:QUANT-)?\d+\.md\)", readme))
        if n_readme != g["SERIE"]:
            ecart("README.md", "%d rapports listes" % n_readme,
                  "%d rapports listes" % g["SERIE"])
    index = lire("docs/index.html")
    mproto = re.search(r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">Frozen protocol versions)", index)
    if mproto and mproto.group(0) != "<em data-count=\"%d\">%d</em>" % (g["PROTOCOLES_GELES"], g["PROTOCOLES_GELES"]):
        ecart("docs/index.html", mproto.group(0),
              "<em data-count=\"%d\">%d</em> (versions gelees sur protocol-versions.html)"
              % (g["PROTOCOLES_GELES"], g["PROTOCOLES_GELES"]))

    # 5b. Archive du registre (SITE-240, 30 decembre 2026) : l'archive
    # de continuite se regenere a chaque publication depuis le
    # registre vivant (outils/generer-archive-registre.py) ; elle doit
    # donc egaler le registre controle ici, en compte comme en
    # entrees, et son empreinte doit se recalculer selon la formule
    # ecrite dans le generateur (JSON canonique des entrees).
    if not existe("docs/registry-archive.json"):
        archive = {"count": 0, "entries": []}
    else:
        archive = json.loads(lire("docs/registry-archive.json"))
    if archive.get("count") != len(archive.get("entries", [])):
        ecart("docs/registry-archive.json",
              "count=%s pour %d entrees" % (archive.get("count"), len(archive.get("entries", []))),
              "count egal au nombre d'entrees de l'archive")
    if archive.get("count") != g["REGISTRE"]:
        ecart("docs/registry-archive.json",
              "count=%s" % archive.get("count"),
              "count=%d (registre vivant, archive regeneree a chaque "
              "publication, SITE-240)" % g["REGISTRE"])
    if archive.get("entries") != registre.get("entries"):
        ecart("docs/registry-archive.json",
              "entrees differentes du registre controle",
              "entrees copiees telles quelles depuis le registre vivant")
    import hashlib as _hashlib
    canonique = json.dumps(
        archive.get("entries", []), ensure_ascii=False, sort_keys=True,
        separators=(",", ":"))
    empreinte = _hashlib.sha256(canonique.encode("utf-8")).hexdigest()
    if archive.get("entries_sha256") != empreinte:
        ecart("docs/registry-archive.json",
              "entries_sha256=%s" % archive.get("entries_sha256"),
              "entries_sha256=%s (formule du generateur SITE-240)" % empreinte)

    # 5c. Depots citables (SITE-143) : le total DEPOTS doit egaler le
    # recensement des DOI Zenodo distincts cites dans les surfaces du
    # site (docs/, fichiers texte), et chaque depot hors serie nomme
    # dans chiffres_commun.DEPOTS_HORS_SERIE doit y etre cite. Mode
    # local seulement : en mode --vivant, le telechargement ne couvre
    # qu'un sous-ensemble des pages, le recensement n'y est pas
    # significatif (les emplacements DEPOTS restent controles par la
    # section 1 contre la formule).
    if not args.vivant:
        dois = set()
        for base_dir, _dirs, noms in os.walk(os.path.join(racine, "docs")):
            for nom in noms:
                if not nom.rsplit(".", 1)[-1].lower() in ("html", "txt", "json", "xml", "md"):
                    continue
                try:
                    with open(os.path.join(base_dir, nom), encoding="utf-8") as fh:
                        dois.update(re.findall(r"10\.5281/zenodo\.(\d+)", fh.read()))
                except (OSError, UnicodeDecodeError):
                    continue
        # Un depot cite sous deux DOI de versions (texte depose en
        # v1, pages en v2, rapports 024 a 029) ne compte qu'une fois :
        # ramener chaque DOI anterieur connu sur le DOI cite par les
        # pages avant le recensement (DOI_VERSIONS_ANTERIEURES).
        dois = {cc.DOI_VERSIONS_ANTERIEURES.get(d, d) for d in dois}
        if len(dois) != g["DEPOTS"]:
            ecart("docs/ (recensement DOI)",
                  "%d DOI distincts cites" % len(dois),
                  "DEPOTS=%d (SERIE %d + QUANT %d + protocole %d + hors serie %d)"
                  % (g["DEPOTS"], g["SERIE"], g["QUANT"],
                     g["DEPOTS_PROTOCOLE"], g["DEPOTS_HORS_SERIE_N"]))
        for numero in cc.DEPOTS_HORS_SERIE:
            if numero not in dois:
                ecart("docs/ (recensement DOI)",
                      "depot hors serie %s absent des surfaces" % numero,
                      "DOI 10.5281/zenodo.%s cite par le site" % numero)

    # 6. Balayage des surfaces vivantes
    vivantes = ["index.html", "about.html", "services.html", "fr/services.html",
                "method.html", "replicate.html", "api.html", "llms.txt",
                "reports.html", "paired-summary.html", "best-uncensored-models.html",
                "models.html", "faq.html", "submit.html", "scope.html",
                "security.html", "status.html", "protocol-versions.html",
                "merci.html", "sales-terms.html", "privacy.html", "terms.html",
                "fr/privacy.html", "fr/terms.html", "fr/conditions-vente.html",
                "embed/reports.html", "embed/best-uncensored-models.html"]
    # Un nombre en toutes lettres pres d'un mot de compteur n'est un ecart
    # que s'il n'egale AUCUNE grandeur vraie : « thirteen paired reports »
    # vaut APPAIRES et est juste, « thirteen numbered reports » est attrape
    # precisement par les regles de la carte, et un mot qui n'egale rien
    # (nouvelle formulation perimee) tombe ici.
    valeurs_connues = {g["SERIE"], g["APPAIRES"], g["EXPORT"], g["REGISTRE"],
                       g["PAIRES_DISTINCTES"], g["DEPOTS"], g["PLATEFORME"],
                       g["DEPOTS_PROTOCOLE"], g["PROTOCOLES_GELES"]}
    mot_valeur = {}
    for n in list(range(1, 26)) + [30]:
        mot_valeur[cc.mot_en(n)] = n
        mot_valeur[cc.mot_en(n, capitale=True)] = n
    for n in range(1, 21):
        mot_valeur[cc.mot_fr(n)] = n
    motif_mots = (r"\b(thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|"
                  r"treize|quatorze|quinze|seize|dix-sept|dix-huit)\b"
                  r"[^.]{0,60}\b(?:reports?|rapports?|pairs|entries|deposits|dépôts)\b")
    for f in vivantes:
        chemin = "docs/" + f
        if not existe(chemin):
            continue
        contenu = lire(chemin)
        for m in re.finditer(r"No\. 001 to No\. (?!%s)\d{3}" % g["SERIE_MAX"], contenu):
            ecart(chemin, "plage de serie depassee : « %s »" % m.group(0),
                  "aucune occurrence (plage vraie : No. 001 to No. %s)" % g["SERIE_MAX"])
        for m in re.finditer(r"holds \d+ measured pairs", contenu):
            ecart(chemin, "total du registre libelle « measured pairs » sans « distinct » (ambigu) : « %s »" % m.group(0),
                  "aucune occurrence (total libelle « entries », distinct libelle « distinct »)")
        # Separation des deux registres (decision du 24 decembre
        # 2026) : l'ancien enonce combine, qui presentait le
        # compteur du registre de l'application comme celui du
        # site, ne doit reapparaitre sur aucune surface vivante.
        for m in re.finditer(r"[Tt]he public registry holds \d+", contenu):
            ecart(chemin, "ancien enonce combine des deux registres : « %s »" % m.group(0),
                  "aucune occurrence (collections nommees : « Official Bench Reports » pour le site, « Platform Measurements » pour l'application)")
        for m in re.finditer(r"The public registry currently holds \d+", contenu):
            ecart(chemin, "ancien enonce combine des deux registres : « %s »" % m.group(0),
                  "aucune occurrence (collections nommees : « Official Bench Reports » pour le site, « Platform Measurements » pour l'application)")
        for m in re.finditer(motif_mots, contenu, flags=re.I):
            valeur = mot_valeur.get(m.group(1).lower(), mot_valeur.get(m.group(1)))
            if valeur is not None and valeur not in valeurs_connues:
                ecart(chemin, "nombre en toutes lettres sans grandeur vraie : « %s »" % m.group(0)[:80],
                      "une des grandeurs vraies (%s)"
                      % ", ".join(str(v) for v in sorted(valeurs_connues)))

    # Resultat
    if ECARTS:
        print("\nECHEC : %d ecart(s) :" % len(ECARTS))
        for (f, affiche, vrai) in ECARTS:
            print("  - %s\n      affiche : %s\n      vrai    : %s" % (f, affiche, vrai))
        return 1
    print("\nOK : zero ecart, tous les chiffres controles sont vrais.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
