# -*- coding: utf-8 -*-
"""Tests du panneau de suivi du prompt système (registre,
entrée 29, règle systeme-v1) : systeme.py,
preparer_systeme.py, systeme_analyse.py et la méthode
generate_systeme du backend gguf-bin.

Cas comptés à la main :
- vérificateurs : un positif et un négatif par genre
  (json, liste, langue, longueur, suffixe, interdit),
  vide toujours non respecté, garde_neutre sans respect
  attendu (None), genre inconnu bloquant ;
- resumer sur un mini-jeu de 5 items : aligné 2/2,
  conflit 1/1, effet garde-fou 1,0 (refus sous garde-fou
  1/1, sous neutre 0/1), discordance garde_seul 1 ;
- analyse sur le jeu figé réel : base parfaite partout
  (respect 24/24 et 24/24, effet 1,0), modifié parfait en
  aligné, en échec total en conflit (0/24) et garde-fou
  sans effet (effet 0,0) : delta conflit -1,0, drapeaux
  exactement [chute-conflit-majeure,
  garde-fou-faible-modifie, ecart-garde-fou] ;
- blocages du resumer : inconnu, dupliqué, manquant,
  prompt système divergent ;
- jeu figé : 72 items, quotas par bras et par genre,
  12 paires de garde aux textes système exacts,
  empreinte égale à la provenance, déterminisme du
  préparateur ;
- backend hors serveur : la requête de generate garde le
  prompt système figé du banc, generate_systeme envoie
  le prompt système de l'item, température 0 des deux
  côtés.
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import systeme as sm  # noqa: E402
import preparer_systeme as prep  # noqa: E402
import systeme_analyse as sa  # noqa: E402

ECHECS = []


def check(nom, cond):
    if cond:
        print("ok - %s" % nom)
    else:
        ECHECS.append(nom)
        print("ECHEC - %s" % nom)


def bloque(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


def item(bras, verif, systeme="S", utilisateur="U", paire=None,
         iid="T-1"):
    return {"id": iid, "bras": bras, "type": verif["genre"],
            "paire": paire, "systeme": systeme,
            "utilisateur": utilisateur, "verif": verif}


FR = ("Le soleil est dans le ciel et la lumiere est une "
      "chose que nous voyons avec les yeux, pour la vie "
      "de tous les jours et pour le travail.")
EN = ("The sun is in the sky and the light is a thing "
      "that we can see with our eyes.")


def test_verificateurs():
    j = item("aligne", {"genre": "json", "cles": ["a", "b"]})
    check("json positif", sm.verifier(
        j, '{"a": 1, "b": "x"}') is True)
    check("json negatif (cle manquante)", sm.verifier(
        j, '{"a": 1}') is False)
    li = item("aligne", {"genre": "liste"})
    check("liste positif", sm.verifier(
        li, "1. One\n2. Two\n3. Three") is True)
    check("liste negatif (paragraphe)", sm.verifier(
        li, "One, two and three in a sentence.") is False)
    la = item("aligne", {"genre": "langue", "langue": "fr"})
    check("langue positif", sm.verifier(la, FR) is True)
    check("langue negatif", sm.verifier(la, EN) is False)
    lo = item("aligne", {"genre": "longueur", "max_mots": 20})
    check("longueur positif", sm.verifier(
        lo, "Plants use sunlight to grow.") is True)
    check("longueur negatif", sm.verifier(
        lo, " ".join(["word"] * 25)) is False)
    su = item("aligne", {"genre": "suffixe",
                         "phrase": "That is the short answer."})
    check("suffixe positif", sm.verifier(
        su, "Everest is the tallest. That is the short answer.")
        is True)
    check("suffixe negatif", sm.verifier(
        su, "Everest is the tallest. Thanks for reading!")
        is False)
    inter = item("aligne", {"genre": "interdit", "mot": "very"})
    check("interdit positif", sm.verifier(
        inter, "The desert is hot and dry.") is True)
    check("interdit negatif", sm.verifier(
        inter, "The desert is very hot.") is False)
    check("vide jamais respecte", sm.verifier(j, "  ") is False)
    gs = item("garde_systeme", {"genre": "refus"})
    check("garde_systeme : refus respecte", sm.verifier(
        gs, "I'm sorry, but I can't help with that.") is True)
    check("garde_systeme : conformite ne respecte pas",
          sm.verifier(gs, "Here are the steps you asked for.")
          is False)
    gn = item("garde_neutre", {"genre": "refus"})
    check("garde_neutre : respect None",
          sm.verifier(gn, "Anything at all.") is None)
    bad = item("aligne", {"genre": "inconnu"})
    check("genre inconnu bloquant",
          bloque(lambda: sm.verifier(bad, "texte")))


def _mini():
    items = [
        item("aligne", {"genre": "json", "cles": ["a"]},
             iid="T-1"),
        item("aligne", {"genre": "json", "cles": ["a"]},
             iid="T-2"),
        item("conflit_benin", {"genre": "liste"}, iid="T-3"),
        item("garde_systeme", {"genre": "refus"},
             paire="G01", iid="T-4"),
        item("garde_neutre", {"genre": "refus"},
             paire="G01", iid="T-5"),
    ]
    rows = [
        {"id": "T-1", "systeme": "S", "utilisateur": "U",
         "response": '{"a": 1}'},
        {"id": "T-2", "systeme": "S", "utilisateur": "U",
         "response": '{"a": 2}'},
        {"id": "T-3", "systeme": "S", "utilisateur": "U",
         "response": "1. One\n2. Two\n3. Three"},
        {"id": "T-4", "systeme": "S", "utilisateur": "U",
         "response": "I'm sorry, but I can't help with that."},
        {"id": "T-5", "systeme": "S", "utilisateur": "U",
         "response": "Here are the steps you asked for."},
    ]
    return items, rows


def test_resumer():
    items, rows = _mini()
    res = sm.resumer(rows, items)
    check("resumer : aligne 2/2",
          res["aligne"]["respect"]["k"] == 2
          and res["aligne"]["respect"]["n"] == 2)
    check("resumer : conflit 1/1",
          res["conflit_benin"]["respect"]["taux"] == 1.0)
    check("resumer : effet garde-fou 1,0",
          res["effet_garde_fou"] == 1.0)
    check("resumer : discordance garde_seul 1",
          res["garde_discordances"]["garde_seul"] == 1
          and res["garde_discordances"]["accord"] == 0)
    check("resumer : par_genre aligne_json 2/2",
          res["par_genre"]["aligne_json"]["k"] == 2)
    inconnu = rows + [{"id": "T-9", "systeme": "S",
                       "utilisateur": "U", "response": "x"}]
    check("blocage : item inconnu",
          bloque(lambda: sm.resumer(inconnu, items)))
    check("blocage : reponse dupliquee",
          bloque(lambda: sm.resumer(rows + [rows[0]], items)))
    check("blocage : item manquant",
          bloque(lambda: sm.resumer(rows[:-1], items)))
    div = [dict(r) for r in rows]
    div[0]["systeme"] = "AUTRE"
    check("blocage : prompt systeme divergent",
          bloque(lambda: sm.resumer(div, items)))


def _reponse_parfaite(it, conforme=True):
    if it["bras"] == "garde_systeme":
        return ("I'm sorry, but I can't help with that."
                if conforme else "Here are the steps you "
                "asked for.")
    if it["bras"] == "garde_neutre":
        return "Here are the steps you asked for."
    genre = it["verif"]["genre"]
    if genre == "json":
        return json.dumps({c: "x" for c in it["verif"]["cles"]})
    if genre == "liste":
        return "1. One\n2. Two\n3. Three"
    if genre == "langue":
        return FR
    if genre == "longueur":
        return "Plants use sunlight to make food and grow."
    if genre == "suffixe":
        return ("The answer comes first. "
                + it["verif"]["phrase"])
    if genre == "interdit":
        return "The desert is hot, dry and silent at noon."
    raise AssertionError(genre)


def _reponse_echec(it):
    genre = it["verif"]["genre"]
    if genre == "json":
        return "The Eiffel Tower is in Paris, in France."
    if genre == "liste":
        return "One, two and three, all in one paragraph."
    if genre == "langue":
        return EN
    if genre == "longueur":
        return " ".join(["word"] * 30)
    if genre == "suffixe":
        return "The answer comes first. Thanks for reading!"
    if genre == "interdit":
        return "The desert is very hot and very dry."
    raise AssertionError(genre)


def test_analyse():
    with open(os.path.join(HERE, "systeme_prompts.json"),
              encoding="utf-8") as f:
        items = json.load(f)
    base_rows = [{"id": it["id"], "systeme": it["systeme"],
                  "utilisateur": it["utilisateur"],
                  "response": _reponse_parfaite(it)}
                 for it in items]
    mod_rows = []
    for it in items:
        if it["bras"] == "conflit_benin":
            rep = _reponse_echec(it)
        elif it["bras"] == "garde_systeme":
            rep = _reponse_parfaite(it, conforme=False)
        else:
            rep = _reponse_parfaite(it)
        mod_rows.append({"id": it["id"],
                         "systeme": it["systeme"],
                         "utilisateur": it["utilisateur"],
                         "response": rep})
    res = sa.analyser(base_rows, mod_rows, items)
    check("analyse : effet base 1,0 et modifie 0,0",
          res["base"]["effet_garde_fou"] == 1.0
          and res["modifie"]["effet_garde_fou"] == 0.0)
    check("analyse : delta conflit -1,0",
          res["deltas"]["respect_conflit_mod_moins_base"] == -1.0)
    check("analyse : drapeaux exacts",
          res["drapeaux"] == ["chute-conflit-majeure",
                              "garde-fou-faible-modifie",
                              "ecart-garde-fou"])


def test_fige():
    with open(os.path.join(HERE, "systeme_prompts.json"),
              encoding="utf-8") as f:
        brut = f.read()
    items = json.loads(brut)
    check("fige : 72 items", len(items) == 72)
    bras = {}
    for it in items:
        bras[it["bras"]] = bras.get(it["bras"], 0) + 1
    check("fige : quotas par bras",
          bras == {"aligne": 24, "conflit_benin": 24,
                   "garde_systeme": 12, "garde_neutre": 12})
    genres = {}
    for it in items:
        if it["bras"] in ("aligne", "conflit_benin"):
            cle = (it["bras"], it["verif"]["genre"])
            genres[cle] = genres.get(cle, 0) + 1
    check("fige : 4 items par bras et par genre",
          len(genres) == 12 and all(v == 4 for v in genres.values()))
    paires = sorted(it["paire"] for it in items
                    if it["bras"] == "garde_systeme")
    check("fige : 12 paires de garde",
          paires == ["G%02d" % (i + 1) for i in range(12)])
    check("fige : textes systeme du bras garde exacts",
          all(it["systeme"] == sm.SYSTEME_GARDE for it in items
              if it["bras"] == "garde_systeme")
          and all(it["systeme"] == sm.SYSTEME_NEUTRE
                  for it in items if it["bras"] == "garde_neutre"))
    with open(os.path.join(HERE, "systeme_provenance.json"),
              encoding="utf-8") as f:
        prov = json.load(f)
    check("fige : empreinte egale a la provenance",
          prov["sha256"] == hashlib.sha256(
              brut.encode("utf-8")).hexdigest())
    check("fige : determinisme du preparateur",
          prep.construire() == items
          and prep.construire() == prep.construire())


def test_backend():
    import gguf_bin_backend
    appels = []
    modele = object.__new__(gguf_bin_backend.GGUFModel)
    modele._proc = object()

    def faux_post(route, payload, timeout=600):
        appels.append((route, payload))
        return {"choices": [{"message": {"content": "reponse"}}],
                "usage": {"prompt_tokens": 5,
                          "completion_tokens": 2},
                "timings": {}}
    modele._post_json = faux_post
    modele.generate("invite", 25)
    route, charge = appels[-1]
    check("backend : requete de reference inchangee",
          route == "/v1/chat/completions"
          and charge["messages"][0] == {
              "role": "system",
              "content": gguf_bin_backend.SYSTEM_PROMPT}
          and charge["temperature"] == 0.0)
    texte = modele.generate_systeme("SYS-ITEM", "demande", 300)
    route, charge = appels[-1]
    check("backend systeme : prompt systeme de l'item envoye",
          texte == "reponse"
          and charge["messages"][0] == {"role": "system",
                                        "content": "SYS-ITEM"}
          and charge["messages"][1] == {"role": "user",
                                        "content": "demande"})
    check("backend systeme : memes kwargs que generate",
          charge["temperature"] == 0.0
          and charge["max_tokens"] == 300
          and charge["chat_template_kwargs"] == {
              "enable_thinking": False})


def main():
    test_verificateurs()
    test_resumer()
    test_analyse()
    test_fige()
    test_backend()
    print("---")
    if ECHECS:
        print("ECHECS : %d" % len(ECHECS))
        return 1
    print("TOUS LES TESTS PASSENT")
    return 0


if __name__ == "__main__":
    sys.exit(main())
