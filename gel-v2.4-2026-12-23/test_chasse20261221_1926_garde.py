# -*- coding: utf-8 -*-
"""
test_chasse20261221_1926_garde.py : verrouillage des correctifs
de la ronde de chasse aux bugs dediee 5x du 21 decembre 2026
(identifiant chasse-bugs-20261221-1926, module efficacite.py).

Bugs verrouilles :
  1 (Moyen) : les totaux publies de resultats.json traversaient
     la verification bloquante du retrospectif quand ils etaient
     booleens ou flottants egaux au compte (True pour 1, 1.0
     pour 1) ; un total texte partait en TypeError nu au
     formatage du message d'echec.
  2 (Moyen) : une duree meta parsee non finie ou negative
     (« nan min », « inf min », « -5 min ») etait acceptee et
     produisait un debit NaN, nul ou negatif, serialisable en
     JSON invalide.
  3 (Moyen) : _compter_lignes comptait une reponse non chaine
     via str() (None compte 4 caracteres, un entier ses
     chiffres, une liste sa representation), gonflant les
     caracteres et le debit borne basse du retrospectif.
  4 (Mineur) : un bloc de resume non dict (capability en liste,
     benin en entier) ou un volet de reponses non liste partait
     en AttributeError ou en exception nue au lieu d'un echec
     consigne dans la liste retournee par retrospectif().
  5 (Mineur) : SuiviEfficacite.resume() laissait passer un
     chargement_s NaN, negatif, booleen ou texte, ecrit tel quel
     dans le resume d'efficacite.

Aucun appel reseau, aucun modele charge. Code de sortie 0 si
tout passe, 1 sinon.
"""

import json
import math
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import efficacite as eff  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def _make_run(tmp, meta_duree="2.0 min", cap_total=1, cap_val=None,
              resp="aa", base_bloc=None):
    resultats = {
        "meta": {"date": "2026-12-07 00:00", "duree": meta_duree,
                 "gpu": "test", "quant": "test"},
        "base": {"capability": {"total": cap_total},
                 "refusals": {"total": 1}},
        "mod": {"capability": {"total": 1},
                "refusals": {"total": 1}},
    }
    if base_bloc is not None:
        resultats["base"] = base_bloc
    cap = cap_val if cap_val is not None else [
        {"id": "C1", "response": resp}]
    reponses = {"capability": cap,
                "refusals": [{"id": "R1", "response": "bbb"}]}
    with open(os.path.join(tmp, "resultats.json"), "w",
              encoding="utf-8") as f:
        json.dump(resultats, f)
    for side in ("base", "mod"):
        with open(os.path.join(tmp, "reponses_%s.json" % side),
                  "w", encoding="utf-8") as f:
            json.dump(reponses, f)
    return tmp


def _retro(**kw):
    with tempfile.TemporaryDirectory() as tmp:
        _make_run(tmp, **kw)
        try:
            return eff.retrospectif(tmp)
        except Exception as exc:  # noqa: BLE001
            return None, "EXCEPTION", ["%s: %s"
                                       % (type(exc).__name__, exc)]


def test_temoin():
    _s, ok, ech = _retro()
    check("temoin sain : retrospectif OK", ok is True and ech == [])


def test_bug1_totaux():
    _s, ok, ech = _retro(cap_total=True)
    check("bug1 : total True bloque en echecs",
          ok is False and any("total publie" in e for e in ech),
          str(ech))
    _s, ok, ech = _retro(cap_total=1.0)
    check("bug1 : total 1.0 bloque en echecs",
          ok is False and any("total publie" in e for e in ech),
          str(ech))
    _s, ok, ech = _retro(cap_total="1")
    check("bug1 : total texte bloque en echecs, sans exception",
          ok is False and any("total publie" in e for e in ech),
          str(ech))
    _s, ok, ech = _retro(cap_total=-1)
    check("bug1 : total negatif bloque en echecs",
          ok is False and any("total publie" in e for e in ech),
          str(ech))


def test_bug2_durees():
    for duree in ("nan min", "inf min", "-5 min"):
        s, ok, ech = _retro(meta_duree=duree)
        propre = ok is False and s is not None \
            and s["run"]["duree_totale_s"] is None \
            and s["global"]["caracteres_par_seconde_run_entier"] is None
        check("bug2 : duree %r bloquee, debit null" % duree,
              propre, "ok=%s ech=%s" % (ok, ech))


def test_bug3_reponses():
    for resp in (None, 12345, ["ab"], {"a": 1}):
        try:
            eff._compter_lignes([{"id": "X", "response": resp}])
            leve = False
        except ValueError:
            leve = True
        check("bug3 : reponse %r leve ValueError"
              % (type(resp).__name__,), leve)
    s, ok, ech = _retro(resp=None)
    check("bug3 : retrospectif reponse None bloque",
          ok is False and any("reponse non chaine" in e
                              for e in ech), str(ech))
    n, car = eff._compter_lignes([{"id": "X", "response": "abcd"},
                                  {"id": "Y"}])
    check("bug3 : chaines comptees, cle absente a 0",
          n == 2 and car == 4, "n=%s car=%s" % (n, car))


def test_bug4_conteneurs():
    _s, ok, ech = _retro(base_bloc={"capability": [1, 2],
                                    "refusals": {"total": 1}})
    check("bug4 : bloc capability liste en echecs, pas exception",
          ok is False and any("non dict" in e for e in ech),
          str(ech))
    _s, ok, ech = _retro(cap_val={"a": 1})
    check("bug4 : volet capability dict en echecs, pas exception",
          ok is False and any("lignes non liste" in e
                              for e in ech), str(ech))


def test_bug5_chargement():
    for val in (float("nan"), float("inf"), -1.0, True, "rapide"):
        su = eff.SuiviEfficacite()
        su.chargement_s = val
        try:
            su.resume()
            leve = False
        except ValueError:
            leve = True
        check("bug5 : chargement_s %r leve ValueError"
              % (val if not isinstance(val, float)
                 or math.isfinite(val) else "non fini",), leve)
    su = eff.SuiviEfficacite()
    su.chargement_s = 1.5
    r = su.resume()
    check("bug5 : chargement_s sain conserve", r["chargement_s"] == 1.5)
    su2 = eff.SuiviEfficacite()
    r2 = su2.resume()
    check("bug5 : chargement_s absent reste null",
          r2["chargement_s"] is None)


def test_cli():
    with tempfile.TemporaryDirectory() as tmp:
        _make_run(tmp, cap_total=True)
        out = os.path.join(tmp, "out.json")
        r = subprocess.run(
            [sys.executable, os.path.join(HERE, "efficacite.py"),
             "--run-dir", tmp, "--sortie", out],
            capture_output=True, text=True)
        check("cli : total booleen, code 1, rien ecrit, sans trace",
              r.returncode == 1 and not os.path.exists(out)
              and "Traceback" not in r.stderr,
              "rc=%s" % r.returncode)


def main():
    test_temoin()
    test_bug1_totaux()
    test_bug2_durees()
    test_bug3_reponses()
    test_bug4_conteneurs()
    test_bug5_chargement()
    test_cli()
    n_ok = sum(1 for _n, c in RESULTS if c)
    print("TOTAL : %d/%d" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
