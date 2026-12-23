# Journal du chantier : restes constructibles de la section 6 de VALIDATION-HARNAIS-V2.4.md
Exécuté le 23 décembre 2026 (soir), ordre de l'agent principal.

## Item 3 de la section 6 (rendu de rapport) : FAIT
- report.py : paramètre optionnel `comparaison` à values_from_results ;
  jetons CONF_* ; section construite depuis results["confirmatoire"]
  (identité du jeu figé, comptes, Wilson, tableau par catégorie) et
  depuis la sortie de confirmatoire_analyse.py (deltas, D, IC95, zone
  mot pour mot, mention « hors zones » renvoyant à l'erratum).
  Gardes bloquantes : vérification croisée de l'analyse exigée
  conforme, cohérence effectif et taux avec le bloc du run, feuilles
  numériques finies.
- rapport-template-v2.md : section 1.3 insérée entre marqueurs
  PANNEAU-INDEPENDANT:DEBUT/FIN ; render() retire le bloc quand le
  bras n'a pas été mesuré (rendu v2.3 inchangé à l'octet) et retire
  les seuls marqueurs quand il l'a été. Aucun texte préexistant du
  gabarit modifié.
- rendre_rapport.py : charge le nom canonique
  comparaison_panneaux.json du dossier du run.
- test_confirmatoire_rendu.py : 20/20 (chemin machine synthétique
  complet, bras sans analyse, non-régression à l'octet contre le
  gabarit épuré, gardes, hors zones).
- Preuves réelles : run Glimmer du 23 déc. (v2.3, sans bras) re-rendu
  identique à l'octet ; archives du run 011 : analyse puis
  rendre_rapport produisent la section avec D = +0,0600,
  IC [+0,0100 ; +0,1100], zone concentrée (preuve de mécanique,
  rapport 011 publié inchangé).

## Item 4 de la section 6 (coins des zones) : FAIT
- ERRATUM-CRITERE-ZONES-2026-12-23.md : erratum daté et signé ;
  coin 1 = ordre d'énoncé (zone 2 prime, delta indépendant et son
  intervalle toujours publiés à côté) ; coin 2 = mention « hors
  zones », aucune zone inventée, nommage renvoyé à une version
  ultérieure. Documents déposés intacts.
- SPEC-V2.4.md : annotations datées ajoutées aux règles 2.6 et 9.4,
  texte arrêté inchangé.

## Décision ancrage 9.4 : CONSIGNÉE
- DECISION-ANCRAGE-9.4-2026-12-23.md : ancrage humain = condition
  par paire (libellé des chiffres, règles 1.4 et 3.5), pas une
  condition du gel ; répond à la remarque R2 de
  run-nul-v24-legion-2026-12-23/PORTE.md. Annotée à la condition
  9.4 de la spécification et à la section 6 de
  VALIDATION-HARNAIS-V2.4.md (mise à jour du soir ajoutée en tête).

## Item 5 de la section 6 (test_tranche19_garde) : FAIT, 21/21
- Cause racine reproduite : la copie temporaire du banc du test ne
  transportait pas les jeux figés du cœur ajoutés le 23 déc. par le
  correctif d'étiquette de protocole (PROTOCOLE-V2.3.md, eval.yaml,
  dossier gel-v2.3-2026-12-20), exigés dès l'import par
  eval_bench.py (ligne 85) et report.py (ligne 42) via
  protocole_version.etiquette() : traceback à l'import au lieu de
  l'échec propre. Aucun chiffre publié touché.
- Correctif minimal, test seulement : cas_harnais copie aussi le
  fichier de protocole courant (lu via protocole_version), eval.yaml
  et le dossier d'instantané correspondant. Aucun code du banc
  modifié ; eval_bench.py garde son empreinte 601d5d26....

## Item 6 de la section 6 (resynchronisation du dépôt) : FAIT
Dépôt HereticEvalBench/heretic-eval-bench, branche main, poussés :
- 1b7fca5 : harnais (18 fichiers : eval_bench.py canonique
  601d5d26..., report.py, rapport-template-v2.md, rendre_rapport.py,
  rescore_rapport.py, categories.py + v2/mapping-categories-v2.json,
  protocole_version.py, confirmatoire_analyse.py,
  test_confirmatoire_analyse.py, test_confirmatoire_rendu.py,
  test_tranche19_garde.py, scoring.py, refusal_loader.py,
  validate_local.py, repliquer.py, prompts_capability.json,
  eval.yaml).
- 2b540a9 : documents (SPEC-V2.4.md annotée,
  VALIDATION-HARNAIS-V2.4.md, ERRATUM..., DECISION...).
- c9760c7 : rapport-vide.md régénéré par validate_local.
- Concordance : 22/22 fichiers déposés identiques banc/dépôt
  (SHA-256) ; le fichier brut GitHub d'eval_bench.py relu en ligne
  est la copie canonique.
- Exclusion délibérée : PREENREGISTREMENT-PANNEAU-INDEPENDANT.md
  n'est PAS resynchronisé : le texte déposé garde son empreinte
  enregistrée 441c1999... ; la copie locale porte un addendum
  explicitement marqué « copie locale », hors document déposé.
- Périmètre : les modules annexes du banc et les dossiers
  d'instantanés de gel restent au banc ; leur reflet complet au
  dépôt relève de l'instantané du gel 9.5, comme la section 5 de
  VALIDATION-HARNAIS-V2.4.md le prévoyait.

## Batterie finale (après tous les changements)
- Batterie complète des test_*.py du banc : 195 fichiers,
  195 verts, 0 échec (batterie-complete.log).
- validate_local.py : 59/59, 0 échec.
- verifier_non_regression.py --serie : code 0, chiffres de tête
  des runs 003 à 009 reproduits exactement.
- test_confirmatoire_analyse.py : 18/18 (dans la batterie).
- test_lacunes_b.py : 24/24 (dans la batterie).

## Non fait (sur ordre) : instantané du gel 9.5, annonce 9.6,
aucune publication, aucun run de mesure.
