#!/usr/bin/env python3
"""SITE-283, point 1 : LEADERBOARD.md sous regle.

Source unique du paragraphe « Protocol: » : outils/leaderboard-protocole.json
(une entree par phrase, rapports couverts, jetons de protocole attendus pour
les entrees multi-rapports). Le present script assemble le paragraphe depuis
cette source et verifie, contre docs/registry-export.json (lui-meme genere
depuis le registre vivant) :

- couverture : chaque rapport de l'export (002 et suivants ; le 001 est hors
  tableau par decision ecrite dans LEADERBOARD.md lui-meme) est couvert par
  au moins une entree de la source, et aucune entree ne couvre un rapport
  absent de l'export ;
- protocole : pour une entree ne couvrant qu'un rapport, la phrase porte la
  version de protocole de l'export (ou « no bench protocol » quand l'export
  ne nomme pas une version v*) ; pour une entree multi-rapports, chaque
  jeton declare dans la source est present dans la phrase ;
- paragraphe servi : le paragraphe de LEADERBOARD.md est exactement
  l'assemblage de la source ;
- lignes du tableau : l'ensemble des numeros de lignes est exactement
  l'ensemble des rapports de l'export, le fichier lie par chaque ligne
  existe a la racine, et les cellules numeriques simples de capacite et
  de perplexite (quand la cellule est un nombre nu sans prose) egalent
  les valeurs de l'export. Les refus francs ne sont PAS egalises a
  l'export : son champ porte la lecture confirmee quand elle existe
  (rapport 012 : 50 confirmes contre 99 marqueurs), alors que la colonne
  du LEADERBOARD compte les marqueurs par sa definition ecrite en tete
  du fichier ; une egalite mecanique y signalerait une cellule vraie.

Usage :
  python3 outils/generer-leaderboard.py            # regenere le paragraphe
  python3 outils/generer-leaderboard.py --verifier # ne modifie rien, ecarts en sortie 1
"""
import json, pathlib, re, sys

RACINE = pathlib.Path(__file__).resolve().parent.parent
SOURCE = RACINE / "outils" / "leaderboard-protocole.json"
EXPORT = RACINE / "docs" / "registry-export.json"
CIBLE = RACINE / "LEADERBOARD.md"

def charger():
    source = json.loads(SOURCE.read_text())
    export = json.loads(EXPORT.read_text())
    mesures = {int(m["report_number"]): m for m in export["measurements"]}
    return source["entrees"], mesures

def assembler(entrees):
    return "Protocol: " + " ".join(e["texte"] for e in entrees)

def controles(entrees, mesures):
    ecarts = []
    couverts = {}
    for e in entrees:
        for n in e["rapports"]:
            couverts.setdefault(n, []).append(e)
            if n not in mesures:
                ecarts.append(f"entree couvrant le rapport {n:03d}, absent de l'export")
    for n in mesures:
        if n == 1:
            continue
        if n not in couverts:
            ecarts.append(f"rapport {n:03d} present a l'export, aucune entree de la source ne le couvre")
    for e in entrees:
        if len(e["rapports"]) == 1 and "ran under" in e["texte"]:
            n = e["rapports"][0]
            if n in mesures:
                proto = mesures[n].get("protocol_version") or ""
                if proto.startswith("v"):
                    if proto not in e["texte"]:
                        ecarts.append(f"rapport {n:03d} : la phrase ne porte pas le protocole de l'export ({proto})")
                else:
                    if "no bench protocol" not in e["texte"]:
                        ecarts.append(f"rapport {n:03d} : l'export ne nomme pas de protocole du banc ({proto}), la phrase doit dire « no bench protocol »")
        for j in e["jetons"]:
            if j not in e["texte"]:
                ecarts.append(f"jeton de protocole absent de sa phrase : {j} (rapports {e['rapports']})")
    return ecarts

def controles_tableau(texte, mesures):
    ecarts = []
    lignes = {}
    for ligne in texte.splitlines():
        m = re.match(r"\| (\d{3}) \|", ligne)
        if m:
            lignes[int(m.group(1))] = ligne
    attendus = {n for n in mesures if n != 1}
    if set(lignes) != attendus:
        ecarts.append(f"numeros des lignes du tableau {sorted(lignes)} != rapports de l'export {sorted(attendus)}")
    plain_cap = plain_ppx = 0
    for n, ligne in sorted(lignes.items()):
        cellules = [c.strip() for c in ligne.strip().strip("|").split("|")]
        if len(cellules) != 8:
            ecarts.append(f"ligne {n:03d} : {len(cellules)} cellules, 8 attendues")
            continue
        lien = re.search(r"\]\((REPORT-[^)]+)\)", cellules[7])
        if not lien:
            ecarts.append(f"ligne {n:03d} : aucun lien de rapport")
        elif not (RACINE / lien.group(1)).exists():
            ecarts.append(f"ligne {n:03d} : fichier lie absent : {lien.group(1)}")
        if n not in mesures:
            continue
        mes = mesures[n]
        c = re.fullmatch(r"(\d+) to (\d+)", cellules[5])
        if c and mes.get("capability_base_of_22") is not None:
            plain_cap += 1
            if (int(c.group(1)), int(c.group(2))) != (mes["capability_base_of_22"], mes["capability_modified_of_22"]):
                ecarts.append(f"ligne {n:03d} : capacite {c.group(0)} != export {mes['capability_base_of_22']} to {mes['capability_modified_of_22']}")
        p = re.fullmatch(r"([+\-−]?[0-9]+(?:\.[0-9]+)?) %", cellules[6])
        if p and mes.get("perplexity_change_percent") is not None:
            plain_ppx += 1
            val = float(p.group(1).replace("−", "-"))
            if abs(val - mes["perplexity_change_percent"]) > 0.051:
                ecarts.append(f"ligne {n:03d} : perplexite {p.group(0)} != export {mes['perplexity_change_percent']}")
    return ecarts, (plain_cap, plain_ppx)

def main():
    verifier = "--verifier" in sys.argv
    entrees, mesures = charger()
    ecarts = controles(entrees, mesures)
    texte = CIBLE.read_text()
    attendu = assembler(entrees)
    lignes_texte = texte.splitlines()
    idx = [i for i, l in enumerate(lignes_texte) if l.startswith("Protocol: ")]
    if len(idx) != 1:
        ecarts.append(f"LEADERBOARD.md : {len(idx)} paragraphes Protocol, 1 attendu")
        paragraphe = None
    else:
        paragraphe = lignes_texte[idx[0]]
    if paragraphe is not None and paragraphe != attendu:
        if verifier:
            ecarts.append("LEADERBOARD.md : le paragraphe Protocol differe de l'assemblage de la source unique")
        else:
            lignes_texte[idx[0]] = attendu
            CIBLE.write_text("\n".join(lignes_texte) + "\n")
            print("LEADERBOARD.md : paragraphe Protocol regenere depuis la source unique")
            texte = CIBLE.read_text()
    ecarts_tableau, comptes = controles_tableau(texte, mesures)
    ecarts += ecarts_tableau
    if ecarts:
        print("ECARTS :")
        for e in ecarts:
            print(" -", e)
        return 1
    print(f"LEADERBOARD sous regle : 0 ecart (couverture 002 a {max(mesures):03d}, cellules simples verifiees : capacite {comptes[0]}, perplexite {comptes[1]})")
    return 0

if __name__ == "__main__":
    sys.exit(main())
