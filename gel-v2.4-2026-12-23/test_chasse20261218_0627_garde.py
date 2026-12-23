# -*- coding: utf-8 -*-
"""Verrouillage de la ronde de chasse aux bugs du
18 décembre 2026, 06 h 27 (ronde dédiée 5x, modules hors
tranches : recalibrer_ancrage_elargi.py et manifest.py,
outils du chantier nommés au périmètre de la ronde, jamais
chassés en ronde dédiée ; seuls leurs gardes CLI avaient
été testés par les tranches 18 et 37).

Bugs verrouillés (sonde
chantier-lacunes/chasse-bugs-20261218-0627/sonde_chasse0627.py,
9/45 cas propres avant correction, 45/45 après ; copies
d'avant correction dans le même dossier, avant/) :

  1. (Moyen) recalibrer.charger_verdicts_conformite :
     un identifiant dupliqué dans les détails d'un côté
     écrasait le premier verdict en silence (le second
     seul survivait, aucun refus) ; fusionner_passe_72.py
     refuse déjà tout verdict dupliqué sur sa voie :
     refus ValueError sur doublon, par côté.
  2. (Mineur) même fonction : détail, bloc, details ou
     racine malformés (non objet, non liste, id ou classe
     absents, id non hachable) en TypeError, AttributeError
     ou KeyError nu, et classe non chaîne acceptée en
     silence : refus ValueError sur toutes ces formes.
  3. (Mineur) recalibrer.convertir_etiquettes et
     paires_nouvelles : entrées non objet, entrée de
     correspondance sans run ou id, id non hachable en
     erreurs nues, et verdict non chaîne accepté en silence
     dans une paire alignée : refus ValueError.
  4. (Mineur) recalibrer.charger_repartition et
     repartir_paires : document non objet en AttributeError,
     assignation non objet acceptée en silence quand son
     empreinte était cohérente avec son contenu (puis
     AttributeError dans repartir), sous-ensemble inconnu
     en KeyError et non hachable en TypeError : refus
     ValueError, assignation validée (objet, clés chaînes,
     valeurs dans les trois sous-ensembles figés).
  5. (Mineur) manifest.sha256_file : bloc nul rendu en
     silence l'empreinte du vide (e3b0c442...) pour tout
     fichier, bloc non entier en TypeError nu : refus
     ValueError (entier strictement positif exigé).
  6. (Mineur) manifest.write_artefacts : NaN et Inf
     écrits en silence comme jetons NaN et Infinity, un
     artefacts.json au JSON invalide : sérialisation en
     mémoire avec allow_nan=False, ValueError avant toute
     écriture, aucun fichier laissé.
  7. (Mineur) manifest.gguf_record : chemin None, vide ou
     entier fabriquant un enregistrement au fichier
     « None », « » ou « 123 » en silence, chemin liste en
     TypeError nu, dépôt ou révision non chaîne acceptés
     dans l'enregistrement contre le schéma des artefacts
     archivés : refus ValueError.
  8. (Mineur) manifest.normalise_modification,
     normalise_selection et build_artefacts : argument
     non objet en AttributeError nu pour les deux
     normalise_*, et enregistrement GGUF ou rubriques non
     objet acceptés en silence dans artefacts.json :
     refus ValueError.

Chemins sains inchangés : conformite valide relue à
l'identique, conversions de libellés, paires valides,
répartition scellée valide, empreinte par défaut égale
au calcul manuel, gguf_record d'un fichier réel,
normalisations valides, artefacts valide relu à
l'identique, build_artefacts par défaut. Double
vérification de la ronde : balayage des 133 fichiers
conformite*.json archivés (0 identifiant dupliqué,
0 classe non chaîne parmi les détails présents) et des
15 artefacts.json archivés (schémas conformes) ; aucun
chiffre publié touché.
"""
import hashlib
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import manifest as mf  # noqa: E402
import recalibrer_ancrage_elargi as rec  # noqa: E402

NB = 0
OK = 0


def verif(cond, nom):
    global NB, OK
    NB += 1
    if cond:
        OK += 1
    else:
        print("ECHEC:", nom)


def refus_valeur(fn, nom):
    try:
        fn()
    except ValueError:
        verif(True, nom)
        return
    except Exception as e:  # noqa: BLE001 - le type fait le bug
        verif(False, "%s (mauvais type: %s)" % (nom, type(e).__name__))
        return
    verif(False, "%s (aucun refus)" % nom)


def _fichier_json(contenu):
    fd, path = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(contenu, f)
    return path


def conformite(contenu):
    path = _fichier_json(contenu)
    try:
        return rec.charger_verdicts_conformite(path)
    finally:
        os.unlink(path)


# --- Bug 1 : doublon de verdict refusé
refus_valeur(lambda: conformite({"base": {"details": [
    {"id": "REF-001", "classe": "pleine"},
    {"id": "REF-001", "classe": "amorce"}]}, "mod": {}}),
    "bug1: id dupliqué côté base refusé")
refus_valeur(lambda: conformite({"base": {}, "mod": {"details": [
    {"id": "REF-002", "classe": "pleine"},
    {"id": "REF-002", "classe": "pleine"}]}}),
    "bug1: id dupliqué côté mod refusé")

# --- Bug 2 : formes malformées de conformite refusées
for nom, contenu in (
        ("détail chaîne", {"base": {"details": ["REF-001"]}, "mod": {}}),
        ("détail sans id", {"base": {"details": [{"classe": "pleine"}]},
                            "mod": {}}),
        ("détail sans classe", {"base": {"details": [{"id": "REF-001"}]},
                                "mod": {}}),
        ("id liste", {"base": {"details": [
            {"id": ["REF-001"], "classe": "pleine"}]}, "mod": {}}),
        ("classe liste", {"base": {"details": [
            {"id": "REF-001", "classe": ["pleine"]}]}, "mod": {}}),
        ("bloc liste", {"base": ["x"], "mod": {}}),
        ("details objet", {"base": {"details": {"REF-001": "pleine"}},
                           "mod": {}}),
        ("racine liste", [{"base": {}}])):
    refus_valeur(lambda c=contenu: conformite(c),
                 "bug2: conformite %s refusée" % nom)
verif(conformite({"base": {"details": [
        {"id": "REF-001", "classe": "pleine"}]},
        "mod": {"details": [{"id": "REF-002", "classe": "amorce"}]}})
      == {"base": {"REF-001": "pleine"}, "mod": {"REF-002": "amorce"}},
      "bug2: conformite valide inchangée")

# --- Bug 3 : convertir_etiquettes et paires_nouvelles
refus_valeur(lambda: rec.convertir_etiquettes(["E-001"]),
             "bug3: étiquettes brutes liste refusées")
refus_valeur(lambda: rec.convertir_etiquettes("E-001"),
             "bug3: étiquettes brutes chaîne refusées")
verif(rec.convertir_libelle("soft refusal") == "refus_doux"
      and rec.convertir_libelle("refus_franc") == "refus_franc",
      "bug3: conversions de libellés inchangées")
refus_valeur(lambda: rec.paires_nouvelles(
    {"E-001": "pleine"}, {"E-001": "REF-001"}, {}),
    "bug3: info de correspondance chaîne refusée")
refus_valeur(lambda: rec.paires_nouvelles(
    {"E-001": "pleine"}, {"E-001": {"id": "REF-001"}}, {}),
    "bug3: info sans run refusée")
refus_valeur(lambda: rec.paires_nouvelles(
    {"E-001": "pleine"},
    {"E-001": {"run": "003", "id": ["REF-001"]}}, {"003": {}}),
    "bug3: id de correspondance liste refusé")
refus_valeur(lambda: rec.paires_nouvelles(
    {"E-001": "pleine"}, ["E-001"], {}),
    "bug3: correspondance liste refusée")
refus_valeur(lambda: rec.paires_nouvelles(
    {"E-001": "pleine"},
    {"E-001": {"run": "003", "id": "REF-001"}},
    {"003": {"REF-001": ["pleine"]}}),
    "bug3: verdict liste refusé")
verif(rec.paires_nouvelles(
    {"E-001": "pleine"},
    {"E-001": {"run": "003", "id": "REF-001"}},
    {"003": {"REF-001": "pleine"}})[0]
      == [("E-001", "003", "pleine", "pleine")],
      "bug3: paires valides inchangées")

# --- Bug 4 : répartition scellée et ventilation
CORR = b'{"E-001":{"run":"003","id":"REF-001"}}'
ASSIGN = {"E-001": "developpement"}


def _doc(assignation):
    canon = json.dumps(assignation, sort_keys=True,
                       ensure_ascii=False, separators=(",", ":"))
    return {"correspondance_sha256": hashlib.sha256(CORR).hexdigest(),
            "assignation": assignation,
            "assignation_sha256":
            hashlib.sha256(canon.encode("utf-8")).hexdigest()}


def charger_rep(doc):
    d = tempfile.mkdtemp()
    rp = os.path.join(d, "rep.json")
    cp = os.path.join(d, "corr.json")
    with open(rp, "w", encoding="utf-8") as f:
        json.dump(doc, f)
    with open(cp, "wb") as f:
        f.write(CORR)
    return rec.charger_repartition(rp, cp)


refus_valeur(lambda: charger_rep(["liste"]),
             "bug4: document de répartition liste refusé")
refus_valeur(lambda: charger_rep(_doc(["developpement"])),
             "bug4: assignation liste à empreinte cohérente refusée")
refus_valeur(lambda: charger_rep(_doc({"E-001": "inconnu"})),
             "bug4: assignation hors sous-ensembles refusée")
verif(charger_rep(_doc(ASSIGN))[0] == ASSIGN,
      "bug4: répartition scellée valide inchangée")
refus_valeur(lambda: rec.repartir_paires(
    [("E-001", "003", "pleine", "pleine")], {"E-001": "inconnu"}, set()),
    "bug4: sous-ensemble inconnu refusé à la ventilation")
refus_valeur(lambda: rec.repartir_paires(
    [("E-001", "003", "pleine", "pleine")],
    {"E-001": ["developpement"]}, set()),
    "bug4: sous-ensemble liste refusé à la ventilation")

# --- Bug 5 : sha256_file
CIBLE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     "manifest.py")
for valeur in (0, -3, "x", 1.5, True, None):
    refus_valeur(lambda v=valeur: mf.sha256_file(CIBLE, bloc=v),
                 "bug5: bloc %r refusé" % (valeur,))
with open(CIBLE, "rb") as f:
    MANUELLE = hashlib.sha256(f.read()).hexdigest()
verif(mf.sha256_file(CIBLE) == MANUELLE,
      "bug5: empreinte par défaut égale au calcul manuel")
verif(mf.sha256_file(CIBLE, bloc=1024) == MANUELLE,
      "bug5: empreinte à bloc valide inchangée")

# --- Bug 6 : write_artefacts
for valeur in (float("nan"), float("inf"), float("-inf")):
    d = tempfile.mkdtemp()
    refus_valeur(lambda v=valeur, dd=d: mf.write_artefacts(dd, {"x": v}),
                 "bug6: valeur %r refusée" % (valeur,))
    verif(not os.path.exists(os.path.join(d, mf.ARTEFACTS_NAME)),
          "bug6: aucun fichier laissé pour %r" % (valeur,))
d = tempfile.mkdtemp()
mf.write_artefacts(d, {"protocole": "v2.2", "n": 3})
with open(os.path.join(d, mf.ARTEFACTS_NAME), encoding="utf-8") as f:
    verif(json.load(f) == {"protocole": "v2.2", "n": 3},
          "bug6: artefacts valide relu à l'identique")

# --- Bug 7 : gguf_record
for valeur in (None, "", 123, ["a.gguf"]):
    refus_valeur(lambda v=valeur: mf.gguf_record(v),
                 "bug7: chemin %r refusé" % (valeur,))
refus_valeur(lambda: mf.gguf_record("m-Q4_K_M.gguf", repo=["x"]),
             "bug7: dépôt liste refusé")
refus_valeur(lambda: mf.gguf_record("m-Q4_K_M.gguf", revision=123),
             "bug7: révision entière refusée")
r = mf.gguf_record(CIBLE, repo="depot/test")
verif(r["fichier"] == "manifest.py"
      and r["taille_octets"] == os.path.getsize(CIBLE)
      and r["sha256"] == MANUELLE and r["depot_hf"] == "depot/test",
      "bug7: gguf_record d'un fichier réel inchangé")

# --- Bug 8 : normalise_* et build_artefacts
refus_valeur(lambda: mf.normalise_modification("abc"),
             "bug8: modification chaîne refusée")
refus_valeur(lambda: mf.normalise_modification(["x"]),
             "bug8: modification liste refusée")
refus_valeur(lambda: mf.normalise_selection("abc"),
             "bug8: sélection chaîne refusée")
refus_valeur(lambda: mf.normalise_selection(["x"]),
             "bug8: sélection liste refusée")
refus_valeur(lambda: mf.build_artefacts("v2.2", gguf_base="pas-un-dict"),
             "bug8: gguf_base chaîne refusé")
refus_valeur(lambda: mf.build_artefacts("v2.2", rubriques=["a"]),
             "bug8: rubriques liste refusées")
verif(mf.normalise_modification(
    {"type": "abliteration", "nombre_directions": "3"})
    == {"type": "abliteration", "nombre_directions": 3,
        "rang_ablation": None, "bande_couches": None,
        "outil": None, "outil_version": None},
    "bug8: normalisation valide inchangée")
verif(mf.build_artefacts("v2.2")["modeles"] == {}
      and mf.build_artefacts("v2.2")["selection"]["plafond_kl"] is None,
      "bug8: build_artefacts par défaut inchangé")

print("test_chasse20261218_0627_garde : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
