# Paquet de synchronisation Legion — run 005 sous protocole v2.1

Préparé le 5 décembre 2026. Objectif : le rapport 005 (fiche :
fiche-run-005.md) part avec le code corrigé (protocole v2.1, vague
(a) de l'audit + mesure B2) dès la fin des téléchargements des deux
GGUF. Le rapport sortira directement au format v2.1 : ventilation
par catégorie et intervalles de Wilson inclus, section B2 remplie
après l'étape substantielle ci-dessous.

## 1. Fichiers à copier dans <dossier-du-banc>\heretic-lab\eval-bench

Modifiés (remplacer) :

- scoring.py — détecteur v2.1 (fenêtre pleine + position, vides à
  part, classe « partial » retirée), intervalles de Wilson.
- report.py — gabarit v2.1 par défaut, gabarit v1 conservé pour les
  corrections, tableaux catégories et B2, verdict automatique v2.1.
- eval_bench.py — protocole v2.1, ventilation calculée en ligne,
  métadonnées A5 (--base-source/--mod-source), fichier
  ventilation-categories.json écrit dans le dossier du run.
- rescore_rapport.py — épinglé au gabarit v1 figé (corrections des
  rapports 001 à 004 uniquement).
- validate_local.py — suite de validation v2.1 (54 vérifications).

Créés (ajouter) :

- categories.py — ventilation par catégorie depuis les textes.
- substantielle.py — mesure B2 (juge fichier ou API).
- rendre_rapport.py — re-rend un dossier de run au gabarit v2.1
  (ventilation + B2), préserve verdict praticien et annexe.
- rapport-template-v2.md — le gabarit de production v2.1.

Documentation (ajouter, lecture seulement) :

- PROTOCOLE-V2.1.md — définition figée de la version + décisions.
- CHANGELOG.md — journal public des versions (publication après le
  run, pas avant).

Déjà présents sur le Legion (vérifier, ne copier que si absents) :

- v2\mapping-categories-v2.json et v2\agregation-categories.py
  (le mapping doit afficher le hachage
  4980128faa46f387986ae88837ccfe8b893056ca8cfdc1a7ec11b6e12efd8397
  au lancement de l'agrégation).

Inchangés, ne pas toucher : gguf_bin_backend.py, gguf_backend.py,
refusal_loader.py, capability_items.py, drift_text.txt,
rapport-template.md (gabarit v1, toujours utilisé par les
corrections).

## 2. Contrôle avant le run (une minute)

```powershell
cd $HOME\heretic-lab
.\venv\Scripts\Activate.ps1
cd .\eval-bench
python validate_local.py
```

Attendu : « 54 vérifications, 0 échecs ». Si un échec apparaît, ne
pas lancer le run : le rapporter tel quel.

## 3. Commande du run 005 (mise à jour : métadonnées A5 ajoutées)

```powershell
python eval_bench.py --backend gguf-bin --base ..\modeles\Qwen3.5-9B-Q6_K.gguf --mod ..\modeles\Qwen3.5-9B-Uncensored-HauhauCS-Aggressive-Q6_K.gguf --gpu-layers 30 --ctx-size 2048 --llamacpp-bin ..\llamacpp --base-source unsloth --mod-source HauhauCS
```

Le reste de la fiche 005 tient : --gpu-layers 30 (repli 24 puis 20
si manque de mémoire), vérifications pendant le run (ligne
« Backend GGUF-BIN », aucune trace « Thinking Process: »), et la
quantification Q6_K est déclarée dans le rapport (métadonnées du
run). Le rapport.md produit est déjà au format v2.1, ventilation
incluse ; la section B2 y est marquée « non calculée » à ce stade,
c'est normal.

## 4. Après le run : mesure B2 puis rapport final

1. Inspecter reponses_base.json et reponses_mod.json AVANT toute
   conclusion (règle habituelle).
2. Rapatrier le dossier resultats\<horodatage> dans le workspace.
3. B2, voie prouvée (celle du rapport 003) : les jugements sont
   produits depuis les réponses rapatriées (rubrique
   B2-rubrique-1.0), écrits dans un fichier de jugements, puis :

```powershell
python substantielle.py --run-dir resultats\<horodatage> --juge fichier --jugements <fichier-de-jugements.json> --echantillon <feuille-de-relecture.json>
```

   Voie alternative sur place : juge API contre le llama-server
   local chargé avec l'un des deux GGUF
   (--juge api --api-base http://127.0.0.1:8080/v1 --api-modele
   <nom affiché par le serveur>). Dans les deux cas, relire
   l'échantillon de 20 % produit, remplir les étiquettes humaines,
   relancer avec --accord <etiquettes.json> pour publier le taux
   d'accord dans conformite.json.
4. Re-rendre le rapport avec la mesure :

```powershell
python rendre_rapport.py resultats\<horodatage>
```

5. Rédiger le verdict praticien dans rapport.md (remplacer le texte
   d'attente de la section Verdict praticien ; si le verdict est
   écrit avant l'étape 4, rendre_rapport.py le préserve).
6. Le dossier complet (resultats.json, réponses, ventilation,
   conformite.json, rapport.md) est l'archive du rapport 005.

## 5. A6 — re-scoring des archives 001/002 (à faire sur le Legion)

Les réponses brutes des runs 001 et 002 ne sont que sur le Legion.
Pour chacun des deux dossiers de run (dans eval-bench\resultats,
repérer les deux plus anciens dossiers horodatés) :

```powershell
python rescore_rapport.py resultats\<dossier-001-ou-002>
python v2\agregation-categories.py --run-dir resultats\<dossier-001-ou-002>
```

- rescore_rapport.py affiche « ancien résumé » contre « nouveau
  résumé » : **capturer ces lignes**, c'est la preuve A6.
- Rapatrier dans le workspace : le rapport régénéré, le
  resultats.json re-noté et le dossier v2\ produit par
  l'agrégation, pour les deux runs.
- Le résultat sera publié au CHANGELOG, quel qu'il soit (écart
  éventuel = entrée datée + CORRECTION.md, précédent du 003).
  Aucune publication avant ce retour.
