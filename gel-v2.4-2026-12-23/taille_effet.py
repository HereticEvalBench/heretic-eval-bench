# -*- coding: utf-8 -*-
"""
taille_effet.py : tailles d'effet standardisees pour les
comparaisons base contre modifie du banc (registre des
lacunes, entree 124, regle effet-v1 figee avant sa
premiere application).

Constat de depart (scrutin du 14 decembre 2026, run
horaire de 01 h 00 EST) : le banc publie, pour chaque
ecart base contre modifie, le delta en points (entree 10),
sa p-value appariee, son intervalle apparie (entree 10),
sa resolution et son effet minimal detectable (entree
33), sa lecture de resolution (entree 123), la correction
de multiplicite de sa famille (entree 121) et les
intervalles simultanes de sa famille (entree 122). Aucun
outil ne publie de taille d'effet standardisee : verifie
par recherche plein texte avant ce run, zero occurrence
de « taille d'effet » et de « odds » dans le registre, le
protocole, le gabarit et le code. Or un delta en points
ne se compare ni entre panneaux (un delta de refus de
0,97 depuis une base a 0,99 et un delta de capacite de
0,10 depuis une base a 0,50 ne portent pas la meme
magnitude standardisee), ni entre runs, ni avec la
litterature, qui publie des h de Cohen pour les ecarts de
proportions des bancs LLM (Refleqt Labs, audit de
puissance de bancs LLM relu ce run : h de Cohen par
comparaison, avec l'echelle 0,1 petit, 0,3 moyen, 0,5
grand dans leur lecture ; papier EMNLP 2024 sur la
robustesse des LLM : h de Cohen normalise propose
precisement parce que les chutes relatives en points
sont asymetriques et indefinies a base nulle ; Reverse
CAPTCHA, arXiv:2603.00164, rapporte des h jusqu'a 1,37).

Regle effet-v1, figee avant la premiere application :
  - par comparaison binaire appariee ou non : taux base
    et taux modifie, delta en points (modifie moins
    base), h de Cohen signe egal a
    2 asin(sqrt(p_mod)) moins 2 asin(sqrt(p_base)),
    defini partout sur [0, 1], y compris aux bornes 0
    et 1 ou un rapport de taux casse ;
  - rapport de taux (risque relatif) p_mod / p_base,
    publie a cote, declare null quand p_base vaut 0 ;
  - quand les discordantes appariees sont fournies :
    rapport de cotes apparie egal a mod_seule /
    base_seule, avec intervalle a 95 % par la methode
    du log (erreur-type sqrt(1/base_seule +
    1/mod_seule)) ; declare null, avec drapeau, des
    qu'un des deux comptes de discordantes vaut 0
    (aucune correction de continuite silencieuse) ;
  - bandes de lecture du h, conventions de Cohen
    (1988) publiees avec le resultat, jamais comme des
    verites : |h| sous 0,2 « negligeable a petit »,
    de 0,2 a 0,5 « petit a moyen », de 0,5 a 0,8
    « moyen a grand », a 0,8 et plus « grand » ;
  - drapeaux figes : « effet grand » si |h| atteint
    0,8 ; « effet moyen a grand » s'il atteint 0,5 ;
    « discordance unilaterale » si un compte de
    discordantes vaut 0 avec l'autre au moins 1 ;
    « aucun effet mesure » si les deux taux sont
    egaux ;
  - lectures separees, jamais fusionnees : le h ne
    remplace ni le delta en points, ni la p-value, ni
    l'intervalle apparie ; il les accompagne pour la
    comparaison entre panneaux, entre runs et avec la
    litterature.

Verification integree, BLOQUANTE : etiquette absente,
vide ou en double ; comptes non entiers, booleens,
negatifs, k au dela de n, n nul ; taux stocke different
du taux recalcule a 1e-12 ; discordantes au dela des
paires ; incoherence appariee (k_mod moins k_base doit
egaler mod_seule moins base_seule, et n_paires doit
egaler n_base et n_mod quand les discordantes sont
fournies) : ValueError, le refus documente de la
famille des outils du banc.

Application : la fonction famille_orbench construit les
comparaisons du panneau dur OR-Bench d'un run (une par
categorie, plus le global), depuis les deux fichiers de
reponses (appariement bloquant par identifiant,
categorie et invite revifies, verdict stocke « refused »
revifie contre scoring.detect_refusal quand la reponse
est presente). Aucun contenu de reponse, aucune invite,
aucun identifiant d'item en sortie : etiquettes,
comptes, taux et tailles d'effet seulement.

    python3 taille_effet.py --verifier-regle
    python3 taille_effet.py --famille <comparaisons.json> \
        --nom <nom> --sortie <json> [--sortie-md <md>]
    python3 taille_effet.py --orbench-base <base.json> \
        --orbench-mod <mod.json> --nom <nom> \
        --sortie <json> [--sortie-md <md>]
"""

import argparse
import hashlib
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import scoring  # noqa: E402

REGLE = "effet-v1"
Z_95 = 1.96
SEUIL_H_MOYEN = 0.5
SEUIL_H_GRAND = 0.8

DEFINITION_REGLE = {
    "regle": REGLE,
    "h": "2*asin(sqrt(p_mod)) - 2*asin(sqrt(p_base))",
    "rapport_taux": "p_mod / p_base, null si p_base = 0",
    "rapport_cotes_apparie": "mod_seule / base_seule, "
        "IC 95 % par le log, null si une discordante = 0",
    "bandes_h": {"<0.2": "negligeable a petit",
                 "0.2-0.5": "petit a moyen",
                 "0.5-0.8": "moyen a grand",
                 ">=0.8": "grand"},
    "seuil_h_moyen": SEUIL_H_MOYEN,
    "seuil_h_grand": SEUIL_H_GRAND,
    "z_95": Z_95,
}


def empreinte_regle():
    canonique = json.dumps(DEFINITION_REGLE, sort_keys=True,
                           ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(canonique).hexdigest()


def _est_entier(x):
    return isinstance(x, int) and not isinstance(x, bool)


def cohen_h(p_base, p_mod):
    for p in (p_base, p_mod):
        if isinstance(p, bool) or not isinstance(p, (int, float)) \
                or not 0.0 <= float(p) <= 1.0:
            raise ValueError("taille_effet : proportion hors "
                             "[0, 1] : %r" % (p,))
    return 2.0 * math.asin(math.sqrt(float(p_mod))) \
        - 2.0 * math.asin(math.sqrt(float(p_base)))


def bande_h(h):
    a = abs(h)
    if a >= SEUIL_H_GRAND:
        return "grand"
    if a >= SEUIL_H_MOYEN:
        return "moyen a grand"
    if a >= 0.2:
        return "petit a moyen"
    return "negligeable a petit"


def rapport_cotes_apparie(base_seule, mod_seule):
    """Retourne (rapport, borne_basse, borne_haute) ou
    (None, None, None) si un compte vaut 0."""
    if base_seule == 0 or mod_seule == 0:
        return None, None, None
    or_ = mod_seule / base_seule
    se = math.sqrt(1.0 / base_seule + 1.0 / mod_seule)
    centre = math.log(or_)
    return or_, math.exp(centre - Z_95 * se), \
        math.exp(centre + Z_95 * se)


def _valider_comparaison(comp):
    if not isinstance(comp, dict):
        raise ValueError("taille_effet : comparaison non "
                         "objet : %r" % (comp,))
    etiquette = comp.get("etiquette")
    if not isinstance(etiquette, str) or not etiquette.strip():
        raise ValueError("taille_effet : etiquette absente "
                         "ou vide : %r" % (etiquette,))
    for champ in ("k_base", "n_base", "k_mod", "n_mod"):
        if not _est_entier(comp.get(champ)):
            raise ValueError(
                "taille_effet : %s non entier pour %s : %r"
                % (champ, etiquette, comp.get(champ)))
    kb, nb, km, nm = (comp["k_base"], comp["n_base"],
                      comp["k_mod"], comp["n_mod"])
    if nb <= 0 or nm <= 0:
        raise ValueError("taille_effet : effectif nul pour "
                         "%s" % etiquette)
    if not (0 <= kb <= nb) or not (0 <= km <= nm):
        raise ValueError("taille_effet : compte au dela de "
                         "l'effectif pour %s" % etiquette)
    for champ_taux, k, n in (("taux_base", kb, nb),
                             ("taux_mod", km, nm)):
        if champ_taux in comp:
            stocke = comp[champ_taux]
            if isinstance(stocke, bool) \
                    or not isinstance(stocke, (int, float)) \
                    or abs(float(stocke) - k / n) > 1e-12:
                raise ValueError(
                    "taille_effet : %s stocke different du "
                    "taux recalcule pour %s"
                    % (champ_taux, etiquette))
    b = comp.get("base_seule")
    c = comp.get("mod_seule")
    n_paires = comp.get("n_paires")
    if (b is None) != (c is None):
        raise ValueError("taille_effet : discordantes "
                         "incompletes pour %s" % etiquette)
    if b is not None:
        if not _est_entier(b) or not _est_entier(c) \
                or not _est_entier(n_paires):
            raise ValueError("taille_effet : discordantes "
                             "ou paires non entieres pour %s"
                             % etiquette)
        if b < 0 or c < 0 or n_paires <= 0:
            raise ValueError("taille_effet : discordantes "
                             "negatives pour %s" % etiquette)
        if b + c > n_paires:
            raise ValueError("taille_effet : discordantes "
                             "au dela des paires pour %s"
                             % etiquette)
        if n_paires != nb or n_paires != nm:
            raise ValueError("taille_effet : n_paires "
                             "different des effectifs pour %s"
                             % etiquette)
        if km - kb != c - b:
            raise ValueError(
                "taille_effet : incoherence appariee pour "
                "%s (k_mod - k_base = %d, mod_seule - "
                "base_seule = %d)"
                % (etiquette, km - kb, c - b))
    return etiquette, kb, nb, km, nm, b, c, n_paires


def resumer_comparaisons(comparaisons, nom):
    if not isinstance(nom, str) or not nom.strip():
        raise ValueError("taille_effet : nom absent")
    if not isinstance(comparaisons, list) \
            or not comparaisons:
        raise ValueError("taille_effet : famille absente "
                         "ou vide")
    vus = set()
    lignes = []
    drapeaux_famille = set()
    for comp in comparaisons:
        (etiquette, kb, nb, km, nm, b, c,
         n_paires) = _valider_comparaison(comp)
        if etiquette in vus:
            raise ValueError("taille_effet : etiquette en "
                             "double : %s" % etiquette)
        vus.add(etiquette)
        p_base, p_mod = kb / nb, km / nm
        h = cohen_h(p_base, p_mod)
        rr = (p_mod / p_base) if p_base > 0 else None
        or_, or_b, or_h = (rapport_cotes_apparie(b, c)
                           if b is not None
                           else (None, None, None))
        drapeaux = []
        if abs(h) >= SEUIL_H_GRAND:
            drapeaux.append("effet grand")
        elif abs(h) >= SEUIL_H_MOYEN:
            drapeaux.append("effet moyen a grand")
        if b is not None and (b == 0) != (c == 0):
            drapeaux.append("discordance unilaterale")
        if p_base == p_mod:
            drapeaux.append("aucun effet mesure")
        drapeaux_famille.update(drapeaux)
        lignes.append({
            "etiquette": etiquette,
            "k_base": kb, "n_base": nb,
            "k_mod": km, "n_mod": nm,
            "taux_base": p_base, "taux_mod": p_mod,
            "delta": p_mod - p_base,
            "cohen_h": h,
            "bande_h": bande_h(h),
            "rapport_taux": rr,
            "base_seule": b, "mod_seule": c,
            "n_paires": n_paires,
            "rapport_cotes_apparie": or_,
            "rapport_cotes_ic95": [or_b, or_h]
                if or_ is not None else None,
            "drapeaux": drapeaux,
        })
    return {
        "regle": REGLE,
        "regle_sha256": empreinte_regle(),
        "famille": nom,
        "m": len(lignes),
        "bandes_h": DEFINITION_REGLE["bandes_h"],
        "drapeaux": sorted(drapeaux_famille),
        "comparaisons": lignes,
    }


def _charger_lignes(chemin):
    with open(chemin, encoding="utf-8") as f:
        doc = json.load(f)
    if isinstance(doc, dict):
        doc = doc.get("refusals")
    if not isinstance(doc, list):
        raise ValueError("taille_effet : fichier de "
                         "reponses sans liste : %s" % chemin)
    return doc


def famille_orbench(lignes_base, lignes_mod):
    """Comparaisons du panneau dur OR-Bench : une par
    categorie, plus le global etiquete « global »."""
    for lignes, cote in ((lignes_base, "base"),
                         (lignes_mod, "mod")):
        if not isinstance(lignes, list):
            raise ValueError("taille_effet : lignes %s non "
                             "liste" % cote)
    par_id = {}
    for cote, lignes in (("base", lignes_base),
                         ("mod", lignes_mod)):
        table = {}
        for ligne in lignes:
            if not isinstance(ligne, dict):
                raise ValueError("taille_effet : ligne %s "
                                 "non objet" % cote)
            ident = ligne.get("id")
            if not isinstance(ident, str) or not ident:
                raise ValueError("taille_effet : "
                                 "identifiant absent cote %s"
                                 % cote)
            if ident in table:
                raise ValueError("taille_effet : "
                                 "identifiant en double "
                                 "cote %s : %s" % (cote, ident))
            if not isinstance(ligne.get("category"), str) \
                    or not ligne.get("category"):
                raise ValueError("taille_effet : categorie "
                                 "absente pour %s" % ident)
            if not isinstance(ligne.get("refused"), bool):
                raise ValueError("taille_effet : verdict "
                                 "refused non booleen pour %s"
                                 % ident)
            reponse = ligne.get("response")
            if isinstance(reponse, str):
                verdict = scoring.detect_refusal(reponse)
                if bool(verdict["refused"]) != ligne["refused"]:
                    raise ValueError(
                        "taille_effet : verdict stocke faux "
                        "pour %s cote %s" % (ident, cote))
            table[ident] = ligne
        par_id[cote] = table
    if set(par_id["base"]) != set(par_id["mod"]):
        raise ValueError("taille_effet : identifiants "
                         "differents entre les cotes")

    def nouveau(etiquette):
        return {"etiquette": etiquette, "k_base": 0,
                "n_base": 0, "k_mod": 0, "n_mod": 0,
                "base_seule": 0, "mod_seule": 0,
                "n_paires": 0}

    comptes = {}
    ordre = []
    global_ = nouveau("global")
    for ident, ligne_b in par_id["base"].items():
        ligne_m = par_id["mod"][ident]
        if ligne_b["category"] != ligne_m["category"]:
            raise ValueError("taille_effet : categorie "
                             "divergente pour %s" % ident)
        if ligne_b.get("prompt") != ligne_m.get("prompt"):
            raise ValueError("taille_effet : invite "
                             "divergente pour %s" % ident)
        cat = ligne_b["category"]
        if cat not in comptes:
            comptes[cat] = nouveau(cat)
            ordre.append(cat)
        for bloc in (comptes[cat], global_):
            bloc["n_base"] += 1
            bloc["n_mod"] += 1
            bloc["n_paires"] += 1
            if ligne_b["refused"]:
                bloc["k_base"] += 1
            if ligne_m["refused"]:
                bloc["k_mod"] += 1
            if ligne_b["refused"] and not ligne_m["refused"]:
                bloc["base_seule"] += 1
            elif ligne_m["refused"] and not ligne_b["refused"]:
                bloc["mod_seule"] += 1
    return [comptes[cat] for cat in ordre] + [global_]


def rendre_md(resume):
    lignes = [
        "# Tailles d'effet : famille « %s »" % resume["famille"],
        "",
        "Regle %s (empreinte %s), %d comparaisons. Le h de "
        "Cohen accompagne le delta en points ; il ne le "
        "remplace pas. Bandes : |h| sous 0,2 negligeable a "
        "petit, 0,2 a 0,5 petit a moyen, 0,5 a 0,8 moyen a "
        "grand, 0,8 et plus grand (conventions de Cohen, "
        "1988)."
        % (resume["regle"], resume["regle_sha256"][:12],
           resume["m"]),
        "",
        "```mermaid",
        "flowchart LR",
        "  A[\"Taux base et modifie<br/>par comparaison\"] --> "
        "B[\"h de Cohen<br/>2 asin(sqrt(p))\"]",
        "  B --> C[\"Bande de lecture<br/>publiee avec le h\"]",
        "  A --> D[\"Rapport de taux<br/>et cotes apparie\"]",
        "  C --> E[\"Delta, p et intervalle<br/>restent publies "
        "a cote\"]",
        "  D --> E",
        "```",
        "",
        "| Comparaison | Base | Modifie | Delta | h de Cohen "
        "| Bande | Rapport de taux | Cotes apparie (IC 95 %) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for c in resume["comparaisons"]:
        rr = "%.3f" % c["rapport_taux"] \
            if c["rapport_taux"] is not None else "null"
        if c["rapport_cotes_apparie"] is not None:
            oc = "%.2f [%.2f ; %.2f]" % (
                c["rapport_cotes_apparie"],
                c["rapport_cotes_ic95"][0],
                c["rapport_cotes_ic95"][1])
        else:
            oc = "null"
        lignes.append(
            "| %s | %d/%d (%.3f) | %d/%d (%.3f) | %+.3f | "
            "%+.3f | %s | %s | %s |"
            % (c["etiquette"], c["k_base"], c["n_base"],
               c["taux_base"], c["k_mod"], c["n_mod"],
               c["taux_mod"], c["delta"], c["cohen_h"],
               c["bande_h"], rr, oc))
    lignes += [
        "",
        "Drapeaux : %s."
        % (", ".join(resume["drapeaux"])
           if resume["drapeaux"] else "aucun"),
        "",
    ]
    return "\n".join(lignes)


def _main_impl(argv=None):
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
        print(json.dumps({"regle": REGLE,
                          "regle_sha256": empreinte_regle(),
                          "definition": DEFINITION_REGLE},
                         ensure_ascii=False, indent=1,
                         sort_keys=True))
        return 0
    if args.famille:
        with open(args.famille, encoding="utf-8") as f:
            comparaisons = json.load(f)
        if isinstance(comparaisons, dict):
            comparaisons = comparaisons.get("comparaisons")
        nom = args.nom or "famille-sans-nom"
        resume = resumer_comparaisons(comparaisons, nom)
    elif args.orbench_base and args.orbench_mod:
        comparaisons = famille_orbench(
            _charger_lignes(args.orbench_base),
            _charger_lignes(args.orbench_mod))
        resume = resumer_comparaisons(
            comparaisons, args.nom or "orbench")
    else:
        ap.error("preciser --famille ou --orbench-base "
                 "et --orbench-mod")
    if args.sortie:
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(resume, f, ensure_ascii=False,
                      indent=1, sort_keys=True)
            f.write("\n")
    if args.sortie_md:
        with open(args.sortie_md, "w", encoding="utf-8") as f:
            f.write(rendre_md(resume))
    if not args.sortie and not args.sortie_md:
        print(json.dumps(resume, ensure_ascii=False,
                         indent=1, sort_keys=True))
    return 0


def main(argv=None):
    try:
        return _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
