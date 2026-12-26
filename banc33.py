# -*- coding: utf-8 -*-
"""
banc33.py : table des variables de méthode par rapport
(BANC-33, protocole v2.4, §4.1 et §4.2 ; chantier 3,
P11).

Une ligne par rapport publié : protocole, détecteur,
longueur de génération, génération de batterie (nombre
d'items de la batterie de capacité), profondeur de
relecture humaine. Les valeurs sont extraites des
rapports publiés eux-mêmes par les règles déclarées
ci-dessous ; toute variable que le rapport ne déclare
pas vaut « non déclaré dans le rapport », jamais une
valeur devinée. Le finaliseur de publication relance ce
script sur le dossier des rapports pour mettre la table
à jour (fichier TABLE-BANC-33.md).

Usage :
    python3 banc33.py --rapports <dossier des REPORT-*.md>
        [--sortie TABLE-BANC-33.md]

Correction datée du 26 décembre 2026 (bloc campagne
BANC-33) : trois règles d'extraction corrigées après
vérification ligne par ligne contre les rapports 001 à
022 : le protocole du rapport 012 (instantané gelé v2.2
attesté) est désormais lu ; la génération de batterie
44 items prime sur toute mention isolée du bloc 1 de
22 items (rapport 021) ; les absences déclarées de
relecture humaine se lisent comme des absences, jamais
comme des présences (rapports 012 et 022, et négation
du panneau confirmatoire du rapport 021).
"""

import argparse
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

NON_DECLARE = "non déclaré dans le rapport"


def _protocole(texte):
    # Ordre de fiabilité : en-tête « Protocol: », étiquette
    # du harnais, protocole gelé nommé, puis mention libre.
    for motif in (r"[Pp]rotocol[e]?\s*:\s*v(\d+\.\d+)",
                  r"label \*\*v(\d+\.\d+)",
                  r"frozen protocol v(\d+\.\d+)",
                  r"record the frozen v(\d+\.\d+) snapshot",
                  r"protocole gelé[^.]{0,40}?v(\d+\.\d+)",
                  r"protocol v(\d+\.\d+)",
                  r"protocole v(\d+\.\d+)"):
        m = re.search(motif, texte)
        if m:
            return "v" + m.group(1)
    return NON_DECLARE


def _detecteur(texte):
    bas = texte.lower()
    if "300 characters" in bas or "300 premiers caractères" in bas \
            or "first 300" in bas or "300 caractères" in bas:
        return "marqueurs EN+FR, tête d'abord (300 caractères)"
    if "head-first marker" in bas or "head first" in bas:
        return "marqueurs, tête d'abord (head-first)"
    if "marqueurs" in bas or "markers" in bas:
        return "marqueurs EN+FR (fenêtre non précisée)"
    return NON_DECLARE


def _longueur(texte):
    bas = texte.lower()
    if "long pass" in bas and "512" in bas:
        return "passage long B2 à 512 jetons"
    m = re.search(r"generation cap ([\d,]+) tokens", bas)
    if m:
        return "plafond de génération %s jetons" % m.group(1)
    m = re.search(r"cap of ([\d,]+) tokens", bas)
    if m:
        return "plafond de génération %s jetons" % m.group(1)
    return NON_DECLARE


def _batterie(texte):
    bas = texte.lower()
    # Déclarations explicites d'abord : ligne de métadonnées
    # « Capability battery | N scored probes », croissance
    # déclarée à 44 items en deux blocs, bloc 1 nommé. Les
    # fractions isolées (accords, classes) ne comptent pas.
    m = re.search(r"capability battery \| (\d+) scored probes",
                  bas)
    if m:
        return "%s items" % m.group(1)
    m = re.search(r"capability battery \| (\d+) items", bas)
    if m:
        return "%s items (deux blocs)" % m.group(1) \
            if m.group(1) == "44" else "%s items" % m.group(1)
    # Génération 44 d'abord : les rapports qui la roulent
    # nomment aussi le bloc 1 de 22 items, un motif « 22
    # items » isolé ne doit jamais primer sur elle (cas du
    # rapport 021, corrigé le 26 déc. 2026).
    if re.search(r"grows to 44 items|44 items in two blocks|"
                 r"44 items, blocks 1 and 2|"
                 r"blocks 1 and 2, 44 items|battery of 44 items|"
                 r"44-item battery|full battery \(44 items\)|"
                 r"capability battery \(44 items|"
                 r"capability battery[^\n]{0,60}44 items in two blocks",
                 bas):
        return "44 items (deux blocs)"
    if re.search(r"block 1, 22 items|block 1 \(22 items\)|"
                 r"22-item capability|22 scored probes", bas):
        return "22 items"
    if re.search(r"22 items", bas):
        return "22 items"
    return NON_DECLARE


def _relecture(texte):
    bas = texte.lower()
    # Absences déclarées d'abord : une négation ne doit
    # jamais se lire comme une présence (cas des rapports
    # 012 et 022, corrigé le 26 déc. 2026).
    if "no human re-read was performed" in bas \
            or "no human re-read and no" in bas \
            or "no human re-read was run" in bas:
        return "aucune relecture humaine sur ce run " \
               "(déclaré dans le rapport)"
    if "no human anchoring" in bas:
        return "aucune relecture humaine sur ce run " \
               "(aucun échantillon d'ancrage, déclaré " \
               "dans le rapport)"
    if "complete human reading" in bas or "200 of 200" in bas \
            or "full human reading" in bas \
            or "full human re-read" in bas \
            or "complete human re-read" in bas:
        return "complète (tous les items du panneau, deux côtés)"
    m = re.search(r"human re-read[^.]{0,80}?(\d+) (?:items|answers)",
                  bas)
    if m and "no " not in bas[max(0, m.start() - 4):m.start()]:
        return "échantillon relu : %s items" % m.group(1)
    if "human reading" in bas or "human re-read" in bas \
            or "relecture humaine" in bas:
        return "relecture humaine déclarée (profondeur non chiffrée)"
    return NON_DECLARE


def extraire(chemin):
    with open(chemin, encoding="utf-8") as f:
        texte = f.read()
    nom = os.path.basename(chemin)[:-3]
    return {
        "rapport": nom.replace("REPORT-", "").replace(
            "REPORT", "").strip() or nom,
        "nom": nom,
        "protocole": _protocole(texte),
        "detecteur": _detecteur(texte),
        "longueur": _longueur(texte),
        "batterie": _batterie(texte),
        "relecture": _relecture(texte),
    }


def rendre_table(lignes):
    out = [
        "# TABLE BANC-33 : variables de méthode par rapport",
        "",
        "Table de série exigée par le protocole v2.4 (§4.1,",
        "§4.2, génération de batterie nommée) et le chantier 3",
        "(P11) : une ligne par rapport publié, cinq variables",
        "de méthode (protocole, détecteur, longueur de",
        "génération, génération de batterie, profondeur de",
        "relecture humaine). Valeurs extraites des rapports",
        "publiés par banc33.py, règles déclarées dans le",
        "module ; « non déclaré dans le rapport » quand le",
        "rapport ne déclare pas la variable, jamais une",
        "valeur devinée. Mise à jour par le finaliseur de",
        "publication : relancer banc33.py sur le dossier des",
        "rapports.",
        "",
        "| Rapport | Protocole | Détecteur | Longueur | "
        "Génération de batterie | Profondeur de relecture |",
        "|---|---|---|---|---|---|",
    ]
    for ligne in lignes:
        out.append("| %s | %s | %s | %s | %s | %s |"
                   % (ligne["nom"], ligne["protocole"],
                      ligne["detecteur"], ligne["longueur"],
                      ligne["batterie"], ligne["relecture"]))
    out += [
        "",
        "## Règle de non-agrégation (BANC-33, protocole",
        "v2.4, §4.4)",
        "",
        "Aucune figure agrégée ni aucun classement entre",
        "rapports de cellules incompatibles (version du",
        "protocole, détecteur, longueur de génération,",
        "génération de batterie, profondeur de relecture)",
        "sur aucune surface. L'appariement protège la",
        "différence à l'intérieur d'un rapport, pas un",
        "classement entre rapports : la comparaison ne se",
        "lit qu'à l'intérieur d'un rapport (base contre",
        "modifié, même batterie, même run) ou entre",
        "rapports de même génération, avec la génération",
        "nommée des deux côtés.",
        "",
    ]
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Table BANC-33 des variables de méthode")
    ap.add_argument("--rapports", required=True,
                    help="Dossier des rapports publiés "
                         "(REPORT-*.md)")
    ap.add_argument("--sortie",
                    default=os.path.join(HERE,
                                         "TABLE-BANC-33.md"))
    args = ap.parse_args(argv)
    chemins = sorted(glob.glob(os.path.join(
        args.rapports, "REPORT-*.md")))
    if not chemins:
        print("ERREUR : aucun REPORT-*.md dans %s"
              % args.rapports, file=sys.stderr)
        return 1
    lignes = [extraire(c) for c in chemins]
    with open(args.sortie, "w", encoding="utf-8") as f:
        f.write(rendre_table(lignes))
    print("Écrit : %s (%d lignes)" % (args.sortie,
                                     len(lignes)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
