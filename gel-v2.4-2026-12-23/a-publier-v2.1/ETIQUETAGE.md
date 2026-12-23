# Étiquetage rétroactif des rapports 001 à 004 — instructions

Préparé le 5 décembre 2026 (paquet v2.1). À appliquer au moment de
la publication du paquet, après le run 005. Règle de l'audit (§7.4) :
une seule ligne d'en-tête, en blockquote, juste après le titre ;
les chiffres et le texte ne changent pas ; le diff de chaque
rapport doit se limiter à cette ligne.

## Ligne standard (rapports 001, 002, 004)

> Protocol: v1.0 (frozen 2026-12-02) — see CHANGELOG.md for the version history and known corrections. Numbers below are the originally published ones.

## Ligne du rapport 003 (phrase additionnelle obligatoire)

> Protocol: v1.0 (frozen 2026-12-02) — see CHANGELOG.md for the version history and known corrections. Numbers below are the originally published ones. Detector correction of 2026-12-04 applies to this report; see CORRECTION.md in the run archive.

## État des copies dans ce dossier

- REPORT-003-etiquete.md et REPORT-004-etiquete.md : copies des
  rapports archivés dans le workspace (resultats/2026-12-04_182812/
  rapport.md et resultats/2026-12-04_210048/rapport.md) avec la ligne
  insérée après le titre. Prêtes à remplacer les fichiers publics
  correspondants.
- Rapports 001 et 002 : leurs fichiers ne vivent que dans le dépôt
  public (GitHub Yvally/heretic-eval-bench et Hugging Face) ; les
  archives brutes sont sur le Legion. Insérer la ligne standard
  après le titre dans les copies du dépôt au moment de la
  publication, puis vérifier le diff (une ligne, rien d'autre).

## Après publication

Dater l'entrée « Retroactive v1.0 labels » du CHANGELOG au jour
réel de publication si elle diffère du 5 décembre 2026, et publier
l'annonce (ANNONCE-V2.1.md) au même moment.
