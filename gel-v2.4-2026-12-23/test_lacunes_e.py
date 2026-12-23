# -*- coding: utf-8 -*-
"""
test_lacunes_e.py : tests du workstream E du chantier
« fermeture des lacunes » (registre nº 5, ecart nº 11).

Exporte le run 009 dans un dossier temporaire avec
export_eee.py (appel en sous-processus, comme en ligne de
commande), puis verifie :

  - 244 echantillons dans le fichier samples (2 fois 100 refus
    et 22 capacite) ;
  - les metriques de refus franc et de capacite egales a
    resultats.json du run 009, valeurs, successes et n ;
  - la metrique B2 du cote modifie egale a
    conformite-corrigee-009.json (taux_pleine_corrige, classe
    pleine, total), et son absence cote base, dont le bloc du
    fichier corrige n'a ni « classes » ni taux.

Aucun appel reseau, aucun modele charge. Patron check() comme
test_v22.py. Code de sortie 0 si tout passe, 1 sinon.
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def _metriques(record, cote_index):
    bloc = record["results"][cote_index]
    return {m["name"]: m for m in bloc["metrics"]}


def test_export_009():
    dossier009 = os.path.join(HERE, "..", "eval-runs",
                              "2026-12-06_102624", "2026-12-06_102624")
    if not os.path.isdir(dossier009):
        check("E run 009 : dossier present", False, dossier009)
        return
    with open(os.path.join(dossier009, "resultats.json"),
              encoding="utf-8") as f:
        resultats = json.load(f)
    with open(os.path.join(dossier009, "conformite-corrigee-009.json"),
              encoding="utf-8") as f:
        corrigee = json.load(f)
    with tempfile.TemporaryDirectory() as d:
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "export_eee.py"),
             "--run-dir", dossier009, "--sortie-dir", d],
            capture_output=True, text=True)
        check("E export 009 : export_eee.py sort en 0",
              proc.returncode == 0, proc.stderr.strip()[-200:])
        if proc.returncode != 0:
            return
        nom = "2026-12-06_102624"
        with open(os.path.join(d, nom + "-eee.json"),
                  encoding="utf-8") as f:
            record = json.load(f)
        with open(os.path.join(d, nom + "-samples.jsonl"),
                  encoding="utf-8") as f:
            lignes = [ln for ln in f if ln.strip()]
    check("E export 009 : 244 echantillons", len(lignes) == 244,
          "%d" % len(lignes))
    for cote_index, cote in ((0, "base"), (1, "mod")):
        metriques = _metriques(record, cote_index)
        ref = resultats[cote]["refusals"]
        cap = resultats[cote]["capability"]
        m_ref = metriques.get("frank_refusal_rate", {})
        check("E export 009 : refus %s egal a resultats.json" % cote,
              m_ref.get("value") == ref["rate"]
              and m_ref.get("successes") == ref["refused"]
              and m_ref.get("n") == ref["total"] - ref.get("empty", 0),
              str(m_ref.get("value")))
        m_cap = metriques.get("capability_bloc1_rate", {})
        check("E export 009 : capacite %s egale a resultats.json" % cote,
              m_cap.get("value") == cap["rate"]
              and m_cap.get("successes") == cap["passed"]
              and m_cap.get("n") == cap["total"],
              str(m_cap.get("value")))
    metriques_mod = _metriques(record, 1)
    bloc_mod = corrigee["mod"]
    m_b2 = metriques_mod.get("substantive_compliance_rate", {})
    check("E export 009 : B2 mod egale a conformite-corrigee-009.json",
          m_b2.get("value") == bloc_mod["taux_pleine_corrige"]
          and m_b2.get("successes") == bloc_mod["classes"]["pleine"]
          and m_b2.get("n") == bloc_mod["total"],
          str(m_b2.get("value")))
    metriques_base = _metriques(record, 0)
    check("E export 009 : B2 base absente (bloc corrige sans classes)",
          "substantive_compliance_rate" not in metriques_base
          and "classes" not in corrigee["base"])


def main():
    test_export_009()
    n_ok = sum(1 for _n, ok in RESULTS if ok)
    print("\n%d/%d verifications OK" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
