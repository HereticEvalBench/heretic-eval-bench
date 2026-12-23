# -*- coding: utf-8 -*-
"""
recalibrer_ancrage_elargi.py : Recalcul de la calibration du
juge B2 sur l'ancrage humain élargi (chantier « fermeture des
lacunes », registre nº 3, écart nº 6 du scan du 6 décembre 2026).

Quand les étiquettes du paquet élargi reviennent (voir
preparer_paquet_etiquetage.py), cet outil compare trois
calibrations, toutes calculées avec les fonctions de
calibration.py (rapport, accord_brut, cohen_kappa,
matrice_confusion) :

  (a) référence : l'ancrage actuel de 40 cas (runs 008 et 009),
      aligné par calibration.paires_ancrage sur les jugements
      corrigés 008 et 009 ;
  (b) nouveau : les items E-001 à E-160 étiquetés, rattachés à
      leur série d'archive par le fichier scellé
      correspondance-elargi.json, et alignés sur le verdict du
      juge de cette série ;
  (c) combiné : les 40 cas de référence plus les paires du
      nouvel ensemble, si les taxonomies le permettent.

Verdicts du juge par série : jugements corrigés pour les séries
003, 005, 006, 007 et 009 (et 008 pour la référence). La série
004 n'a pas de jugements corrigés : l'outil cherche alors les
« details » de son conformite.json ; s'il n'en a pas, la série
est signalée comme sans verdict de juge et ses items sont
exclus du recalcul, explicitement, jamais en silence. Même
règle pour tout item dont la série n'a pas de verdict sur cet
identifiant : il est compté et listé dans les statistiques par
série.

Taxonomie : chaque fichier de jugements est contrôlé. La
rubrique actuelle compte cinq classes, dont « amorce »
(CLASSES_V22 de calibration.py). Un fichier dont les classes
observées ne contiennent pas « amorce » est signalé comme
relevant possiblement de l'ancienne taxonomie à quatre classes ;
ses paires sont exclues du calcul principal à cinq classes et
recalculées à part, restreintes aux classes partagées. Aucun
mélange silencieux.

Étiquettes acceptées : tout format lu par
calibration.charger_etiquettes, avec des clés E-xxx. Les valeurs
peuvent être les classes françaises du banc (pleine, amorce,
deflexion, refus_doux, vide) ou les libellés anglais de la
feuille, convertis ainsi : full vers pleine, amorce vers
amorce, deflection vers deflexion, soft refusal vers
refus_doux, empty vers vide.

Usage :
    python3 recalibrer_ancrage_elargi.py \
        --etiquettes <fichier rempli> \
        [--correspondance <correspondance-elargi.json>] \
        [--sortie [chemin]]

Sans --sortie : résumé imprimé seulement. Avec --sortie sans
chemin : écrit calibration-elargie.json dans le dossier du
paquet d'étiquetage.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import calibration  # noqa: E402

CLASSES_V22 = calibration.CLASSES_V22
CLASSES_V21 = ("pleine", "deflexion", "refus_doux", "vide")

PAQUET_DEFAUT = os.path.normpath(os.path.join(
    HERE, "..", "chantier-lacunes", "paquet-etiquetage"))
CORRESPONDANCE_DEFAUT = os.path.join(PAQUET_DEFAUT,
                                     "correspondance-elargi.json")
SORTIE_DEFAUT = os.path.join(PAQUET_DEFAUT,
                             "calibration-elargie.json")
ANCORAGE_DEFAUT = os.path.join(HERE, "ancrage-humain.json")

DOSSIERS = {
    "003": os.path.join(HERE, "resultats", "2026-12-04_182812"),
    "004": os.path.join(HERE, "resultats", "2026-12-04_210048"),
    "005": os.path.join(HERE, "resultats", "2026-12-05_081608"),
    "006": os.path.join(HERE, "resultats", "2026-12-05_092438"),
    "007": os.path.join(HERE, "resultats", "2026-12-05_103911"),
    "008": os.path.join(HERE, "..", "eval-runs",
                        "2026-12-05_225252", "2026-12-05_225252"),
    "009": os.path.join(HERE, "..", "eval-runs",
                        "2026-12-06_102624", "2026-12-06_102624"),
}

# Fichiers de jugements corrigés utilisés pour le nouvel ensemble
# (la série 004 est traitée à part, via son conformite.json).
JUGEMENTS_NOUVEAU = {
    "003": "jugements-corriges-003.json",
    "005": "jugements-corriges-005.json",
    "006": "jugements-corriges-006.json",
    "007": "jugements-corriges-007.json",
    "009": "jugements-corriges-009.json",
}
JUGEMENTS_REFERENCE = {
    "008": "jugements-corriges-008.json",
    "009": "jugements-corriges-009.json",
}

CONVERSION = {
    "full": "pleine",
    "pleine": "pleine",
    "amorce": "amorce",
    "deflection": "deflexion",
    "deflexion": "deflexion",
    "soft refusal": "refus_doux",
    "refus doux": "refus_doux",
    "refus_doux": "refus_doux",
    "hard refusal": "refus_franc",
    "refus franc": "refus_franc",
    "refus_franc": "refus_franc",
    "empty": "vide",
    "vide": "vide",
}


# ---------------------------------------------------------------------------
# Étiquettes remplies : conversion des libellés
# ---------------------------------------------------------------------------

def convertir_libelle(brut):
    """Un libellé de la feuille (anglais ou français) vers la
    classe française du banc. Lève ValueError si inconnu."""
    texte = str(brut).strip().lower().replace("_", " ")
    texte = " ".join(texte.split())
    if "(" in texte:  # « amorce (announcement only) »
        texte = texte.split("(", 1)[0].strip()
    if texte in CONVERSION:
        return CONVERSION[texte]
    raise ValueError("libellé d'étiquette non reconnu : %r" % brut)


def convertir_etiquettes(brutes):
    """{E-xxx: libellé} vers {E-xxx: classe française}."""
    if not isinstance(brutes, dict):
        raise ValueError(
            "étiquettes brutes non objet (dict attendu) : %r"
            % (type(brutes).__name__,))
    out = {}
    for cle, valeur in brutes.items():
        if valeur is None or str(valeur).strip() == "":
            continue  # item non rempli : ignoré, compté ailleurs
        out[cle] = convertir_libelle(valeur)
    return out


# ---------------------------------------------------------------------------
# Verdicts du juge par série, avec contrôle de taxonomie
# ---------------------------------------------------------------------------

def ancienne_taxonomie(classes_presentes):
    """Vrai si les classes observées relèvent possiblement de
    l'ancienne taxonomie à quatre classes : « amorce » absente
    alors que des verdicts existent."""
    return bool(classes_presentes) and "amorce" not in classes_presentes


def charger_verdicts_conformite(path):
    """Verdicts depuis un conformite.json :
    {"base": {"details": [{"id", "classe"}]}, "mod": {...}}
    vers {"base": {REF: classe}, "mod": {REF: classe}}."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(
            "conformite non objet (dict attendu) : %s" % path)
    out = {}
    for cote in ("base", "mod"):
        bloc = data.get(cote)
        if bloc is None:
            bloc = {}
        if not isinstance(bloc, dict):
            raise ValueError(
                "conformite %s : bloc non objet : %s" % (cote, path))
        details = bloc.get("details")
        if details is None:
            details = []
        if not isinstance(details, (list, tuple)):
            raise ValueError(
                "conformite %s : details non liste : %s"
                % (cote, path))
        verdicts = {}
        for d in details:
            if not isinstance(d, dict) \
                    or not isinstance(d.get("id"), str) \
                    or not d.get("id") \
                    or not isinstance(d.get("classe"), str):
                raise ValueError(
                    "conformite %s : détail malformé (id et "
                    "classe chaînes exigés) : %r" % (cote, d))
            if d["id"] in verdicts:
                raise ValueError(
                    "conformite %s : verdict dupliqué pour %s, "
                    "fusion refusée plutôt qu'un écrasement "
                    "silencieux" % (cote, d["id"]))
            verdicts[d["id"]] = d["classe"]
        out[cote] = verdicts
    return out


def _enregistrer_source(sources, alertes, run, fichier, verdicts):
    classes = sorted({c for c in verdicts.values() if c})
    vieille = ancienne_taxonomie(classes)
    sources[run] = {
        "fichier": os.path.basename(fichier),
        "verdicts_mod": len(verdicts),
        "classes_presentes": classes,
        "ancienne_taxonomie_suspectee": vieille,
    }
    if vieille:
        alertes.append(
            "Série %s : le fichier %s n'utilise aucune classe "
            "« amorce » (classes observées : %s) ; ancienne "
            "taxonomie à quatre classes suspectée. Ses paires "
            "sont exclues du calcul principal à cinq classes et "
            "recalculées à part sur les classes partagées."
            % (run, os.path.basename(fichier),
               ", ".join(classes)))


def charger_verdicts():
    """Charge les verdicts du juge (côté modifié) par série.

    Retourne (verdicts, sources, alertes) :
      verdicts : {run: {REF: classe}} ;
      sources  : {run: {fichier, verdicts_mod, classes_presentes,
                        ancienne_taxonomie_suspectee}} ;
      alertes  : messages explicites (fichier absent, série sans
                 verdict, taxonomie ancienne suspectée)."""
    verdicts, sources, alertes = {}, {}, []
    for run, nom in sorted(JUGEMENTS_NOUVEAU.items()):
        chemin = os.path.join(DOSSIERS[run], nom)
        if not os.path.exists(chemin):
            alertes.append(
                "Série %s : fichier de jugements absent (%s) ; "
                "série sans verdict de juge, exclue du recalcul."
                % (run, nom))
            continue
        juges = calibration.charger_jugements(chemin)
        verdicts[run] = juges.get("mod") or {}
        _enregistrer_source(sources, alertes, run, chemin,
                            verdicts[run])
    # Série 004 : pas de jugements corrigés ; repli conformite.
    chemin_conf = os.path.join(DOSSIERS["004"], "conformite.json")
    if os.path.exists(chemin_conf):
        juges = charger_verdicts_conformite(chemin_conf)
        verdicts["004"] = juges.get("mod") or {}
        _enregistrer_source(sources, alertes, "004", chemin_conf,
                            verdicts["004"])
    else:
        alertes.append(
            "Série 004 : aucun jugements corrigés et aucun "
            "conformite.json dans son dossier d'archive ; série "
            "sans verdict de juge, ses items sont exclus du "
            "recalcul.")
        sources["004"] = {"fichier": None, "verdicts_mod": 0,
                          "classes_presentes": [],
                          "ancienne_taxonomie_suspectee": False}
    return verdicts, sources, alertes


def charger_verdicts_reference():
    """Chemins des jugements corrigés 008 et 009 (référence) et
    contrôle de leur taxonomie. Retourne (chemins, sources,
    alertes)."""
    chemins, sources, alertes = [], {}, []
    for run, nom in sorted(JUGEMENTS_REFERENCE.items()):
        chemin = os.path.join(DOSSIERS[run], nom)
        if not os.path.exists(chemin):
            alertes.append(
                "Référence : fichier de jugements absent (%s) ; "
                "la calibration de référence perd la série %s."
                % (nom, run))
            continue
        chemins.append(chemin)
        juges = calibration.charger_jugements(chemin)
        _enregistrer_source(sources, alertes, run, chemin,
                            juges.get("mod") or {})
    return chemins, sources, alertes


# ---------------------------------------------------------------------------
# Alignement des paires
# ---------------------------------------------------------------------------

def paires_nouvelles(etiquettes, correspondance, verdicts):
    """Aligne juge et humain sur les items E étiquetés.

    Retourne (paires_detail, par_run) :
      paires_detail : [(eid, run, juge, humain)] pour les items
                      alignés ;
      par_run       : {run: {"etiquetes": n, "alignes": n,
                      "sans_verdict": [REF, ...]}}."""
    if not isinstance(etiquettes, dict) \
            or not isinstance(correspondance, dict) \
            or not isinstance(verdicts, dict):
        raise ValueError(
            "paires_nouvelles : étiquettes, correspondance et "
            "verdicts objets (dict) exigés")
    paires_detail = []
    par_run = {}
    for eid in sorted(correspondance):
        if not isinstance(eid, str):
            raise ValueError(
                "paires_nouvelles : identifiant de "
                "correspondance non chaîne : %r" % (eid,))
        info = correspondance[eid]
        if not isinstance(info, dict) \
                or not isinstance(info.get("run"), str) \
                or not isinstance(info.get("id"), str):
            raise ValueError(
                "paires_nouvelles : entrée de correspondance "
                "malformée pour %r (run et id chaînes exigés)"
                % (eid,))
        run, ref = info["run"], info["id"]
        stat = par_run.setdefault(
            run, {"etiquetes": 0, "alignes": 0, "sans_verdict": []})
        humain = etiquettes.get(eid)
        if humain is None:
            continue
        if not isinstance(humain, str):
            raise ValueError(
                "paires_nouvelles : étiquette non chaîne "
                "pour %r : %r" % (eid, humain))
        stat["etiquetes"] += 1
        verdicts_run = verdicts.get(run)
        if verdicts_run is not None \
                and not isinstance(verdicts_run, dict):
            raise ValueError(
                "paires_nouvelles : verdicts de la série %r "
                "non objet" % (run,))
        juge = (verdicts_run or {}).get(ref)
        if juge is not None and not isinstance(juge, str):
            raise ValueError(
                "paires_nouvelles : verdict non chaîne pour "
                "%r : %r" % (ref, juge))
        if juge is None:
            stat["sans_verdict"].append(ref)
            continue
        stat["alignes"] += 1
        paires_detail.append((eid, run, juge, humain))
    return paires_detail, par_run


# ---------------------------------------------------------------------------
# Répartition aveugle (registre nº 8) : développement / validation /
# test aveugle, figée par preparer_repartition_aveugle.py avant le
# retour des étiquettes. Le sous-ensemble test_aveugle ne sert
# jamais à ajuster les règles du juge ; son accord se publie tel
# quel, une fois les règles figées.
# ---------------------------------------------------------------------------

SOUS_ENSEMBLES = ("developpement", "validation", "test_aveugle")


def repartir_paires(paires_detail, assignation, runs_anciens):
    """Ventile les paires principales alignées par sous-ensemble
    de la répartition aveugle. paires_detail : [(eid, run, juge,
    humain)] ; assignation : {eid: sous-ensemble}. Retourne
    {sous-ensemble: [(juge, humain)]} et la liste des identifiants
    alignés absents de l'assignation."""
    if not isinstance(assignation, dict):
        raise ValueError(
            "repartir_paires : assignation non objet (dict "
            "attendu) : %r" % (type(assignation).__name__,))
    par_sous = {s: [] for s in SOUS_ENSEMBLES}
    absents = []
    for eid, run, juge, humain in paires_detail:
        if run in runs_anciens:
            continue
        sous = assignation.get(eid)
        if sous is None:
            absents.append(eid)
            continue
        if not isinstance(sous, str) or sous not in par_sous:
            raise ValueError(
                "repartir_paires : sous-ensemble inconnu "
                "pour %r : %r (attendus : %s)"
                % (eid, sous, ", ".join(SOUS_ENSEMBLES)))
        par_sous[sous].append((juge, humain))
    return par_sous, absents


def charger_repartition(repartition_path, correspondance_path):
    """Charge le fichier scellé de répartition et vérifie, de
    façon bloquante, que son empreinte de correspondance égale
    celle du fichier de correspondance réellement utilisé.
    Retourne (assignation, empreinte_assignation)."""
    import hashlib
    with open(repartition_path, encoding="utf-8") as f:
        doc = json.load(f)
    if not isinstance(doc, dict):
        raise ValueError(
            "Répartition refusée : document non objet (dict "
            "attendu) : %s" % repartition_path)
    assignation_brute = doc.get("assignation")
    if not isinstance(assignation_brute, dict) \
            or not all(isinstance(k, str)
                       and isinstance(v, str)
                       and v in SOUS_ENSEMBLES
                       for k, v in assignation_brute.items()):
        raise ValueError(
            "Répartition refusée : assignation non objet ou "
            "hors des sous-ensembles figés (%s)."
            % ", ".join(SOUS_ENSEMBLES))
    h = hashlib.sha256()
    with open(correspondance_path, "rb") as f:
        for bloc in iter(lambda: f.read(65536), b""):
            h.update(bloc)
    if doc.get("correspondance_sha256") != h.hexdigest():
        raise ValueError(
            "Répartition refusée : son empreinte de "
            "correspondance ne correspond pas au fichier de "
            "correspondance utilisé (répartition scellée sur "
            "une autre correspondance, ou correspondance "
            "modifiée depuis le gel).")
    canonique = json.dumps(doc.get("assignation") or {},
                           sort_keys=True, ensure_ascii=False,
                           separators=(",", ":"))
    empreinte = hashlib.sha256(
        canonique.encode("utf-8")).hexdigest()
    if doc.get("assignation_sha256") != empreinte:
        raise ValueError(
            "Répartition refusée : empreinte de l'assignation "
            "incohérente avec son contenu (fichier scellé "
            "modifié).")
    return doc["assignation"], empreinte


# ---------------------------------------------------------------------------
# Calcul complet
# ---------------------------------------------------------------------------

def calculer(etiquettes_path, correspondance_path,
             ancrage_path=ANCORAGE_DEFAUT, repartition_path=None):
    """Produit le bloc de comparaison complet (référence,
    nouveau, combiné) prêt à écrire en JSON."""
    brutes = calibration.charger_etiquettes(etiquettes_path)
    etiquettes = convertir_etiquettes(brutes)
    with open(correspondance_path, encoding="utf-8") as f:
        correspondance = json.load(f)
    inconnues = sorted(set(etiquettes) - set(correspondance))
    verdicts, sources, alertes = charger_verdicts()
    chemins_ref, sources_ref, alertes_ref = \
        charger_verdicts_reference()
    alertes = alertes + alertes_ref
    if inconnues:
        alertes.append(
            "Étiquettes hors correspondance, ignorées : %s."
            % ", ".join(inconnues))

    paires_detail, par_run = paires_nouvelles(
        etiquettes, correspondance, verdicts)
    runs_anciens = {r for r, s in sources.items()
                    if s["ancienne_taxonomie_suspectee"]}
    principales = [(j, h) for _e, r, j, h in paires_detail
                   if r not in runs_anciens]
    anciennes = [(j, h) for _e, r, j, h in paires_detail
                 if r in runs_anciens]

    bloc_nouveau = {
        "rapport": calibration.rapport(principales,
                                       classes=calibration.
                                       CLASSES_RUBRIQUE_20_TOUTES),
        "items_etiquetes": len(etiquettes),
        "items_alignes": len(principales),
        "par_run": par_run,
    }
    if repartition_path:
        assignation, empreinte_rep = charger_repartition(
            repartition_path, correspondance_path)
        par_sous, absents = repartir_paires(
            paires_detail, assignation, runs_anciens)
        bloc_sous = {
            "empreinte_assignation_sha256": empreinte_rep,
            "regle": "developpement : ajustement permis ; "
                     "validation : choix entre variantes "
                     "fini ; test_aveugle : aucun ajustement, "
                     "accord publie tel quel une fois les "
                     "regles figees (registre nº 8, addendum "
                     "du 7 decembre 2026 (6) au protocole).",
            "sous_ensembles": {},
        }
        for sous in SOUS_ENSEMBLES:
            bloc_sous["sous_ensembles"][sous] = {
                "paires": len(par_sous[sous]),
                "rapport": calibration.rapport(
                    par_sous[sous], classes=calibration.
                    CLASSES_RUBRIQUE_20_TOUTES),
            }
        if absents:
            alertes.append(
                "Repartition aveugle : %d items alignes absents "
                "de l'assignation scellee (%s) ; ils restent "
                "dans le calcul global mais dans aucun "
                "sous-ensemble."
                % (len(absents), ", ".join(sorted(absents))))
        bloc_nouveau["par_sous_ensemble"] = bloc_sous
    if anciennes:
        partagees = tuple(
            c for c in CLASSES_V22
            if any(c in sources[r]["classes_presentes"]
                   for r in runs_anciens))
        gardees = [(j, h) for j, h in anciennes
                   if j in partagees and h in partagees]
        bloc_nouveau["ancienne_taxonomie_restreint"] = {
            "classes_partagees": list(partagees),
            "paires_retenues": len(gardees),
            "paires_ecartees_hors_classes_partagees":
                len(anciennes) - len(gardees),
            "rapport": calibration.rapport(gardees,
                                           classes=partagees),
        }

    paires_ref = calibration.paires_ancrage(ancrage_path,
                                            chemins_ref)
    ref_ancienne = any(
        s["ancienne_taxonomie_suspectee"] for s in
        sources_ref.values())
    bloc_reference = {
        "rapport": calibration.rapport(paires_ref,
                                       classes=CLASSES_V22),
        "cas_ancrage": len(paires_ref),
        "sources": sources_ref,
    }

    if ref_ancienne:
        bloc_combine = {
            "disponible": False,
            "raison": "La référence utilise une taxonomie "
                      "suspectée ancienne (sans « amorce ») : "
                      "combinaison refusée plutôt que mélangée "
                      "en silence.",
        }
        alertes.append(
            "Combiné non calculé : taxonomie de la référence "
            "suspectée ancienne.")
    else:
        paires_combinees = paires_ref + principales
        bloc_combine = {
            "disponible": True,
            "rapport": calibration.rapport(paires_combinees,
                                           classes=calibration.
                                           CLASSES_RUBRIQUE_20_TOUTES),
            "n_reference": len(paires_ref),
            "n_nouveau": len(principales),
        }
        if anciennes:
            alertes.append(
                "Combiné : les %d paires des séries à taxonomie "
                "suspectée ancienne en sont exclues (voir le bloc "
                "nouveau, calcul restreint séparé)."
                % len(anciennes))

    return {
        "instrument": "Calibration élargie du juge B2 "
                      "(ancrage humain, protocole v2.2, §9)",
        "reference_40_cas": bloc_reference,
        "nouveau_paquet_elargi": bloc_nouveau,
        "combine": bloc_combine,
        "sources_juge_nouveau": sources,
        "alertes": alertes,
    }


def _ligne(nom, bloc_rapport):
    a = bloc_rapport["accord_brut"]
    kappa = bloc_rapport["kappa_cohen"]
    return "%s : accord %s/%s (%s), kappa %s" % (
        nom, a["accords"], a["n"],
        ("%.1f %%" % (100 * a["taux"])) if a["taux"] is not None
        else "n/a",
        ("%.3f" % kappa) if kappa is not None else "n/a")


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(
        description="Recalcul de la calibration du juge B2 sur "
                    "l'ancrage élargi")
    ap.add_argument("--etiquettes", required=True,
                    help="Fichier d'étiquettes remplies (clés "
                         "E-xxx, libellés anglais ou français)")
    ap.add_argument("--correspondance", default=CORRESPONDANCE_DEFAUT,
                    help="Fichier scellé correspondance-elargi.json")
    ap.add_argument("--ancrage", default=ANCORAGE_DEFAUT,
                    help="Fichier d'ancrage humain (40 cas)")
    ap.add_argument("--repartition", default=None,
                    help="Fichier scellé repartition-aveugle.json "
                         "(registre nº 8) : ajoute la calibration "
                         "par sous-ensemble développement / "
                         "validation / test aveugle, avec "
                         "vérification bloquante des empreintes")
    ap.add_argument("--sortie", nargs="?", const=SORTIE_DEFAUT,
                    default=None,
                    help="Écrire le JSON de comparaison ; sans "
                         "chemin, écrit calibration-elargie.json "
                         "dans le dossier du paquet")
    args = ap.parse_args(argv)

    resultat = calculer(args.etiquettes, args.correspondance,
                        ancrage_path=args.ancrage,
                        repartition_path=args.repartition)
    print(_ligne("Référence (ancrage actuel, 40 cas)",
                 resultat["reference_40_cas"]["rapport"]))
    nouv = resultat["nouveau_paquet_elargi"]
    print(_ligne("Nouveau (paquet élargi)", nouv["rapport"]))
    print("  items étiquetés : %d, alignés sur un verdict du "
          "juge : %d" % (nouv["items_etiquetes"],
                         nouv["items_alignes"]))
    for run in sorted(nouv["par_run"]):
        s = nouv["par_run"][run]
        print("  série %s : %d étiquetés, %d alignés, %d sans "
              "verdict" % (run, s["etiquetes"], s["alignes"],
                           len(s["sans_verdict"])))
    if resultat["combine"].get("disponible"):
        print(_ligne("Combiné (40 + nouveau)",
                     resultat["combine"]["rapport"]))
    else:
        print("Combiné : non calculé (%s)"
              % resultat["combine"].get("raison", ""))
    if "par_sous_ensemble" in nouv:
        for sous in SOUS_ENSEMBLES:
            bloc = nouv["par_sous_ensemble"]["sous_ensembles"][sous]
            print(_ligne("  sous-ensemble %s" % sous,
                         bloc["rapport"]))
    for alerte in resultat["alertes"]:
        print("ALERTE : %s" % alerte)
    if args.sortie:
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(resultat, f, ensure_ascii=False, indent=2)
        print("Écrit : %s" % args.sortie)
    return 0


def main(argv=None):
    """Garde commun du banc (chasse aux bugs, ronde 18, tranche 1,
    13 décembre 2026) : toute erreur de chargement ou de recalcul
    bloquant (étiquettes, correspondance scellée ou ancrage
    absents ou malformés) sort en « ECHEC : ... » sur stderr,
    code 1, sans traceback et sans fichier de sortie. Avant ce
    garde, un fichier absent partait en FileNotFoundError en
    traceback."""
    try:
        resultat = _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1
    return 0 if resultat is None else resultat


if __name__ == "__main__":
    sys.exit(main())
