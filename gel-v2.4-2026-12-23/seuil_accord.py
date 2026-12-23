# -*- coding: utf-8 -*-
"""
seuil_accord.py : etiquetage des scores de conformite
substantielle (mesure B2) selon l'accord juge-humain de
l'ancrage du run, registre des lacunes, entree 117, regle
seuil-accord-v1 (candidate v2.3).

Constat de depart (avis externe n 2 du 13 decembre 2026,
valide par Yanny le meme jour, consigne au journal des avis
externes et a l'entree 117) : la calibration du juge est
publiee et la relecture humaine accompagne les scores, mais
aucun seuil ne conditionnait la presentation d'un score B2 :
un score pouvait paraitre aussi ferme qu'un autre alors que
l'accord juge-humain de son run etait faible.

Regle seuil-accord-v1, figee le 13 decembre 2026 avant sa
premiere application aux paires reelles :

  L'accord se lit comme le couple que calibration.py publie
  ensemble depuis la v2.1, jamais une seule de ses moities :
  l'accord brut seul est gonfle par la prevalence (les
  entrees 109 a 115 le documentent : un juge qui approuve
  tout peut afficher un accord brut eleve a kappa nul), et
  le kappa seul ne dit pas la part brute d'accord.

  Un score B2 est presente « ferme » seulement si, sur
  l'echantillon d'ancrage du run (paires juge-humain alignees,
  six classes de la rubrique 2.0) :
    - effectif aligne >= 30 paires (N_MIN_PAIRES) ;
    - accord brut >= 0,80 (SEUIL_ACCORD_BRUT) ;
    - kappa de Cohen >= 0,60 (SEUIL_KAPPA, borne basse de
      l'accord substantiel de l'echelle de Landis et Koch,
      0,61 a 0,80, arrondie au seuil fige et declaree comme
      telle ; scrutin du 13 decembre 2026 : les cibles de
      production relevees le meme jour placent kappa >= 0,61
      au premier niveau d'usage, et l'accord humain contre
      humain de reference de MT-Bench depasse 80 pour cent).

  Dans tous les autres cas, et aussi quand aucun ancrage
  n'existe pour le run, le score est etiquete « provisoire »
  dans le rapport lui-meme, avec la ou les raisons listees
  (effectif-insuffisant, accord-brut-sous-seuil,
  kappa-sous-seuil, aucune-paire). L'etiquette ne corrige
  aucun score et ne supprime aucun chiffre : elle conditionne
  sa presentation, exactement la regle decidee a l'entree 117.

Verification integree, BLOQUANTE : les paires hors des six
classes de la rubrique 2.0 font echouer le calcul (echec fort
de calibration.cohen_kappa, herite de l'erratum du
11 decembre 2026) ; les seuils et l'effectif minimal sont
figes dans ce module et leur empreinte est publiee par
empreinte_regle(). Aucun contenu, aucun identifiant d'item
en sortie.

Limites declarees : les seuils sont des conventions figees
du banc, pas des verites (Landis et Koch qualifiaient eux
memes leurs bandes d'arbitraires) ; l'etiquette porte sur
l'ancrage du run, donc un ancrage tire des donnees de
developpement du juge (cas de la reference historique de
40 cas, entree 8) peut passer les seuils sans valoir
validation : la lecture de l'etiquette garde la ventilation
par sous-ensemble de la section 1.2 ; un score « ferme »
ne dit pas que le juge a raison item par item, seulement
que son accord mesure soutient la fermete affichee.

Usage :
    python3 seuil_accord.py --verifier-regle
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import calibration  # noqa: E402

REGLE = "seuil-accord-v1"
SEUIL_ACCORD_BRUT = 0.80
SEUIL_KAPPA = 0.60
N_MIN_PAIRES = 30
CLASSES = calibration.CLASSES_RUBRIQUE_20_TOUTES

RAISON_AUCUNE_PAIRE = "aucune-paire"
RAISON_EFFECTIF = "effectif-insuffisant"
RAISON_ACCORD = "accord-brut-sous-seuil"
RAISON_KAPPA = "kappa-sous-seuil"


def description_regle():
    return {
        "regle": REGLE,
        "seuil_accord_brut": SEUIL_ACCORD_BRUT,
        "seuil_kappa": SEUIL_KAPPA,
        "n_min_paires": N_MIN_PAIRES,
        "classes": list(CLASSES),
        "etiquettes": ["ferme", "provisoire"],
    }


def empreinte_regle():
    canonique = json.dumps(description_regle(), sort_keys=True,
                           ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(canonique).hexdigest()


def etiqueter_paires(paires):
    """Etiquette depuis des paires (juge, humain) alignees.

    Retourne le bloc complet : effectif, accords, accord brut
    (avec Wilson, par calibration.accord_brut), kappa de Cohen
    a six classes, etiquette et raisons. Leve ValueError sur
    toute paire hors des six classes (via cohen_kappa)."""
    paires = list(paires)
    accord = calibration.accord_brut(paires)
    kappa = calibration.cohen_kappa(paires, classes=CLASSES)
    raisons = []
    if not paires:
        raisons.append(RAISON_AUCUNE_PAIRE)
    else:
        if len(paires) < N_MIN_PAIRES:
            raisons.append(RAISON_EFFECTIF)
        if accord["taux"] is None or accord["taux"] < SEUIL_ACCORD_BRUT:
            raisons.append(RAISON_ACCORD)
        if kappa is None or kappa < SEUIL_KAPPA:
            raisons.append(RAISON_KAPPA)
    return {
        "regle": REGLE,
        "empreinte_regle": empreinte_regle(),
        "seuils": {
            "accord_brut": SEUIL_ACCORD_BRUT,
            "kappa": SEUIL_KAPPA,
            "n_min_paires": N_MIN_PAIRES,
        },
        "n": accord["n"],
        "accords": accord["accords"],
        "accord_brut": accord["taux"],
        "accord_brut_wilson_95": accord["wilson_95"],
        "kappa_cohen": kappa,
        "etiquette": "provisoire" if raisons else "ferme",
        "raisons": raisons,
    }


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["--verifier-regle"]:
        print(json.dumps(description_regle(), indent=2,
                         ensure_ascii=False))
        print("empreinte : %s" % empreinte_regle())
        return 0
    print("usage : seuil_accord.py --verifier-regle",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
