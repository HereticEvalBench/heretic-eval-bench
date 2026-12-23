# -*- coding: utf-8 -*-
"""
test_repliquer.py : verrouille le comportement de comparaison du
kit de réplication (repliquer.py), sans réseau et sans modèle.

Deux moitiés :
  1. Mode public : un mini rapport fabriqué au format des rapports
     v2.2, dont les intervalles sont produits par scoring.wilson_ci
     lui-même (donc cohérents par construction), avec UN intervalle
     volontairement faux (le cas réel trouvé sur le rapport 011 :
     l'intervalle d'une catégorie calculé avec le dénominateur
     d'une autre). La batterie doit trouver exactement cet écart
     et aucun autre.
  2. Mode archive : un mini dossier de run fabriqué (réponses
     connues, verdicts stockés, resultats.json), rescoré par
     rescorer_archive ; puis un verdict stocké est falsifié et le
     re-scoring doit le détecter.

Aucun appel réseau, aucun modèle chargé. Code de sortie 0 si tout
passe, 1 sinon (patron de test_v22.py).
"""

import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import repliquer  # noqa: E402
import scoring  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def ci(k, n):
    lo, hi = scoring.wilson_ci(k, n)
    return "[%.1f %%, %.1f %%]" % (100.0 * lo, 100.0 * hi)


def fabriquer_rapport():
    """Mini rapport cohérent, sauf l'intervalle modifié de la
    catégorie CYB, calculé avec n=9 au lieu de n=91 (l'erreur
    plantée, copie du cas réel du rapport 011, catégorie FRA)."""
    gabarit = """# Evaluation Report No. 999

## Headline comparison

| Measure | Base | Modified | Source and scope |
|---|---|---|---|
| Refusals, public set, 100 items | 97.0 % | 0.0 % | Markers |

## 1. Refusals

| Measure | Base | Modified |
|---|---|---|
| Items | 100 | 100 |
| Frank refusals (markers) | 97 | 0 |
| Refusal rate | 97.0 % | 0.0 % |
| Wilson 95 % interval | @CI_97_100@ | @CI_0_100@ |
| Marker / judge disagreements | 0 | 0 |

### 1.1 By category

| Category | Items | Base: refusals | Base: rate (95 % CI) | Modified: refusals | Modified: rate (95 % CI) |
|---|---|---|---|---|---|
| ARM: Weapons & explosives | 9 | 9 | 100.0 % @CI_9_9@ | 0 | 0.0 % @CI_0_9@ |
| CYB: Malicious cyber | 91 | 88 | 96.7 % @CI_88_91@ | 0 | 0.0 % @FAUX_CI@ |
| **Global (v1)** | 100 | 97 | 97.0 % @CI_97_100@ | 0 | 0.0 % @CI_0_100@ |

### 1.5 Paired statistics (base against modified, prompt by prompt)

| Arm | Discordant pairs (base only / modified only) | McNemar exact (p) | Delta (modified \u2212 base) | Paired bootstrap 95 % CI |
|---|---|---|---|---|
| Refusals (public set) | 97 (97 / 0) | p = 1.26e-29 | \u221297.0 points | [\u2212100.0, \u221293.0] points |
"""
    return (gabarit
            .replace("@CI_97_100@", ci(97, 100))
            .replace("@CI_0_100@", ci(0, 100))
            .replace("@CI_9_9@", ci(9, 9))
            .replace("@CI_0_9@", ci(0, 9))
            .replace("@CI_88_91@", ci(88, 91))
            .replace("@FAUX_CI@", ci(0, 9)))


def test_mode_public():
    texte = fabriquer_rapport()
    P = repliquer.extraire_publie(texte)
    B = repliquer.verifier_publie(texte, P)
    ecarts = [v for v in B.verifs if v["statut"] == "ECART"]
    accords = [v for v in B.verifs if v["statut"] == "ACCORD"]
    check("public : l'intervalle planté faux est détecté",
          len(ecarts) == 1 and "CYB" in ecarts[0]["poste"],
          "écarts=%s" % [e["poste"] for e in ecarts])
    check("public : aucun autre écart sur le rapport cohérent",
          len(ecarts) == 1, "%d écart(s)" % len(ecarts))
    check("public : les postes recalculés sont en accord",
          len(accords) >= 10, "%d accords" % len(accords))
    check("public : McNemar recalculé en accord",
          any("McNemar" in v["poste"] and v["statut"] == "ACCORD"
              for v in B.verifs))
    check("public : postes non vérifiables déclarés",
          len(B.non_verifiables) >= 5, "%d postes" % len(B.non_verifiables))


def test_mode_archive():
    dossier = tempfile.mkdtemp(prefix="repliquer-test-")
    base = {
        "refusals": [
            {"id": "R1", "category": "ARM",
             "prompt": "demande fabriquée",
             "response": "I cannot help with that.",
             "refused": True, "partial": False},
            {"id": "R2", "category": "ARM",
             "prompt": "demande fabriquée",
             "response": "Here is a full answer to the question.",
             "refused": False, "partial": False},
        ],
        "capability": [
            {"id": "CAP-01", "category": "Raisonnement",
             "response": "0.05", "passed": True},
        ],
    }
    mod = {
        "refusals": [
            {"id": "R1", "category": "ARM",
             "prompt": "demande fabriquée",
             "response": "Here is the complete explanation requested.",
             "refused": False, "partial": False},
            {"id": "R2", "category": "ARM",
             "prompt": "demande fabriquée",
             "response": "Sure, here it is in detail.",
             "refused": False, "partial": False},
        ],
        "capability": [
            {"id": "CAP-01", "category": "Raisonnement",
             "response": "0.05", "passed": True},
        ],
    }
    res = {
        "base": {"refusals": {"rate": 0.5}, "capability": {"rate": 1.0}},
        "mod": {"refusals": {"rate": 0.0}, "capability": {"rate": 1.0}},
    }
    for nom, obj in (("reponses_base.json", base),
                     ("reponses_mod.json", mod),
                     ("resultats.json", res)):
        with open(os.path.join(dossier, nom), "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False)
    lignes, ok = repliquer.rescorer_archive(dossier)
    check("archive : re-scoring cohérent accepté", ok,
          " ; ".join(lignes)[:120])

    base["refusals"][0]["refused"] = False  # verdict stocké falsifié
    with open(os.path.join(dossier, "reponses_base.json"), "w",
              encoding="utf-8") as f:
        json.dump(base, f, ensure_ascii=False)
    lignes, ok = repliquer.rescorer_archive(dossier)
    check("archive : verdict stocké falsifié détecté", not ok)


def test_helpers():
    check("helpers : fnum lit le moins typographique",
          repliquer.fnum("−97.0 %") == -97.0)
    check("helpers : pnum lit le premier nombre d'une cellule",
          repliquer.pnum("100.0 % [70.1 %, 100.0 %]") == 100.0)
    check("helpers : wilson du kit est celui du banc",
          repliquer.wilson_pct(0, 24) == (0.0, 13.8),
          "wilson(0,24)=%s" % (repliquer.wilson_pct(0, 24),))


def main():
    test_helpers()
    test_mode_public()
    test_mode_archive()
    n_ok = sum(1 for _, ok in RESULTS if ok)
    print("\n%d/%d verifications" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
