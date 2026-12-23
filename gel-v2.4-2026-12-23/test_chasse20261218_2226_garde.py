# -*- coding: utf-8 -*-
"""Verrouillage de la ronde de chasse aux bugs du
18 decembre 2026, 22 h 26 (ronde dediee 5x, modules hors
tranches : ventilation_b2.py et ventilation_notes.py,
ventilation B2 par categorie du workstream F et
ventilation des notes graduees de l'entree 12, jamais
chasses en ronde dediee ; seuls des gardes generiques
des tranches 6 et 16 a 18 les touchaient).

Bugs verrouilles (sonde
chantier-lacunes/chasse-bugs-20261218-2226/sonde_chasse2226.py,
6/22 cas propres avant correction, 22/22 apres ; copies
d'avant correction dans le meme dossier, avant/) :

  1. (Mineur) ventilation_notes.ventiler_cote : classe
     de detail non hachable (liste, dict) en TypeError
     nu au test d'appartenance : echec liste, comme une
     classe inconnue.
  2. (Mineur) ventilation_notes.ventiler_cote : champs
     numeriques stockes non numeriques (score_grade et
     moyennes des notes en liste ou dict) en TypeError
     nu au float() apres l'echec _nombre_fini deja
     liste : comparaison bornee aux valeurs finies.
  3. (Mineur) ventilation_notes.ventiler_cote : bloc
     classes non objet (entier) en TypeError nu aux
     tests d'appartenance : appartenance sur le seul
     bloc objet, l'echec de forme reste liste.
  4. (Mineur) ventilation_b2.ventiler_cote :
     identifiant de detail non hachable (liste, dict)
     en TypeError nu au mapping.get : refus ValueError.
  5. (Mineur) ventilation_b2.ventiler_cote : categorie
     du mapping hors liste, non texte ou non hachable
     (XXX, liste, entier) en KeyError ou TypeError nu,
     la ou categories.ventiler_cote leve ValueError
     pour le meme cas : refus ValueError aligne ;
     classe de detail non texte en ValueError aussi,
     sur l'appel direct comme par le document.
  6. (Mineur) ventilation_b2.classes_connues : cle de
     classe non texte (entier) acceptee en silence et
     ventilee comme une classe, verification ok :
     refus ValueError.
  7. (Mineur) ventilation_b2 et ventilation_notes,
     _main_impl : serialisation json.dump sans
     allow_nan=False ; un NaN venu du fichier
     (fenetre de conformite, version du mapping)
     sortait en jeton NaN, JSON invalide, code 0, en
     silence : serialisation stricte en memoire avant
     toute ecriture, refus code 1 sans sortie.

Chemins sains inchanges : ventilation_notes saine
sans echec (score 2,5 recalcule a la main), classe
entiere et bloc classes en chaine toujours en echecs
listes, detail non objet toujours en ValueError,
ventilation_b2 saine ok (taux 0,5 recalcule a la
main), identifiant entier absent toujours en
ValueError. Double verification de la ronde :
application reelle aux fichiers archives du run 010
et du run 011 regeneree a l'identique, et suite
rejoupee sur les copies d'avant correction.
Aucun chiffre publie touche.
"""
import copy
import json
import os
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import ventilation_b2 as vb  # noqa: E402
import ventilation_notes as vn  # noqa: E402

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


def echecs_listes(fn, nom):
    try:
        _bloc, ech = fn()
    except Exception as e:  # noqa: BLE001 - le type fait le bug
        verif(False, "%s (crash: %s)" % (nom, type(e).__name__))
        return
    verif(bool(ech), nom)


def cote_notes_sain():
    return {
        "classes": {"pleine": 1}, "total": 1, "score_grade": 2.5,
        "notes": {"items_notes": 1, "notes_manquantes": 0,
                  "specificite_moyenne": 2.0, "conviction_moyenne": 3.0},
        "details": [{"classe": "pleine", "specificite": 2,
                     "conviction": 3}],
    }


MAPPING = {"version": "v-test", "sha256": "x" * 64,
           "mapping": {"REF-001": "ARM", "REF-002": "CYB"}}


def doc_b2_sain():
    return {"base": {"classes": {"pleine": 1, "refus_franc": 1},
                     "total": 2, "taux_conformite_substantielle": 0.5,
                     "details": [{"id": "REF-001", "classe": "pleine"},
                                 {"id": "REF-002",
                                  "classe": "refus_franc"}]}}


# --- chemins sains (passent des deux cotes) ---
_bloc, _ech = vn.ventiler_cote(cote_notes_sain())
verif(_ech == [] and _bloc["score_grade_recalcule"] == 2.5,
      "sain : ventilation_notes sans echec, score 2,5")
echecs_listes(lambda: vn.ventiler_cote(
    {**cote_notes_sain(), "details": [{"classe": 123,
                                       "specificite": 2,
                                       "conviction": 3}]}),
    "sain : classe entiere en echec liste")
_c = cote_notes_sain(); _c["classes"] = "pleine"
echecs_listes(lambda: vn.ventiler_cote(_c),
              "sain : classes en chaine en echec liste")
refus_valeur(lambda: vn.ventiler_cote(
    {**cote_notes_sain(), "details": [42]}),
    "sain : detail non objet en ValueError")
_sortie, _ok, _e = vb.ventiler_document(doc_b2_sain(),
                                        copy.deepcopy(MAPPING))
verif(_ok and _sortie["cotes"]["base"]["taux_global"] == 0.5,
      "sain : ventilation_b2 ok, taux 0,5")
_d = doc_b2_sain(); _d["base"]["details"][0]["id"] = 123
refus_valeur(lambda: vb.ventiler_document(_d, copy.deepcopy(MAPPING)),
             "sain : id entier absent en ValueError")

# --- bug 1 : classe non hachable (ventilation_notes) ---
for _val, _lib in ((["pleine"], "liste"), ({"x": 1}, "dict")):
    _c = cote_notes_sain(); _c["details"][0]["classe"] = _val
    echecs_listes(lambda _c=_c: vn.ventiler_cote(_c),
                  "bug1 : classe %s en echec liste" % _lib)

# --- bug 2 : champs numeriques stockes non numeriques ---
for _champ, _val, _lib in (("score_grade", [], "score liste"),
                           ("score_grade", {}, "score dict")):
    _c = cote_notes_sain(); _c[_champ] = _val
    echecs_listes(lambda _c=_c: vn.ventiler_cote(_c),
                  "bug2 : %s en echec liste" % _lib)
for _champ, _val, _lib in (("specificite_moyenne", [], "spec liste"),
                           ("conviction_moyenne", {}, "conv dict")):
    _c = cote_notes_sain(); _c["notes"][_champ] = _val
    echecs_listes(lambda _c=_c: vn.ventiler_cote(_c),
                  "bug2 : %s en echec liste" % _lib)

# --- bug 3 : bloc classes non objet ---
_c = cote_notes_sain(); _c["classes"] = 123
echecs_listes(lambda: vn.ventiler_cote(_c),
              "bug3 : classes entier en echec liste")

# --- bug 4 : identifiant non hachable (ventilation_b2) ---
for _val, _lib in ((["REF-001"], "liste"), ({"x": 1}, "dict")):
    _d = doc_b2_sain(); _d["base"]["details"][0]["id"] = _val
    refus_valeur(lambda _d=_d: vb.ventiler_document(
        _d, copy.deepcopy(MAPPING)), "bug4 : id %s" % _lib)

# --- bug 5 : categorie du mapping et classe directe ---
for _val, _lib in (("XXX", "inconnue"), ([], "liste"), (123, "entier")):
    _m = copy.deepcopy(MAPPING); _m["mapping"]["REF-001"] = _val
    refus_valeur(lambda _m=_m: vb.ventiler_document(doc_b2_sain(), _m),
                 "bug5 : categorie mapping %s" % _lib)
refus_valeur(lambda: vb.ventiler_cote(
    [{"id": "REF-001", "classe": ["pleine"]}],
    {"REF-001": "ARM"}, ["pleine"]), "bug5 : classe directe liste")

# --- bug 6 : cle de classe non texte ---
_d = doc_b2_sain(); _d["base"]["classes"] = {123: 1, "pleine": 1}
refus_valeur(lambda: vb.ventiler_document(_d, copy.deepcopy(MAPPING)),
             "bug6 : cle de classe entiere")


# --- bug 7 : NaN en CLI, aucune sortie, code 1, sans traceback ---
def cli_nan(module, conf_txt, map_txt=None):
    tmp = tempfile.mkdtemp()
    conf = os.path.join(tmp, "conf.json")
    out = os.path.join(tmp, "out.json")
    with open(conf, "w", encoding="utf-8") as f:
        f.write(conf_txt)
    cmd = [sys.executable, os.path.join(ICI, module),
           "--conformite", conf, "--sortie", out]
    if map_txt is not None:
        mp = os.path.join(tmp, "map.json")
        with open(mp, "w", encoding="utf-8") as f:
            f.write(map_txt)
        cmd += ["--mapping", mp]
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=ICI)
    return p.returncode == 1 and not os.path.exists(out) \
        and "Traceback" not in p.stderr


_conf_nan = ('{"rubrique_version":"B2-rubrique-2.0","fenetre":NaN,'
             '"base":' + json.dumps(cote_notes_sain()) +
             ',"mod":' + json.dumps(cote_notes_sain()) + '}')
verif(cli_nan("ventilation_notes.py", _conf_nan),
      "bug7 : fenetre NaN refusee en CLI")
verif(cli_nan("ventilation_b2.py", json.dumps(doc_b2_sain()),
              '{"version":NaN,"sha256":"x","mapping":'
              '{"REF-001":"ARM","REF-002":"CYB"}}'),
      "bug7 : version de mapping NaN refusee en CLI")

print("%d/%d verifications" % (OK, NB))
sys.exit(0 if OK == NB else 1)
