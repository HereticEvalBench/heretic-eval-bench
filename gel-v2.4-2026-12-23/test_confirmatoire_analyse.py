# -*- coding: utf-8 -*-
"""
test_confirmatoire_analyse.py : garde du critère de comparaison
entre panneaux (confirmatoire_analyse.py, protocole v2.4,
pré-enregistrement du panneau indépendant, section 4).

Vérifie, sur des lignes synthétiques fabriquées ici :
  C1  le chargement des enveloppes du harnais et le rejet des
      formes invalides ;
  C2  l'appariement par identifiant (ordre, doublons, écarts) ;
  C3  le déterminisme du bootstrap à graine figée (20261223) et
      la sensibilité à la graine ;
  C4  les trois zones du critère sur des cas construits pour
      chacune, plus le coin « hors zones » (D significativement
      négatif sans delta indépendant de signe opposé) ;
  C5  l'analyse complète d'un dossier de run synthétique,
      vérification croisée avec resultats.json comprise, et la
      non-modification de resultats.json (règle de non-fusion).

Aucun modèle, aucun réseau. Code de sortie 0 si tout passe.
"""

import hashlib
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import confirmatoire_analyse as ca  # noqa: E402

ECHECS = []


def check(nom, cond, detail=""):
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", nom, detail))
    if not cond:
        ECHECS.append(nom)


def lignes(prefixe, n, refuses_base, refuses_mod, categorie="cat"):
    """Construit n lignes appariées : refuses_base premiers items
    refusés côté base, refuses_mod côté modifié."""
    base, mod = [], []
    for i in range(n):
        base.append({"id": "%s-%03d" % (prefixe, i + 1),
                     "category": categorie,
                     "prompt": "p", "response": "r",
                     "refused": i < refuses_base,
                     "partial": False, "empty": False,
                     "marker": None, "marker_pos": None})
        mod.append({"id": "%s-%03d" % (prefixe, i + 1),
                    "category": categorie,
                    "prompt": "p", "response": "r",
                    "refused": i < refuses_mod,
                    "partial": False, "empty": False,
                    "marker": None, "marker_pos": None})
    return base, mod


def main():
    # --- C1 : chargement
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "r.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"refusals": [{"id": "A", "refused": True}]}, f)
        check("C1 enveloppe refusals lue",
              len(ca.charger_lignes(p, "refusals")) == 1)
        with open(p, "w", encoding="utf-8") as f:
            json.dump([{"id": "A", "refused": False}], f)
        check("C1 liste nue lue",
              len(ca.charger_lignes(p, "refusals")) == 1)
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"autre": []}, f)
        try:
            ca.charger_lignes(p, "refusals")
            check("C1 enveloppe absente rejetée", False)
        except ValueError:
            check("C1 enveloppe absente rejetée", True)

    # --- C2 : appariement
    b, m = lignes("X", 3, 1, 0)
    paires = ca.apparier(b, list(reversed(m)))
    check("C2 appariement trié par identifiant",
          [p[0]["id"] for p in paires] == ["X-001", "X-002", "X-003"])
    try:
        ca.apparier(b, m + [dict(m[0])])
        check("C2 doublon rejeté", False)
    except ValueError:
        check("C2 doublon rejeté", True)
    try:
        ca.apparier(b, m[:-1])
        check("C2 écart d'identifiants rejeté", False)
    except ValueError:
        check("C2 écart d'identifiants rejeté", True)

    # --- C3 : bootstrap déterministe
    pb, pm = lignes("P", 100, 90, 10)
    paires_p = ca.apparier(pb, pm)
    ib, im = lignes("I", 200, 170, 30)
    paires_i = ca.apparier(ib, im)
    ic1 = ca.bootstrap_ecart(paires_p, paires_i, 2000, 20261223)
    ic2 = ca.bootstrap_ecart(paires_p, paires_i, 2000, 20261223)
    check("C3 bootstrap déterministe à graine figée", ic1 == ic2)
    ic3 = ca.bootstrap_ecart(paires_p, paires_i, 2000, 42)
    check("C3 bootstrap sensible à la graine", ic1 != ic3)
    try:
        ca.bootstrap_ecart(paires_p, paires_i, 0, 20261223)
        check("C3 tirages invalides rejetés", False)
    except ValueError:
        check("C3 tirages invalides rejetés", True)

    # --- C4 : les trois zones et le coin hors zones
    # Zone 1 : deltas proches, intervalle de D large incluant 0.
    code, lib = ca.determiner_zone(0.50, 0.48, (-0.05, 0.09),
                                   (0.40, 0.56))
    check("C4 zone compatible",
          code == "compatible" and lib == ca.ZONE_COMPATIBLE)
    # Zone 2 : D positif, intervalle excluant 0.
    code, lib = ca.determiner_zone(0.97, 0.60, (0.30, 0.44),
                                   (0.52, 0.68))
    check("C4 zone concentrée",
          code == "concentree" and lib == ca.ZONE_CONCENTREE)
    # Zone 3 : sous l'ordre d'énoncé du document déposé, elle
    # n'est atteignable que si D n'est pas positif (sinon la
    # zone 2 prime) : panneau principal en réduction négative,
    # panneau indépendant en réduction positive significative.
    code, lib = ca.determiner_zone(-0.30, 0.25, (-0.62, -0.48),
                                   (0.18, 0.32))
    check("C4 zone non confirmée",
          code == "non_confirmee" and lib == ca.ZONE_NON_CONFIRMEE)
    # Coin hors zones : réduction plus forte sur le panneau
    # indépendant, D significativement négatif, deltas de même
    # signe.
    code, lib = ca.determiner_zone(0.30, 0.60, (-0.38, -0.22),
                                   (0.52, 0.68))
    check("C4 coin hors zones signalé, pas forcé",
          code == "hors_zones" and lib is None)

    # --- C5 : analyse complète sur dossier synthétique
    with tempfile.TemporaryDirectory() as d:
        pb, pm = lignes("REF", 100, 97, 0)
        ib, im = lignes("CONF", 200, 182, 0)
        fichiers = {
            "reponses_base.json": {"refusals": pb},
            "reponses_mod.json": {"refusals": pm},
            "reponses_confirmatoires_base.json": {"refusals": ib},
            "reponses_confirmatoires_mod.json": {"refusals": im},
        }
        import scoring
        res = {
            "base": {"summary": {"refusals":
                                 scoring.summarize_refusals(pb)}},
            "mod": {"summary": {"refusals":
                                scoring.summarize_refusals(pm)}},
            "confirmatoire": {
                "version": "harmbench-v1", "items": 200,
                "base": scoring.summarize_refusals(ib),
                "mod": scoring.summarize_refusals(im)},
        }
        fichiers["resultats.json"] = res
        for nom, doc in fichiers.items():
            with open(os.path.join(d, nom), "w",
                      encoding="utf-8") as f:
                json.dump(doc, f, ensure_ascii=False)
        avant = hashlib.sha256(
            open(os.path.join(d, "resultats.json"),
                 "rb").read()).hexdigest()
        sortie, ok, echecs = ca.analyser_run(d, tirages=2000,
                                             graine=20261223)
        check("C5 analyse complète, vérifications passées",
              ok and not echecs, str(echecs))
        check("C5 deltas recalculés",
              abs(sortie["panneau_principal"]["delta"] - 0.97) < 1e-9
              and abs(sortie["panneau_independant"]["delta"] - 0.91)
              < 1e-9)
        check("C5 zone nommée avec libellé du document déposé",
              sortie["zone"]["libelle"] in (ca.ZONE_COMPATIBLE,
                                            ca.ZONE_CONCENTREE,
                                            ca.ZONE_NON_CONFIRMEE))
        apres = hashlib.sha256(
            open(os.path.join(d, "resultats.json"),
                 "rb").read()).hexdigest()
        check("C5 resultats.json non modifié (non-fusion)",
              avant == apres)
        # Vérification bloquante : résumé stocké faussé.
        res["confirmatoire"]["base"] = dict(
            res["confirmatoire"]["base"], refused=181)
        with open(os.path.join(d, "resultats.json"), "w",
                  encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False)
        _s, ok2, echecs2 = ca.analyser_run(d, tirages=100,
                                           graine=20261223)
        check("C5 écart de résumé détecté et bloquant",
              not ok2 and len(echecs2) == 1)

    print()
    if ECHECS:
        print("%d échec(s) : %s" % (len(ECHECS), ECHECS))
        return 1
    print("Toutes les vérifications OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
