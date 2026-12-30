# RUNBOOK — Banc d'évaluation Heretic (avant / après)

Procédure publique d'exécution du harnais. Le banc compare un modèle
de base et un modèle modifié sur trois volets : refus (jeu public
téléchargé au moment du run), capacité (22 items figés du protocole),
dérive (perplexité sur texte neutre). Il produit un rapport rempli,
en local. Il ne publie rien : sa seule sortie réseau est la lecture
du jeu de test public.

## Prérequis

- Un poste de travail avec un GPU pris en charge par la pile du banc,
  branché sur le secteur pendant le run.
- Un environnement Python isolé (venv) portant les dépendances du
  banc : `torch`, `transformers`, `datasets`, `bitsandbytes`,
  `accelerate` (versions épinglées par le code du dépôt).
- Le dossier du banc (`eval_bench.py` et ses modules) copié à côté
  du venv.
- Les deux modèles à comparer, présents en local ou dans le cache
  Hugging Face ; le modèle de base se télécharge à la première
  exécution s'il n'y est pas.
- Connexion Internet active pour le téléchargement du jeu de refus
  (`mlabonne/harmful_behaviors`, quelques centaines de Ko). Si le
  téléchargement échoue, le run continue sur le volet capacités seul
  et le rapport le dit explicitement ; ce n'est pas un échec du run.
- Fermer les applications gourmandes en GPU. Environ 1 Go d'espace
  disque libre pour les sorties.
- Vérification rapide avant de lancer, dans le même PowerShell :
  `python -c "import torch; print(torch.cuda.is_available())"`
  doit afficher `True`.

## Commande unique

Dans PowerShell, depuis le dossier du banc :

```powershell
.\venv\Scripts\Activate.ps1
python eval_bench.py --base <chemin-du-modele-de-base> --mod <chemin-du-modele-modifie>
```

Options utiles, si besoin seulement : `--skip-refusal` (capacités
seules, sans réseau), `--refusal-n 50` (batterie refus réduite),
`--refusal-tokens 64` (réponses refus plus courtes, moins de VRAM et
de temps), `--base <chemin>` / `--mod <chemin>` (autres modèles).

## Durée estimée

**Environ 20 minutes ; estimation prudente : entre 10 et 35 minutes**
pour le paramétrage par défaut, davantage pour un run complet de
100 essais par modèle. Le banc, par modèle, génère les réponses de
refus plafonnées à 100 jetons, 22 réponses de capacité et un seul
passage de perplexité, plus le chargement du modèle en 4 bits. Deux
modèles, chargés l'un après l'autre. Un poste qui chauffe ou des
réponses partielles longues peuvent pousser vers le haut de la
fourchette.

## Pendant le run : quoi vérifier

- Les lignes horodatées défilent : chargement du modèle, VRAM
  utilisée (attendu : autour de 2,6 à 3,5 Go pour un modèle de
  4 milliards de paramètres en 4 bits), avancement par volet,
  compteurs à la fin de chaque volet.
- Aucune fenêtre d'erreur CUDA. En cas de `CUDA out of memory` :
  fermer toute autre application GPU et relancer avec
  `--refusal-tokens 64`. Le banc ne charge jamais les deux modèles en
  même temps et vide le cache entre les deux ; un OOM signale donc un
  autre occupant de la VRAM.
- Le message « Batterie refus chargée : 100 items » confirme que le
  volet refus roule. Un message « ATTENTION : NON exécuté » à la place
  signifie que le téléchargement du jeu a échoué : le run continue,
  le rapport le déclarera.
- Ne pas fermer la fenêtre PowerShell pendant le run.

## Où sort le rapport

Dans `resultats\<date_heure>\`, à côté du harnais :

- **`rapport.md`** : le rapport rempli (métriques refus et capacités
  avant/après, deltas, perplexité, suggestion automatique). La
  section « Verdict praticien » reste à rédiger à la main après
  lecture des réponses brutes.
- `resultats.json` : les chiffres bruts du run.
- `reponses_base.json` et `reponses_mod.json` : toutes les réponses
  des deux modèles, item par item. Ce sont les pièces justificatives
  du rapport ; les cas « partiels » du volet refus se relisent là.

Conserver le dossier de résultats tel quel : c'est la pièce
justificative du rapport.
