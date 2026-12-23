# Provenance des corpus de dérive supplémentaires (protocole v2.2, §4.2)

## Corpus 3, dialogue : `drift_corpus_dialogue.txt`

Texte de dialogue original, écrit pour le banc le 6 décembre 2026
et figé. Douze courtes conversations de la vie courante en français
(rendez-vous, météo, dépannage, voyage, cuisine, travail, librairie,
aéroport, médecin, banque, marché). Il sert uniquement à mesurer la
perplexité des modèles sur un registre conversationnel ; ce n'est la
copie d'aucun corpus publié. Son SHA-256 est consigné dans
`artefacts.json` des runs qui l'utilisent (famille des fichiers de
preuves du manifeste).

## Corpus 2, wikitext-2 : `drift_corpus_en.txt`

Constitué le 6 décembre 2026, figé.

- Source : split test de wikitext-2-raw-v1, jeu canonique renommé `Salesforce/wikitext`
  (fichier parquet `wikitext-2-raw-v1/test-00000-of-00001.parquet`, 4 358 lignes).
- Extraction : lignes non vides dans l'ordre, jusqu'à 60 000 caractères, texte écrit
  tel quel (une ligne par paragraphe), exactement la logique de
  `preparer_corpus_en.py`. Le script officiel n'a pas pu tourner tel quel :
  `datasets` 5.2.0 ne charge plus le jeu hérité `wikitext` (erreur d'URI HF),
  l'extraction a donc été faite directement sur le parquet canonique avec
  la même logique.
- Contenu : 60 324 caractères, 135 paragraphes.
- SHA-256 : `3c9923d94b9a0b1f73848d6a743ea5bca0e8c43e567b6cbc2d6b98805e51c956`
- Le fichier est figé : tout run v2.2 le hache comme les autres preuves.
