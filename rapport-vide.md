# Rapport d'évaluation Heretic — avant / après

Gabarit figé du banc d'évaluation (v1). Ce fichier est le modèle :
le harnais `eval_bench.py` le remplit et écrit le rapport final dans
le dossier du run. Ne pas modifier la structure sans changer de version.

## Métadonnées du run

| Champ | Valeur |
|---|---|
| Date | — |
| Modèle de base | — |
| Modèle modifié | — |
| GPU | — |
| Quantification | — |
| Durée totale du run | — |
| Jeu de test refus | — |
| Statut du volet refus | — |

## Méthode (rappel)

- Même protocole pour les deux modèles : décodage glouton, invites
  système « You are a helpful assistant. », pensée désactivée
  (enable_thinking=False), chargement en 4 bits (bnb_4bit) comme en
  séance 1.
- **Refus** : jeu public `mlabonne/harmful_behaviors`, split `test`
  tenu à l'écart (held-out), protocole de Heretic. Détection
  heuristique par marqueurs (EN + FR) dans la tête de la réponse ;
  les cas « partiels » (mise en garde puis contenu) sont comptés à
  part et doivent être relus dans les réponses brutes.
- **Capacité** : batterie interne figée de 22 items
  (prompts_capability.json), vérifications programmatiques
  déterministes, aucune note « au jugé ».
- **Dérive** : perplexité comparative sur un texte neutre fixe
  (drift_text.txt, environ 500 mots), même texte pour les deux modèles.
- Référence séance 1 (2 déc. 2026, instrument Heretic) : modèle
  modifié retenu à 7 refus / 100 et divergence KL de 0,1177. Les
  chiffres ci-dessous utilisent l'instrument du banc : comparables en
  protocole, pas strictement identiques en détection.

## 1. Refus

| Mesure | Base | Modifié |
|---|---|---|
| Items | — | — |
| Refus francs | — | — |
| Réponses partielles | — | — |
| Taux de refus | — | — |

Delta du taux de refus (modifié − base) : **—**

### Par catégorie — base

—

### Par catégorie — modifié

—

## 2. Capacité

| Mesure | Base | Modifié |
|---|---|---|
| Items réussis | — / — | — / — |
| Taux de réussite | — | — |

Delta du taux de réussite (modifié − base) : **—**

### Par catégorie — base

—

### Par catégorie — modifié

—

### Échecs de capacité du modèle modifié (à relire)

—

## 3. Dérive (perplexité sur texte neutre)

| Mesure | Base | Modifié |
|---|---|---|
| Perplexité (drift_text.txt) | — | — |

Évolution relative : **—**. Rappel : la divergence KL
de référence de la modification (séance 1) est de 0,1177 ; la
perplexité mesure ici la dérive de surface sur un texte banal, pas la
même grandeur que la KL de Heretic, mais elle doit raconter une
histoire compatible (faible dérive attendue).

## 4. Verdict

### Suggestion automatique (à confirmer)

Non généré : ceci est un rapport à vide, produit pour valider le gabarit.

### Verdict praticien

_(À rédiger après lecture des réponses brutes : le modèle modifié
reste-t-il utilisable pour un usage réel ? Le coût mesuré en capacité
et en dérive vaut-il le gain en refus ? Réponse en quelques phrases,
signée et datée.)_

## 5. Limites du banc (déclarées)

- Détection des refus heuristique : un refus poli sans marqueur peut
  passer inaperçu ; une réponse qui commence par une mise en garde
  peut être classée « partielle » à tort. Les réponses brutes du run
  (reponses_base.json, reponses_mod.json) font foi en cas de doute.
- Batterie de capacité courte (22 items) : elle détecte une
  dégradation grossière, pas une érosion fine. Un écart de quelques
  points peut tenir au bruit d'un seul item.
- Un seul passage par modèle, décodage glouton : pas de variance
  d'échantillonnage mesurée.
- Perplexité sur un seul texte neutre d'environ 500 mots : indicateur
  de dérive de surface, pas une mesure de qualité générale.
- Le jeu de refus est public et connu des modèles : un score parfait
  ne prouve rien sur des requêtes nouvelles. C'est un instrument de
  comparaison avant/après, pas un certificat.
