# Correctif étiquette de protocole — 23 décembre 2026

## Le problème

La version de protocole écrite dans les métadonnées de chaque run
était une chaîne codée en dur dans le code : `eval_bench.py` portait
`PROTOCOLE = "v2.1 (gelé le 2026-12-05)"`, `report.py` portait la
même valeur en défaut, et l'en-tête du gabarit
`rapport-template-v2.md` affichait « protocole v2.1 » en dur. Le
contenu du banc est passé en v2.3 (gelée le 20 décembre 2026, DOI
10.5281/zenodo.25503311) sans que ces trois endroits soient mis à
jour. Résultat : les runs des rapports 014 et SmolSwarm (Legion,
23 décembre 2026) ont étiqueté « v2.1 » des mesures faites avec le
banc v2.3. L'écart a été réglé pour 014 par une réserve écrite dans
le rapport publié, et pour SmolSwarm par le contrôle à la réception
côté VM. Ordre de Yanny : que ce genre d'erreur ne se reproduise
plus jamais.

## Le mécanisme (correctif durable, pas un simple changement de chaîne)

Nouveau module `protocole_version.py`, source unique de vérité :

- Aucune constante de version dans le code. L'étiquette se lit
  depuis le banc lui-même : le fichier de protocole gelé courant
  (le `PROTOCOLE-V<x>.<y>.md` de plus haute version présent dans le
  dossier). Version depuis le nom du fichier, date de gel depuis
  son titre. Format produit, inchangé : « v2.3 (gelé le
  2026-12-20) ».
- `verifier_coherence()` recoupe trois sources indépendantes : le
  fichier de protocole gelé, le dossier d'instantané du gel
  (`gel-v<x>.<y>-<date ISO>`) et `eval.yaml` (version et référence
  au fichier). Tout écart est un problème explicite.
- `eval_bench.py` appelle cette vérification au démarrage et
  refuse de mesurer si l'étiquette est incohérente (code de sortie
  2, message « étiquette de protocole incohérente »), avant tout
  chargement de modèle.
- `report.py` : le défaut de rendu vient de la même lecture. Les
  métadonnées des runs historiques portent leur propre étiquette
  et ne sont pas touchées.
- `rapport-template-v2.md` : l'en-tête affiche désormais le jeton
  `{{PROTOCOLE}}` au lieu de la version en dur.
- `validate_local.py` : quatre vérifications nouvelles (cohérence
  des trois sources, étiquette du harnais, étiquette par défaut des
  rapports, détection d'un écart simulé par le garde-fou) plus la
  compilation du nouveau module. Total : 59 vérifications, 0 échec
  côté VM le 23 décembre 2026. Le garde-fou du harnais a aussi été
  éprouvé en réel : instantané du gel retiré temporairement, le
  harnais refuse de démarrer ; état restauré et revérifié ensuite.

À chaque futur gel : déposer le nouveau `PROTOCOLE-V<x>.<y>.md`,
son dossier `gel-v<x>.<y>-<date>` et mettre `eval.yaml` à jour.
Aucune ligne de code à toucher ; un oubli arrête le banc en pleine
lumière au lieu de fausser un run.

## Paquet de synchro Legion (à copier dans <dossier-du-banc>\heretic-lab\eval-bench)

Créé (ajouter) :

- protocole_version.py — source unique de vérité de l'étiquette.

Modifiés (remplacer) :

- eval_bench.py — étiquette lue depuis le banc, garde-fou
  fail-fast au démarrage.
- report.py — défaut d'étiquette lu depuis le banc.
- validate_local.py — vérifications de cohérence (59 au total).
- rapport-template-v2.md — en-tête au jeton {{PROTOCOLE}}.

Documentation (ajouter, lecture seulement) :

- CORRECTIF-ETIQUETTE-PROTOCOLE-2026-12-23.md — la présente note.

Après copie sur le Legion : lancer `validate_local.py` et exiger
59 vérifications, 0 échec, avant tout nouveau run. Le harnais
journalise au démarrage « Étiquette de protocole vérifiée : v2.3
(gelé le 2026-12-20) » ; toute autre ligne à cet endroit est un
arrêt, pas un avertissement.

## Runs Legion lancés avant la synchro

Tout run parti d'une copie du banc antérieure à ce paquet peut
porter l'ancienne étiquette « v2.1 » dans ses métadonnées et dans
l'en-tête de son rapport automatique, même si la mesure a été faite
avec le banc v2.3. À la réception des fichiers sur la VM, revérifier
systématiquement l'étiquette contre le banc réellement synchronisé
(journal de session, hash du mapping) avant toute relecture et
toute publication, comme fait pour SmolSwarm le 23 décembre 2026.
Ne jamais corriger l'étiquette dans les fichiers du run : l'écart
se règle par une mention écrite au dossier, pas par réécriture.
