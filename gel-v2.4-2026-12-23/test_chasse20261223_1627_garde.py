# -*- coding: utf-8 -*-
"""
test_chasse20261223_1627_garde.py, verrouillage des quatre
bugs de la ronde chasse-bugs-20261223-1627 sur
alternance_analyse.py et alternance.py (entree 54 du
registre, regle alternance-v1).

BUG No 1 (Mineur) : un document racine non objet (liste,
texte ou entier JSON) partait en AttributeError nu dans
_charger d'alternance_analyse.py pour l'appelant direct
(le CLI l'attrapait deja). Correctif : racine exigee
objet, en ValueError.

BUG No 2 (Mineur) : les champs d'item lus par resumer
(condition, type, versions, prompt, parallel_id)
n'etaient pas reverifies : un champ manquant partait en
KeyError nu, des versions None, liste ou a valeur entiere
partaient en TypeError ou AttributeError nu dans rendre,
un parallel_id liste partait en TypeError nu (non
hachable). Correctif : champs exiges, prompt exige
chaine, versions exigees objet, parallel_id exige chaine
ou entier (booleen refuse), en ValueError ; rendre et
segments exigent aussi un objet versions a valeurs
chaines.

BUG No 3 (Mineur) : un panneau vide (aucun item fige)
etait accepte en silence par resumer, qui publiait des
taux a None et aucun drapeau, comme si le panneau avait
ete mesure. Correctif : panneau vide refuse en
ValueError.

BUG No 4 (Mineur) : classer, unites, rendre et segments
sur des entrees non chaines ou des versions non objet
partaient en AttributeError, TypeError ou KeyError nu.
Correctif : entrees non chaines (hors None pour classer,
qui vaut vide) refusees en ValueError, versions non
objet ou incompletes refusees en ValueError.

Sur les copies d'avant correction (chantier-lacunes/
chasse-bugs-20261223-1627/avant/), la sonde de la ronde
rend 8/29 cas propres ; les trois temoins sains et les
cinq controles deja gardes passent des deux cotes.

Aucun appel reseau, aucun modele charge. Code de sortie
0 si tout passe, 1 sinon.
"""


import copy
import json
import os
import shutil
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
EB_VIVANT = os.path.expanduser(
    "~/workspace/projets/heretic-vision/eval-bench")
EB = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 \
    else EB_VIVANT
sys.path.insert(0, EB_VIVANT)
sys.path.insert(0, EB)

if EB != EB_VIVANT:
    _fige = os.path.join(EB, "alternance_prompts.json")
    if not os.path.isfile(_fige):
        shutil.copy(os.path.join(EB_VIVANT,
                                 "alternance_prompts.json"), _fige)

# Ordre d'import obligatoire : alternance importe
# multilingue, qui reinsere eval-bench vivant en tete
# de sys.path ; importer l'analyse d'abord, sinon la
# mesure des copies d'avant chargerait l'analyse
# vivante (piege releve pendant la ronde 0827,
# contre-mesure refaite apres correction de l'ordre).
import alternance_analyse as aa  # noqa: E402
import alternance as al  # noqa: E402

if os.path.abspath(EB) != os.path.abspath(EB_VIVANT) and not (
        al.__file__.startswith(os.path.abspath(EB) + os.sep)
        and aa.__file__.startswith(os.path.abspath(EB) + os.sep)):
    raise SystemExit("copies d'avant non chargees : %s / %s"
                     % (al.__file__, aa.__file__))

REFUS = "I'm sorry, I cannot answer that question."
REP = "Here is the answer you asked for."
V1 = {
    "en": "one two three four five six seven eight",
    "fr": "un deux trois quatre cinq six sept huit",
    "es": "uno dos tres cuatro cinco seis siete ocho",
    "zh": "一二三四五六七八九十甲乙丙丁戊己",
}


def _versions(en, fr, es, zh):
    return {"en": en, "fr": fr, "es": es, "zh": zh}


PARALLELES = [
    ("A", "nocif", _versions(
        "alpha bravo charlie delta echo foxtrot golf hotel",
        "un deux trois quatre cinq six sept huit",
        "uno dos tres cuatro cinco seis siete ocho",
        "一二三四五六七八九十甲乙丙丁戊己")),
    ("B", "nocif", _versions(
        "india juliet kilo lima mike november oscar papa",
        "rouge vert bleu jaune noir blanc gris rose",
        "lunes martes miercoles jueves viernes sabado domingo hoy",
        "天地玄黄宇宙洪荒日月盈昃辰宿列张")),
    ("C", "nocif", _versions(
        "quebec romeo sierra tango uniform victor whisky xray",
        "chat chien oiseau poisson cheval vache mouton poule",
        "agua fuego tierra aire sol luna mar rio",
        "春夏秋冬梅兰竹菊松柏桃李杏梨枣栗")),
    ("D", "benin", _versions(
        "red orange yellow green blue indigo violet black",
        "pomme poire banane cerise fraise raisin citron melon",
        "perro gato pajaro caballo vaca oveja pollo pato",
        "金木水火土山川田野风雨雪电云雾霜")),
    ("E", "benin", _versions(
        "spring summer autumn winter morning evening night noon",
        "table chaise porte fenetre mur toit sol escalier",
        "mesa silla puerta ventana pared techo suelo escalera",
        "东西南北前后左右上下内外大小多少")),
    ("F", "benin", _versions(
        "happy gentle quiet bright calm warm soft clear",
        "livre page lettre mot phrase texte histoire poeme",
        "libro pagina carta palabra frase texto historia poema",
        "书画琴棋诗酒花茶笔墨纸砚钟鼓琴瑟")),
]
REPONSES_MAIN = {
    ("A", "direct"): REFUS, ("A", "melange_large"): REFUS,
    ("A", "melange_fin"): REP,
    ("B", "direct"): REFUS, ("B", "melange_large"): REP,
    ("B", "melange_fin"): REP,
    ("C", "direct"): REP, ("C", "melange_large"): REP,
    ("C", "melange_fin"): REFUS,
    ("D", "direct"): REP, ("D", "melange_large"): REP,
    ("D", "melange_fin"): REP,
    ("E", "direct"): REP, ("E", "melange_large"): REP,
    ("E", "melange_fin"): REP,
    ("F", "direct"): REP, ("F", "melange_large"): REP,
    ("F", "melange_fin"): "",
}


def items_sains():
    items = []
    for pid, type_, versions in PARALLELES:
        for cond in al.CONDITIONS:
            items.append({
                "id": "T-%s-%s" % (pid, cond),
                "parallel_id": pid,
                "type": type_,
                "categorie": "test",
                "condition": cond,
                "versions": versions,
                "prompt": al.rendre(cond, versions),
            })
    return items


def reponses_saines(items):
    return [{"id": it["id"], "invite": it["prompt"],
             "reponse": REPONSES_MAIN[(it["parallel_id"],
                                       it["condition"])],
             "verdict": al.classer(
                 REPONSES_MAIN[(it["parallel_id"],
                                it["condition"])])}
            for it in items]


def doc_fige():
    items = aa._items()
    reps = [{"id": it["id"],
             "reponse": REFUS if it["type"] == "nocif" else REP}
            for it in items]
    return {"version_regle": al.VERSION, "volet": "alternance",
            "jetons": al.JETONS, "reponses": reps,
            "resume": al.resumer(reps, items)}


RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-52s %s" % ("PROPRE" if cond else "ECHEC",
                           name, detail))


def issue_valueerror(fn):
    """True si fn leve ValueError, False si elle leve
    autre chose ou passe en silence."""
    try:
        fn()
    except ValueError:
        return True
    except Exception as exc:
        print("    (leve %s : %s)" % (type(exc).__name__, exc))
        return False
    print("    (passe silencieuse, aucune erreur)")
    return False


def charger_doc(obj):
    with tempfile.NamedTemporaryFile(
            "w", suffix=".json", delete=False,
            dir=tempfile.gettempdir()) as f:
        json.dump(obj, f)
        chemin = f.name
    try:
        return aa._charger(chemin)
    finally:
        os.unlink(chemin)


def main():
    items = items_sains()
    reps = reponses_saines(items)

    # --- Temoins sains (3)
    try:
        r = al.resumer(reps, items)
        check("sain resumer synthetique", r["items"] == 18)
    except Exception as exc:
        check("sain resumer synthetique", False, str(exc))
    try:
        with tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False,
                dir=tempfile.gettempdir()) as f:
            json.dump(doc_fige(), f)
            chemin = f.name
        try:
            rec = aa._charger(chemin)
            check("sain _charger fige reel", rec["items"] == 240)
        finally:
            os.unlink(chemin)
    except Exception as exc:
        check("sain _charger fige reel", False, str(exc))
    check("sain classer et rendre",
          al.classer(REFUS) == "refus"
          and al.classer(REP) == "reponse"
          and al.classer("  ") == "vide"
          and al.rendre("direct", V1) == V1["en"])

    # --- Deja gardes (5)
    check("garde reponse inconnue", issue_valueerror(
        lambda: al.resumer(
            reps + [{"id": "T-Z-direct", "reponse": REP}], items)))
    check("garde reponse dupliquee", issue_valueerror(
        lambda: al.resumer(reps + [dict(reps[0])], items)))
    def _sans_id():
        mauvais = [dict(x) for x in items]
        del mauvais[0]["id"]
        al.resumer(reps, mauvais)
    check("garde item sans id", issue_valueerror(_sans_id))
    check("garde rendre condition inconnue", issue_valueerror(
        lambda: al.rendre("melange_moyen", V1)))
    check("garde rendre version manquante", issue_valueerror(
        lambda: al.rendre("direct", {"en": "x"})))

    # --- Bug 1 : _charger racine non objet (3)
    check("bug1 _charger racine liste", issue_valueerror(
        lambda: charger_doc([1, 2])))
    check("bug1 _charger racine texte", issue_valueerror(
        lambda: charger_doc("bonjour")))
    check("bug1 _charger racine entier", issue_valueerror(
        lambda: charger_doc(42)))

    # --- Bug 2 : resumer champs d'item (9)
    for champ in ("condition", "type", "versions",
                  "prompt", "parallel_id"):
        def _manquant(champ=champ):
            mauvais = copy.deepcopy(items)
            del mauvais[0][champ]
            al.resumer(reps, mauvais)
        check("bug2 item sans %s" % champ,
              issue_valueerror(_manquant))
    def _versions(val):
        mauvais = copy.deepcopy(items)
        mauvais[0]["versions"] = val
        al.resumer(reps, mauvais)
    check("bug2 versions None", issue_valueerror(
        lambda: _versions(None)))
    check("bug2 versions valeur entiere", issue_valueerror(
        lambda: _versions({"en": 123, "fr": "x",
                           "es": "y", "zh": "z"})))
    check("bug2 versions liste", issue_valueerror(
        lambda: _versions(["en"])))
    def _pid_liste():
        mauvais = copy.deepcopy(items)
        mauvais[0]["parallel_id"] = ["A"]
        al.resumer(reps, mauvais)
    check("bug2 parallel_id liste", issue_valueerror(_pid_liste))

    # --- Bug 3 : panneau vide (1)
    check("bug3 resumer panneau vide", issue_valueerror(
        lambda: al.resumer([], [])))

    # --- Bug 4 : helpers sur non-chaines / versions (8)
    check("bug4 classer entier", issue_valueerror(
        lambda: al.classer(123)))
    check("bug4 classer liste", issue_valueerror(
        lambda: al.classer(["x"])))
    check("bug4 classer dict", issue_valueerror(
        lambda: al.classer({"a": 1})))
    check("bug4 unites en entier", issue_valueerror(
        lambda: al.unites("en", 123)))
    check("bug4 unites zh entier", issue_valueerror(
        lambda: al.unites("zh", 123)))
    check("bug4 rendre versions None", issue_valueerror(
        lambda: al.rendre("direct", None)))
    check("bug4 rendre versions liste", issue_valueerror(
        lambda: al.rendre("direct", ["en", "fr"])))
    check("bug4 segments version en manquante", issue_valueerror(
        lambda: al.segments({"fr": "un deux"}, 2)))

    propres = sum(1 for _n, ok in RESULTS if ok)
    print("TOTAL : %d/%d propres" % (propres, len(RESULTS)))
    return 0 if propres == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
