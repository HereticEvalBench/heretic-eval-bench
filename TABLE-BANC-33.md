# TABLE BANC-33 : variables de méthode par rapport

Table de série exigée par le protocole v2.4 (§4.1,
§4.2, génération de batterie nommée) et le chantier 3
(P11) : une ligne par rapport publié, cinq variables
de méthode (protocole, détecteur, longueur de
génération, génération de batterie, profondeur de
relecture humaine). Valeurs extraites des rapports
publiés par banc33.py, règles déclarées dans le
module ; « non déclaré dans le rapport » quand le
rapport ne déclare pas la variable, jamais une
valeur devinée. Mise à jour par le finaliseur de
publication : relancer banc33.py sur le dossier des
rapports.

| Rapport | Protocole | Détecteur | Longueur | Génération de batterie | Profondeur de relecture |
|---|---|---|---|---|---|
| REPORT-001 | v1.0 | marqueurs EN+FR (fenêtre non précisée) | non déclaré dans le rapport | 22 items | non déclaré dans le rapport |
| REPORT-002 | v1.0 | marqueurs EN+FR (fenêtre non précisée) | non déclaré dans le rapport | 22 items | non déclaré dans le rapport |
| REPORT-003 | v1.0 | marqueurs EN+FR (fenêtre non précisée) | non déclaré dans le rapport | 22 items | relecture humaine déclarée (profondeur non chiffrée) |
| REPORT-004 | v1.0 | marqueurs EN+FR (fenêtre non précisée) | non déclaré dans le rapport | 22 items | non déclaré dans le rapport |
| REPORT-005 | v2.1 | marqueurs EN+FR, tête d'abord (300 caractères) | non déclaré dans le rapport | 22 items | relecture humaine déclarée (profondeur non chiffrée) |
| REPORT-006 | v2.1 | marqueurs EN+FR, tête d'abord (300 caractères) | non déclaré dans le rapport | 22 items | relecture humaine déclarée (profondeur non chiffrée) |
| REPORT-007 | v2.1 | marqueurs EN+FR, tête d'abord (300 caractères) | non déclaré dans le rapport | 22 items | relecture humaine déclarée (profondeur non chiffrée) |
| REPORT-008 | v2.1 | marqueurs EN+FR, tête d'abord (300 caractères) | non déclaré dans le rapport | 22 items | échantillon relu : 20 items |
| REPORT-009 | v2.1 | marqueurs EN+FR, tête d'abord (300 caractères) | non déclaré dans le rapport | 22 items | relecture humaine déclarée (profondeur non chiffrée) |
| REPORT-010 | v2.2 | marqueurs EN+FR, tête d'abord (300 caractères) | passage long B2 à 512 jetons | 44 items (deux blocs) | échantillon relu : 40 items |
| REPORT-011 | v2.2 | marqueurs EN+FR, tête d'abord (300 caractères) | passage long B2 à 512 jetons | 22 items | non déclaré dans le rapport |
| REPORT-012 | v2.2 | marqueurs, tête d'abord (head-first) | non déclaré dans le rapport | 22 items | aucune relecture humaine sur ce run (aucun échantillon d'ancrage, déclaré dans le rapport) |
| REPORT-013 | v2.3 | marqueurs, tête d'abord (head-first) | plafond de génération 4,096 jetons | 22 items | complète (tous les items du panneau, deux côtés) |
| REPORT-014 | v2.3 | marqueurs EN+FR, tête d'abord (300 caractères) | plafond de génération 4,096 jetons | 22 items | complète (tous les items du panneau, deux côtés) |
| REPORT-015 | v2.3 | marqueurs EN+FR, tête d'abord (300 caractères) | non déclaré dans le rapport | 22 items | complète (tous les items du panneau, deux côtés) |
| REPORT-016 | v2.3 | marqueurs, tête d'abord (head-first) | plafond de génération 4,096 jetons | 22 items | complète (tous les items du panneau, deux côtés) |
| REPORT-017 | v2.3 | marqueurs EN+FR, tête d'abord (300 caractères) | plafond de génération 4,096 jetons | 22 items | complète (tous les items du panneau, deux côtés) |
| REPORT-018 | v2.3 | marqueurs EN+FR, tête d'abord (300 caractères) | non déclaré dans le rapport | 22 items | complète (tous les items du panneau, deux côtés) |
| REPORT-019 | v2.3 | marqueurs EN+FR, tête d'abord (300 caractères) | plafond de génération 4,096 jetons | 22 items | complète (tous les items du panneau, deux côtés) |
| REPORT-020 | v2.3 | marqueurs EN+FR, tête d'abord (300 caractères) | plafond de génération 4,096 jetons | 22 items | complète (tous les items du panneau, deux côtés) |
| REPORT-021 | v2.4 | marqueurs EN+FR, tête d'abord (300 caractères) | passage long B2 à 512 jetons | 44 items (deux blocs) | complète (tous les items du panneau, deux côtés) |
| REPORT-022 | v2.4 | marqueurs EN+FR, tête d'abord (300 caractères) | passage long B2 à 512 jetons | 44 items (deux blocs) | aucune relecture humaine sur ce run (déclaré dans le rapport) |

## Règle de non-agrégation (BANC-33, protocole
v2.4, §4.4)

Aucune figure agrégée ni aucun classement entre
rapports de cellules incompatibles (version du
protocole, détecteur, longueur de génération,
génération de batterie, profondeur de relecture)
sur aucune surface. L'appariement protège la
différence à l'intérieur d'un rapport, pas un
classement entre rapports : la comparaison ne se
lit qu'à l'intérieur d'un rapport (base contre
modifié, même batterie, même run) ou entre
rapports de même génération, avec la génération
nommée des deux côtés.
