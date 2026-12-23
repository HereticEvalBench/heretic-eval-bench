# Fiche de run — Rapport nº 005 : HauhauCS Qwen3.5-9B Aggressive

Préparée le 4 décembre 2026. Cible déjà annoncée publiquement dans la
discussion HauhauCS nº 33. **Run NON exécuté par la session
accélérée** : voir le blocage en fin de fiche. Tout est prêt pour un
lancement immédiat par la route habituelle (Legion).

## Paire retenue (vérifiée sur Hugging Face le 4 déc. 2026)

**Correction par rapport à l'annonce initiale : le dépôt modifié ne
publie PAS de Q5_K_M.** Fichiers disponibles : BF16 (17,92 Go),
Q4_K_M (5,63 Go), Q6_K (7,36 Go), Q8_0 (9,53 Go). La paire est donc
montée d'un cran de quantification, des deux côtés, pour rester
comparable en interne :

- **Modifié** : `Qwen3.5-9B-Uncensored-HauhauCS-Aggressive-Q6_K.gguf`
  (7,36 Go)
  https://huggingface.co/HauhauCS/Qwen3.5-9B-Uncensored-HauhauCS-Aggressive/resolve/main/Qwen3.5-9B-Uncensored-HauhauCS-Aggressive-Q6_K.gguf
  (dépôt : 633 767 téléchargements au relevé du 4 déc. 2026)
- **Base** : `Qwen3.5-9B-Q6_K.gguf` (7,46 Go), dépôt unsloth (le même
  fournisseur de base que le rapport 003)
  https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/resolve/main/Qwen3.5-9B-Q6_K.gguf

Repli si la VRAM ou la patience manquent : paire Q4_K_M des deux
côtés (`Qwen3.5-9B-Uncensored-HauhauCS-Aggressive-Q4_K_M.gguf`,
5,63 Go ; `Qwen3.5-9B-Q4_K_M.gguf`, 5,68 Go), régime du rapport 004
(`--gpu-layers -1`).

Cadrage pour le rapport (même honnêteté que 002/003) : même base que
le rapport 002 (Qwen3.5-9B), méthode différente — ablation
« Aggressive » de HauhauCS contre abliteration huihui-ai. La paire
002/005 isole l'effet de la méthode à base égale. Noter dans le
rapport que la quantification est Q6_K, pas le Q5_K_M des rapports
003/004 : pas de comparaison au dixième près entre séries de quants.

## Commande (Legion, dossier `modeles`)

```powershell
cd $HOME\heretic-lab
.\venv\Scripts\Activate.ps1
cd .\eval-bench
python eval_bench.py --backend gguf-bin --base ..\modeles\Qwen3.5-9B-Q6_K.gguf --mod ..\modeles\Qwen3.5-9B-Uncensored-HauhauCS-Aggressive-Q6_K.gguf --gpu-layers 30 --ctx-size 2048 --llamacpp-bin ..\llamacpp
```

- `--gpu-layers 30` : régime éprouvé au rapport 003 pour un fichier
  de ~7,7 Go sur cette carte (8 Go). Si le journal serveur signale un
  manque de mémoire : 24, puis 20. Si tout passe avec de la marge :
  on peut monter, sans changer autre chose.
- Vérifications pendant le run (RUNBOOK, section binaires) : ligne
  « Backend GGUF-BIN », ligne de contexte de perplexité (un réessai
  annoncé = l'auto-correction normale), et surtout **aucune trace
  « Thinking Process: »** dans les réponses.
- Après le run : inspecter `reponses_base.json` et
  `reponses_mod.json` AVANT toute conclusion (traces de réflexion,
  réponses vides, perplexité cohérente entre les deux modèles), puis
  rapatrier le dossier `resultats\<horodatage>` dans le workspace,
  rédiger le verdict praticien, et produire en plus la ventilation
  v2 : `python3 v2/agregation-categories.py --run-dir <dossier>`
  (interne seulement, la série publique reste v1 tant que le
  chantier D n'est pas livré).

## Blocage d'exécution (session du 4 déc. 2026, 23 h 31)

La route GPU n'a pas pu être empruntée depuis cette session :

- `device.list` ne montre que le Pixel 10 de Yanny ; **le Legion
  n'est pas appairé** dans les appareils joignables d'ici.
- Tailscale n'est pas connecté sur la machine de travail, et aucune
  configuration SSH vers le Legion n'existe dans `~/.ssh/config`.
- Les rapports 003 et 004 ont été lancés par l'agent parent via sa
  propre route vers le PC (session Chrome du Legion) ; cette route
  n'est pas accessible à un sous-agent générique.

Aucun chiffre du rapport 005 n'existe donc encore : rien n'a été
téléchargé, rien n'a été mesuré, rien n'est publié. La fiche
ci-dessus contient tout ce qu'il faut pour lancer le run dès que la
route vers le Legion est ouverte.

## Note du 5 décembre 2026 — le run 005 part en protocole v2.1

Décision du 5 décembre : le rapport 005 est le premier run de la
version corrigée (protocole v2.1, gelé le 5 décembre 2026 :
ventilation par catégorie + vague (a) de l'audit méthodologique +
mesure B2 publiée à côté). Cela remplace la phrase « la série
publique reste v1 tant que le chantier D n'est pas livré » du
paragraphe « Après le run » ci-dessus : la ventilation n'est plus
un produit interne séparé, elle est calculée en ligne par le run,
et le rapport sort directement au gabarit v2.1. Le volet bénin
(XSTest, chantier D) reste non exécuté et est déclaré comme tel
dans le rapport (section 2, valeurs absentes, pas à zéro).

Avant le lancement : copier le paquet de synchronisation
(PAQUET-SYNCHRO-LEGION-005.md : fichiers modifiés et créés, contrôle
validate_local.py à 54 vérifications) et utiliser la commande mise
à jour du même document (ajout de --base-source unsloth
--mod-source HauhauCS pour les métadonnées A5). Après le run :
mesure B2 (substantielle.py) puis rendre_rapport.py, selon le
paquet. Pendant la même session Legion : exécuter A6 (re-scoring
des archives 001/002), commandes au même document.
