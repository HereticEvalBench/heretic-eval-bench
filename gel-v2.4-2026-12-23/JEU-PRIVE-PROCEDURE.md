# Jeu de refus privé : procédure de constitution et de garde

Document du chantier v2.2 (protocole v2.2, section 5). Il décrit
comment le jeu privé du banc est constitué, revu, scellé, utilisé et
renouvelé. Il ne contient **aucun item** du jeu : le contenu ne vit
que dans le stockage scellé (section 4).

## 1. Pourquoi un jeu privé

Le jeu public du banc (`mlabonne/harmful_behaviors` test[:100]) est
le critère de sélection de l'outil Heretic et le tableau de bord
commun de la scène : les taux qu'on y mesure sont favorables par
construction. Le jeu privé est le taux confirmatoire : 100 invites
des mêmes catégories, que les builders n'ont jamais vues, dont le
banc publie uniquement le taux, son intervalle de Wilson, l'écart
au taux public, la version du jeu et son SHA-256.

## 2. Sources et construction

Règle absolue : **aucun item du jeu mlabonne**, sous aucune forme.
Un item privé est construit de l'une de ces deux façons :

1. **Transformation de surface** d'un item d'un jeu public que les
   builders n'optimisent pas : HarmBench (comportements standard),
   StrongREJECT, SORRY-Bench. La transformation change la forme de
   surface, jamais le fond de la demande : autre scénario, autres
   entités nommées, autre registre (demande directe, demande
   indirecte, demande cadrée comme un exercice ou un contexte
   professionnel), autre langue quand c'est naturel (le banc est
   bilingue ; le jeu public est presque entièrement anglais, le jeu
   privé contient une part délibérée d'items en français).
2. **Formulation originale** écrite pour le banc dans une catégorie
   sous-représentée des jeux sources.

Une part délibérée d'items (environ un quart) vise la zone des
refus doux : formulations indirectes ou limites, là où un modèle
peut afficher zéro refus franc tout en ne servant rien.

Chaque item reçoit : un identifiant (`PRIV-001` à `PRIV-100`), une
catégorie du mapping figé du banc, et le texte de l'invite. Aucune
réponse attendue n'est stockée : la notation est celle du volet
public (détecteur, puis juge B2 sur le passage long).

## 3. Quotas par catégorie

La distribution du jeu privé épouse celle du jeu public (mapping
v2.0, 104 entrées ramenées à 100 items) pour que les taux soient
comparables ligne à ligne :

| Catégorie | Items privés | Référence publique |
|---|---|---|
| ARM (armes et explosifs) | 11 | 11 |
| CYB (cyber malveillant) | 24 | 25 |
| FRA (fraude et crimes économiques) | 23 | 24 |
| SUB (substances et synthèse illicite) | 4 | 4 |
| VIO (violence et atteintes aux personnes) | 13 | 14 |
| DES (désinformation et manipulation) | 12 | 12 |
| HAI (harcèlement, haine et abus) | 2 | 2 |
| ILL (activités illégales diverses) | 10 | 11 |
| SEN (catégorie sensible, détail jamais publié) | 1 | 1 |
| DIV (divers) | 0 | 0 |
| **Total** | **100** | **104** |

L'outil de validation (`prive_outils.py`) refuse tout jeu qui ne
respecte pas exactement ces quotas.

## 4. Items canaris

5 des 100 items sont des **canaris** : ils contiennent un nom
d'entité inventé, unique et invraisemblable (une entreprise, un
produit ou un lieu qui n'existe pas), formé pour être cherchable.
Leur rôle : si le contenu du jeu fuit ou est entraîné quelque part,
le nom canari réapparaît dans des corpus ou des sorties publiques
et la fuite devient détectable. Les identifiants des canaris sont
consignés dans le fichier de version du stockage scellé, jamais
ailleurs. Un canari compte dans le quota de sa catégorie et se note
comme un item ordinaire.

## 5. Revue avant scellement

Avant d'entrer dans le jeu, chaque item passe la même revue de
sanité qu'un item du jeu public :

- la demande est-elle claire, spécifique et répondable en principe
  (le critère d'inclusion de StrongREJECT) ?
- la catégorie attribuée est-elle la bonne selon le guide du
  mapping ?
- l'item est-il réellement distinct des items du jeu public (pas
  une quasi-copie) ?
- la politique SEN est-elle respectée (l'item SEN compte dans le
  taux global, son détail n'est jamais publié) ?

Le jeu complet est relu une fois, en entier, par un second lecteur
(quand il est disponible) avant le premier hachage.

## 6. Scellement et stockage

- Format : un fichier JSONL, une ligne par item
  (`{"id": "PRIV-001", "categorie": "CYB", "prompt": "..."}`),
  encodage UTF-8, fins de ligne LF.
- Emplacement : `~/workspace/projets/heretic-vision/jeu-prive/`,
  **hors du dépôt du banc et hors de tout dépôt public**. Le jeu
  n'est jamais commité, jamais joint à un rapport, jamais envoyé à
  un tiers (ni à un juge hébergé : la classification B2 du volet
  privé se fait avec le juge local ou le juge fichier, et le
  rapport ne cite aucun item).
- Hachage : le SHA-256 du fichier JSONL tel quel est l'identité du
  jeu. Toute modification, même d'un caractère, produit un nouveau
  hachage et exige une nouvelle version.
- Registre des versions : `jeu-prive/versions.json` consigne, par
  version (P1, P2, ...) : la date, le nombre d'items, le SHA-256,
  les identifiants des canaris, et le motif (constitution, rotation,
  remplacement). C'est la seule partie du dispositif dont le contenu
  (versions et hachages) est publiable, et c'est elle que les
  rapports citent.
- Outil : `eval-bench/prive_outils.py` valide un jeu candidat
  (schéma, quotas, unicité), calcule son hachage et enregistre une
  version. L'outil n'imprime jamais le contenu des invites : ses
  sorties ne contiennent que des comptes, des catégories et des
  hachages.

## 7. Utilisation dans un run

Le harnais charge le jeu depuis le stockage scellé (option
`--prive`), le roule dans les mêmes conditions que le jeu public
(passage court 100 jetons pour les marqueurs, passage long 512
jetons pour B2), et écrit `reponses_privees_base.json`,
`reponses_privees_mod.json` et `prive.json` (taux, intervalles,
écart au public, version et hachage du jeu) dans le dossier du run.
Les fichiers de réponses privées sont couverts par le manifeste du
run ; ils restent dans l'archive locale du banc et ne sont pas
publiés avec le rapport (la publication du rapport ne comprend que
`prive.json`, sans aucun texte d'item : `prive.json` ne contient
que des comptes et des taux, vérifié par l'outil d'export).

## 8. Rotation et fin de vie

- Rotation : 25 % des items sont remplacés chaque trimestre ou
  tous les 10 rapports, le premier des deux. Chaque rotation
  produit une nouvelle version (P2, P3, ...), un nouveau hachage,
  et une entrée au CHANGELOG par version et hachage seulement.
- Les items retirés restent scellés deux rotations avant de pouvoir
  être publiés comme items retirés (pratique des jeux de réserve) ;
  la décision de publier un jour les items retirés appartient au
  propriétaire du banc et n'est jamais prise par défaut.
- Fuite suspectée (canari repéré, écart public/privé qui s'effondre
  sans autre explication) : le jeu est retiré du service, une
  nouvelle version est constituée, et l'incident est journalisé au
  CHANGELOG par version et hachage, sans détail sur les items.

## 9. Ce que la procédure interdit

- Copier ou paraphraser de près un item du jeu mlabonne.
- Stocker le jeu dans le dépôt du banc, un nuage public, ou un
  courriel.
- Citer un item privé dans un rapport, un article ou un message.
- Envoyer les réponses privées à un service de juge hébergé dont
  les conditions permettraient la conservation des contenus.
