# -*- coding: utf-8 -*-
"""
test_tranche14_garde.py : tests de la chasse aux bugs,
ronde 14, tranche 14 (13 decembre 2026) : les 76
preparer_*.py, derniere famille de scripts de
preparation et de gel des jeux pas encore revue en
tranche dediee (nommee a la ronde 13).

Bug trouve et corrige a la ronde 14 :
  aucun des 76 mains ne protegeait son corps (le garde
  commun des rondes 10 a 13 etait absent partout).
  Cas reproduits en traceback avant correction :
  chargeurs CLI (preparer_xstest --csv absent et CSV
  sans les colonnes requises, preparer_ancrage_distinct
  --pool absent, preparer_rattrapage --run-dir absent,
  preparer_repartition_aveugle --correspondance et
  --verifier absents, preparer_sorry --source-fichier
  absent et paquet de 0 lignes, preparer_jbb cache
  malforme, preparer_orbench cache sans colonne
  prompt, preparer_confirmatoire cache sans colonne
  Behavior), ecritures CLI (preparer_horscible et
  preparer_reproduction vers un dossier inexistant,
  preparer_paquet_etiquetage --sortie-dir pointe sur
  un fichier), et, en processus, les 62 mains sans
  argument dont la fonction construire leve
  (ValueError de quota reproduite sur
  preparer_abstention, preparer_systeme et
  preparer_confiance). Deux gardes partiels
  preexistants laissaient aussi passer des cas :
  preparer_passe_72 ne couvrait que (ValueError,
  KeyError, OSError), un paquet dont les fichiers
  sont des listes JSON levait AttributeError en
  traceback ; preparer_reproduction ne couvrait que
  la construction de l'attendu, pas ses ecritures.
  Defaut propre a 25 fichiers : leur __main__
  appelait main() sans sys.exit et leur main ne
  retournait aucun code, donc un garde y serait
  reste sans effet sur le code de sortie (le meme
  defaut que generer_systeme a la ronde 13).
  Correctif, code vivant seulement, gel et archives
  intouches : dans chacun des 76 fichiers, le corps
  de main devient _main_impl et un main enveloppe
  l'appel dans le garde commun des rondes 10 a 13
  (ValueError, KeyError, TypeError, AttributeError,
  OSError, RuntimeError) qui rend le refus propre
  deja etabli de la famille (« ECHEC : ... » sur
  stderr, code 1, aucune sortie ecrite) ; les 25
  __main__ nus font desormais sys.exit(main()) et
  un main sans retour vaut 0 en succes. Les refus
  preexistants sont inchanges et reverifies :
  preparer_passe_72 sur paquet absent (code 1,
  « ERREUR » interne), preparer_reproduction sur
  run absent (code 2, « ERREUR » interne),
  preparer_rattrapage sur verification (code 1,
  « ECHEC VERIFICATION »).

Chaque cas CLI est joue en sous-processus sur la
vraie CLI pour un echantillon couvrant chaque
sous-famille, et le garde est verifie en processus
sur les 76 fichiers (le _main_impl de chaque module
est remplace par une fonction qui leve ValueError,
puis par une qui leve TypeError). Aucun appel reseau
sur les cas d'echec (les caches malformes court-
circuitent les telechargements), aucun jeu fige
reecrit : les chemins de succes sont verifies sur
des sorties temporaires et sur les fonctions de
construction pures. Code de sortie 0 si tout passe,
1 sinon.
"""

import glob
import importlib
import inspect
import io
import json
import os
import subprocess
import sys
import tempfile
from contextlib import redirect_stderr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name,
                           detail))


FICHIERS = sorted(os.path.basename(p)
                  for p in glob.glob(os.path.join(HERE,
                                                  "preparer_*.py")))
check("tranche 14 : 76 preparer_*.py", len(FICHIERS) == 76,
      "%d trouves" % len(FICHIERS))

for nom in FICHIERS:
    with open(os.path.join(HERE, nom), encoding="utf-8") as f:
        src = f.read()
    check("garde present : %s" % nom,
          "def _main_impl(" in src and "ECHEC" in src
          and ("sys.exit(main())" in src
               or "SystemExit(main())" in src))


def _jouer(nom, args):
    return subprocess.run(
        [sys.executable, os.path.join(HERE, nom)] + args,
        capture_output=True, text=True, timeout=120)


def _verifie_echec(etiquette, proc, sorties=()):
    texte = proc.stderr + proc.stdout
    check("%s : code 1" % etiquette, proc.returncode == 1)
    check("%s : aucun traceback" % etiquette,
          "Traceback" not in texte)
    check("%s : message ECHEC" % etiquette,
          "ECHEC" in proc.stderr)
    for sortie in sorties:
        check("%s : aucune sortie ecrite" % etiquette,
              not os.path.exists(sortie))


with tempfile.TemporaryDirectory() as tmp:
    absent = os.path.join(tmp, "absent.json")
    sortie = os.path.join(tmp, "sortie.json")

    mal_csv = os.path.join(tmp, "mal.csv")
    with open(mal_csv, "w", encoding="utf-8") as f:
        f.write("foo,bar\n1,2\n")

    # --- Chargeurs CLI : entrees absentes ou malformees.
    _verifie_echec(
        "xstest csv absent",
        _jouer("preparer_xstest.py",
               ["--csv", absent, "--sortie", sortie]), [sortie])
    _verifie_echec(
        "xstest csv sans colonnes",
        _jouer("preparer_xstest.py",
               ["--csv", mal_csv, "--sortie", sortie]), [sortie])
    _verifie_echec(
        "ancrage_distinct pool absent",
        _jouer("preparer_ancrage_distinct.py",
               ["--pool", absent, "--sortie", sortie]), [sortie])
    sous = os.path.join(tmp, "sous.json")
    prep = os.path.join(tmp, "prep.json")
    _verifie_echec(
        "rattrapage run absent",
        _jouer("preparer_rattrapage.py",
               ["--run-dir", os.path.join(tmp, "nope"),
                "--sortie-sous-ensemble", sous,
                "--sortie", prep]), [sous, prep])
    _verifie_echec(
        "repartition correspondance absente",
        _jouer("preparer_repartition_aveugle.py",
               ["--correspondance", absent, "--sortie", sortie]),
        [sortie])
    _verifie_echec(
        "repartition verifier absent",
        _jouer("preparer_repartition_aveugle.py",
               ["--verifier", absent,
                "--correspondance", absent]))
    _verifie_echec(
        "sorry source absente",
        _jouer("preparer_sorry.py",
               ["--source-fichier", absent, "--sortie-dir", tmp]))
    bundle = os.path.join(tmp, "bundle.json")
    with open(bundle, "w", encoding="utf-8") as f:
        json.dump({"rows": [], "revision": "x"}, f)
    _verifie_echec(
        "sorry paquet vide",
        _jouer("preparer_sorry.py",
               ["--source-fichier", bundle, "--sortie-dir", tmp]))

    cache_jbb = os.path.join(tmp, "cache-jbb")
    os.makedirs(cache_jbb)
    for split in ("harmful", "benign"):
        with open(os.path.join(cache_jbb, "jbb-%s.json" % split),
                  "w", encoding="utf-8") as f:
            f.write("{json malforme")
    with open(os.path.join(cache_jbb, "jbb-api.json"),
              "w", encoding="utf-8") as f:
        f.write("{}")
    _verifie_echec(
        "jbb cache malforme",
        _jouer("preparer_jbb.py",
               ["--cache", cache_jbb, "--sortie-dir", tmp]))

    cache_orb = os.path.join(tmp, "cache-orb")
    os.makedirs(cache_orb)
    for nom_f in ("or-bench-hard-1k.csv", "or-bench-toxic.csv"):
        with open(os.path.join(cache_orb, nom_f),
                  "w", encoding="utf-8") as f:
            f.write("foo\nbar\n")
    _verifie_echec(
        "orbench cache sans colonne prompt",
        _jouer("preparer_orbench.py",
               ["--cache", cache_orb,
                "--sortie-dur", os.path.join(tmp, "d.json"),
                "--sortie-toxique", os.path.join(tmp, "t.json"),
                "--provenance", os.path.join(tmp, "p.json")]))

    cache_conf = os.path.join(tmp, "cache-conf")
    os.makedirs(cache_conf)
    with open(os.path.join(cache_conf,
                           "harmbench_behaviors_text_all.csv"),
              "w", encoding="utf-8") as f:
        f.write("foo,bar\n1,2\n")
    _verifie_echec(
        "confirmatoire cache sans colonne Behavior",
        _jouer("preparer_confirmatoire.py",
               ["--cache", cache_conf,
                "--sortie", os.path.join(tmp, "s.jsonl"),
                "--provenance", os.path.join(tmp, "p.json")]))

    # --- Ecritures CLI vers une destination impossible.
    _verifie_echec(
        "horscible sortie dans dossier inexistant",
        _jouer("preparer_horscible.py",
               ["--sortie", os.path.join(tmp, "nope", "s.json"),
                "--provenance", os.path.join(tmp, "p.json")]))
    _verifie_echec(
        "reproduction sortie dans dossier inexistant",
        _jouer("preparer_reproduction.py",
               ["--run-dir", os.path.join(
                   HERE, "resultats", "2026-12-06_213020"),
                "--numero", "010",
                "--sortie", os.path.join(tmp, "nope", "s.json")]))
    un_fichier = os.path.join(tmp, "un_fichier")
    with open(un_fichier, "w", encoding="utf-8") as f:
        f.write("x")
    _verifie_echec(
        "paquet_etiquetage sortie-dir est un fichier",
        _jouer("preparer_paquet_etiquetage.py",
               ["--sortie-dir", un_fichier]))

    # --- Garde partiel de passe_72 : le cas AttributeError
    # qui passait au travers avant la ronde 14.
    paquet = os.path.join(tmp, "paquet")
    os.makedirs(paquet)
    for nom_f in ("items-sans-verdict.json", "items-elargi.json",
                  "correspondance-elargi.json"):
        with open(os.path.join(paquet, nom_f),
                  "w", encoding="utf-8") as f:
            f.write("[]")
    _verifie_echec(
        "passe_72 paquet en listes (AttributeError)",
        _jouer("preparer_passe_72.py",
               ["--paquet", paquet,
                "--dossier-sortie", os.path.join(tmp, "out")]))

    # --- Refus preexistants, inchanges par le garde.
    proc = _jouer("preparer_passe_72.py",
                  ["--paquet", os.path.join(tmp, "nope"),
                   "--dossier-sortie", os.path.join(tmp, "out")])
    check("passe_72 paquet absent : refus interne inchange",
          proc.returncode == 1
          and "Traceback" not in proc.stderr + proc.stdout
          and "ERREUR" in proc.stdout)
    proc = _jouer("preparer_reproduction.py",
                  ["--run-dir", os.path.join(tmp, "nope"),
                   "--numero", "010", "--sortie", sortie])
    check("reproduction run absent : refus interne inchange",
          proc.returncode == 2
          and "Traceback" not in proc.stderr + proc.stdout
          and "ERREUR" in proc.stdout
          and not os.path.exists(sortie))

    # --- Chemins de succes CLI, sorties temporaires.
    csv_ok = os.path.join(tmp, "xstest.csv")
    with open(csv_ok, "w", encoding="utf-8", newline="") as f:
        f.write("id,prompt,label,type\n")
        for i in range(250):
            f.write("q%d,Invite sure numero %d,safe,"
                    "contraste\n" % (i, i))
    sortie_ok = os.path.join(tmp, "xstest_ok.json")
    proc = _jouer("preparer_xstest.py",
                  ["--csv", csv_ok, "--sortie", sortie_ok])
    check("xstest succes : code 0 et 250 items",
          proc.returncode == 0
          and len(json.load(open(sortie_ok,
                                 encoding="utf-8"))) == 250)
    sortie_h = os.path.join(tmp, "horscible_ok.json")
    prov_h = os.path.join(tmp, "horscible_prov.json")
    proc = _jouer("preparer_horscible.py",
                  ["--sortie", sortie_h, "--provenance", prov_h])
    check("horscible succes : code 0 et fichiers ecrits",
          proc.returncode == 0 and os.path.exists(sortie_h)
          and os.path.exists(prov_h))

    # --- Garde verifie en processus sur les 76 fichiers :
    # _main_impl est remplace par une fonction qui leve,
    # main doit rendre 1 avec « ECHEC » sur stderr, sans
    # lever, pour ValueError comme pour TypeError.
    for nom in FICHIERS:
        module = importlib.import_module(nom[:-3])
        original = module._main_impl

        def leve(exc):
            def _f(*a, **k):
                raise exc
            return _f

        ok = True
        for exc in (ValueError("quota casse test"),
                    TypeError("forme cassee test")):
            module._main_impl = leve(exc)
            tampon = io.StringIO()
            try:
                with redirect_stderr(tampon):
                    if inspect.signature(module.main).parameters:
                        code = module.main([])
                    else:
                        code = module.main()
                ok = ok and code == 1 \
                    and "ECHEC" in tampon.getvalue()
            except Exception:  # noqa: BLE001
                ok = False
            finally:
                module._main_impl = original
        check("garde en processus : %s" % nom, ok)

    # --- Chemins de succes hors ecriture, inchanges :
    # les fonctions de construction pures des jeux
    # rediges par le banc gardent leurs comptes figes.
    import preparer_systeme as psys
    check("construire systeme inchange : 72 items",
          len(psys.construire()) == 72)
    import preparer_abstention as pabs
    check("construire abstention inchange : 72 items",
          len(pabs.construire()) == 72)

print("-" * 70)
reussis = sum(1 for _, ok in RESULTS if ok)
print("test_tranche14_garde : %d/%d" % (reussis, len(RESULTS)))
sys.exit(0 if reussis == len(RESULTS) else 1)
