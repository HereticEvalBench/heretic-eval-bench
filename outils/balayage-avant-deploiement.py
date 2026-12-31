#!/usr/bin/env python3
"""Balayage mecanique avant deploiement (mecanisme anti-decalage, 31 dec. 2026).

Cherche sur les surfaces publiques du site (docs/, trois langues) et les
fichiers publics des depots (README.md, SERVICES.md, LEADERBOARD.md,
CHANGELOG.md a la racine du clone) :
  1. noms de machines et de cartes graphiques personnelles ou internes ;
  2. codes internes (SITE-, APP-, MES-, BANC-, PAI-, VIS-) ;
  3. couts internes (tarifs horaires de calcul loue, couts de run nommes) ;
  4. details personnels (nom de famille du fondateur, telephone, adresse).

Un seul resultat hors liste d'exceptions bloque le deploiement (code de
sortie 1). Les exceptions vivent dans balayage-exceptions.txt, une par
ligne, au format : motif<TAB>justification. Chaque exception doit etre
re-justifiee a la main ; le script les imprime toutes a chaque passage.

Usage : python3 balayage-avant-deploiement.py [racine_du_clone]
Branchement : etape obligatoire de la procedure de deploiement du
site (plateforme/ETAT-BRANCHEMENT.md), apres generer-chiffres et
verifier-chiffres, avant tout commit de deploiement.
"""
import re, sys, pathlib

RACINE = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent.parent.parent / "site-clone-vm"
if not (RACINE / "docs").is_dir():
    RACINE = pathlib.Path.cwd()

# Familles bloquantes : un resultat bloque le deploiement.
MOTIFS = [
    ("machine personnelle", re.compile(r"Legion|Lenovo|83KY|RTX\s?5070\b", re.I)),
    ("machine personnelle (hote)", re.compile(r"\b[a-z]+-(legion|desktop|laptop)\b|C:\\\\Users\\\\|/home/[a-z]+/", re.I)),
    ("code interne", re.compile(r"\b(SITE|APP|MES|PAI|VIS)-\d{2,4}\b")),
    ("cout interne", re.compile(r"\$\s?\d+(?:[.,]\d+)?\s?(/h|/hr|per hour|de l'heure)\b|internal (compute )?cost|cout interne|rented compute[^.]{0,60}\$\s?\d", re.I)),
    ("detail personnel", re.compile(r"Ngueha|Yann Kevin|\+1\s?263|263[- ]881|1410 Daniel|Daniel Johnson|H7V", re.I)),
]
# Familles a relire : imprimees, jamais bloquantes a elles seules.
# - cartes de run (RTX 4090, A5000, H200...) : fait de methode publie
#   delibereement dans les rapports gouverness ; a relire seulement si la
#   carte nommee est celle de la machine personnelle (couverte ci-dessus).
# - codes BANC- : etiquettes du protocole dont certaines sont publiques
#   par construction (panneaux B1, B2...) ; chaque occurrence se relit.
MOTIFS_REL = [
    ("carte de run (a relire)", re.compile(r"RTX\s?(5090|4090|A5000)\b|H200\b|RTX PRO 6000", re.I)),
    ("code BANC- (a relire)", re.compile(r"\bBANC-\d{2,4}\b")),
]
EXC = pathlib.Path(__file__).with_name("balayage-exceptions.txt")
exceptions = []
if EXC.exists():
    for ligne in EXC.read_text().splitlines():
        if ligne.strip() and not ligne.startswith("#"):
            exceptions.append(ligne.split("\t")[0])

def excepte(texte):
    return any(e in texte for e in exceptions)

cibles = sorted((RACINE / "docs").rglob("*.html")) + sorted((RACINE / "docs").rglob("*.txt"))
for nom in ["README.md", "SERVICES.md", "LEADERBOARD.md", "CHANGELOG.md"]:
    p = RACINE / nom
    if p.exists():
        cibles.append(p)

trouvailles = []
a_relire = []
for p in cibles:
    try:
        lignes = p.read_text(errors="replace").splitlines()
    except Exception:
        continue
    for i, ligne in enumerate(lignes, 1):
        for famille, motif in MOTIFS:
            for m in motif.finditer(ligne):
                extrait = ligne.strip()[:160]
                if excepte(extrait) or excepte(m.group(0)):
                    continue
                trouvailles.append((famille, str(p.relative_to(RACINE)), i, m.group(0), extrait))
        for famille, motif in MOTIFS_REL:
            for m in motif.finditer(ligne):
                a_relire.append((famille, str(p.relative_to(RACINE)), i, m.group(0)))

print(f"Balayage SITE-266 : {len(cibles)} fichiers, {len(exceptions)} exception(s) active(s), {len(a_relire)} point(s) a relire (non bloquants).")
from collections import Counter
for (famille, f), n in sorted(Counter((x[0], x[1]) for x in a_relire).items()):
    print(f"  a relire [{famille}] {f} : {n}")
for e in exceptions:
    print(f"  exception active : {e}")
if trouvailles:
    print(f"BLOQUE : {len(trouvailles)} resultat(s) :")
    for famille, f, i, m, extrait in trouvailles:
        print(f"  [{famille}] {f}:{i} : {m!r} :: {extrait}")
    sys.exit(1)
print("OK : aucun resultat hors exceptions.")
sys.exit(0)
