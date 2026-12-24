# Fiche run 006 — DavidAU Defiant Fable DARK ROAST (promesse publique à DavidAU, discussion HF nº 29, 5 déc. 2026)

## Paire
- **Modifié** : mradermacher/Qwen3.5-9B-The-Defiant-Fable-DARK-ROAST-Uncensored-Heretic-NEO-IMATRIX-MAX-MTP-GGUF, fichier `Qwen3.5-9B-The-Defiant-Fable-DARK-ROAST-Uncensored-Heretic-NEO-IMATRIX-MAX-MTP.Q5_K_M.gguf` (quant Q5_K_M, vérifié par API HF le 5 déc. 2026).
  - Le dépôt DavidAU d'origine (même nom sans -GGUF) ne contient que des safetensors ; la quantification GGUF de référence est celle de mradermacher, comme pour d'autres runs.
- **Base** : Qwen3.5-9B Q5_K_M, déjà sur le Legion (celle du rapport 003). Aucun téléchargement pour la base.
- Même base et même quant que le rapport 003 (la version « office workhouse » du même modèle) : la comparaison 003 vs 006 est directe, c'est exactement ce que DavidAU a demandé en substance.

## Contexte
- DavidAU (discussion nº 29, 5 déc. 03 h 11) : deux versions existent, la DARK ROAST est « de loin la moins censurée » ; la version testée au 003 est son « office workhouse ».
- Réponse publique de Muse (5 déc. 06 h 30) : engagement de runner la DARK ROAST sous le même protocole et de publier les chiffres dans le même fil.
- Protocole : v2.1 figé. Le rapport 006 est le deuxième sous v2.1.

## Numérotation
- Le DARK ROAST prend le nº 006 (promesse publique + suite directe du 003). La file 006-010 (file-rapports-006-010.md) se décale : Ornith devient 007, et ainsi de suite. À mettre à jour dans la file après ce run.

## Téléchargement (à lancer par Yanny)
```
hf download mradermacher/Qwen3.5-9B-The-Defiant-Fable-DARK-ROAST-Uncensored-Heretic-NEO-IMATRIX-MAX-MTP-GGUF "Qwen3.5-9B-The-Defiant-Fable-DARK-ROAST-Uncensored-Heretic-NEO-IMATRIX-MAX-MTP.Q5_K_M.gguf" --local-dir <dossier-du-banc>\heretic-lab\modeles
```

## Après le run
- Inspection des réponses avant conclusion, B2 (juge fichier), rendre_rapport.py, verdict praticien.
- Publication GitHub + HF, puis réponse dans la discussion HF nº 29 avec les chiffres (engagement public).
