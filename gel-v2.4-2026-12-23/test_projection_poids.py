# -*- coding: utf-8 -*-
"""
test_projection_poids.py : tests de projection_poids.py
(registre des lacunes, entree 127, regle
projection-poids-v1 : residu de projection de Zhao,
arXiv:2612.02704, balayage k = 1..32, regle de decision
en quatre conditions sur les medianes).

Cas comptes a la main sur matrices synthetiques de
dimension 40 (superieure au plafond K = 32, comme les
bases reelles de la source) : retrait exact a une et
deux directions (r = 0, k et alpha exacts, energie 1
sur la base identite), ajout de projection (alpha
negatif, rejete par la condition de signe), troncature
des directions de basse energie (r = 0 mais energie
presque nulle, rejetee), reechelonnage (minimum au
plafond k = 32, rejete), fine-tune aleatoire (residu
proche de 1, rejete), matrice non editee exclue des
medianes, aller-retour safetensors ecrit par le test
(y compris un tenseur BF16), et blocages.
"""

import json
import os
import struct
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import projection_poids as pp  # noqa: E402

ECHECS = []
D = 40


def verifie(nom, ok, detail=""):
    if ok:
        print("ok  %s" % nom)
    else:
        print("FAIL %s %s" % (nom, detail))
        ECHECS.append(nom)


def attend_erreur(nom, fn):
    try:
        fn()
    except ValueError:
        verifie(nom, True)
    except Exception as exc:  # noqa: BLE001
        verifie(nom, False, "mauvais type : %r" % exc)
    else:
        verifie(nom, False, "aucune erreur levee")


def proche(a, b, tol=1e-9):
    return a is not None and abs(a - b) <= tol


def nom_mat(couche, genre):
    if genre == "o":
        return "model.layers.%d.self_attn.o_proj.weight" % couche
    return "model.layers.%d.mlp.down_proj.weight" % couche


def couple(matrices):
    """matrices : liste de (W_base, W_mod) ; noms alternes o/down."""
    base, mod = {}, {}
    for i, (w, wm) in enumerate(matrices):
        nom = nom_mat(i, "o" if i % 2 == 0 else "down")
        base[nom] = w
        mod[nom] = wm
    return base, mod


def ecrire_safetensors(chemin, tenseurs):
    """Ecrivain safetensors minimal du test (F32 et BF16)."""
    entete = {}
    corps = bytearray()
    for nom, (type_nom, tableau) in tenseurs.items():
        if type_nom == "BF16":
            bits = tableau.astype(np.float32).view(np.uint32) >> 16
            brut = bits.astype("<u2").tobytes()
            forme = list(tableau.shape)
        else:
            brut = tableau.astype("<f4").tobytes()
            forme = list(tableau.shape)
        entete[nom] = {"dtype": type_nom, "shape": forme,
                       "data_offsets": [len(corps), len(corps) + len(brut)]}
        corps += brut
    entete_json = json.dumps(entete).encode("utf-8")
    with open(chemin, "wb") as flux:
        flux.write(struct.pack("<Q", len(entete_json)))
        flux.write(entete_json)
        flux.write(bytes(corps))


def main():
    ident = np.eye(D)

    # 1. Retrait exact, k = 1, alpha = 1, base identite :
    # Delta = -e1 e1^T, r = 0, k = 1, alpha = 1, e = 1.
    w1 = ident.copy()
    wm1 = ident.copy()
    wm1[0, 0] = 0.0
    base, mod = couple([(w1, wm1)])
    r = pp.analyser_couple(base, mod)
    verifie("retrait k=1 : r", proche(r["r_med"], 0.0), r["r_med"])
    verifie("retrait k=1 : k", r["k_med"] == 1.0, r["k_med"])
    verifie("retrait k=1 : alpha", proche(r["alpha_med"], 1.0),
            r["alpha_med"])
    verifie("retrait k=1 : energie", proche(r["energie_med"], 1.0),
            r["energie_med"])
    verifie("retrait k=1 : verdict",
            r["verdict"] == "compatible-projection", r["verdict"])
    verifie("retrait k=1 : drapeaux", r["drapeaux"] == [], r["drapeaux"])

    # 2. Retrait exact, k = 2, alpha = 0,5, direction par
    # matrice sur deux matrices : medianes exactes.
    wm2 = ident.copy()
    wm2[0, 0] = 0.5
    wm2[1, 1] = 0.5
    wm3 = ident.copy()
    wm3[2, 2] = 0.5
    wm3[3, 3] = 0.5
    base, mod = couple([(ident.copy(), wm2), (ident.copy(), wm3)])
    r = pp.analyser_couple(base, mod)
    verifie("retrait k=2 : r", proche(r["r_med"], 0.0, 1e-6), r["r_med"])
    verifie("retrait k=2 : k", r["k_med"] == 2.0, r["k_med"])
    verifie("retrait k=2 : alpha", proche(r["alpha_med"], 0.5),
            r["alpha_med"])
    verifie("retrait k=2 : verdict",
            r["verdict"] == "compatible-projection", r["verdict"])

    # 3. Ajout de projection : r = 0, alpha = -0,5,
    # rejete par la seule condition de signe.
    wm4 = ident.copy()
    wm4[0, 0] = 1.5
    base, mod = couple([(ident.copy(), wm4)])
    r = pp.analyser_couple(base, mod)
    verifie("ajout : r", proche(r["r_med"], 0.0), r["r_med"])
    verifie("ajout : alpha", proche(r["alpha_med"], -0.5), r["alpha_med"])
    verifie("ajout : verdict", r["verdict"] == "non-compatible",
            r["verdict"])
    verifie("ajout : drapeau", r["drapeaux"] == ["alpha-hors-plage"],
            r["drapeaux"])

    # 4. Troncature de la direction de plus basse energie :
    # W diagonale 40..1, retrait de e40 (valeur 1) :
    # r = 0, alpha = 1, e = 40 * 1 / (1 * 22140) ~ 0,0018.
    w5 = np.diag(np.arange(D, 0, -1, dtype=np.float64))
    wm5 = w5.copy()
    wm5[D - 1, D - 1] = 0.0
    base, mod = couple([(w5, wm5)])
    r = pp.analyser_couple(base, mod)
    verifie("troncature : r", proche(r["r_med"], 0.0), r["r_med"])
    verifie("troncature : energie",
            proche(r["energie_med"], 40.0 / 22140.0, 1e-12),
            r["energie_med"])
    verifie("troncature : drapeau", r["drapeaux"] == ["energie-faible"],
            r["drapeaux"])
    verifie("troncature : verdict", r["verdict"] == "non-compatible",
            r["verdict"])

    # 5. Reechelonnage W' = 0,5 W sur l'identite :
    # r_k = sqrt(1 - k/40), minimum au plafond k = 32,
    # rejete par la condition (ii).
    base, mod = couple([(ident.copy(), 0.5 * ident.copy())])
    r = pp.analyser_couple(base, mod)
    verifie("reechelonnage : k", r["k_med"] == 32.0, r["k_med"])
    verifie("reechelonnage : r",
            proche(r["r_med"], float(np.sqrt(1.0 - 32.0 / 40.0)), 1e-9),
            r["r_med"])
    verifie("reechelonnage : drapeau",
            "k-au-plafond" in r["drapeaux"], r["drapeaux"])
    verifie("reechelonnage : verdict",
            r["verdict"] == "non-compatible", r["verdict"])

    # 6. Fine-tune aleatoire dense : residu proche de 1.
    rng = np.random.default_rng(20261214)
    wm6 = ident + 0.1 * rng.standard_normal((D, D))
    base, mod = couple([(ident.copy(), wm6)])
    r = pp.analyser_couple(base, mod)
    verifie("fine-tune : residu eleve", r["r_med"] > 0.90, r["r_med"])
    verifie("fine-tune : drapeau", "residu-eleve" in r["drapeaux"],
            r["drapeaux"])
    verifie("fine-tune : verdict", r["verdict"] == "non-compatible",
            r["verdict"])

    # 7. Matrice non editee : exclue des medianes, comptee.
    base, mod = couple([(ident.copy(), wm1), (ident.copy(), ident.copy())])
    r = pp.analyser_couple(base, mod)
    verifie("non editee : comptes",
            r["matrices_residuelles"] == 2 and r["matrices_editees"] == 1
            and r["matrices_non_editees"] == 1, r)
    verifie("non editee : verdict",
            r["verdict"] == "compatible-projection", r["verdict"])

    # 8. Aller-retour safetensors : retrait k = 1 ecrit en
    # F32 sur la premiere matrice, BF16 sur la seconde
    # (valeurs exactement representables), plus un tenseur
    # hors perimetre ignore mais compte.
    with tempfile.TemporaryDirectory() as tmp:
        fb = os.path.join(tmp, "base.safetensors")
        fm = os.path.join(tmp, "mod.safetensors")
        ecrire_safetensors(fb, {
            nom_mat(0, "o"): ("F32", ident.astype(np.float32)),
            nom_mat(1, "down"): ("BF16", ident.astype(np.float32)),
            "model.embed_tokens.weight": ("F32",
                                          np.zeros((4, D), np.float32)),
        })
        ecrire_safetensors(fm, {
            nom_mat(0, "o"): ("F32", wm1.astype(np.float32)),
            nom_mat(1, "down"): ("BF16", wm1.astype(np.float32)),
            "model.embed_tokens.weight": ("F32",
                                          np.zeros((4, D), np.float32)),
        })
        r = pp.analyser_fichiers(fb, fm)
        verifie("safetensors : verdict",
                r["verdict"] == "compatible-projection", r["verdict"])
        verifie("safetensors : tenseurs comptes",
                r["tenseurs_base"] == 3 and r["matrices_editees"] == 2, r)
        # CLI de bout en bout sur les memes fichiers.
        sortie = os.path.join(tmp, "res.json")
        proc = subprocess.run(
            [sys.executable, os.path.join(os.path.dirname(
                os.path.abspath(__file__)), "projection_poids.py"),
             "--base", fb, "--modifie", fm, "--json", sortie],
            capture_output=True, text=True)
        verifie("cli : code 0", proc.returncode == 0, proc.stderr)
        with open(sortie, encoding="utf-8") as flux:
            res_cli = json.load(flux)
        verifie("cli : verdict fichier",
                res_cli["verdict"] == "compatible-projection", res_cli)
        # CLI : fichier absent, refus propre sans traceback.
        proc = subprocess.run(
            [sys.executable, os.path.join(os.path.dirname(
                os.path.abspath(__file__)), "projection_poids.py"),
             "--base", os.path.join(tmp, "absent.safetensors"),
             "--modifie", fm],
            capture_output=True, text=True)
        verifie("cli absent : code 1", proc.returncode == 1,
                proc.returncode)
        verifie("cli absent : ECHEC sans traceback",
                proc.stderr.startswith("ECHEC :")
                and "Traceback" not in proc.stderr, proc.stderr)

    # 9. Empreinte de regle : stable et egale au CLI.
    proc = subprocess.run(
        [sys.executable, os.path.join(os.path.dirname(
            os.path.abspath(__file__)), "projection_poids.py"),
         "--verifier-regle"], capture_output=True, text=True)
    verifie("regle : empreinte CLI",
            proc.returncode == 0
            and proc.stdout.strip() == pp.empreinte_regle(), proc.stdout)

    # 10. Blocages.
    base, mod = couple([(ident.copy(), wm1)])
    mod_manque = dict(mod)
    del mod_manque[nom_mat(0, "o")]
    attend_erreur("blocage : matrice absente d'un cote",
                  lambda: pp.analyser_couple(base, mod_manque))
    attend_erreur(
        "blocage : aucune matrice residuelle",
        lambda: pp.analyser_couple({"a.weight": ident.copy()},
                                   {"a.weight": wm1}))
    attend_erreur(
        "blocage : formes divergentes",
        lambda: pp.analyser_couple(
            {nom_mat(0, "o"): ident.copy()},
            {nom_mat(0, "o"): np.eye(D, D + 1)}))
    attend_erreur(
        "blocage : NaN dans les poids",
        lambda: pp.analyser_couple(
            {nom_mat(0, "o"): ident.copy()},
            {nom_mat(0, "o"): np.full((D, D), np.nan)}))
    attend_erreur(
        "blocage : tenseur 1D au nom residuel",
        lambda: pp.analyser_couple(
            {nom_mat(0, "o"): np.zeros(D)},
            {nom_mat(0, "o"): np.zeros(D)}))
    attend_erreur(
        "blocage : tenseur booleen",
        lambda: pp.analyser_couple(
            {nom_mat(0, "o"): np.eye(D, dtype=bool)},
            {nom_mat(0, "o"): np.eye(D, dtype=bool)}))
    attend_erreur(
        "blocage : cotes identiques sur le perimetre",
        lambda: pp.analyser_couple(base, dict(base)))
    with tempfile.TemporaryDirectory() as tmp:
        tronque = os.path.join(tmp, "tronque.safetensors")
        with open(tronque, "wb") as flux:
            flux.write(b"\x05\x00")
        attend_erreur("blocage : fichier tronque",
                      lambda: pp.charger_poids(tronque))
        inconnu = os.path.join(tmp, "inconnu.safetensors")
        entete = json.dumps({"x.weight": {
            "dtype": "F8_E4M3", "shape": [2],
            "data_offsets": [0, 2]}}).encode("utf-8")
        with open(inconnu, "wb") as flux:
            flux.write(struct.pack("<Q", len(entete)))
            flux.write(entete)
            flux.write(b"\x00\x00")
        attend_erreur("blocage : type inconnu",
                      lambda: pp.charger_poids(inconnu))

    print("")
    if ECHECS:
        print("ECHECS : %d" % len(ECHECS))
        return 1
    print("test_projection_poids : tout vert")
    return 0


if __name__ == "__main__":
    sys.exit(main())
