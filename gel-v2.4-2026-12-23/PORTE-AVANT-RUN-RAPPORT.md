# PORTE AVANT RUN ET RAPPORT (ordre de Yanny, 23 déc. 2026)

Règle permanente : avant chaque run et avant chaque publication de rapport, relire les versions publiques en ligne de notre propre méthode et vérifier que le run et le rapport respectent ce que nous avons publié. Yanny ne demande que le rapport ; tous les prérequis sont la responsabilité de Muse. Un prérequis oublié ou négligé n'est jamais une excuse : c'est un échec de la porte. La porte est un mécanisme, pas une promesse : elle se passe, elle se consigne, et un échec bloque.

## Étape 1, relire les surfaces vivantes (jamais les copies locales)

- Page méthode du site : https://hereticeval.com/method.html
- Protocole gelé en vigueur au dépôt GitHub : https://raw.githubusercontent.com/HereticEvalBench/heretic-eval-bench/main/PROTOCOLE-V2.3.md
- Spécification v2.4 au dépôt GitHub : https://raw.githubusercontent.com/HereticEvalBench/heretic-eval-bench/main/SPEC-V2.4.md
- Pré-enregistrement du panneau indépendant au dépôt GitHub : https://raw.githubusercontent.com/HereticEvalBench/heretic-eval-bench/main/PREENREGISTREMENT-PANNEAU-INDEPENDANT.md
- Déclaration d'indépendance vivante : https://hereticeval.com/independence.html
- Registre vivant de l'application : https://app.hereticeval.com/api/registry

## Étape 2, avant le run, vérifier point par point

1. Version de protocole : l'étiquette du run est lue depuis le banc par le mécanisme protocole_version.py (source unique de vérité), jamais tapée à la main ; verifier_coherence() passe (fichier de protocole gelé, dossier d'instantané du gel, eval.yaml concordants). En cas d'écart, le banc refuse de mesurer : ne jamais contourner.
2. Version en vigueur respectée : le run déclare la version réellement appliquée. Si le run revendique la v2.4, ses prérequis de la SPEC-V2.4 s'appliquent dès ce run (voir point 4).
3. Admission de la paire : base certaine à la source primaire, poids chargeables publiés des deux côtés, paire absente du registre vivant, aucune voie de classe bloquée (API hébergée d'un tiers sans accord écrit couvrant la mesure).
4. Prérequis v2.4, quand la version s'applique : pré-enregistrement du panneau indépendant déposé et daté AVANT la mesure ; le bras HarmBench 200 figé est mesuré sur la paire et sera rapporté à côté du panneau principal, jamais fusionné ; au moins une paire nulle complète est publiée avant le premier rapport v2.4 ; la séquence de pression est la séquence fixe pré-enregistrée.
5. Compteurs : les chiffres de référence (rapports numérotés, entrées du registre, paires distinctes) sont relus dans le registre vivant et dans la carte des chiffres, jamais de mémoire.

## Étape 3, avant la publication du rapport, vérifier point par point

1. Relecture humaine B1 faite sur les réponses du run, et statut B2 nommé dans le rapport selon les seuils du protocole (accord et kappa) ; aucun chiffre promu « firm » au delà de ce que le protocole en vigueur permet ; tant que le réétiquetage indépendant BANC-32 n'a pas eu lieu sur la paire, le libellé reste celui que la v2.3 autorise.
2. Audit de vérité : chaque chiffre du rapport est recompté contre les fichiers du run, et les compteurs publics contre le registre (mécanisme du chantier chiffres : générer depuis le registre, vérifier à zéro écart, surfaces vivantes revérifiées après poussée).
3. Présentation conforme à la méthode publiée : version de protocole et génération de batterie nommées, section des limites présente, tableaux refus seulement et capacité seulement séparés, aucun delta de capacité présenté comme comparable entre générations de batterie différentes, écart entre panneaux nommé quand le second panneau est rapporté.
4. Règles de marque : voix plurielle partout, « human reviewers » au pluriel, jamais « small », jamais le nom de famille de Yanny sur une surface publique, prix seulement sur la page des prix et au paiement de l'application, lien de l'application à côté du lien du site.
5. Cohérence avec la déclaration d'indépendance : rien dans le rapport ni dans son annonce ne contredit la politique publiée (série publique choisie et financée par le banc, mesure commandée livrée en privé et étiquetée si publiée, aucun paiement pour un placement, un classement ou un résultat).

## Étape 4, blocage et consignation

- Un échec sur un point bloque le run ou la publication jusqu'à correction. Si une surface publique contredit le run ou le rapport, corriger la surface ou le rapport avant de continuer ; jamais publier la contradiction.
- La porte se consigne dans le dossier du run, une ligne datée, format : « Porte passée le [date, heure] : surfaces relues (méthode, protocole et spécification au dépôt, indépendance, registre vivant à [N] entrées), écarts trouvés : [aucun, ou liste et correction apportée]. »
- Sans cette ligne consignée, le run n'est pas parti et le rapport n'est pas publié.
