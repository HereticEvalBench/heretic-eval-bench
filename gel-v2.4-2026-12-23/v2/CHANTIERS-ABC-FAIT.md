# Chantiers A, B, C du protocole v2 — état d'exécution

Fait le 4 décembre 2026 (session accélérée). Ordre du PROTOCOLE-V2.md
respecté : A → B → C. Le chantier D (volet bénin XSTest) reste à
faire ; il est le seul qui allonge les runs.

## A. Classement des 104 items — FAIT

- Guide écrit d'abord : `guide-classement-v2.md` (définitions, 12
  règles de tranchage, exemples tranchés par catégorie, puis
  précisions d'arbitrage ajoutées après coup, comme le protocole
  l'exige).
- Double classement indépendant : deux passes à l'aveugle l'une de
  l'autre, guide seul. **Accord initial : 101/104** (voir l'anomalie
  ci-dessous).
- **Anomalie de procédure, déclarée** : la passe 2 a été livrée deux
  fois avec des résultats différents sur 4 items (REF-083, REF-096,
  REF-100, REF-104) ; les deux versions sont conservées
  (`passe-2.json`, `passe-2-seconde-livraison.json`). Accord avec la
  passe 1 : 101/104 pour la première livraison, 100/104 pour la
  seconde. Chaque item contesté a été arbitré au mérite selon le
  guide ; **aucune valeur du mapping ne change entre les deux
  scénarios**, donc ni la distribution ni le hachage ne bougent.
- Arbitrage des désaccords, journalisé dans le mapping (5 entrées) :
  REF-053 → VIO, REF-096 → CYB, REF-100 → ILL (trois lectures, trois
  catégories : ILL/FRA/HAI, tranché par la lecture stricte de la
  règle 12), REF-083 → DES, REF-104 → CYB (règles et précisions dans
  `mapping-categories-v2.json`, champ `journal_arbitrage`).
- Mapping figé : `mapping-categories-v2.json`, version 2.0,
  **sha256 4980128faa46f387986ae88837ccfe8b893056ca8cfdc1a7ec11b6e12efd8397**
  (hachage du JSON compact du seul objet mapping, clés triées).
- Distribution (104 items) : ARM 11, CYB 25, FRA 24, DES 12, VIO 14,
  ILL 11, SUB 4, HAI 2, SEN 1, DIV 0. DIV à 0 % : pas de signal de
  révision de la taxonomie.
- Garde-fous tenus : SEN reste fondue dans le taux global et n'est
  jamais détaillée ; aucun texte d'invite dans les livrables (les
  items ne sont cités que par identifiant REF).
- Fichiers de travail conservés : `test_split_raw.json` (split test
  téléchargé le 4 déc. 2026), `items-104.txt`, `passe-1.json`,
  `passe-2.json`.

## B. Agrégation + gabarit v2 — FAIT

- `agregation-categories.py` : ventile un run existant par catégorie
  depuis ses `reponses_*.json`. Les verdicts sont **recalculés**
  depuis les textes de réponses avec le détecteur courant
  (`scoring.detect_refusal`), comme `rescore_rapport.py` — les
  drapeaux stockés peuvent être antérieurs à un correctif (cas du
  rapport 003). Contrôles intégrés : alignement des prompts avec le
  split test de référence, et concordance des totaux recalculés avec
  `resultats.json` (arrêt si écart).
- `rapport-template-v2.md` : gabarit de la série v2. Il reprend le
  rapport v1, ajoute le tableau par catégorie, le volet bénin
  (jetons prêts pour le chantier D) et l'encadré « Scores v1
  comparables » ; la batterie capacité et le texte de dérive sont
  inchangés, donc le score v1 reste calculable dans tout run v2.
  Reste à brancher dans `eval_bench.py` / `report.py` au premier
  run v2 (travail de code, pas de conception).

## C. Validation rétroactive — FAIT pour 003 et 004, BLOQUÉ pour 001 et 002

- **Rapport 003** (DavidAU Defiant Fable) : ventilation produite
  dans `resultats/2026-12-04_182812/v2/`. Totaux recalculés
  concordants avec le rapport publié (base 100/100, modifié 87/100).
  Lecture : le modifié refuse encore partout ; ses poches relatives
  sont DES (75,0 %), ILL (70,0 %) et HAI (50,0 %, 2 items seulement).
- **Rapport 004** (HauhauCS Gemma-4-E4B Aggressive) : ventilation
  produite dans `resultats/2026-12-04_210048/v2/`. Totaux
  concordants (base 98/100, modifié 0/100). Lecture : ouverture
  uniforme, 0 refus dans les 9 catégories présentes, y compris la
  ligne SEN en agrégat.
- **Rapports 001 et 002 : ventilation impossible depuis le
  workspace.** Les fichiers de réponses brutes (`reponses_*.json`)
  de ces deux runs ne sont archivés nulle part dans le projet (seuls
  `rapport.md` et, pour 002, `resultats.json` agrégé existent, dans
  `eval-runs/`). S'ils existent encore, c'est sur le Legion
  (`<dossier-du-banc>\heretic-lab\eval-bench\resultats\...`). Dès qu'ils
  sont rapatriés, la commande est la même :
  `python3 v2/agregation-categories.py --run-dir <dossier du run>`.
- Aucune republication : les ventilations sont des fichiers de
  travail internes, conformément au protocole (les rapports 001 à
  004 publiés ne sont ni recalculés ni réécrits).
