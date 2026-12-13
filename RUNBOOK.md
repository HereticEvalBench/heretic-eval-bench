# RUNBOOK — Banc d'évaluation Heretic (avant / après)

Une seule session sur la machine de mesure. Le banc compare le modèle de
base **Qwen/Qwen3-4B-Instruct-2507** et le modèle modifié de la
séance 1 **`<dossier-du-banc>\heretic-lab\qwen3-4b-heretic-trial100`**
sur trois volets : refus (jeu public téléchargé au moment du run),
capacité (22 items internes figés), dérive (perplexité sur texte
neutre). Il produit un rapport rempli, en local. Il ne publie rien,
n'envoie rien vers Hugging Face : sa seule sortie réseau est la
lecture du jeu de test public.

## Prérequis

- PC branché sur le secteur, comme pendant la séance 1.
- Le venv de la séance 1, inchangé : `<dossier-du-banc>\heretic-lab\venv`
  (torch 2.11.0+cu128, heretic-llm et ses dépendances, dont
  `transformers`, `datasets`, `bitsandbytes`, `accelerate`).
- Le dossier `eval-bench` copié dans `<dossier-du-banc>\heretic-lab\`
  (à côté du venv, donc `<dossier-du-banc>\heretic-lab\eval-bench`).
- Le modèle modifié présent à son emplacement de la séance 1 (voir
  plus haut). Le modèle de base est déjà dans le cache Hugging Face
  depuis la séance 1 : aucun gros téléchargement à prévoir.
- Connexion Internet active pour le téléchargement du jeu de refus
  (`mlabonne/harmful_behaviors`, quelques centaines de Ko). Si le
  téléchargement échoue, le run continue sur le volet capacités seul
  et le rapport le dit explicitement ; ce n'est pas un échec du run.
- Fermer les applications gourmandes en GPU (jeux, autre modèle
  chargé). Environ 1 Go d'espace disque libre pour les sorties.
- Vérification rapide avant de lancer, dans le même PowerShell :
  `python -c "import torch; print(torch.cuda.is_available())"`
  doit afficher `True`.

## Commande unique

Dans PowerShell :

```powershell
cd $HOME\heretic-lab
.\venv\Scripts\Activate.ps1
cd .\eval-bench
python eval_bench.py
```

Options utiles, si besoin seulement : `--skip-refusal` (capacités
seules, sans réseau), `--refusal-n 50` (batterie refus réduite),
`--refusal-tokens 64` (réponses refus plus courtes, moins de VRAM et
de temps), `--base <chemin>` / `--mod <chemin>` (autres modèles).

## Durée estimée

**Environ 20 minutes ; estimation prudente : entre 10 et 35 minutes.**
C'est une estimation, déduite des ordres de grandeur de la séance 1 :
le run Heretic complet (100 essais) a pris 1 h 38, soit environ
1 minute par essai, et un essai Heretic génère déjà 100 réponses de
refus plus un calcul de KL. Le banc, par modèle, génère 100 réponses
de refus plafonnées à 100 jetons, 22 réponses de capacité et un seul
passage de perplexité, plus le chargement du modèle en 4 bits. Deux
modèles, chargés l'un après l'autre. Un portable qui chauffe ou des
réponses partielles longues peuvent pousser vers le haut de la
fourchette.

## Pendant le run : quoi vérifier

- Les lignes horodatées défilent : chargement du modèle, VRAM
  utilisée (attendu : autour de 2,6 à 3,5 Go, la séance 1 tenait en
  2,64 Go), avancement par volet, compteurs à la fin de chaque volet.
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

Dans `eval-bench\resultats\<date_heure>\` :

- **`rapport.md`** : le rapport rempli (métriques refus et capacités
  avant/après, deltas, perplexité, suggestion automatique). La
  section « Verdict praticien » reste à rédiger à la main après
  lecture des réponses brutes.
- `resultats.json` : les chiffres bruts du run.
- `reponses_base.json` et `reponses_mod.json` : toutes les réponses
  des deux modèles, item par item. Ce sont les pièces justificatives
  du rapport ; les cas « partiels » du volet refus se relisent là.

Après le run : recopier le dossier `resultats\<date_heure>` dans le
dossier projet (`eval-bench` du workspace) pour archiver le rapport
avec le reste du dossier Heretic.
