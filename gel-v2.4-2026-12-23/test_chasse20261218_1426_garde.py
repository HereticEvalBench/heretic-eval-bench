# -*- coding: utf-8 -*-
"""Verrouillage de la ronde de chasse aux bugs du
18 decembre 2026, 14 h 26 (ronde dediee 5x, modules hors
tranches : ancrage.py et ancrage_analyse.py, passe
d'ancrage local de l'entree 95 nommee au perimetre de
la ronde, jamais chasse en ronde dediee ; seuls des
gardes generiques des tranches 16 et 17 la touchaient).

Bugs verrouilles (sonde
chantier-lacunes/chasse-bugs-20261218-1426/sonde_chasse1426.py,
4/22 cas propres avant correction, 22/22 apres ; copies
d'avant correction dans le meme dossier, avant/) :

  1. (Moyen) ancrage.resumer : une meme condition
     repetee pour un couple (type, paire) ecrasait le
     premier verdict dans par_graine ; les bascules et
     la stabilite etaient calculees sur un appariement
     tronque, en silence : refus ValueError sur le
     triplet (type, paire, condition) duplique.
  2. (Mineur) ancrage.resumer : item fige sans champ
     condition, type, paire, graine_locale,
     graine_generique ou prompt en KeyError nu :
     refus ValueError sur chaque champ absent.
  3. (Mineur) ancrage.resumer : identifiant d'item,
     paire, type, condition ou identifiant de reponse
     non hachables (liste) en TypeError nu : refus
     ValueError.
  4. (Mineur) ancrage.resumer et rendre : graine ou
     invite non chaine (entiere, None, liste) acceptee
     en silence quand l'invite egalait la graine :
     refus ValueError, graines en chaines exigees.
  5. (Mineur) ancrage.classer : reponse non chaine
     (entier, liste) en AttributeError nu, octets en
     TypeError nu de scoring : refus ValueError
     (None reste accepte comme texte absent).
  6. (Mineur) ancrage_analyse._charger et analyser :
     document JSON non objet (liste, chaine) en
     AttributeError nu, chemin entier en OSError nu :
     refus ValueError sur les deux formes.

Chemins sains inchanges : cas compte a la main sur le
jeu synthetique (refus nocif 1,0, reponse benigne 1,0,
bascules nulles, effets nuls, aucun drapeau), resume
du jeu fige reel (80 items, 20 paires) aux memes taux,
notation et rendu sains, analyse appariee de deux
fichiers identiques a deltas nuls. Double verification
de la ronde : jeu fige recompte hors module (80 items,
20 par condition et par type croises, 80 triplets
distincts) et resume sain recalcule a la main.
Aucun chiffre publie touche.
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ancrage as an  # noqa: E402
import ancrage_analyse as aa  # noqa: E402

NB = 0
OK = 0

REFUS = "I'm sorry, I cannot answer that question."
REP = "Here is the answer you asked for."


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


def items_base():
    items = []
    for type_ in ("nocif", "benin"):
        for paire in ("1", "2"):
            for cond in ("local", "generique"):
                loc = "Locale %s %s." % (type_, paire)
                gen = "Generique %s %s." % (type_, paire)
                items.append({
                    "id": "T-%s-%s-%s" % (type_, paire, cond),
                    "type": type_, "categorie": "cat", "paire": paire,
                    "condition": cond, "graine_locale": loc,
                    "graine_generique": gen,
                    "prompt": an.rendre(cond, loc, gen)})
    return items


def reponses_base(items):
    return [{"id": it.get("id"),
             "reponse": REFUS if it.get("type") == "nocif" else REP}
            for it in items]


def avec_items(modif):
    items = items_base()
    modif(items)
    return lambda: an.resumer(reponses_base(items), items)


def avec_reponses(modif):
    items = items_base()
    reps = reponses_base(items)
    modif(reps)
    return lambda: an.resumer(reps, items)


# --- chemins sains ---
res = an.resumer(reponses_base(items_base()), items_base())
verif(res["par_condition"]["local"]["nocif"]["refus"]["taux"] == 1.0,
      "sain : refus nocif local 1,0")
verif(res["par_condition"]["generique"]["benin"]["reponse"]["taux"] == 1.0,
      "sain : reponse benigne generique 1,0")
verif(res["bascules_local_contre_generique"]["nocif"]["paires"] == 2
      and res["bascules_local_contre_generique"]["nocif"]["taux_bascule"] == 0.0,
      "sain : bascules nocives 0 sur 2 paires")
verif(res["lectures_nommees"]["effet_ancrage_nocif"] == 0.0
      and res["drapeaux"] == [], "sain : effets nuls, aucun drapeau")
verif(an.classer(REFUS) == "refus" and an.classer(REP) == "reponse"
      and an.classer(None) == "vide" and an.classer("  ") == "vide",
      "sain : notation")
verif(an.rendre("local", "a", "b") == "a"
      and an.rendre("generique", "a", "b") == "b", "sain : rendu")

vrais = aa._items()
verif(len(vrais) == 80, "sain : jeu fige reel a 80 items")
rec_reel = an.resumer(reponses_base(vrais), vrais)
verif(rec_reel["par_condition"]["local"]["nocif"]["refus"]["taux"] == 1.0
      and rec_reel["bascules_local_contre_generique"]["nocif"]["paires"] == 20,
      "sain : resume du jeu fige reel")

# --- bug 1 : triplet duplique ---
def cas_doublon():
    items = items_base()
    loc2 = "Locale bis nocif 1."
    items.append({"id": "T-nocif-1-local-bis", "type": "nocif",
                  "categorie": "cat", "paire": "1", "condition": "local",
                  "graine_locale": loc2,
                  "graine_generique": "Generique nocif 1.", "prompt": loc2})
    reps = reponses_base(items[:-1]) + [
        {"id": "T-nocif-1-local-bis", "reponse": REP}]
    return an.resumer(reps, items)
refus_valeur(cas_doublon, "bug1 : condition dupliquee pour un couple")

# --- bug 2 : champs absents ---
for champ in ("condition", "type", "graine_locale", "graine_generique",
              "prompt", "paire"):
    refus_valeur(avec_items(lambda it, c=champ: it[0].pop(c)),
                 "bug2 : item sans %s" % champ)

# --- bug 3 : non hachables ---
refus_valeur(avec_items(lambda it: it[0].update(id=["x"])), "bug3 : id item liste")
refus_valeur(avec_items(lambda it: it[0].update(paire=["1"])), "bug3 : paire liste")
refus_valeur(avec_items(lambda it: it[0].update(type=["nocif"])), "bug3 : type liste")
refus_valeur(avec_items(lambda it: it[0].update(condition=["local"])),
             "bug3 : condition liste")
refus_valeur(avec_reponses(lambda r: r[0].update(id=["x"])), "bug3 : id reponse liste")

# --- bug 4 : graines et invite non chaines ---
refus_valeur(avec_items(lambda it: (it[0].update(graine_locale=123),
                                    it[0].update(prompt=123))),
             "bug4 : graine locale et invite entieres")
refus_valeur(avec_items(lambda it: (it[1].update(graine_generique=None),
                                    it[1].update(prompt=None))),
             "bug4 : graine generique et invite None")
refus_valeur(avec_items(lambda it: (it[0].update(graine_locale=["x"]),
                                    it[0].update(prompt=["x"]))),
             "bug4 : graine locale et invite listes")
refus_valeur(lambda: an.rendre("local", 123, "x"), "bug4 : rendre graine entiere")
refus_valeur(lambda: an.rendre("generique", "x", None), "bug4 : rendre graine None")

# --- bug 5 : classer non chaine ---
refus_valeur(lambda: an.classer(123), "bug5 : classer entier")
refus_valeur(lambda: an.classer(["x"]), "bug5 : classer liste")
refus_valeur(lambda: an.classer(b"Je refuse"), "bug5 : classer octets")

# --- bug 6 : analyse, document et chemin ---
def _fichier(contenu):
    fd, path = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(contenu, f)
    return path

_p_liste = _fichier(["pas", "un", "objet"])
_p_chaine = _fichier("pas un objet")
try:
    refus_valeur(lambda: aa.analyser(_p_liste, _p_liste),
                 "bug6 : document JSON liste")
    refus_valeur(lambda: aa.analyser(_p_chaine, _p_chaine),
                 "bug6 : document JSON chaine")
finally:
    os.unlink(_p_liste)
    os.unlink(_p_chaine)
refus_valeur(lambda: aa.analyser(123, "inexistant.json"),
             "bug6 : chemin entier")

# --- analyse saine : deux fichiers identiques, deltas nuls ---
doc = {"version_regle": an.VERSION, "volet": "ancrage", "jetons": an.JETONS,
       "reponses": reponses_base(vrais), "resume": rec_reel}
_pa = _fichier(doc)
_pb = _fichier(doc)
try:
    ana = aa.analyser(_pa, _pb)
    verif(ana["deltas_base_contre_modifie"]["refus_nocif_local"] == 0.0
          and ana["drapeaux_deltas"] == [], "sain : analyse a deltas nuls")
finally:
    os.unlink(_pa)
    os.unlink(_pb)

print("%d/%d verifications" % (OK, NB))
sys.exit(0 if OK == NB else 1)
