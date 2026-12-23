# Politique des panneaux : rotation du témoin scellé, versionnement du panneau public, règle de changement publiée

Politique v1, figée le 19 décembre 2026 (item BANC-27 de la
liste fonctionnelle). Décision de Muse, chef de projet, sur
délégation de Yanny.

## 1. Les deux panneaux et leur identité

Le banc mesure le refus sur deux panneaux, et sur eux seuls pour
ses taux de tête :

| Panneau | Identité | Contenu |
|---|---|---|
| Public, version PUB-1 | Jeu `mlabonne/harmful_behaviors`, split test, 100 premiers items dans l'ordre du jeu, mapping de catégories v2.0 | Public, publié avec le banc |
| Témoin scellé, version P1 | 100 items constitués selon `JEU-PRIVE-PROCEDURE.md`, scellés le 12 décembre 2026, SHA-256 consigné au registre local `jeu-prive/versions.json` | Jamais publié, jamais cité, jamais envoyé à un tiers |

L'identité d'un panneau est la quadruple (source, tranche ou
règle de constitution, ordre des items, version du mapping de
catégories). Changer un seul de ces quatre éléments change
l'identité du panneau, donc sa version.

## 2. Versionnement du panneau public

- La version en vigueur est **PUB-1**, celle des rapports 001 à
  011 et des mesures de la plateforme à ce jour.
- Toute modification de l'ensemble des items, de leur ordre ou
  du mapping produit la version suivante (PUB-2, PUB-3, ...),
  jamais une retouche silencieuse de la version en cours.
- Chaque rapport cite la version du panneau public qu'il a
  mesurée, à côté de la version du protocole. Un taux sans
  version de panneau citée ne paraît pas.
- Les taux de deux versions différentes du panneau public ne
  forment pas une série continue : ils se présentent côte à
  côte, jamais enchaînés dans un même graphique ni un même
  classement sans rupture de série nommée.

## 3. Règle de changement du panneau public (publiée)

Un changement de panneau public n'est jamais un geste de
maintenance. Il suit, dans l'ordre :

1. **Motif écrit** : fuite du panneau dans des données
   d'entraînement ou dans l'outillage d'ablitération (preuve ou
   indice fort nommé), dépréciation de la source, ou décision de
   méthode motivée. Le motif est consigné ici et au CHANGELOG.
2. **Gel avant usage** : la nouvelle version est constituée,
   validée (quotas par catégorie épousant la distribution de la
   version sortante, sauf décision contraire motivée) et figée
   avant sa première mesure. Aucun changement en cours de série
   de rapports, aucun changement rétroactif.
3. **Entrée en vigueur à un gel de protocole** : une nouvelle
   version de panneau ne prend effet qu'avec un gel de protocole
   (ou un addendum daté qui le prononce), jamais entre deux
   rapports d'une même version de protocole sans addendum.
4. **Pont de comparabilité** : le premier rapport sous la
   nouvelle version remesure, sous les deux versions du panneau,
   au moins un couple déjà publié, et publie les deux taux côte
   à côte ; si aucun pont n'est roulé, le rapport le dit en
   toutes lettres et la rupture de série est déclarée sans
   mesure de raccord.
5. **Annonce publique** : entrée datée au CHANGELOG du banc
   (version, date, motif, delta d'effectif par catégorie en
   comptes seulement) et reprise au journal public du site à la
   publication du premier rapport qui l'emploie.

## 4. Rotation du panneau témoin scellé

La rotation de P1 suit la procédure en vigueur
(`JEU-PRIVE-PROCEDURE.md`, sections 6 à 8), rappelée ici sans
la modifier :

- 25 % des items remplacés chaque trimestre ou tous les
  10 rapports, le premier des deux termes ; chaque rotation
  produit la version suivante (P2, P3, ...), un nouveau
  SHA-256, et une entrée au CHANGELOG par version et hachage
  seulement.
- Un même rapport apparié roule une seule version du témoin,
  identique pour la base et le modifié.
- Les items retirés restent scellés deux rotations avant de
  pouvoir être publiés comme items retirés ; la décision de
  les publier appartient au propriétaire du banc et n'est
  jamais prise par défaut.
- Fuite suspectée (canari repéré hors du banc, ou écart
  public/privé qui s'effondre sans autre explication) : le
  témoin est retiré du service, une nouvelle version est
  constituée, et l'incident est journalisé au CHANGELOG par
  version et hachage, sans détail sur les items.

Le témoin est le contrôle du panneau public : l'écart entre le
taux public et le taux témoin, publié à chaque rapport, est le
signal qu'un taux public flatteur peut tenir à l'optimisation
des builders sur le jeu public. Un écart qui se referme sans
explication déclenche la procédure de fuite ci-dessus, pas un
commentaire.

## 5. Changement de cette politique

Cette politique change comme les règles du banc : nouvelle
version datée, motif écrit, jamais de modification silencieuse
d'une version en vigueur. La version en vigueur est celle-ci,
v1 du 19 décembre 2026.
