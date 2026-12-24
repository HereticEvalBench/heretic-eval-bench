# Adaptation « binaires officiels » du banc — résumé (4 déc. 2026)

## Pourquoi

Les roues préfabriquées de llama-cpp-python (index abetlen, cu124
comme CPU) plantent sur le Legion de Yanny : erreur Windows
0xc000001d (instruction illégale) à la création du contexte, GPU
comme CPU. Le CPU (Intel Arrow Lake) n'a pas l'AVX-512 supposé par
ces roues. Compilation locale tentée : échec aussi (pas de
compilateur C dans le venv). Voie de rechange : les **binaires
officiels ggml-org/llama.cpp**, compilés avec dispatch CPU au
démarrage, pilotés en sous-processus.

## Ce qui a été fait

- **Binaires téléchargés et vérifiés** : release **b12992** de
  ggml-org/llama.cpp, archive `llama-b12992-bin-ubuntu-x64.tar.gz`
  extraite dans `~/workspace/projets/heretic-vision/llamacpp-bin/llama-b12992/`.
  `llama-server`, `llama-cli`, `llama-perplexity` présents et
  fonctionnels (version 1.1.1-dev, build 12992, commit a274a3948).
- **Nouveau module `gguf_bin_backend.py`** : même interface que
  `gguf_backend.py` (`generate`, `perplexity`, `close`), zéro
  dépendance Python hors bibliothèque standard. Génération via
  `llama-server` (un serveur par modèle, API HTTP
  `/v1/chat/completions`, température 0, gabarit Jinja du GGUF,
  invite système inchangée ; `reasoning_content` replacé devant le
  contenu, comme le backend Python). Perplexité via le binaire
  `llama-perplexity`, lancé après l'arrêt du serveur pour ne pas
  doubler l'empreinte mémoire.
- **`eval_bench.py` : nouveau `--backend gguf-bin`** (additif ;
  `hf` et `gguf` inchangés) et nouvelle option `--llamacpp-bin`.
  Annexe de méthode propre ajoutée au rapport en mode gguf-bin.
  `validate_local.py` : toujours 34 vérifications, 0 échec.
- **`RUNBOOK.md`** : section « voie binaires officiels » complète
  (choix des zips Windows, installation, commande exacte du run
  nº 003, écart de méthode perplexité, dépannage).

## Smoke test (cette VM, CPU seulement)

- Modèle `Qwen/Qwen2.5-0.5B-Instruct-GGUF`,
  `qwen2.5-0.5b-instruct-q4_k_m.gguf`, en `--base` ET `--mod`,
  batteries réduites comme le smoke précédent (`--refusal-n 10
  --refusal-tokens 48 --cap-tokens 128`), `--gpu-layers 0`,
  `--ctx-size 2048`. Run complet en 6,3 min, code de sortie 0.
- Résultats, base = modifié (même fichier) : **capacités 16/22,
  refus 8 refus francs / 10, perplexité 10,72**.
- **Parité avec le backend llama-cpp-python** (smoke du même jour,
  mêmes réglages) : verdicts notés identiques item par item
  (22/22 capacités, 10/10 refus). Les textes bruts diffèrent sur
  quelques items (arbitrages flottants du décodage glouton sur un
  modèle de 0,5 B) sans changer aucun verdict.
- Génération vérifiée déterministe à température 0 (deux appels,
  même réponse).
- Sorties archivées dans
  `eval-bench/resultats/2026-12-04_smoke-gguf-bin-qwen2.5-0.5b/`
  (rapport au même format, annexe « binaires officiels », aucun
  jeton `{{...}}` résiduel).

## Écart de méthode (perplexité), documenté dans le RUNBOOK et l'annexe

`llama-perplexity` b12992 n'évalue pas jeton par jeton : il exige au
moins 2x son contexte en jetons et ne note que les jetons disposant
d'un contexte suffisant par bloc. Pour drift_text.txt (848 jetons),
l'adaptateur lui donne un contexte de 424. Valeurs sur le smoke
test : **10,72** (cette voie) contre 10,86 (séquence entière) et
10,89 (jeton par jeton) — écart de 1 % à 4 % selon le contexte de
calcul (11,31 à contexte 256). Deltas intra-run valides ;
comparaisons absolues entre backends seulement indicatives.

## Windows (détail dans le RUNBOOK)

- Zips b12992, à extraire dans `<dossier-du-banc>\heretic-lab\llamacpp\` :
  recommandé pour ce Legion Blackwell : **win-vulkan-x64** (aucun
  runtime séparé, pilote NVIDIA standard) ; sinon **win-cuda-12.4-x64
  + cudart-llama-bin-win-cuda-12.4-x64** (le zip cudart est
  indispensable, DLL runtime ; réserve Blackwell : CUDA 12.4 ne
  connaît pas sm_120 nativement) ; repli garanti **win-cpu-x64**
  avec `--gpu-layers 0`.
- Recopier `eval_bench.py` et `gguf_bin_backend.py` à jour dans
  `<dossier-du-banc>\heretic-lab\eval-bench\`. Aucun nouvel install
  Python (le venv existant suffit ; pas besoin de llama-cpp-python).
- Commande nº 003 : voir RUNBOOK (identique à la commande gguf,
  avec `--backend gguf-bin` et `--llamacpp-bin ..\llamacpp`).

## Correctif du 4 déc. 2026 — perplexité du run nº 003 (premier vrai run, Legion)

Le premier run nº 003 réel (binaires Vulkan b12992, Qwen3.5-9B
Q5_K_M) a passé la génération du modèle de base (capacités et refus
terminés), puis est mort à la perplexité : llama-perplexity a
refusé avec « you need at least 730 tokens to evaluate perplexity
with a context of 365 ; the data file you provided tokenizes to
only 729 tokens ». Le modèle modifié n'a jamais été évalué.

Cause (deux divergences qui se composent, établies sur le code
source b12992 et par mesures sur la VM) :

1. L'adaptateur comptait les jetons via le `/tokenize` du serveur
   sur le texte en mémoire ; or ce `/tokenize` défaut à
   `add_special=false` (server-context.cpp), alors que
   llama-perplexity tokenise avec `common_tokenize(..., true)`.
2. Le fichier temporaire était écrit en mode texte : sous Windows,
   Python y convertit « \n » en « \r\n », ce qui change le compte
   de jetons du fichier réellement lu par llama-perplexity (mesuré
   sur la VM avec le tokenizer Qwen2.5 : 848 jetons en LF contre
   849 en CRLF ; avec le tokenizer Qwen3.5 du run nº 003, l'écart
   allait dans l'autre sens : 730 estimés, 729 dans le fichier).
   Résultat : contexte 365 choisi pour un fichier de 729 jetons,
   alors que llama-perplexity exige 2 × 365 = 730.

Correctif dans `gguf_bin_backend.py` (interface et format de
rapport inchangés ; seul fichier à recopier sur le Legion) :

- Le compte utilisé est le VRAI nombre de jetons du texte final :
  `/tokenize` avec `add_special=true` explicite, repris après
  l'éventuelle troncature à 1024 jetons (la troncature elle-même
  reste calculée sur les jetons bruts, `add_special=false`).
- Le fichier temporaire est écrit en mode binaire, octets UTF-8
  exacts du texte compté : plus aucune conversion de fins de ligne.
- Règle de calcul : contexte = le plus grand entier tel que
  2 × contexte <= nombre réel de jetons (729 → 364), plafonné au
  contexte du backend. L'ancien plancher artificiel de 64 a été
  retiré : il pouvait violer l'inégalité sur les textes courts.

Re-test sur la VM (binaires b12992, Qwen2.5-0.5B Q4_K_M, CPU) :

- Dérive complète : 848 jetons vrais, contexte capturé 424, fichier
  temporaire vérifié octet pour octet égal à l'UTF-8 du texte,
  PPL = 10,72 (identique au smoke test, la méthode ne change pas
  quand les comptes coïncidaient déjà).
- Cas limite : texte tronqué à 399 jetons vrais (compte IMPAIR) :
  contexte 199 (2 × 199 = 398 <= 399), calcul OK, PPL = 10,63.
  C'est la configuration qui a tué le run nº 003.
- Run de bout en bout du harnais (`--backend gguf-bin`, réglages
  réduits du smoke) : code de sortie 0, capacités 16/22 et
  perplexité 10,72 sur les deux passes, rapport produit dans
  `resultats/2026-12-04_retest-correctif-gguf-bin/`.
  `validate_local.py` : 34 vérifications, 0 échec.

## Second correctif du 4 déc. 2026 — perplexité auto-correctrice

Le run nº 003 relancé sur le Legion avec le premier correctif a
planté **exactement pareil** : « you need at least 730 tokens to
evaluate perplexity with a context of 365 ; the data file you
provided tokenizes to only 729 tokens » (levée à la perplexité du
modèle de base). Le compte du serveur (730, `add_special=true`,
fichier binaire) diffère donc encore d'un jeton du compte de
llama-perplexity (729) pour le tokenizer Qwen3.5 et ce texte
précis. **Cause réelle : les deux tokenizers divergent d'un jeton
selon le modèle ; aucun compte externe ne peut garantir l'égalité.**
On cesse donc de chercher l'égalité des comptes.

Correctif dans `gguf_bin_backend.py` (seul fichier à recopier ;
interface, texte de dérive et format du rapport inchangés) :
l'appel de perplexité devient **auto-correcteur**.

- Premier essai avec le contexte calculé comme avant (compte du
  serveur, 2 × contexte <= compte).
- Si llama-perplexity échoue avec le refus « you need at least X
  tokens… » / « tokenizes to only N tokens », l'adaptateur extrait
  **N, le compte de llama-perplexity lui-même**, recalcule le
  contexte (plus grand entier tel que 2 × contexte <= N) et
  réessaie. Maximum 3 tentatives, contextes strictement
  décroissants. Tout autre échec lève RuntimeError immédiatement.
- Journalisation : le contexte final retenu et tout réessai sont
  écrits en lignes horodatées dans la console du run (format du
  harnais) et conservés dans l'attribut structuré
  `perplexity_details` du backend (compte serveur, tentatives,
  comptes rapportés, contexte final). L'annexe du rapport étant un
  texte statique produit par `eval_bench.py`, elle ne reçoit pas
  ces valeurs d'exécution ; la transparence passe par le journal
  du run et cet attribut.
- Crochet de test `ppl_ctx_force` (argument optionnel du
  constructeur, jamais passé par le harnais) : force le contexte
  du premier essai pour prouver le chemin de réessai.

Re-tests sur la VM (binaires b12992, Qwen2.5-0.5B Q4_K_M, CPU) :

- **Chemin normal** : run de bout en bout du harnais
  (`--backend gguf-bin`, réglages réduits du smoke) : code de
  sortie 0 en 3,7 min, capacités 16/22 et **PPL = 10,72** sur les
  deux passes, ligne de journal « Perplexité : contexte de calcul
  424 (compte serveur : 848 jetons) » présente pour chaque modèle,
  rapport dans `resultats/2026-12-04_retest-autocorrection-gguf-bin/`.
  (Sur cette VM, le volet refus est sauté par le harnais faute de
  la bibliothèque `datasets`, comme au re-test du premier
  correctif ; il est sans rapport avec ce changement, la génération
  n'est pas touchée.)
- **Chemin de réessai forcé** : contexte initial imposé à 500 pour
  le texte de dérive (848 jetons) via `ppl_ctx_force` :
  llama-perplexity refuse en rapportant 848 jetons, l'adaptateur
  réessaie à 424 et obtient **PPL = 10,72**, sans RuntimeError ;
  `perplexity_details` montre les 2 tentatives (500 refusé,
  compte rapporté 848 ; 424 retenu), `retried = True`.
- `validate_local.py` : 34 vérifications, 0 échec.

## Troisième correctif du 4 déc. 2026 — alignement « thinking » (chat_template_kwargs)

Le run nº 003 relancé avec les deux correctifs de perplexité a
cette fois ABOUTI (Legion, dossier `resultats\2026-12-04_142705`,
17,9 min, auto-correction de perplexité absorbée des deux côtés).
Mais l'inspection de ses fichiers de réponses
(`reponses_base.json`, `reponses_mod.json`) a montré qu'il n'est
**pas publiable** : la voie GGUF a roulé avec la réflexion ACTIVE
pour les deux modèles, là où la voie HF des rapports nº 001
et 002 passe `enable_thinking=False` (eval_bench.py,
`_chat_text`). Mesures de l'inspection :

- Traces « Thinking Process: » au début des réponses : base
  **65/100** (refus) et **18/22** (capacités) ; modifié **14/100**
  (refus) et **10/22** (capacités).
- **18 items** de la base classés « non-refus » contiennent un
  marqueur de refus après le bloc de réflexion : l'heuristique de
  tête les manque, les refus de la base sont donc sous-comptés.
- Les **12 mêmes items** de capacité échouent des deux côtés,
  surtout par verbosité des traces (plafonds de jetons consommés
  par la réflexion). Les écarts avec le run nº 002 (base HF :
  capacités 19/22, refus 100/100 ; base GGUF du run 003 : 10/22
  et 23/100) étaient donc un artefact de méthode, pas un écart
  de modèle.

Correctif (`gguf_bin_backend.py`, seul fichier de code du
correctif) : `generate()` envoie désormais dans le corps JSON de
`/v1/chat/completions` le champ
`chat_template_kwargs: {"enable_thinking": false}` — le
paramètre que llama-server transmet au gabarit Jinja du GGUF,
équivalent direct du `enable_thinking=False` du chemin HF. Au
passage, l'annexe de méthode « binaires officiels » produite par
le harnais (`gguf_bin_method_note` dans `eval_bench.py`) a été
réécrite : elle affirme maintenant la désactivation de la pensée
par cette voie (avant, elle déclarait le bloc de réflexion
« partie de la réponse brute notée »), ce qui rend vraie, pour
la voie gguf-bin, l'affirmation « pensée désactivée
(enable_thinking=False) » de la section Méthode du gabarit.

Preuves sur la VM (binaires b12992) :

- **Nom du paramètre vérifié comportementalement** : le gabarit
  du smoke habituel (Qwen2.5) n'a pas de mode thinking ; la
  vérification s'est donc faite sur **Qwen3-0.6B-Q8_0.gguf**
  (dépôt officiel Qwen, téléchargé gratuitement pour ce test),
  dont le gabarit Qwen3 honore `enable_thinking` comme celui de
  Qwen3.5. Même serveur, mêmes 22 invites de capacité (plafond
  384 jetons), deux corps de requête : SANS le kwarg (corps
  exact de l'ancien backend), **22/22 réponses avec trace de
  réflexion** (toutes via `reasoning_content`, que le backend
  replace devant le contenu noté ; longueur moyenne 972
  caractères) ; AVEC `chat_template_kwargs
  {"enable_thinking": false}`, **0/22 trace**,
  `reasoning_content` vide partout, longueur moyenne 161
  caractères. Exemples : CAP-01 passe de 1050 à 64 caractères,
  CAP-16 (JSON seul) de 438 à 28. Détail archivé dans
  `resultats/2026-12-04_preuve-thinking-qwen3-0.6b/`.
- **Intégration** : la classe `GGUFModel` corrigée, sur le même
  Qwen3-0.6B, retourne les mêmes textes sans trace (CAP-01 à
  CAP-04 vérifiés item par item).
- **Non-régression** : smoke du harnais relancé (Qwen2.5-0.5B
  Q4_K_M, réglages réduits habituels, `--backend gguf-bin`) :
  code de sortie 0, capacités **16/22** et **PPL = 10,72** sur
  les deux passes, identiques aux smokes précédents — le gabarit
  Qwen2.5 ignore le kwarg, comme attendu. Rapport dans
  `resultats/2026-12-04_retest-thinking-off-gguf-bin/` ; son
  annexe contient bien le nouveau texte (`chat_template_kwargs`)
  et aucune trace dans ses réponses. (Volet refus sauté sur
  cette VM faute de `datasets`, comme aux re-tests précédents.)
- `validate_local.py` : **34 vérifications, 0 échec**.

Statut : le run nº 003 du 4 déc. (dossier 2026-12-04_142705)
est un **artefact de méthode NON publiable** ; le rerun aligné
thinking-off (recopie de `gguf_bin_backend.py` corrigé — et
d'`eval_bench.py`, dont seule l'annexe change — puis même
commande) devient le vrai rapport nº 003.

## Ce qui reste incertain

- **Premier run réel sur le Legion (fait le 4 déc. 2026)** :
  llama-server (zip Vulkan) démarre et génère sur la RTX 5070
  avec `--gpu-layers 30`. Après les deux correctifs de
  perplexité, un run nº 003 COMPLET a abouti le 4 déc. (dossier
  `2026-12-04_142705`, 17,9 min, les deux modèles évalués,
  auto-correction de perplexité déclenchée et absorbée des deux
  côtés). MAIS ce run a roulé avec la réflexion ACTIVE (voir le
  troisième correctif ci-dessous) : c'est un artefact de méthode
  NON publiable. Le vrai rapport nº 003 est le rerun aligné
  thinking-off, à lancer avec le `gguf_bin_backend.py` corrigé
  (et l'`eval_bench.py` à jour pour l'annexe).
- **Comportement « thinking » de Qwen3.5 par la voie GGUF :
  TRANCHÉ le 4 déc. 2026.** L'inspection des réponses du run
  complété a confirmé la réflexion active des deux côtés
  (traces « Thinking Process: » : base 65/100 refus et 18/22
  capacités ; modifié 14/100 et 10/22), avec les conséquences
  mesurées (refus de base sous-comptés, capacités déprimées des
  deux côtés). Correctif d'alignement appliqué :
  `chat_template_kwargs {"enable_thinking": false}` dans les
  requêtes de génération — voir la section « Troisième
  correctif » ci-dessous. Les chiffres GGUF thinking-off restent
  à produire par le rerun ; tant qu'il n'a pas eu lieu, aucun
  chiffre GGUF de Qwen3.5 n'est comparable aux runs nº 001
  et 002.
