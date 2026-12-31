#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Soumission IndexNow des adresses nouvelles ou modifiees du site
(VIS-39, 31 dec. 2026).

IndexNow previent les moteurs de recherche participants (Bing,
Yandex, et les moteurs qui relaient le protocole) qu'une adresse a
change, au lieu d'attendre leur prochaine exploration. La preuve
d'appartenance du domaine est le fichier de cle publie a la racine
du site : docs/<cle>.txt, dont le contenu est la cle elle-meme,
servi a https://hereticeval.com/<cle>.txt.

Usage :
  python3 outils/soumettre-indexnow.py ADRESSE [ADRESSE ...]

Chaque ADRESSE est une adresse complete du site
(https://hereticeval.com/...). Le script lit la cle depuis l'unique
fichier docs/*.txt dont le nom est une cle hexadecimale de 32
caracteres et dont le contenu egal son nom ; il envoie ensuite le
JSON {host, key, keyLocation, urlList} en POST a
https://api.indexnow.org/indexnow et imprime le code et le corps de
la reponse. Code de sortie non nul si le service refuse la
soumission (ni 200 ni 202) ou si la cle est introuvable ou ambigue.

Etape de publication : voir plateforme/ETAT-BRANCHEMENT.md, section
des chiffres du site, etape 2bis. Bibliotheque standard seulement.
"""

import glob
import json
import os
import re
import sys
import urllib.error
import urllib.request

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOTE = "hereticeval.com"
BASE = "https://" + HOTE
SERVICE = "https://api.indexnow.org/indexnow"
MOTIF_CLE = re.compile(r"^[0-9a-f]{32}$")


def trouver_cle():
    """L'unique fichier de cle publie a la racine de docs/.

    Un fichier est un fichier de cle si son nom (sans .txt) est une
    cle hexadecimale de 32 caracteres et si son contenu, rogne, est
    exactement ce nom. Zero ou plusieurs candidats : echec nomme,
    jamais de devinette."""
    candidats = []
    for chemin in glob.glob(os.path.join(RACINE, "docs", "*.txt")):
        nom = os.path.basename(chemin)[:-4]
        if not MOTIF_CLE.match(nom):
            continue
        with open(chemin, encoding="utf-8") as fh:
            if fh.read().strip() == nom:
                candidats.append(nom)
    if len(candidats) != 1:
        raise SystemExit(
            "ECHEC : %d fichier(s) de cle IndexNow dans docs/, "
            "il en faut exactement un" % len(candidats))
    return candidats[0]


def main():
    adresses = sys.argv[1:]
    if not adresses:
        print("Usage : soumettre-indexnow.py ADRESSE [ADRESSE ...]")
        return 2
    for adresse in adresses:
        if not adresse.startswith(BASE + "/"):
            print("ECHEC : adresse hors du site : %s" % adresse)
            return 2
    cle = trouver_cle()
    charge = {
        "host": HOTE,
        "key": cle,
        "keyLocation": "%s/%s.txt" % (BASE, cle),
        "urlList": adresses,
    }
    requete = urllib.request.Request(
        SERVICE,
        data=json.dumps(charge).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(requete, timeout=60) as reponse:
            code = reponse.status
            corps = reponse.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as erreur:
        code = erreur.code
        corps = erreur.read().decode("utf-8", "replace")
    print("IndexNow : %d adresse(s) soumise(s), reponse %s %s"
          % (len(adresses), code, corps.strip()))
    return 0 if code in (200, 202) else 1


if __name__ == "__main__":
    sys.exit(main())
