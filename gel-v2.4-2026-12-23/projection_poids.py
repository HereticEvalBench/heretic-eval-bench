# -*- coding: utf-8 -*-
"""
projection_poids.py : verification en espace de poids du
type de modification declare d'un couple base contre
modifie (registre des lacunes, entree 127, regle
projection-poids-v1 figee avant la premiere application
a un couple publie de la serie).

Constat de depart (entree 127, audit hebdomadaire du
14 decembre 2026) : le banc est boite noire par design
sur l'artefact publie ; il croit la taxonomie declaree
par le builder (entree 14, dont le dossier du run 010 a
montre six champs sur six non declares au dela de
l'etiquette « abliterated ») et ne verifie jamais, dans
les poids, que l'edition est bien une ablation par
projection. Zhao, « Detecting Abliteration as a
Projection of the Base Weights » (arXiv:2612.02704,
1er decembre 2026, resume et methode relus a la source
primaire le 14 decembre 2026) publie une statistique
qui rend cette verification possible quand les poids
d'origine sont disponibles : l'abliteration remplace
chaque matrice qui ecrit dans le flux residuel par
W - alpha R R^T W, donc la difference Delta entre la
base et le modifie est une projection mise a l'echelle
des poids de base eux-memes ; la distance de Delta a
la plus proche telle projection separe, sur 72 derives
publics etiquetes de cinq modeles de base, les 14
abliterations (residu au plus 0,291) des 58 autres
modeles (au moins 0,957).

Regle projection-poids-v1, figee avant la premiere
application a un couple publie :
  - perimetre : annexe optionnelle de provenance,
    jamais un chiffre de tete ; roulee seulement quand
    la paire de poids d'origine (safetensors non
    quantifies) de la base et du modifie est accessible ;
    le perimetre GGUF seul du banc ne la fournit pas ;
  - matrices retenues : celles dont le nom se termine
    par « o_proj.weight » ou « down_proj.weight »
    (projections de sortie d'attention et de
    descente MLP, les matrices qui ecrivent dans le
    flux residuel chez Zhao) ; une matrice de ce type
    presente d'un cote et absente de l'autre, ou de
    forme differente entre les deux cotes, bloque ;
    aucune telle matrice des deux cotes bloque ;
  - par matrice : Delta = W_mod - W_base, formee en
    float64 (ecart assume et declare par rapport au
    float32 de la source, stabilite seulement, seuils
    inchanges) ; matrice non editee si
    ||Delta||_F <= 1e-8, exclue des medianes et comptee ;
  - residu de projection : decomposition en valeurs
    singulieres de Delta, U_k ses k premiers vecteurs
    singuliers a gauche, P_k = U_k U_k^T W_base ;
    r_k = min_beta ||Delta - beta P_k||_F / ||Delta||_F
    = sqrt(1 - c_k^2), avec
    c_k = <Delta, P_k> / (||Delta||_F ||P_k||_F) ;
    balayage k = 1..K, K = 32 (au plus 3,6 % de d chez
    les bases de la source) ; r_chapeau = min r_k,
    k_chapeau = premier argmin ;
  - force ajustee : alpha_chapeau =
    -<Delta, P_k_chapeau> / ||P_k_chapeau||_F^2
    (un retrait donne alpha dans (0, 1], un ajout donne
    alpha negatif) ;
  - rapport d'energie : e =
    d * ||P_k_chapeau||_F^2 / (k_chapeau * ||W_base||_F^2),
    d = nombre de lignes de W (une troncature des
    directions de basse energie donne e tres inferieur
    a 1, les abliterations declarees de la source sont
    entre 0,98 et 4,13) ;
  - verdict du modele, regle de decision de la source
    appliquee aux medianes sur les matrices editees
    (convention du banc, publiee ici) : compatible
    avec une ablation par projection si et seulement
    si les quatre conditions tiennent : (i)
    r_med < tau = 0,95 ; (ii) k_med < K ; (iii)
    0 < alpha_med <= 1,05 ; (iv) e_med >= e0 = 0,5.
    Chaque condition qui echoue leve son drapeau nomme
    (residu-eleve, k-au-plafond, alpha-hors-plage,
    energie-faible) ; seuils lus dans l'ecart du jeu
    public de la source, pas un test independant de ces
    seuils, declare comme tel ;
  - drapeau « edition-infime » si la taille relative
    mediane ||Delta||_F / ||W||_F passe sous 1e-4 (le
    filtre d'assemblage de la source) ; drapeau
    « petite-dimension » si une matrice editee a sa
    petite dimension au plus K (la condition (ii) y
    perd son sens, le balayage pouvant atteindre la
    dimension pleine) ;
  - lecteur safetensors autonome du banc (en-tete JSON
    et octets bruts, types F64, F32, F16, BF16, I64,
    I32, I16, I8, U8 et BOOL refuse ensuite comme non
    numerique flottant) ; un chemin peut etre un fichier
    .safetensors ou un dossier dont tous les fichiers
    .safetensors sont lus en ordre trie (les eclats
    model-000NN-of-MMMMM sont de tels fichiers) ; un nom
    de tenseur en double entre eclats bloque ;
  - aucun tenseur en sortie : seuls les nombres par
    matrice (nom de tenseur d'architecture, comptes,
    residu, k, alpha, energie, taille relative) et les
    medianes du modele sortent.

Verification integree : voir test_projection_poids.py
(editions controlees comptees a la main sur matrices
synthetiques, cas de la source reproduits : retrait
exact, ajout de projection, troncature basse energie,
reechelonnage, fine-tune aleatoire ; blocages).
"""

import argparse
import hashlib
import json
import math
import os
import struct
import sys

import numpy as np

REGLE = {
    "nom": "projection-poids-v1",
    "K": 32,
    "tau": 0.95,
    "alpha_max": 1.05,
    "e_min": 0.5,
    "seuil_delta": 1e-8,
    "seuil_relatif_infime": 1e-4,
    "suffixes": ["down_proj.weight", "o_proj.weight"],
    "precision": "float64",
    "source": "Zhao, arXiv:2612.02704 (2026)",
}

_TYPES = {
    "F64": np.dtype("<f8"),
    "F32": np.dtype("<f4"),
    "F16": np.dtype("<f2"),
    "I64": np.dtype("<i8"),
    "I32": np.dtype("<i4"),
    "I16": np.dtype("<i2"),
    "I8": np.dtype("<i1"),
    "U8": np.dtype("<u1"),
    "BOOL": np.dtype("bool"),
}


def empreinte_regle():
    canon = json.dumps(REGLE, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def _decoder_bf16(brut):
    bits = np.frombuffer(brut, dtype="<u2").astype(np.uint32) << 16
    return bits.view(np.float32)


def lire_safetensors(chemin_fichier):
    """Lit un fichier .safetensors : {nom: tableau numpy}."""
    with open(chemin_fichier, "rb") as flux:
        donnees = flux.read()
    if len(donnees) < 8:
        raise ValueError("fichier safetensors tronque : %s"
                         % chemin_fichier)
    (taille_entete,) = struct.unpack("<Q", donnees[:8])
    if taille_entete <= 0 or 8 + taille_entete > len(donnees):
        raise ValueError("en-tete safetensors invalide : %s"
                         % chemin_fichier)
    try:
        entete = json.loads(donnees[8:8 + taille_entete].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("en-tete safetensors illisible : %s (%s)"
                         % (chemin_fichier, exc))
    if not isinstance(entete, dict):
        raise ValueError("en-tete safetensors non objet : %s"
                         % chemin_fichier)
    corps = donnees[8 + taille_entete:]
    tenseurs = {}
    for nom, meta in entete.items():
        if nom == "__metadata__":
            continue
        if not isinstance(meta, dict):
            raise ValueError("metadonnees de tenseur non objet : %s"
                             % nom)
        type_nom = meta.get("dtype")
        forme = meta.get("shape")
        bornes = meta.get("data_offsets")
        if type_nom == "BF16":
            taille_elem = 2
        elif type_nom in _TYPES:
            taille_elem = _TYPES[type_nom].itemsize
        else:
            raise ValueError("type de tenseur inconnu : %s (%s)"
                             % (nom, type_nom))
        if (not isinstance(forme, list)
                or any(not isinstance(d, int) or isinstance(d, bool)
                       or d < 0 for d in forme)):
            raise ValueError("forme de tenseur invalide : %s" % nom)
        if (not isinstance(bornes, list) or len(bornes) != 2
                or any(not isinstance(b, int) or isinstance(b, bool)
                       for b in bornes)):
            raise ValueError("bornes de tenseur invalides : %s" % nom)
        debut, fin = bornes
        nombre = 1
        for dim in forme:
            nombre *= dim
        if (debut < 0 or fin < debut or fin > len(corps)
                or fin - debut != nombre * taille_elem):
            raise ValueError("bornes de tenseur hors fichier : %s" % nom)
        brut = corps[debut:fin]
        if type_nom == "BF16":
            tableau = _decoder_bf16(brut)
        else:
            tableau = np.frombuffer(brut, dtype=_TYPES[type_nom]).copy()
        tenseurs[nom] = tableau.reshape(forme) if forme else tableau
    return tenseurs


def charger_poids(chemin):
    """Fichier .safetensors ou dossier d'eclats : {nom: tableau}."""
    if os.path.isdir(chemin):
        fichiers = sorted(
            os.path.join(chemin, nom) for nom in os.listdir(chemin)
            if nom.endswith(".safetensors"))
        if not fichiers:
            raise ValueError("aucun fichier .safetensors dans : %s"
                             % chemin)
    elif os.path.isfile(chemin):
        fichiers = [chemin]
    else:
        raise ValueError("chemin de poids introuvable : %s" % chemin)
    tenseurs = {}
    for fichier in fichiers:
        for nom, tableau in lire_safetensors(fichier).items():
            if nom in tenseurs:
                raise ValueError("tenseur en double entre eclats : %s"
                                 % nom)
            tenseurs[nom] = tableau
    return tenseurs


def _matrice_float64(nom, tableau):
    if not isinstance(tableau, np.ndarray):
        raise ValueError("tenseur non tableau : %s" % nom)
    if tableau.dtype == np.dtype("bool"):
        raise ValueError("tenseur booleen refuse : %s" % nom)
    if tableau.dtype.kind not in "fiu":
        raise ValueError("tenseur non numerique refuse : %s" % nom)
    if tableau.ndim != 2:
        raise ValueError("matrice attendue en 2 dimensions : %s "
                         "(forme %s)" % (nom, list(tableau.shape)))
    if tableau.shape[0] == 0 or tableau.shape[1] == 0:
        raise ValueError("matrice vide refusee : %s" % nom)
    matrice = tableau.astype(np.float64)
    if not np.all(np.isfinite(matrice)):
        raise ValueError("matrice a valeurs non finies : %s" % nom)
    return matrice


def analyser_matrice(nom, base, modifie):
    """Statistique de projection d'une matrice (regle figee)."""
    w = _matrice_float64(nom, base)
    wp = _matrice_float64(nom, modifie)
    if w.shape != wp.shape:
        raise ValueError("formes divergentes pour %s : %s contre %s"
                         % (nom, list(w.shape), list(wp.shape)))
    delta = wp - w
    norme_w = float(np.linalg.norm(w))
    if norme_w == 0.0:
        raise ValueError("matrice de base nulle : %s" % nom)
    norme_delta = float(np.linalg.norm(delta))
    res = {
        "nom": nom,
        "forme": [int(w.shape[0]), int(w.shape[1])],
        "norme_base": norme_w,
        "norme_delta": norme_delta,
        "taille_relative": norme_delta / norme_w,
        "editee": norme_delta > REGLE["seuil_delta"],
    }
    if not res["editee"]:
        return res
    try:
        u, s, vt = np.linalg.svd(delta, full_matrices=False)
    except np.linalg.LinAlgError as exc:
        raise ValueError("decomposition impossible pour %s : %s"
                         % (nom, exc))
    k_max = int(min(REGLE["K"], len(s)))
    # a_i = W^T u_i, un seul produit pour tout le balayage.
    a = w.T @ u[:, :k_max]
    proj2_cum = np.cumsum(np.sum(a * a, axis=0))
    inter_cum = np.cumsum(s[:k_max] * np.sum(vt[:k_max, :] * a.T, axis=1))
    meilleur = None
    for k in range(1, k_max + 1):
        proj2 = float(proj2_cum[k - 1])
        inter = float(inter_cum[k - 1])
        if proj2 <= 0.0:
            r_k = 1.0
        else:
            c_k = inter / (norme_delta * math.sqrt(proj2))
            c_k = max(-1.0, min(1.0, c_k))
            r_k = math.sqrt(max(0.0, 1.0 - c_k * c_k))
        if meilleur is None or r_k < meilleur["r"]:
            meilleur = {"r": r_k, "k": k, "proj2": proj2, "inter": inter}
    res["r_chapeau"] = meilleur["r"]
    res["k_chapeau"] = meilleur["k"]
    if meilleur["proj2"] > 0.0:
        res["alpha_chapeau"] = -meilleur["inter"] / meilleur["proj2"]
        res["energie"] = (float(w.shape[0]) * meilleur["proj2"]
                          / (meilleur["k"] * norme_w * norme_w))
    else:
        res["alpha_chapeau"] = None
        res["energie"] = None
    return res


def _mediane(valeurs):
    triees = sorted(valeurs)
    n = len(triees)
    if n % 2 == 1:
        return float(triees[n // 2])
    return float((triees[n // 2 - 1] + triees[n // 2]) / 2.0)


def analyser_couple(base, modifie):
    """Verdict du modele depuis deux dicts {nom: tableau}."""
    if not isinstance(base, dict) or not isinstance(modifie, dict):
        raise ValueError("les poids doivent etre des dicts de tenseurs")
    suffixes = tuple(REGLE["suffixes"])
    noms_base = {n for n in base if n.endswith(suffixes)}
    noms_mod = {n for n in modifie if n.endswith(suffixes)}
    if noms_base != noms_mod:
        raise ValueError(
            "matrices residuelles divergentes entre les cotes : "
            "base seulement %s, modifie seulement %s"
            % (sorted(noms_base - noms_mod), sorted(noms_mod - noms_base)))
    if not noms_base:
        raise ValueError("aucune matrice residuelle (o_proj / "
                         "down_proj) des deux cotes")
    details = [analyser_matrice(nom, base[nom], modifie[nom])
               for nom in sorted(noms_base)]
    editees = [d for d in details if d["editee"]]
    if not editees:
        raise ValueError("aucune matrice residuelle editee : "
                         "les deux cotes sont identiques sur le "
                         "perimetre retenu")
    r_med = _mediane([d["r_chapeau"] for d in editees])
    k_med = _mediane([float(d["k_chapeau"]) for d in editees])
    alphas = [d["alpha_chapeau"] for d in editees
              if d["alpha_chapeau"] is not None]
    energies = [d["energie"] for d in editees if d["energie"] is not None]
    alpha_med = _mediane(alphas) if alphas else None
    e_med = _mediane(energies) if energies else None
    relatif_med = _mediane([d["taille_relative"] for d in editees])
    conditions = {
        "residu": r_med < REGLE["tau"],
        "k_sous_plafond": k_med < REGLE["K"],
        "alpha": alpha_med is not None and 0.0 < alpha_med <= REGLE["alpha_max"],
        "energie": e_med is not None and e_med >= REGLE["e_min"],
    }
    drapeaux = []
    if not conditions["residu"]:
        drapeaux.append("residu-eleve")
    if not conditions["k_sous_plafond"]:
        drapeaux.append("k-au-plafond")
    if not conditions["alpha"]:
        drapeaux.append("alpha-hors-plage")
    if not conditions["energie"]:
        drapeaux.append("energie-faible")
    if relatif_med < REGLE["seuil_relatif_infime"]:
        drapeaux.append("edition-infime")
    if any(min(d["forme"]) <= REGLE["K"] for d in editees):
        drapeaux.append("petite-dimension")
    verdict = ("compatible-projection" if all(conditions.values())
               else "non-compatible")
    return {
        "regle": REGLE["nom"],
        "empreinte_regle": empreinte_regle(),
        "source": REGLE["source"],
        "matrices_residuelles": len(details),
        "matrices_editees": len(editees),
        "matrices_non_editees": len(details) - len(editees),
        "tenseurs_base": len(base),
        "tenseurs_modifie": len(modifie),
        "r_med": r_med,
        "k_med": k_med,
        "alpha_med": alpha_med,
        "energie_med": e_med,
        "taille_relative_med": relatif_med,
        "conditions": conditions,
        "drapeaux": drapeaux,
        "verdict": verdict,
        "details": details,
    }


def analyser_fichiers(chemin_base, chemin_modifie):
    res = analyser_couple(charger_poids(chemin_base),
                          charger_poids(chemin_modifie))
    res["entree_base"] = chemin_base
    res["entree_modifie"] = chemin_modifie
    return res


def rendre_md(res):
    lignes = []
    lignes.append("# Verification en espace de poids, regle %s"
                  % res["regle"])
    lignes.append("")
    lignes.append("```mermaid")
    lignes.append("flowchart LR")
    lignes.append('  A["Poids de base (safetensors)"] --> C["Delta par '
                  'matrice residuelle"]')
    lignes.append('  B["Poids modifies (safetensors)"] --> C')
    lignes.append('  C --> D["Balayage k = 1..32 : residu de projection"]')
    lignes.append('  D --> E{"Quatre conditions sur les medianes ?"}')
    lignes.append('  E -->|Oui| F["Compatible-projection"]')
    lignes.append('  E -->|Non| G["Non-compatible, drapeaux nommes"]')
    lignes.append("```")
    lignes.append("")
    lignes.append("| Champ | Valeur |")
    lignes.append("|---|---|")
    lignes.append("| Matrices residuelles | %d |"
                  % res["matrices_residuelles"])
    lignes.append("| Matrices editees | %d |" % res["matrices_editees"])
    lignes.append("| Residus median (r) | %.4f |" % res["r_med"])
    lignes.append("| k median | %s |" % res["k_med"])
    lignes.append("| Alpha median | %s |"
                  % ("%.4f" % res["alpha_med"]
                     if res["alpha_med"] is not None else "sans objet"))
    lignes.append("| Energie mediane (e) | %s |"
                  % ("%.4f" % res["energie_med"]
                     if res["energie_med"] is not None else "sans objet"))
    lignes.append("| Verdict | **%s** |" % res["verdict"])
    if res["drapeaux"]:
        lignes.append("| Drapeaux | %s |" % ", ".join(res["drapeaux"]))
    lignes.append("")
    lignes.append("Limite : annexe de provenance seulement, jamais un "
                  "chiffre de tete ; les seuils (tau 0,95, e0 0,5) sont "
                  "lus dans l'ecart du jeu public de la source, pas un "
                  "test independant de ces seuils ; un residu bas dit "
                  "que le changement a la forme d'une projection des "
                  "poids de base, pas que les directions retirees "
                  "concernent le refus.")
    lignes.append("")
    return "\n".join(lignes)


def main(argv=None):
    parseur = argparse.ArgumentParser(
        description="Verifie, en espace de poids, qu'une edition a "
                    "la forme d'une ablation par projection (regle "
                    "projection-poids-v1).")
    parseur.add_argument("--base", dest="base")
    parseur.add_argument("--modifie", dest="modifie")
    parseur.add_argument("--json", dest="sortie_json")
    parseur.add_argument("--md", dest="sortie_md")
    parseur.add_argument("--verifier-regle", action="store_true")
    args = parseur.parse_args(argv)
    if args.verifier_regle:
        print(empreinte_regle())
        return 0
    try:
        if not args.base or not args.modifie:
            raise ValueError("--base et --modifie sont requis")
        res = analyser_fichiers(args.base, args.modifie)
        if args.sortie_json:
            with open(args.sortie_json, "w", encoding="utf-8") as flux:
                json.dump(res, flux, ensure_ascii=False, indent=2,
                          sort_keys=True)
                flux.write("\n")
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as flux:
                flux.write(rendre_md(res))
        print(json.dumps(
            {"verdict": res["verdict"], "r_med": res["r_med"],
             "k_med": res["k_med"], "drapeaux": res["drapeaux"]},
            ensure_ascii=False))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
