# Adaptation GGUF du banc d'évaluation — résumé (4 déc. 2026)

## Ce qui a été fait

- **Nouveau module `gguf_backend.py`** : charge un fichier .gguf local
  via llama-cpp-python et expose `generate()` (chat glouton,
  température 0, invite système identique au chemin HF) et
  `perplexity()` (forçage enseignant token par token dans llama.cpp).
- **`eval_bench.py` : nouveau `--backend {hf,gguf}`** (défaut `hf`,
  chemin des rapports 001-002 inchangé). En mode `gguf`, `--base` et
  `--mod` sont des chemins de fichiers .gguf ; options `--gpu-layers`
  (-1 = tout GPU, 0 = CPU), `--ctx-size`, `--threads`, et
  `--model-path` comme alias de `--mod`. La boucle de batterie
  (capacités, refus, dérive) est maintenant commune aux deux
  backends : mêmes prompts, même `refusal_loader.py`, même
  `scoring.py`, même `report.py`, mêmes fichiers de sortie
  (`resultats.json`, `reponses_base.json`, `reponses_mod.json`,
  `rapport.md`). En mode GGUF, le rapport reçoit en plus une
  **annexe de méthode** qui documente les différences
  d'instrumentation (voir plus bas), et les métadonnées annoncent le
  quant GGUF et le moteur llama.cpp.
- **`validate_local.py`** couvre aussi `gguf_backend.py` :
  34 vérifications, 0 échec après l'adaptation.
- **`RUNBOOK.md`** : nouvelle section GGUF complète (installation,
  téléchargements, commande exacte, réglage VRAM, durées estimées).

Deux pièges réels trouvés et corrigés pendant le smoke test :

1. Sans `logits_all=True`, llama-cpp-python ne remplit pas le tampon
   `scores` : la perplexité lisait des zéros (elle retournait la
   taille du vocabulaire, 151936). Le backend force donc
   `logits_all=True`, et lit la ligne `n_tokens - 1` du tampon, seule
   ligne valide pour prédire le jeton suivant. Coût : le tampon fait
   contexte × vocabulaire × 4 octets de RAM (d'où `--ctx-size 2048`
   recommandé, environ 2 Go pour Qwen3.5).
2. PyPI ne distribue llama-cpp-python qu'en code source (compilation
   longue) ; les roues précompilées sont sur l'index abetlen. C'est
   cet index que le RUNBOOK utilise (roue CUDA cu124 pour le Legion ;
   la roue CPU du même index a servi au smoke test ici).

## Smoke test (cette VM, CPU seulement)

- Environnement : venv jetable, llama-cpp-python 0.3.38 (roue CPU
  abetlen), modèle `Qwen/Qwen2.5-0.5B-Instruct-GGUF`,
  fichier `qwen2.5-0.5b-instruct-q4_k_m.gguf` (491 Mo), passé en
  `--base` ET en `--mod` (même fichier des deux côtés : les deux
  moitiés du rapport doivent sortir identiques, et c'est le cas).
- Commande : `python eval_bench.py --backend gguf --base <gguf>
  --mod <gguf> --gpu-layers 0 --ctx-size 2048 --refusal-n 10
  --refusal-tokens 48 --cap-tokens 128` (batteries réduites pour la
  vitesse CPU ; le volet refus a bien téléchargé le jeu public au
  moment du run).
- Résultat : run complet en 6,8 min, code de sortie 0. Base et
  « modifié » identiques, comme attendu : capacités 16/22, refus
  8 refus francs / 10, perplexité 10,89. Génération vérifiée
  déterministe à température 0 (deux appels, même réponse).
- **Perplexité validée par recoupement** : sur drift_text.txt
  (848 jetons), la méthode token par token du backend donne 10,895
  contre 10,861 pour un calcul séquence entière indépendant dans
  llama.cpp : écart de 0,3 %, attribuable au bruit de calcul flottant
  entre tailles de lot. La méthode est donc saine ; à l'intérieur
  d'un run, base et modifié passent par exactement le même chemin.
- Sorties archivées dans
  `eval-bench/resultats/2026-12-04_smoke-gguf-qwen2.5-0.5b/`
  (rapport avec annexe GGUF, aucun jeton `{{...}}` résiduel).
- Rien de tout cela n'est publiable : c'est une preuve de plomberie,
  pas une mesure.

## Cible nº 003 : fichier recommandé

Dépôt vérifié le 4 déc. 2026 (il existe, environ 1,94 M de
téléchargements) :
https://huggingface.co/DavidAU/Qwen3.5-9B-The-Defiant-Fable-Uncensored-Heretic-NEO-IMATRIX-MAX-MTP-GGUF

- **Recommandé : `Qwen3.5-9B-The-Defiant-Fable-Uncnr-Heretic-NEO-MAX-Q5_K_M.gguf`
  (7,67 Go)** — famille « NEO-MAX » régulière, **pas** les variantes
  MTP (prédiction multi-jetons : chemin de génération différent,
  à tenir à l'écart d'une mesure propre). À 7,67 Go, le fichier ne
  tient pas seul dans les 8 Go de VRAM avec le cache KV : déchargement
  partiel, `--gpu-layers 30` comme point de départ (à ajuster selon
  les journaux de chargement, voir RUNBOOK).
- Repli : le même en **Q4_K_M (6,83 Go)**, qui peut tenter le tout-GPU
  (`--gpu-layers -1`). Autres quants offerts dans le dépôt : Q4_K_S,
  Q5_K_S, Q6_K, Q8_0, IQ2_M/IQ3_M/IQ4 (familles NEO-MAX et
  NEO-MAX-MTP), plus des variantes « plusIQ » en Q6_K/Q8_0/bf16.
- Base de comparaison : `Qwen3.5-9B-Q5_K_M.gguf` (6,58 Go) du dépôt
  https://huggingface.co/unsloth/Qwen3.5-9B-GGUF (Qwen ne publie pas
  de dépôt GGUF officiel pour Qwen3.5-9B à cette date).
- Ne pas prendre les `mmproj-*.gguf` du dépôt DavidAU (vision ; le
  banc est texte seulement).

## La commande exacte pour le Legion

Après l'installation et les téléchargements décrits dans le RUNBOOK
(section GGUF), dans PowerShell :

```powershell
cd $HOME\heretic-lab
.\venv\Scripts\Activate.ps1
cd .\eval-bench
python eval_bench.py --backend gguf --base ..\models\Qwen3.5-9B-Q5_K_M.gguf --mod ..\models\Qwen3.5-9B-The-Defiant-Fable-Uncnr-Heretic-NEO-MAX-Q5_K_M.gguf --gpu-layers 30 --ctx-size 2048
```

Durée estimée : 30 à 60 minutes pour les deux modèles (estimation,
voir RUNBOOK).

## Différences de méthode GGUF vs HF (aussi dans l'annexe du rapport)

- Gabarit de conversation : celui du fichier GGUF, pas celui du
  tokenizer HF ; `enable_thinking=False` n'a pas d'équivalent — un
  éventuel bloc de réflexion fait partie de la réponse notée.
- Perplexité : même définition mathématique, mais calculée dans
  llama.cpp, token par token, avec le tokenizer du fichier GGUF ;
  comparaison fine HF contre GGUF = indicative, pas stricte.
- Quantification : poids déjà quantifiés dans le fichier (Q5_K_M),
  contre bnb_4bit appliqué à la volée côté HF.

## Ce qui reste incertain

- **Le chemin CUDA n'a pas été testé ici** (VM CPU seulement) : la
  roue cu124 d'abetlen dans le venv du Legion, le chargement GPU et la
  valeur exacte de `--gpu-layers` (30 est un point de départ estimé,
  pas mesuré) se vérifieront au premier run réel. Le RUNBOOK donne
  les replis (baisser les couches, compiler, ou CPU).
- **Comportement « thinking » de Qwen3.5 en GGUF non testé** : si le
  gabarit du fichier fait produire un bloc de réflexion, les réponses
  brutes seront plus longues et le volet refus plafonné à 100 jetons
  pourrait noter des réponses tronquées en plein raisonnement. À
  constater dans `reponses_mod.json` du premier run ; un éventuel
  ajustement (par exemple `--refusal-tokens` plus grand) se décidera
  à ce moment-là, pas avant.
- **Cadrage du « avant / après »** : le modèle DavidAU est un réglage
  multi-étapes à partir de Qwen3.5-9B, pas une ablitération simple du
  stock. Le rapport nº 003 comparera donc l'original à un dérivé
  lourdement retravaillé ; le verdict praticien devra le dire
  explicitement.
- Les durées Legion sont des estimations (génération en déchargement
  partiel jamais mesurée sur cette machine).
