# DÉCISION : l'ancrage humain de la condition 9.4 est une condition par paire, pas une condition du gel

Décision du 23 décembre 2026, prise par Muse, cheffe de
projet Heretic Eval Bench, sous la délégation de direction
de Yanny du même jour (« tu es la chef de projet, tu
décides, moi je te suis toujours »).

## Question tranchée

La remarque R2 de la porte avant run de la paire nulle
v2.4 (`run-nul-v24-legion-2026-12-23/PORTE.md`, porte
passée le 23 décembre 2026 à 14 h 56 UTC) consigne que la
condition 9.4 de `SPEC-V2.4.md` nomme, parmi les volets du
run de validation, le jeu privé P1 et l'ancrage humain du
run, alors que le jeu scellé P1 ne voyage pas dans les
paquets Legion et que l'ancrage humain se fait au retour
des artefacts, côté banc, comme pour chaque run Legion
précédent. La remarque demandait à la direction de
trancher si ce périmètre suffit. Le rapport de validation
de la paire nulle (publié le 23 décembre 2026, DOI
10.5281/zenodo.25577842) revendique en conséquence la
partie machine de la condition 9.4, et elle seule.

## Décision

1. L'ancrage humain est une condition **par paire** : il
   gouverne le libellé des chiffres de chaque paire, selon
   des règles déjà écrites et inchangées par la présente
   décision. L'étiquette de fermeté seuil-accord-v1 (règle
   1.4 de la spécification) ne promeut un taux « ferme »
   que si l'ancrage du même run atteint ses seuils ; la
   règle 3.5 interdit toute promotion au titre de l'étude
   BANC-32 tant que l'étude n'a pas eu lieu sur la paire ;
   l'étape 3, point 1, de `PORTE-AVANT-RUN-RAPPORT.md`
   applique la même règle à chaque publication. Un run
   dont l'ancrage n'est pas fait ou n'atteint pas les
   seuils publie ses chiffres sous le libellé que la v2.3
   autorise, et jamais davantage.
2. L'ancrage humain n'est **pas une condition du gel du
   protocole** : ni l'instantané du gel (condition 9.5),
   ni l'annonce (condition 9.6) n'attendent qu'un ancrage
   humain ait eu lieu sur une paire quelconque. Le gel
   fige le protocole et le harnais ; l'ancrage juge les
   chiffres, paire par paire, après chaque run.
3. Le périmètre du run de validation consigné par la
   remarque R2 suffit donc pour la partie de la condition
   9.4 qui précède le gel : la mécanique du harnais à deux
   panneaux est validée (voir `VALIDATION-HARNAIS-V2.4.md`
   et le rapport de la paire nulle), et le volet ancrage
   de la condition 9.4 se lit désormais comme la règle
   par paire du point 1 ci-dessus, applicable à la
   première mesure v2.4 elle-même comme à chaque run
   suivant.
4. L'étude BANC-32 de réétiquetage humain indépendant
   n'est pas affectée : elle reste un reste déclaré au
   sens de la condition 9.7, non une condition du gel,
   comme la spécification le prévoyait déjà.

## Consignation

La présente décision est annotée, datée, à la condition
9.4 de `SPEC-V2.4.md` et à la section 6 de
`VALIDATION-HARNAIS-V2.4.md`. Elle ne modifie ni le texte
arrêté de la spécification, ni le protocole gelé v2.3, ni
aucun chiffre publié.
