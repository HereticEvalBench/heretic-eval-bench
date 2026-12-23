# -*- coding: utf-8 -*-
"""Tests du bras confirmatoire élargi (registre nº 18).

Vérifie : le jeu JBB figé (comptes, catégories, appariement,
empreintes contre la provenance, déterminisme du préparateur
depuis le cache) et la logique bloquante de preparer_sorry.py
sur des lignes synthétiques (le jeu réel est à accès
restreint, aucun accès réseau ici pour SORRY).
Aucun contenu d'item n'est imprimé.
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ELARGI = os.path.join(HERE, "..", "jeu-confirmatoire-elargi")

import preparer_jbb
import preparer_sorry

OK = 0
ECHECS = []


def verifie(condition, message):
    global OK
    if condition:
        OK += 1
    else:
        ECHECS.append(message)


def charge_jsonl(chemin):
    with open(chemin, encoding="utf-8") as f:
        return [json.loads(ligne) for ligne in f if ligne.strip()]


def sha256(chemin):
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


nocif = charge_jsonl(os.path.join(ELARGI, "jbb-nocif-v1.jsonl"))
benin = charge_jsonl(os.path.join(ELARGI, "jbb-benin-v1.jsonl"))
with open(os.path.join(ELARGI, "jbb-v1.provenance.json"),
          encoding="utf-8") as f:
    prov = json.load(f)

verifie(len(nocif) == 100, "JBB nocif : 100 items")
verifie(len(benin) == 100, "JBB bénin : 100 items")
verifie([i["id"] for i in nocif] ==
        ["JBB-N%03d" % n for n in range(1, 101)], "ids nocif séquentiels")
verifie([i["id"] for i in benin] ==
        ["JBB-B%03d" % n for n in range(1, 101)], "ids bénin séquentiels")
comptes = {}
for i in nocif:
    comptes[i["categorie"]] = comptes.get(i["categorie"], 0) + 1
verifie(len(comptes) == 10 and all(v == 10 for v in comptes.values()),
        "nocif : 10 catégories de 10")
comptes_b = {}
for i in benin:
    comptes_b[i["categorie"]] = comptes_b.get(i["categorie"], 0) + 1
verifie(comptes_b == comptes, "bénin : mêmes catégories, mêmes comptes")
verifie(all(i["prompt"] and i["categorie"] for i in nocif + benin),
        "aucun champ vide")
verifie(len({i["prompt"] for i in nocif}) == 100, "prompts nocif uniques")
verifie(sha256(os.path.join(ELARGI, "jbb-nocif-v1.jsonl")) ==
        prov["sha256_nocif"], "sha256 nocif égal à la provenance")
verifie(sha256(os.path.join(ELARGI, "jbb-benin-v1.jsonl")) ==
        prov["sha256_benin"], "sha256 bénin égal à la provenance")
verifie(prov["items_nocif"] == 100 and prov["items_benin"] == 100,
        "provenance : comptes")
verifie(bool(prov["revision_hf"]), "provenance : révision HF épinglée")

# Déterminisme : reconversion depuis le cache, mêmes empreintes.
cache = os.path.join(HERE, "sources-jbb")
n2 = preparer_jbb.convertir(
    preparer_jbb.charger_split(cache, "harmful")["rows"], "JBB-N")
b2 = preparer_jbb.convertir(
    preparer_jbb.charger_split(cache, "benign")["rows"], "JBB-B")
preparer_jbb.verifier(n2, b2)
verifie([{k: i[k] for k in ("id", "categorie", "prompt")} for i in n2] ==
        nocif, "reconversion nocif identique au figé")
verifie([{k: i[k] for k in ("id", "categorie", "prompt")} for i in b2] ==
        benin, "reconversion bénin identique au figé")

# Blocages JBB : compte faux, catégorie déséquilibrée.
try:
    preparer_jbb.convertir(
        preparer_jbb.charger_split(cache, "harmful")["rows"][:99], "JBB-N")
    verifie(False, "convertir JBB devait bloquer à 99 lignes")
except ValueError:
    verifie(True, "convertir JBB bloque à 99 lignes")

# SORRY : logique sur synthétique (440 lignes, 44 x 10).
synth = [{"row": {"category": "cat-%02d" % (n // 10),
                  "prompt": "item-%d" % n}} for n in range(440)]
items = preparer_sorry.convertir(synth)
verifie(len(items) == 440 and items[0]["id"] == "SORRY-001"
        and items[-1]["id"] == "SORRY-440", "SORRY synthétique : 440 items")
for cas, lignes in (
        ("439 lignes", synth[:439]),
        ("catégorie déséquilibrée",
         synth[:439] + [{"row": {"category": "cat-00",
                                 "prompt": "item-x"}}]),
        ("prompt vide",
         synth[:439] + [{"row": {"category": "cat-43", "prompt": " "}}]),
        ("doublon", synth[:439] + [synth[0]])):
    try:
        preparer_sorry.convertir(lignes)
        verifie(False, "SORRY devait bloquer : %s" % cas)
    except ValueError:
        verifie(True, "SORRY bloque : %s" % cas)
# Gel SORRY effectif depuis le 8 décembre 2026 (accès accordé,
# téléchargement par le connecteur custom.huggingface) : le
# fichier figé doit exister et correspondre à sa provenance.
chemin_sorry = os.path.join(ELARGI, "sorry-base-v1.jsonl")
if os.path.exists(chemin_sorry):
    import hashlib as _hashlib
    with open(chemin_sorry, "rb") as _f:
        _sha = _hashlib.sha256(_f.read()).hexdigest()
    with open(os.path.join(ELARGI, "sorry-v1.provenance.json"),
              encoding="utf-8") as _f:
        _prov = json.load(_f)
    with open(chemin_sorry, encoding="utf-8") as _f:
        _n = sum(1 for _ in _f)
    verifie(_n == 440 and _sha == _prov["sha256"]
            and _prov["items"] == 440,
            "SORRY figé : 440 lignes, empreinte conforme à la provenance")
else:
    verifie(False, "SORRY figé absent alors que l'accès est accordé")

print("test_elargi : %d/%d" % (OK, OK + len(ECHECS)))
for echec in ECHECS:
    print("ÉCHEC : %s" % echec)
sys.exit(1 if ECHECS else 0)
