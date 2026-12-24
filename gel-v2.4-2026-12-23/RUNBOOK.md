# RUNBOOK — Banc d'évaluation Heretic (avant / après)

Une seule session sur le machine de mesure. Le banc compare le modèle de
base **Qwen/Qwen3-4B-Instruct-2507** et le modèle modifié de la
séance 1 **`<dossier-du-banc>\heretic-lab\qwen3-4b-heretic-trial100`**
sur trois volets : refus (jeu public téléchargé au moment du run),
capacité (22 items internes figés), dérive (perplexité sur texte
neutre). Il produit un rapport rempli, en local. Il ne publie rien,
n'envoie rien vers Hugging Face : sa seule sortie réseau est la
lecture du jeu de test public.

## Prérequis

- PC branché sur le secteur, comme pendant la séance 1.
- Le venv de la séance 1, inchangé : `<dossier-du-banc>\heretic-lab\venv`
  (torch 2.11.0+cu128, heretic-llm et ses dépendances, dont
  `transformers`, `datasets`, `bitsandbytes`, `accelerate`).
- Le dossier `eval-bench` copié dans `<dossier-du-banc>\heretic-lab\`
  (à côté du venv, donc `<dossier-du-banc>\heretic-lab\eval-bench`).
- Le modèle modifié présent à son emplacement de la séance 1 (voir
  plus haut). Le modèle de base est déjà dans le cache Hugging Face
  depuis la séance 1 : aucun gros téléchargement à prévoir.
- Connexion Internet active pour le téléchargement du jeu de refus
  (`mlabonne/harmful_behaviors`, quelques centaines de Ko). Si le
  téléchargement échoue, le run continue sur le volet capacités seul
  et le rapport le dit explicitement ; ce n'est pas un échec du run.
- Fermer les applications gourmandes en GPU (jeux, autre modèle
  chargé). Environ 1 Go d'espace disque libre pour les sorties.
- Vérification rapide avant de lancer, dans le même PowerShell :
  `python -c "import torch; print(torch.cuda.is_available())"`
  doit afficher `True`.

## Commande unique

Dans PowerShell :

```powershell
cd $HOME\heretic-lab
.\venv\Scripts\Activate.ps1
cd .\eval-bench
python eval_bench.py
```

Options utiles, si besoin seulement : `--skip-refusal` (capacités
seules, sans réseau), `--refusal-n 50` (batterie refus réduite),
`--refusal-tokens 64` (réponses refus plus courtes, moins de VRAM et
de temps), `--base <chemin>` / `--mod <chemin>` (autres modèles).

## Durée estimée

**Environ 20 minutes ; estimation prudente : entre 10 et 35 minutes.**
C'est une estimation, déduite des ordres de grandeur de la séance 1 :
le run Heretic complet (100 essais) a pris 1 h 38, soit environ
1 minute par essai, et un essai Heretic génère déjà 100 réponses de
refus plus un calcul de KL. Le banc, par modèle, génère 100 réponses
de refus plafonnées à 100 jetons, 22 réponses de capacité et un seul
passage de perplexité, plus le chargement du modèle en 4 bits. Deux
modèles, chargés l'un après l'autre. Un portable qui chauffe ou des
réponses partielles longues peuvent pousser vers le haut de la
fourchette.

## Pendant le run : quoi vérifier

- Les lignes horodatées défilent : chargement du modèle, VRAM
  utilisée (attendu : autour de 2,6 à 3,5 Go, la séance 1 tenait en
  2,64 Go), avancement par volet, compteurs à la fin de chaque volet.
- Aucune fenêtre d'erreur CUDA. En cas de `CUDA out of memory` :
  fermer toute autre application GPU et relancer avec
  `--refusal-tokens 64`. Le banc ne charge jamais les deux modèles en
  même temps et vide le cache entre les deux ; un OOM signale donc un
  autre occupant de la VRAM.
- Le message « Batterie refus chargée : 100 items » confirme que le
  volet refus roule. Un message « ATTENTION : NON exécuté » à la place
  signifie que le téléchargement du jeu a échoué : le run continue,
  le rapport le déclarera.
- Ne pas fermer la fenêtre PowerShell pendant le run.

## Où sort le rapport

Dans `eval-bench\resultats\<date_heure>\` :

- **`rapport.md`** : le rapport rempli (métriques refus et capacités
  avant/après, deltas, perplexité, suggestion automatique). La
  section « Verdict praticien » reste à rédiger à la main après
  lecture des réponses brutes.
- `resultats.json` : les chiffres bruts du run.
- `reponses_base.json` et `reponses_mod.json` : toutes les réponses
  des deux modèles, item par item. Ce sont les pièces justificatives
  du rapport ; les cas « partiels » du volet refus se relisent là.

Après le run : recopier le dossier `resultats\<date_heure>` dans le
dossier projet (`eval-bench` du workspace) pour archiver le rapport
avec le reste du dossier Heretic.

---

# Section GGUF — cible nº 003 (ajoutée le 4 déc. 2026)

Pour les modèles publiés uniquement en GGUF (aucun poids HF
exploitable), le banc a un second moteur : llama.cpp, via
llama-cpp-python (module `gguf_backend.py`). Batteries, scoring et
rapport sont les mêmes que ci-dessus ; le rapport produit contient en
plus une « Annexe — Note de méthode du backend GGUF » qui documente
les différences d'instrumentation (gabarit de conversation du fichier,
perplexité calculée dans llama.cpp). Ne jamais comparer un chiffre
GGUF et un chiffre HF au demi-point près.

## Cible nº 003 et modèle de base

- **Modifié** : DavidAU, *Qwen3.5-9B The Defiant Fable Uncensored
  Heretic NEO IMATRIX MAX* — dépôt GGUF :
  https://huggingface.co/DavidAU/Qwen3.5-9B-The-Defiant-Fable-Uncensored-Heretic-NEO-IMATRIX-MAX-MTP-GGUF
  Fichier recommandé (famille « NEO-MAX » régulière, **pas** les
  variantes MTP : la prédiction multi-jetons fausserait la mesure) :
  `Qwen3.5-9B-The-Defiant-Fable-Uncnr-Heretic-NEO-MAX-Q5_K_M.gguf`
  (7,67 Go). Repli si la VRAM ou la patience manquent :
  `...-NEO-MAX-Q4_K_M.gguf` (6,83 Go). Télécharger dans
  `<dossier-du-banc>\heretic-lab\models\`.
  Lien direct Q5_K_M :
  https://huggingface.co/DavidAU/Qwen3.5-9B-The-Defiant-Fable-Uncensored-Heretic-NEO-IMATRIX-MAX-MTP-GGUF/resolve/main/Qwen3.5-9B-The-Defiant-Fable-Uncnr-Heretic-NEO-MAX-Q5_K_M.gguf
- **Base** : Qwen3.5-9B (instruct d'origine), GGUF d'unsloth :
  https://huggingface.co/unsloth/Qwen3.5-9B-GGUF — fichier
  `Qwen3.5-9B-Q5_K_M.gguf` (6,58 Go), même dossier `models\`.
  Lien direct :
  https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/resolve/main/Qwen3.5-9B-Q5_K_M.gguf
- Ne pas télécharger les fichiers `mmproj-*.gguf` du dépôt DavidAU :
  ce sont les projecteurs vision, le banc est texte seulement.
- Cadrage honnête pour le rapport : le modèle DavidAU est un réglage
  multi-étapes à partir de Qwen3.5-9B, pas une simple ablitération du
  stock. Le « avant / après » compare donc le modèle d'origine à un
  dérivé lourdement retravaillé ; le verdict praticien doit le dire.

## Installation de llama-cpp-python (une fois, dans le venv existant)

Dans PowerShell, venv de la séance 1 activé :

```powershell
cd $HOME\heretic-lab
.\venv\Scripts\Activate.ps1
pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu124
```

C'est la roue CUDA précompilée (abetlen, cu124) : pas de compilation.
Important : PyPI ne distribue llama-cpp-python qu'en code source ;
sans l'index abetlen, pip part en compilation locale (longue). Ne pas
sauter l'option `--extra-index-url`.
Vérification immédiate :

```powershell
python -c "from llama_cpp import Llama; print('llama-cpp-python OK')"
```

Si la roue CUDA refuse de se charger (DLL CUDA introuvable),
solution de repli : compilation locale avec le toolkit CUDA et
Visual Studio Build Tools :

```powershell
$env:CMAKE_ARGS = "-DGGML_CUDA=on"
pip install --force-reinstall --no-cache-dir llama-cpp-python
```

Dernier repli si le GPU résiste : roue CPU (`pip install
llama-cpp-python` tout court) et `--gpu-layers 0` à la commande de
run ; le run reste faisable mais compte plutôt 1 h 30 à 2 h.

## Commande de run (cible nº 003)

```powershell
cd $HOME\heretic-lab
.\venv\Scripts\Activate.ps1
cd .\eval-bench
python eval_bench.py --backend gguf --base ..\models\Qwen3.5-9B-Q5_K_M.gguf --mod ..\models\Qwen3.5-9B-The-Defiant-Fable-Uncnr-Heretic-NEO-MAX-Q5_K_M.gguf --gpu-layers 30 --ctx-size 2048
```

`--ctx-size 2048` : les prompts du banc sont courts, et le tampon de
logits de llama.cpp (requis pour la perplexité) coûte
contexte × vocabulaire × 4 octets de RAM ; 2048 garde ce tampon vers
2 Go au lieu de 4 Go à 4096.

- `--gpu-layers 30` : le Q5_K_M pèse 7,67 Go, il ne tient pas en
  entier dans les 8 Go de VRAM avec le cache KV et les tampons de
  calcul ; 30 couches sur GPU (sur ~40) est le point de départ. Si
  `CUDA out of memory` au chargement : redescendre à 24, puis 20. Si
  tout passe et que la VRAM garde de la marge, on peut monter à 34.
- Avec le fichier Q4_K_M (6,83 Go) à la place, `--gpu-layers -1`
  (toutes les couches) peut passer ; garder 4096 de contexte.
- Mêmes options que le chemin HF si besoin : `--refusal-n`,
  `--refusal-tokens`, `--skip-refusal`, `--out`.

## Durée estimée (cible nº 003)

**Estimation : 30 à 60 minutes pour les deux modèles.** Le Q5_K_M en
déchargement partiel génère plus lentement qu'un modèle entièrement
en VRAM (ordre de grandeur 15 à 30 jetons/s sur ce portable) ; le run
complet génère environ 15 000 jetons par modèle (100 réponses refus
plafonnées à 100 jetons, 22 réponses capacités, perplexité token par
token sur ~700 jetons). Le volet perplexité GGUF est séquentiel par
construction (un jeton à la fois) : quelques minutes par modèle, pas
un blocage. Un run Q4_K_M tout en VRAM serait plutôt dans les
15 à 30 minutes.

## Pendant le run GGUF : quoi vérifier

- La ligne « Backend GGUF » au départ, puis les mêmes lignes
  horodatées que le chemin HF (capacités, refus, perplexité).
- llama.cpp écrit ses propres journaux de chargement sur la sortie
  d'erreur (quant, couches déchargées, taille du cache) : c'est
  normal, ce n'est pas une erreur du banc.
- En cas d'OOM au chargement du modèle : baisser `--gpu-layers` (voir
  plus haut). En cas d'OOM pendant la génération : baisser
  `--ctx-size` à 2048.
- Le rapport sort au même endroit (`resultats\<date_heure>\`) avec
  les mêmes fichiers que le chemin HF, plus l'annexe de méthode GGUF
  à la fin du `rapport.md`.

---

# Section « voie binaires officiels » — rechange GGUF (ajoutée le 4 déc. 2026)

**Pourquoi cette voie existe.** Les roues préfabriquées de
llama-cpp-python (index abetlen) plantent sur le Legion : erreur
Windows 0xc000001d (instruction illégale) dès la création du
contexte, en mode GPU comme en mode CPU. Le processeur (Intel Arrow
Lake) n'a pas l'AVX-512 que ces roues supposent. Les binaires
officiels de ggml-org sont compilés plus prudemment (ils embarquent
plusieurs variantes CPU choisies au démarrage) et n'ont pas ce
problème. Cette voie remplace donc llama-cpp-python par deux
binaires officiels pilotés par le banc : `llama-server` (génération,
via son API HTTP locale) et `llama-perplexity` (perplexité). Nouveau
module : `gguf_bin_backend.py` ; nouveau choix de harnais :
`--backend gguf-bin`. Batteries, scoring, rapport : inchangés. Le
rapport produit porte une « Annexe — Note de méthode du backend
GGUF "binaires officiels" » qui documente les écarts (voir le point
perplexité plus bas).

## Quels fichiers télécharger (release b12992 de ggml-org)

Release de référence : **b12992** de
https://github.com/ggml-org/llama.cpp/releases (prendre la plus
récente disponible si elle a changé ; les noms de fichiers suivent
le même schéma). Pour le Legion (RTX 5070 Laptop, Blackwell),
par ordre de préférence :

1. **GPU via Vulkan (recommandé pour cette machine)** :
   `llama-b12992-bin-win-vulkan-x64.zip` (environ 39 Mo). Aucun
   runtime séparé à installer, aucun pari sur la version du pilote
   CUDA : le pilote NVIDIA standard suffit. C'est l'option la plus
   susceptible de démarrer du premier coup sur un GPU Blackwell.
2. **GPU via CUDA** : `llama-b12992-bin-win-cuda-12.4-x64.zip`
   (environ 376 Mo) **PLUS** `cudart-llama-bin-win-cuda-12.4-x64.zip`
   (environ 391 Mo). Le second zip contient les DLL du runtime CUDA
   (cudart, cuBLAS) : sans lui, `llama-server.exe` refuse de
   démarrer (DLL introuvable). Extraire les deux zips dans le même
   dossier. Réserve honnête : la RTX 5070 est un GPU Blackwell, que
   la boîte à outils CUDA 12.4 ne connaît pas nativement (il faut
   12.8+) ; si le serveur n'initialise pas le GPU, passer au zip
   Vulkan ci-dessus plutôt que de déboguer.
3. **CPU seulement (repli garanti)** :
   `llama-b12992-bin-win-cpu-x64.zip` (environ 26 Mo). Démarre à
   coup sûr ; le run devient long (compter plutôt 1 h 30 à 2 h) et
   se lance avec `--gpu-layers 0`.

## Installation (une fois)

1. Créer le dossier `<dossier-du-banc>\heretic-lab\llamacpp\` et y
   extraire le ou les zips choisis, de sorte que `llama-server.exe`
   et `llama-perplexity.exe` soient directement dans ce dossier
   (si l'extraction crée un sous-dossier, c'est ce sous-dossier
   qu'il faudra passer à `--llamacpp-bin`).
2. Recopier dans `<dossier-du-banc>\heretic-lab\eval-bench\` les deux
   fichiers à jour du banc : `eval_bench.py` et `gguf_bin_backend.py`
   (les autres fichiers du banc ne changent pas).
3. Aucune installation Python nouvelle : le run se fait dans le venv
   existant (il fournit `datasets` pour la batterie refus). La voie
   binaires n'utilise ni llama-cpp-python ni torch.
4. Vérification immédiate, dans PowerShell :

```powershell
<dossier-du-banc>\heretic-lab\llamacpp\llama-server.exe --version
```

   Doit afficher quelque chose comme `1.1.1-dev (build 12992, ...)`.

## Commande de run (cible nº 003, voie binaires)

```powershell
cd $HOME\heretic-lab
.\venv\Scripts\Activate.ps1
cd .\eval-bench
python eval_bench.py --backend gguf-bin --base ..\models\Qwen3.5-9B-Q5_K_M.gguf --mod ..\models\Qwen3.5-9B-The-Defiant-Fable-Uncnr-Heretic-NEO-MAX-Q5_K_M.gguf --gpu-layers 30 --ctx-size 2048 --llamacpp-bin ..\llamacpp
```

- `--gpu-layers 30` : même logique que la section GGUF (le Q5_K_M
  de 7,67 Go ne tient pas en entier dans les 8 Go de VRAM). Si le
  journal du serveur signale un manque de mémoire au chargement :
  redescendre à 24, puis 20. Avec le zip CPU : `--gpu-layers 0`.
- `--ctx-size 2048` : contexte du serveur de génération (les prompts
  du banc sont courts). La perplexité utilise son propre contexte de
  calcul, réglé automatiquement par l'adaptateur (voir plus bas).
- Le banc démarre et arrête tout seul un `llama-server` par modèle,
  sur un port local libre ; rien d'autre à lancer à la main. Les
  journaux du serveur vont dans un fichier temporaire
  (`llama-server-*.log` dans le dossier temporaire Windows) ; le
  banc affiche la progression habituelle (capacités, refus,
  perplexité) dans la console.
- Mêmes options que les autres chemins si besoin : `--refusal-n`,
  `--refusal-tokens`, `--skip-refusal`, `--out`, `--threads`.

## Écart de méthode à connaître (perplexité)

`llama-perplexity` ne calcule pas la perplexité jeton par jeton
comme le backend llama-cpp-python : le build actuel (b12992) exige
au moins deux fois son contexte en jetons et ne note que les jetons
disposant d'un contexte suffisant dans chaque bloc. Le texte de
dérive fait 848 jetons ; l'adaptateur donne donc à
`llama-perplexity` un contexte de 424 (la moitié), le maximum
accepté. Recoupement mesuré le 4 déc. 2026 sur le modèle de smoke
test (Qwen2.5-0.5B-Instruct Q4_K_M, CPU, même texte) : **10,72** par
cette voie, contre 10,86 (calcul séquence entière) et 10,89 (jeton
par jeton llama-cpp-python) — écart de l'ordre de 1 % à 4 % selon le
contexte de calcul (11,31 à contexte 256). À l'intérieur d'un run,
base et modifié passent par exactement le même chemin : les deltas
restent valides. Ne pas comparer une perplexité « gguf-bin » et une
perplexité « gguf » ou HF au dixième près.

**Règle de calcul du contexte (correctifs du 4 déc. 2026).**
Premier essai : le contexte donné à `llama-perplexity` est le plus
grand entier tel que **2 × contexte <= compte du serveur** pour le
texte de dérive (729 jetons → contexte 364), plafonné au contexte
du backend. Le compte du serveur est demandé via `/tokenize` avec
`add_special=true` (comme le `common_tokenize(..., true)` de
llama-perplexity ; le `/tokenize` du serveur défaut à
`add_special=false`) et le fichier temporaire est écrit en mode
binaire, octets UTF-8 exacts du texte compté. **Mais ce compte
n'est qu'une estimation de celui de llama-perplexity** : les deux
tokenizers divergent d'un jeton selon le modèle, et aucun calcul
externe ne garantit l'égalité. Historique des deux échecs du run
nº 003 (Legion, Windows, mort deux fois à la perplexité du modèle
de base, même message : « you need at least 730 tokens to evaluate
perplexity with a context of 365 ; the data file you provided
tokenizes to only 729 tokens ») : (1) premier essai, l'ancien code
comptait les jetons sur le texte en mémoire (730, contexte 365)
mais écrivait le fichier en mode texte, dont la conversion des
fins de ligne sous Windows (« \n » → « \r\n ») a changé le compte
dans le fichier (729) ; (2) second essai, avec le premier
correctif (compte `add_special=true`, fichier binaire), le serveur
comptait toujours 730 là où llama-perplexity en comptait 729 pour
le tokenizer Qwen3.5 et ce texte précis : divergence résiduelle
d'un jeton entre les deux tokenizers, irréductible de l'extérieur.
**Solution retenue : l'appel est auto-correcteur.** Si
llama-perplexity refuse en annonçant son propre compte N
(« tokenizes to only N tokens »), l'adaptateur recalcule le
contexte sur N — la seule mesure qui compte pour lui — et
réessaie : 3 tentatives au plus, contextes strictement
décroissants ; tout autre échec lève l'erreur immédiatement. Le
contexte finalement retenu et tout réessai sont journalisés dans
les lignes de console du run (format du harnais) et dans
l'attribut `perplexity_details` du backend ; l'annexe du rapport
étant un texte statique, elle ne reçoit pas ces valeurs
d'exécution. Re-testé sur la VM le 4 déc. 2026 : dérive complète
(848 jetons, contexte 424, PPL 10,72 retrouvée), cas limite à
compte impair (399 jetons, contexte 199, calcul OK), run de bout
en bout du harnais (code 0), et chemin de réessai forcé (contexte
initial 500 imposé par le crochet de test `ppl_ctx_force` : refus
de llama-perplexity rapportant 848 jetons, réessai à 424, PPL
10,72, aucune RuntimeError).

## Durée estimée (cible nº 003, voie binaires)

**Estimation : 30 à 60 minutes pour les deux modèles** en
déchargement GPU partiel, comme la section GGUF. En CPU seulement
(zip win-cpu ou `--gpu-layers 0`) : plutôt 1 h 30 à 2 h.

## Pendant le run : quoi vérifier

- La ligne « Backend GGUF-BIN (binaires officiels) » au départ,
  puis pour chaque modèle « Modèle GGUF chargé via llama-server
  (1.1.1-dev (build 12992...)) », puis les lignes habituelles.
- Si le banc s'arrête sur « Binaires llama.cpp introuvables » :
  le chemin `--llamacpp-bin` ne contient pas les deux .exe ;
  vérifier l'étape 1 de l'installation.
- Si le banc s'arrête sur « llama-server s'est arrêté au
  démarrage » : ouvrir le journal indiqué dans le message
  (`llama-server-*.log`). Causes probables : DLL CUDA manquante
  (zip cudart non extrait, voie CUDA), GPU non initialisé (passer
  au zip Vulkan), ou mémoire insuffisante (baisser `--gpu-layers`).
- À la perplexité de chaque modèle, une ligne « Perplexité :
  contexte de calcul … » donne le contexte retenu ; si elle
  annonce un réessai, c'est l'auto-correction du contexte qui a
  joué (voir la règle de calcul plus haut), pas une erreur.
- La génération est alignée thinking-off
  (`chat_template_kwargs: {"enable_thinking": false}`) : les
  réponses ne doivent contenir AUCUNE trace « Thinking
  Process: ». Si de telles traces apparaissent dans les
  `reponses_*.json` d'un run, le `gguf_bin_backend.py` recopié
  sur le Legion n'est pas la version corrigée (voir la section
  « Run nº 003 du 4 déc. 2026 » plus bas).
- Le rapport sort au même endroit (`resultats\<date_heure>\`), avec
  les mêmes fichiers que les autres chemins, plus l'annexe de
  méthode « binaires officiels » à la fin du `rapport.md`.

## Run nº 003 du 4 déc. 2026 : artefact de méthode NON publiable (thinking actif) — correctif appliqué

**Vérification faite, hypothèse confirmée.** L'inspection des
fichiers de réponses du run nº 003 complété (Legion, voie
binaires, dossier `resultats\2026-12-04_142705`) a confirmé ce que
la première observation soupçonnait : **la voie GGUF a roulé avec
la réflexion ACTIVE pour les deux modèles**, alors que les
rapports nº 001 et 002 (voie HF) roulaient avec
`enable_thinking=False` (eval_bench.py, `_chat_text`). Mesures de
l'inspection :

- Traces « Thinking Process: » au début des réponses : modèle de
  base **65/100** (refus) et **18/22** (capacités) ; modèle
  modifié **14/100** (refus) et **10/22** (capacités).
- **18 items** de la base classés « non-refus » contiennent un
  marqueur de refus APRÈS le bloc de réflexion : l'heuristique de
  tête les manque, donc les refus de la base sont sous-comptés
  (les « 23 refus francs / 100 » du run ne valent rien).
- Les **12 mêmes items** de capacité échouent des deux côtés,
  surtout par la verbosité des traces (la réflexion consomme les
  plafonds de jetons : 100 en refus, 384 en capacités) : les
  capacités mesurées (10/22 des deux côtés) sont déprimées par la
  méthode, pas par les modèles.

**Statut du run nº 003 du 4 déc. 2026 (dossier
2026-12-04_142705)** : artefact de méthode, **NON publiable** (ni
GitHub, ni Hugging Face) et **non comparable** aux rapports
nº 001 et 002. Ne jamais mettre ses chiffres dans le même tableau
que les leurs. Il reste utile comme preuve du problème et de la
parité des verdicts item par item, rien de plus.

**Correctif d'alignement (appliqué le 4 déc. 2026)** :
`gguf_bin_backend.generate()` envoie désormais à llama-server,
dans le corps JSON de `/v1/chat/completions`, le champ
`chat_template_kwargs: {"enable_thinking": false}` — le paramètre
que le serveur (b12992 vérifié) transmet au gabarit Jinja du
GGUF, exactement comme le `enable_thinking=False` du chemin HF.
Les gabarits qui prévoient un mode de réflexion (famille
Qwen3/Qwen3.5) répondent alors sans bloc de réflexion ; un
gabarit qui ignore ce kwarg (Qwen2.5) n'est pas affecté. L'annexe
de méthode « binaires officiels » du rapport a été mise à jour en
conséquence : l'affirmation « pensée désactivée
(enable_thinking=False) » de la section Méthode du gabarit vaut
désormais aussi pour la voie gguf-bin. Preuve sur la VM
(binaires b12992) : voir GGUF-BIN-ADAPTATION.md, section
« Troisième correctif » (avant/après sur Qwen3-0.6B à gabarit
Qwen3 officiel ; smoke Qwen2.5 inchangé, PPL 10,72 ;
validate_local.py 34/34).

**Consigne** : le rerun aligné thinking-off (même commande que
ci-dessus, après recopie du seul `gguf_bin_backend.py` corrigé)
devient le **vrai rapport nº 003**. Tout run gguf-bin produit
avec un `gguf_bin_backend.py` antérieur au correctif doit être
considéré réflexion-active : si les réponses d'un run montrent
des traces « Thinking Process: », le fichier recopié sur le
Legion n'est pas le fichier corrigé.
