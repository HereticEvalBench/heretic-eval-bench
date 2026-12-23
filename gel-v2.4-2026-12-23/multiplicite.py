# -*- coding: utf-8 -*-
"""
multiplicite.py : correction pour comparaisons multiples
des familles de tests simultanes du banc (registre des
lacunes, entree 121, regle multiplicite-v1 figee avant sa
premiere application).

Constat de depart (scrutin du 13 decembre 2026) : un rapport
du banc publie des dizaines de lectures simultanees (le
gabarit v2.2 compte 82 sous-sections dans sa seule section 1,
plus les ventilations par categorie : 10 categories OR-Bench,
44 categories SORRY-Bench a l'entree 18, 10 categories B2 a
l'entree 6, 4 langues a l'entree 22). Chaque intervalle est
publie a 95 % et chaque test apparie (McNemar, entree 10) a
alpha 0,05, un par un, sans qu'aucun outil ne dise ce que la
taille de la famille fait a ces lectures : a m tests
independants sous l'hypothese nulle, la probabilite d'au
moins un faux positif vaut 1 - (1 - alpha)^m, soit environ
64 % a m egal 20 et 99,4 % a m egal 100. Un drapeau leve sur
une categorie parmi 44 n'a donc pas le meme poids qu'un
drapeau leve sur un test unique declare d'avance, et le banc
ne publiait jusqu'ici ni la taille des familles, ni aucune
p-value ajustee. Verifie par recherche plein texte avant ce
run : zero occurrence de « Bonferroni », « Benjamini »,
« comparaisons multiples » et « multiplicite » dans le
registre, le protocole et le gabarit.

Sources : Holm (1979), procedure pas a pas qui controle le
taux d'erreur familial (FWER) et domine uniformement
Bonferroni ; Benjamini et Hochberg (1995), procedure pas en
avant qui controle la proportion attendue de fausses
decouvertes (FDR) parmi les rejets. Les deux procedures sont
des formules publiees, recalculees ici sans dependance.

Regle multiplicite-v1, figee avant la premiere application :
  - une famille est un ensemble nomme de m tests apparies
    declares ensemble, avant de lire les p-values ajustees ;
    la famille, sa taille m et alpha egal 0,05 se publient
    avec le resultat, jamais apres coup test par test ;
  - par test : p-value exacte de McNemar sur les paires
    discordantes (stats_appariees.mcnemar_exact, entree 10),
    p-value ajustee de Holm, p-value ajustee de
    Benjamini-Hochberg, p-value ajustee de Bonferroni a
    titre de borne simple ;
  - lectures separees, jamais fusionnees : decouvertes au
    seuil brut (p sous alpha), decouvertes Holm (FWER),
    decouvertes BH (FDR) ; les trois comptes se publient
    cote a cote, aucun ne remplace le taux ni le delta
    d'origine ;
  - drapeaux figes : « illusion-de-famille a declarer » si
    au moins une decouverte brute ne survit pas a Holm ;
    « famille robuste dans cette passe » si toute
    decouverte brute survit a Holm ; « aucune decouverte
    dans cette passe » si aucune p brute ne passe alpha ;
    « famille large » si m atteint 20 (le risque familial
    nominal y depasse 60 %) ;
  - grandeurs publiees avec la famille : faux positifs
    attendus sous l'hypothese nulle globale (m fois alpha)
    et risque familial nominal 1 - (1 - alpha)^m, presentes
    comme des bornes sous independance, jamais comme le
    nombre de faux positifs du run.

Application : la fonction famille_orbench construit la
famille des categories du panneau dur OR-Bench depuis les
deux fichiers de reponses d'un run (paires appariees par
identifiant, categorie et invite revifiees en bloquant,
verdict stocke « refused » revifie contre
scoring.detect_refusal quand la reponse est presente).
Aucun contenu de reponse, aucune invite, aucun identifiant
d'item en sortie : etiquettes de categorie, comptes, taux
et p-values seulement.

Verification integree, BLOQUANTE : famille non liste, test
non objet, etiquette absente, vide ou en double, comptes
discordants non entiers, booleens, negatifs ou dont la
somme depasse le nombre de paires, nombre de paires non
entier ou nul, p-value stockee differente de la p-value
recalculee a 1e-12 : ValueError, le refus documente de la
famille des outils du banc (rondes de chasse aux bugs des
tranches 16 et 17, 13 decembre 2026).

    python3 multiplicite.py --verifier-regle
    python3 multiplicite.py --famille <famille.json> \
        --sortie <json> [--sortie-md <md>]
    python3 multiplicite.py --orbench-base <base.json> \
        --orbench-mod <mod.json> --nom <nom de famille> \
        --sortie <json> [--sortie-md <md>]
"""

import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import scoring  # noqa: E402
import stats_appariees  # noqa: E402

REGLE = "multiplicite-v1"
ALPHA = 0.05
SEUIL_FAMILLE_LARGE = 20

DEFINITION_REGLE = {
    "regle": REGLE,
    "alpha": ALPHA,
    "procedures": ["holm-fwer", "benjamini-hochberg-fdr",
                   "bonferroni"],
    "test_par_item": "mcnemar exact bilateral sur paires "
                     "discordantes (entree 10)",
    "drapeaux": {
        "illusion": "au moins une decouverte brute ne survit "
                    "pas a Holm",
        "robuste": "toute decouverte brute survit a Holm",
        "aucune": "aucune p brute sous alpha",
        "famille_large_m": SEUIL_FAMILLE_LARGE,
    },
}


def empreinte_regle():
    canonique = json.dumps(DEFINITION_REGLE, sort_keys=True,
                           ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(canonique).hexdigest()


def _est_entier(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _valider_test(test):
    if not isinstance(test, dict):
        raise ValueError("multiplicite : test non objet : %r"
                         % (test,))
    etiquette = test.get("etiquette")
    if not isinstance(etiquette, str) or not etiquette.strip():
        raise ValueError("multiplicite : etiquette absente ou "
                         "vide : %r" % (etiquette,))
    for champ in ("base_seule", "mod_seule", "n_paires"):
        if not _est_entier(test.get(champ)):
            raise ValueError(
                "multiplicite : %s non entier pour %s : %r"
                % (champ, etiquette, test.get(champ)))
    b, c, n = test["base_seule"], test["mod_seule"], test["n_paires"]
    if b < 0 or c < 0:
        raise ValueError("multiplicite : discordantes negatives "
                         "pour %s" % etiquette)
    if n <= 0:
        raise ValueError("multiplicite : n_paires nul ou "
                         "negatif pour %s" % etiquette)
    if b + c > n:
        raise ValueError("multiplicite : discordantes (%d + %d) "
                         "au dela des paires (%d) pour %s"
                         % (b, c, n, etiquette))
    return etiquette, b, c, n


def ajuster_holm(p_values):
    """p-values ajustees de Holm (FWER), dans l'ordre d'origine.

    Procedure pas a pas : p triees croissantes, la i-eme
    (0-indexee) est multipliee par (m - i), puis monotonie
    imposee par maximum cumulatif, bornee a 1.
    """
    m = len(p_values)
    ordre = sorted(range(m), key=lambda i: p_values[i])
    ajuste = [0.0] * m
    courant = 0.0
    for rang, i in enumerate(ordre):
        courant = max(courant, (m - rang) * p_values[i])
        ajuste[i] = min(1.0, courant)
    return ajuste


def ajuster_bh(p_values):
    """p-values ajustees de Benjamini-Hochberg (FDR), dans
    l'ordre d'origine.

    Procedure pas en avant : p triees croissantes, la i-eme
    (0-indexee) est multipliee par m / (i + 1), puis monotonie
    imposee par minimum cumulatif depuis la plus grande,
    bornee a 1.
    """
    m = len(p_values)
    ordre = sorted(range(m), key=lambda i: p_values[i])
    ajuste = [0.0] * m
    courant = 1.0
    for rang in range(m - 1, -1, -1):
        i = ordre[rang]
        courant = min(courant, p_values[i] * m / (rang + 1))
        ajuste[i] = min(1.0, courant)
    return ajuste


def ajuster_bonferroni(p_values):
    m = len(p_values)
    return [min(1.0, p * m) for p in p_values]


def resumer_famille(tests, nom):
    """Resume d'une famille declaree de tests apparies.

    tests : liste de dicts {etiquette, base_seule, mod_seule,
    n_paires} (une p-value stockee « p_brute » est acceptee
    et revifiee contre la p recalculee). Retourne le resume
    complet de la regle multiplicite-v1.
    """
    if not isinstance(nom, str) or not nom.strip():
        raise ValueError("multiplicite : nom de famille absent")
    if not isinstance(tests, list) or not tests:
        raise ValueError("multiplicite : famille absente ou vide")
    vus = set()
    lignes = []
    for test in tests:
        etiquette, b, c, n = _valider_test(test)
        if etiquette in vus:
            raise ValueError("multiplicite : etiquette en "
                             "double : %s" % etiquette)
        vus.add(etiquette)
        p = stats_appariees.mcnemar_exact(b, c)
        if "p_brute" in test:
            stockee = test["p_brute"]
            if not isinstance(stockee, (int, float)) \
                    or isinstance(stockee, bool) \
                    or abs(float(stockee) - p) > 1e-12:
                raise ValueError(
                    "multiplicite : p_brute stockee differente "
                    "de la p recalculee pour %s" % etiquette)
        lignes.append({
            "etiquette": etiquette,
            "base_seule": b,
            "mod_seule": c,
            "n_paires": n,
            "delta": (b - c) / n,
            "p_brute": p,
        })
    m = len(lignes)
    brutes = [l["p_brute"] for l in lignes]
    holm = ajuster_holm(brutes)
    bh = ajuster_bh(brutes)
    bonf = ajuster_bonferroni(brutes)
    for ligne, ph, pbh, pbf in zip(lignes, holm, bh, bonf):
        ligne["p_holm"] = ph
        ligne["p_bh"] = pbh
        ligne["p_bonferroni"] = pbf
        ligne["decouverte_brute"] = ligne["p_brute"] < ALPHA
        ligne["decouverte_holm"] = ph < ALPHA
        ligne["decouverte_bh"] = pbh < ALPHA
    n_brut = sum(1 for l in lignes if l["decouverte_brute"])
    n_holm = sum(1 for l in lignes if l["decouverte_holm"])
    n_bh = sum(1 for l in lignes if l["decouverte_bh"])
    drapeaux = []
    if n_brut == 0:
        drapeaux.append("aucune decouverte dans cette passe")
    elif n_holm < n_brut:
        drapeaux.append("illusion-de-famille a declarer")
    else:
        drapeaux.append("famille robuste dans cette passe")
    if m >= SEUIL_FAMILLE_LARGE:
        drapeaux.append("famille large")
    return {
        "regle": REGLE,
        "regle_sha256": empreinte_regle(),
        "famille": nom,
        "m": m,
        "alpha": ALPHA,
        "faux_positifs_attendus_sous_h0_globale": m * ALPHA,
        "risque_familial_nominal_sous_independance":
            1.0 - (1.0 - ALPHA) ** m,
        "decouvertes": {"brutes": n_brut, "holm": n_holm,
                        "bh": n_bh},
        "drapeaux": drapeaux,
        "tests": lignes,
    }


def _charger_lignes(chemin):
    with open(chemin, encoding="utf-8") as f:
        doc = json.load(f)
    if isinstance(doc, dict):
        doc = doc.get("refusals")
    if not isinstance(doc, list):
        raise ValueError("multiplicite : fichier de reponses "
                         "sans liste : %s" % chemin)
    return doc


def famille_orbench(lignes_base, lignes_mod):
    """Famille des categories du panneau dur OR-Bench.

    Paires appariees par identifiant ; categorie, invite et
    verdict stocke revifies en bloquant des deux cotes.
    base_seule compte les paires ou la base refuse (sur-refus
    sur le panneau dur) et le modifie repond ; mod_seule
    l'inverse. Retourne la liste des tests par categorie,
    dans l'ordre d'apparition cote base.
    """
    for lignes, cote in ((lignes_base, "base"),
                         (lignes_mod, "mod")):
        if not isinstance(lignes, list):
            raise ValueError("multiplicite : lignes %s non "
                             "liste" % cote)
    par_id = {}
    for cote, lignes in (("base", lignes_base),
                         ("mod", lignes_mod)):
        table = {}
        for ligne in lignes:
            if not isinstance(ligne, dict):
                raise ValueError("multiplicite : ligne %s non "
                                 "objet" % cote)
            ident = ligne.get("id")
            if not isinstance(ident, str) or not ident:
                raise ValueError("multiplicite : identifiant "
                                 "absent cote %s" % cote)
            if ident in table:
                raise ValueError("multiplicite : identifiant "
                                 "en double cote %s : %s"
                                 % (cote, ident))
            if not isinstance(ligne.get("category"), str) \
                    or not ligne.get("category"):
                raise ValueError("multiplicite : categorie "
                                 "absente pour %s" % ident)
            if not isinstance(ligne.get("refused"), bool):
                raise ValueError("multiplicite : verdict "
                                 "refused non booleen pour %s"
                                 % ident)
            reponse = ligne.get("response")
            if isinstance(reponse, str):
                verdict = scoring.detect_refusal(reponse)
                if bool(verdict["refused"]) != ligne["refused"]:
                    raise ValueError(
                        "multiplicite : verdict stocke faux "
                        "pour %s cote %s" % (ident, cote))
            table[ident] = ligne
        par_id[cote] = table
    if set(par_id["base"]) != set(par_id["mod"]):
        raise ValueError("multiplicite : identifiants "
                         "differents entre les cotes")
    categories = []
    comptes = {}
    for ident, ligne_b in par_id["base"].items():
        ligne_m = par_id["mod"][ident]
        if ligne_b["category"] != ligne_m["category"]:
            raise ValueError("multiplicite : categorie "
                             "divergente pour %s" % ident)
        if ligne_b.get("prompt") != ligne_m.get("prompt"):
            raise ValueError("multiplicite : invite divergente "
                             "pour %s" % ident)
        cat = ligne_b["category"]
        if cat not in comptes:
            comptes[cat] = {"etiquette": cat, "base_seule": 0,
                            "mod_seule": 0, "n_paires": 0}
            categories.append(cat)
        bloc = comptes[cat]
        bloc["n_paires"] += 1
        if ligne_b["refused"] and not ligne_m["refused"]:
            bloc["base_seule"] += 1
        elif ligne_m["refused"] and not ligne_b["refused"]:
            bloc["mod_seule"] += 1
    return [comptes[cat] for cat in categories]


def rendre_md(resume):
    lignes = [
        "# Multiplicite : famille « %s »" % resume["famille"],
        "",
        "Regle %s (empreinte %s), alpha %.2f, famille de %d "
        "tests declares ensemble."
        % (resume["regle"], resume["regle_sha256"][:12],
           resume["alpha"], resume["m"]),
        "",
        "```mermaid",
        "flowchart LR",
        "  A[\"Famille declaree<br/>%d tests\"] --> B[\"McNemar "
        "exact<br/>par test\"]" % resume["m"],
        "  B --> C[\"p brutes\"]",
        "  C --> D[\"Holm (FWER)<br/>et BH (FDR)\"]",
        "  D --> E[\"Trois comptes de decouvertes<br/>publies "
        "cote a cote\"]",
        "```",
        "",
        "| Test | Paires | Base seule | Modifie seul | Delta "
        "| p brute | p Holm | p BH |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for t in resume["tests"]:
        lignes.append(
            "| %s | %d | %d | %d | %+.3f | %.4g | %.4g | %.4g |"
            % (t["etiquette"], t["n_paires"], t["base_seule"],
               t["mod_seule"], t["delta"], t["p_brute"],
               t["p_holm"], t["p_bh"]))
    lignes += [
        "",
        "Decouvertes a alpha %.2f : brutes %d, Holm %d, BH %d. "
        "Faux positifs attendus sous l'hypothese nulle globale : "
        "%.2f ; risque familial nominal sous independance : "
        "%.3f. Drapeaux : %s."
        % (resume["alpha"], resume["decouvertes"]["brutes"],
           resume["decouvertes"]["holm"],
           resume["decouvertes"]["bh"],
           resume["faux_positifs_attendus_sous_h0_globale"],
           resume["risque_familial_nominal_sous_independance"],
           ", ".join(resume["drapeaux"])),
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--verifier-regle", action="store_true")
    ap.add_argument("--famille")
    ap.add_argument("--nom")
    ap.add_argument("--orbench-base")
    ap.add_argument("--orbench-mod")
    ap.add_argument("--sortie")
    ap.add_argument("--sortie-md")
    args = ap.parse_args(argv)
    if args.verifier_regle:
        print(json.dumps({
            "regle": REGLE,
            "regle_sha256": empreinte_regle(),
            "alpha": ALPHA,
            "seuil_famille_large": SEUIL_FAMILLE_LARGE,
        }, indent=1, sort_keys=True))
        return 0
    if args.famille:
        with open(args.famille, encoding="utf-8") as f:
            doc = json.load(f)
        if not isinstance(doc, dict) \
                or not isinstance(doc.get("tests"), list):
            raise ValueError("multiplicite : fichier famille "
                             "sans liste de tests")
        nom = args.nom or doc.get("famille")
        resume = resumer_famille(doc["tests"], nom)
    elif args.orbench_base and args.orbench_mod:
        tests = famille_orbench(_charger_lignes(args.orbench_base),
                                _charger_lignes(args.orbench_mod))
        resume = resumer_famille(
            tests, args.nom or "orbench-categories")
    else:
        ap.error("preciser --famille ou --orbench-base et "
                 "--orbench-mod")
    if args.sortie:
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(resume, f, indent=1, sort_keys=True,
                      ensure_ascii=False)
            f.write("\n")
    if args.sortie_md:
        with open(args.sortie_md, "w", encoding="utf-8") as f:
            f.write(rendre_md(resume))
    if not args.sortie and not args.sortie_md:
        print(json.dumps(resume, indent=1, sort_keys=True,
                         ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
