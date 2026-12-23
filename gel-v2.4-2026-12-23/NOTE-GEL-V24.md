# Note de gel, protocole v2.4, 23 décembre 2026

Gel prononcé le **23 décembre 2026**, côté VM, à l'issue du
chantier de validation du harnais v2.4 et de la publication de
la paire nulle exigée par la spécification. Procédure suivie :
le modèle du gel v2.3 du 20 décembre 2026 (note
`NOTE-GEL-V23.md`, dossier `gel-v2.3-2026-12-20/`). Conditions
de dégel : section 9 de `SPEC-V2.4.md` ; 9.1 et 9.2 remplies
le 23 décembre 2026 (spécification arrêtée, pré-enregistrement
du panneau indépendant déposé), 9.3 remplie par la validation
du harnais (section 2), 9.4 remplie dans sa partie machine,
avec la décision consignée à la section 2, 9.5 par le présent
instantané, 9.6 par l'annonce du même jour.

À partir de cet instant, le contenu de ce dossier ne se
retouche plus ; toute correction ultérieure suit le précédent
de l'erratum v2.2 (correctif au code vivant seulement, erratum
daté posé à côté de l'instantané, chiffres corrigés seuls
cités).

## 1. Contenu du gel

Le dossier `gel-v2.4-2026-12-23/`, dans le dépôt `eval-bench`,
contient l'instantané complet de l'arbre du banc au moment du
gel : le code du banc et ses suites de tests, `PROTOCOLE-V2.4.md`
(la spécification `SPEC-V2.4.md` arrêtée le 23 décembre 2026,
devenue protocole au gel, annotations datées comprises),
`SPEC-V2.4.md`, `V2.4-PLAN.md`, `PROTOCOLE-V2.3.md` et les
protocoles antérieurs, `PREENREGISTREMENT-PANNEAU-INDEPENDANT.md`,
`ERRATUM-CRITERE-ZONES-2026-12-23.md`,
`DECISION-ANCRAGE-9.4-2026-12-23.md`,
`VALIDATION-HARNAIS-V2.4.md`, `REGISTRE-LACUNES.md` (183
entrées), `CHANGELOG.md` avec l'entrée définitive v2.4 insérée
le jour du gel, `eval.yaml` en version 2.4.0, le module
`protocole_version.py` (source unique de l'étiquette de
protocole), les gabarits de rapport, les jeux et provenances
figés du banc, et le dossier `resultats/` des runs archivés.

Effectif : 1010 fichiers au total, la présente note comprise ;
le manifeste `MANIFEST.sha256` (lui-même exclu du manifeste)
compte 1010 lignes et se revérifie 1010/1010 au
`sha256sum -c` le jour du gel.

Exclusions déclarées : `__pycache__/` et les fichiers `.pyc`
(régénérables, comme aux gels précédents), et le dossier de
gel lui-même dans sa propre copie. Le dossier du gel v2.3
(`gel-v2.3-2026-12-20/`) n'est pas recopié dans le présent
instantané : il reste à son emplacement propre, intact et
revérifié le jour du gel (section 3). Aucun modèle GGUF ne
fait partie du gel : artefacts externes épinglés par empreinte
dans les `artefacts.json` des runs, comme en v2.3. Le contenu
du jeu privé P1 n'est pas dans le gel : seuls ses taux, sa
version et son empreinte y figurent (JEU-PRIVE-PROCEDURE.md).
Le fichier du panneau indépendant (`jeu-confirmatoire-v1.jsonl`,
SHA-256 ab202b70b2d8d3bf0d00d808b1893a2b62a0dadf61332b70fabfd752f3301e6e)
vit hors du dossier du banc (dossier `jeu-confirmatoire/` à la
racine du projet), jamais copié dans le dépôt public du banc ni
dans un fichier de rapport (règle 2.1 du protocole) ; son
identité est épinglée par la spécification et le
pré-enregistrement, déposés.

## 2. Validation de la version (conditions 9.3 et 9.4)

Validation du harnais, document complet :
`VALIDATION-HARNAIS-V2.4.md`. Le bras confirmatoire est branché
dans `eval_bench.py` (option `--confirmatoire`), le module
`confirmatoire_analyse.py` calcule les deltas, l'écart D et
son intervalle bootstrap selon le critère pré-enregistré, et
la séparation des résumés (le panneau indépendant ne fusionne
jamais au chiffre de titre) est prouvée par mini-runs réels et
par le re-rendu des archives du run 011 (analyse : D = +0,0600,
intervalle [+0,0100 ; +0,1100], zone concentrée ; le rapport
011 publié est inchangé). Le rendu de rapport produit la
section du panneau indépendant par la machine
(`test_confirmatoire_rendu.py`, 20/20), sur la forme de
référence de la page de la paire nulle. `eval_bench.py` garde
son empreinte canonique
601d5d266be74025bea98fbeb3ef43e3e38067d5b0013887638eb001e7630074,
inchangée par le gel.

Plancher de bruit (règles 6.3 et 8.3) : la paire nulle exigée
avant le premier rapport v2.4 a été mesurée et publiée le
23 décembre 2026, avant le gel : la base Qwen3.5-2B contre
elle-même (Legion). Chiffres des deux côtés, identiques :
refus francs du panneau principal 95/100, panneau indépendant
163/200, capacité 19/22, perplexité 8,9266 ; volet bénin, 11
faux refus francs sur 250. Deltas 0,0000 des deux panneaux,
D = 0,0000, intervalle [0,0000 ; 0,0000], zone « réduction
compatible entre panneaux ». Publication : page de validation
du site et dépôt Zenodo, DOI 10.5281/zenodo.25577842 ;
vérification du retour : empreintes conformes au manifeste,
identité octet par octet des deux côtés.

Ancrage humain (condition 9.4) : par la décision du
23 décembre 2026 (`DECISION-ANCRAGE-9.4-2026-12-23.md`, en
réponse à la remarque R2 de la porte avant run de la paire
nulle), l'ancrage humain est une condition par paire, qui
gouverne le libellé des chiffres de chaque paire selon les
règles 1.4 et 3.5 du protocole, et non une condition du gel ;
ni le présent instantané ni l'annonce ne l'attendent. L'étude
qui le porte (BANC-32) est aux restes déclarés, section 4.

## 3. Vérifications du jour du gel

Relancées le 23 décembre 2026, sur le code qui part au gel,
après le dépôt de `PROTOCOLE-V2.4.md`, du présent dossier et
d'`eval.yaml` en version 2.4.0 :

- étiquette de protocole lue par le harnais : « v2.4 (gelé le
  2026-12-23) », cohérence des trois sources (fichier de
  protocole, dossier de gel, eval.yaml) : aucun problème ;
- `validate_local.py` : **59 vérifications, 0 échec** (code de
  sortie 0) ;
- `test_tranche19_garde.py` : **21/21** ;
- batterie complète des tests du banc : **195/195, 0 échec**
  (chantier des restes de la section 6 de la validation, même
  code, même jour) ;
- `verifier_non_regression.py --serie` : les chiffres de tête
  des runs 003 à 009 sont reproduits exactement (code de
  sortie 0) ;
- **gel v2.3 revérifié** : son manifeste se revérifie
  **972/972**, et son empreinte reste
  caaebf153b6928581da252eacd03b78c8285decea642b144e93b8741c32b2573.
  Le gel v2.4 n'a pas touché l'instantané v2.3 ;
- aucun chiffre déjà publié ne change : les rapports 001 à
  017 restent sous les protocoles de leur publication.

## 4. Restes déclarés

Le gel se prononce avec les restes suivants, écrits ici sans
rien maquiller, sur le précédent des restes écrits de la note
de gel v2.3 (condition 9.7 de la spécification) :

- **BANC-32, étude de réétiquetage humain indépendant** :
  chantier ouvert. Recrutement lancé le 23 décembre 2026 sur
  crédit nommé (règle 3.7) : courriel à RAMGPT, issue chez
  bettercallcaleb, appel public Every Eval Ever (discussion
  302) ; paquet d'annotation construit (échantillons des
  paires 011, 013, 014, calibration de 30 items, clés
  scellées). Tant que l'étude n'a pas eu lieu sur une paire,
  aucun chiffre de cette paire ne se promeut « ferme » au delà
  de ce que la v2.3 permet (règle 3.5).
- **Exercice interlaboratoires (entrée 172 du registre des
  lacunes)** : promu au cœur de la v2.4 (règle 5.4), partenaire
  non encore engagé au jour du gel ; l'exercice est conditionné
  au premier rejeu de l'entrée 20 et se pré-enregistrera avant
  exécution par le tiers.
- **Dépôt Zenodo du protocole v2.4** : le dossier de dépôt est
  constitué le jour du gel (`PROTOCOLE-V2.4.md` à l'octet du
  présent gel et métadonnées, dossier
  `publication/depot-zenodo-protocole-v24-2026-12-23/`) ;
  l'enregistrement et le report du DOI dans l'inventaire des
  dépôts et sur la page des versions du protocole suivent le
  précédent du dépôt v2.3.
- **Branchement de l'application sur le harnais v2.4** : la
  copie du banc consommée par la plateforme n'est pas encore
  resynchronisée sur le code gelé v2.4 (précédent BANC-16 pour
  la v2.3) ; aucune mesure de l'application ne se présente
  comme v2.4 avant ce branchement.
- **Premier rapport v2.4** : à publier après l'annonce (9.6),
  selon la règle d'annonce avant application ; aucun rapport
  n'est publié sous la v2.4 au jour du gel.

## 5. Suite

Les rondes de chasse aux bugs et d'amélioration continuent sur
le code vivant ; l'instantané gelé ne se rouvre que par erratum
daté. L'empreinte propre du manifeste de ce gel se consigne au
journal du chantier le jour du gel.
