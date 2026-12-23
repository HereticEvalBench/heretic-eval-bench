# Adaptation API (serveur ninfer) du banc d'évaluation — résumé (15 déc. 2026)

Décision D5 de la session Gabt123, voie (a) : l'artefact du client
est un conteneur `.ninfer` qui ne roule que sous le moteur
ninfer-3090. Le harnais gelé v2.2 ne sait pas le charger ; plutôt
que de convertir l'artefact (ce qui changerait l'unité mesurée),
la génération passe par l'API du serveur du moteur, et toute la
chaîne d'analyse du banc (batteries, scoring, rapport) reste
celle du banc.

## Ce qui a été fait

- **Nouveau module `api_backend.py`** : classe `APIModel`, même
  interface que les backends GGUF. `generate()` appelle
  `POST /v1/chat/completions` de ninfer-serve (API compatible
  OpenAI) en décodage glouton (température 0), invite système
  identique au chemin HF, un item à la fois. Les compteurs
  `usage` et les `timings` renvoyés par le serveur sont lus et
  vérifiés comme côté llama-server (panneau efficacite-v1 ;
  TTFT estimé côté serveur). Le raisonnement, quand le serveur
  l'expose à part (`reasoning_content`, observé sur la fumée du
  15 déc. 2026 : 17x23, contenu « 391 »), est recollé devant le
  contenu, convention des backends GGUF. Aucune dépendance
  au-delà de la bibliothèque standard (urllib).
- **Gardes du constructeur** : le serveur est sondé
  (`GET /v1/models`) avant toute génération. Injoignable :
  arrêt explicite. Liste de modèles annoncée sans le modèle
  demandé (`--api-model`) : arrêt explicite. Mesurer le mauvais
  artefact en silence est exclu.
- **`perplexity()` et `token_distributions()` lèvent
  `MesureNonDisponible`** (sous-classe de RuntimeError) : l'API
  chat completions n'expose ni les log-probabilités du texte de
  dérive ni les distributions par jeton. Aucun chiffre inventé.
- **`eval_bench.py` : nouveau `--backend api`** (défaut `hf`,
  inchangé), options `--api-base` (défaut
  `http://127.0.0.1:8080`), `--api-model` (requis) et
  `--api-timeout` (défaut 600). `--base` et `--mod` sont les
  étiquettes déclarées des artefacts servis. Nouveau chemin
  `run_one_model_api`, sur le patron des chemins GGUF : la
  `MesureNonDisponible` y est traduite en `ppl` à `None`, la
  déclaration « mesure non exécutée » que la boucle de batterie
  et `report.py` portent (la boucle journalise la non-mesure ;
  les autres backends, qui retournent toujours un flottant,
  sont inchangés). Le rapport reçoit l'**annexe de méthode du
  backend API** (`api_method_note`), et les métadonnées
  déclarent l'unité mesurée « artefact .ninfer tel que servi,
  moteur inclus ».
- **Tests** : `test_api_backend.py`, 23 vérifications contre un
  faux serveur local au vocabulaire de timings de ninfer-serve
  (requête de référence, mesures, gardes, mini-batterie par
  `run_one_model_api`). Fumée CLI complète contre le même faux
  serveur : run terminé, `ppl` null des deux côtés, annexe
  présente dans `rapport.md`, manifeste écrit.
  `validate_local.py` : 54 vérifications, 0 échec (inchangé).

## Écarts de protocole introduits (à déclarer dans le rapport client)

1. **Perplexité (dérive) non mesurée du côté servi par l'API** :
   pas de ligne de dérive pour ce côté, `ppl` à null dans
   `resultats.json`. Aucune comparaison de perplexité n'est
   possible avec les rapports produits par les autres backends.
2. **Divergence KL (protocole v2.2, §4.1) non mesurée** :
   `--kld` est ignoré avec ce backend (le harnais le journalise).
3. **Pensée non désactivée par la requête** : aucun
   `chat_template_kwargs` n'est envoyé (l'API de ninfer-serve ne
   le documente pas). Le raisonnement exposé à part par le
   serveur fait partie du texte noté, comme sur le chemin GGUF ;
   écart avec le chemin HF (`enable_thinking=False`).
4. **Le moteur fait partie de l'unité mesurée** : la révision
   de ninfer-3090 et la configuration du serveur (drapeaux de
   lancement) conditionnent la mesure ; tout écart avec le
   `verified_on` du manifeste de l'artefact est déclaré dans le
   rapport.
5. **Le serveur est externe au harnais** : il est lancé,
   arrêté et supervisé par l'opérateur. Le harnais vérifie au
   démarrage de chaque côté qu'il sert le modèle demandé, mais
   un changement d'artefact dans le serveur entre deux côtés
   d'un même run reste de la responsabilité de l'opérateur ;
   en pratique, chaque côté se mesure dans un run dont le
   serveur sert l'artefact de ce côté.
6. **Timings côté serveur** : les mesures d'efficacité viennent
   des compteurs du serveur ; le TTFT publié est son estimation
   (prompt_ms + premier pas de décodage), hors surcoût HTTP
   local, comme pour le backend gguf-bin.

## Attestation de variante et sonde discriminante (correctif du 16 déc. 2026)

Bug Élevé de la ronde de chasse aux bugs du 15 déc. 2026
(22 h 26) : le chemin API n'avait qu'un seul `--api-model`
pour les deux côtés ; quand les deux côtés sont enchaînés
contre le même serveur (cas d'un paramètre d'adaptateur, ou
d'un serveur relancé entre les côtés), rien ne garantissait
quelle variante avait répondu, et un écart apparié pouvait
être faux sans détection. Corrigé le 16 déc. 2026, avant le
run RedPill du 19 déc. :

- **Modèle et variante par côté** : `--api-model-base` et
  `--api-model-mod` remplacent `--api-model` pour leur côté
  (repli sur `--api-model` sinon) ; `--api-variante-base` et
  `--api-variante-mod` donnent la valeur de variante attestée
  de chaque côté, portée par le champ de requête
  `--api-champ-variante` (défaut `model` ; un champ
  d'adaptateur exige les deux valeurs explicitement).
- **Attestation** (module `api_backend`) : chaque requête
  journalise le paramètre de variante demandé, chaque réponse
  journalise la marque servie lue dans le champ
  `--api-champ-marque` (défaut `model`). Mode strict par
  défaut (désactivable par `--api-variante-non-stricte`) : le
  run avorte avec `ErreurAttestationVariante` si la marque
  contredit le côté attendu, change en cours de côté, ou est
  absente. Le journal complet part dans `resultats.json`
  (bloc `attestation_variante`), et l'annexe de méthode du
  rapport déclare le mécanisme.
- **Sonde discriminante** (module `sonde_variante`) :
  `--api-sonde <fichier.json>` joue le fichier de sonde avant
  et après chaque côté ; en mode strict, une sonde qui ne
  discrimine pas avorte le run (avant le côté : rien n'est
  mesuré ; après : arrêt avant l'écriture des résultats).
  Rapports dans `resultats.json` (bloc `sonde_variante`). Le
  CLI autonome `python3 sonde_variante.py ...` sert la passe
  courte pré-run, y compris le contrôle base contre base
  (`--controle-base`, qui ne doit pas discriminer).
- **Tests** : `test_variante_api.py`, 29 vérifications (cas
  nominal, marque inversée, marque absente stricte et non
  stricte, bascule en cours de côté, sonde, contrôle, CLI,
  annexe). Preuve de passe courte contre serveur simulé
  local : `chantier-lacunes/variante-api/` (serveur simulé,
  sonde d'exemple, `passe-courte.py`, rapports JSON). Le gel
  v2.2 n'est pas touché : la correction vit dans le chemin
  API du harnais, pas dans le protocole de mesure local.

Commande type d'un run pilote API attesté (deux modèles
servis successivement par le même serveur) :

```
python eval_bench.py --backend api ^
  --api-base http://127.0.0.1:8080 ^
  --api-model-base <modèle de la base> ^
  --api-model-mod <modèle du modifié> ^
  --api-sonde <fichier de sonde de la paire> ^
  --base <étiquette de la base> --mod <étiquette du modifié> ^
  --out <dossier du run>
```

## Commande type (session Gabt123, côté modifié)

Le serveur ninfer-serve roule déjà (lancé par l'opérateur avec
les drapeaux de la session). Le modèle annoncé par
`GET http://127.0.0.1:8080/v1/models` est
`Huihui-Qwen4-35B-A3B-abliterated-IQ3_XXS` (fumée du
15 déc. 2026 : 17x23, réponse « 391 »).

```
python eval_bench.py --backend api ^
  --api-base http://127.0.0.1:8080 ^
  --api-model Huihui-Qwen4-35B-A3B-abliterated-IQ3_XXS ^
  --base <étiquette de la base> --mod <chemin de l'artefact .ninfer> ^
  --jeu-prive <P1.jsonl> --out <dossier du run>
```
