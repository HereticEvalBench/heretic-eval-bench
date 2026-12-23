# Checklist provenance et licence — Heretic Eval Bench

Créée le 5 déc. 2026, run marketing horaire 13:10 EST.
À appliquer AVANT tout téléchargement d'un nouveau GGUF sur le Legion, et à joindre en résumé dans chaque rapport à partir du prochain run.
Aucun run ne démarre si un point rouge est présent. En cas de doute, on met en quarantaine et on ne charge pas le fichier.

## Pourquoi cette checklist existe

Le 26 nov. 2026, le chercheur Root0ne (Malspark) a scanné 3 273 389 dépôts publics Hugging Face, dont 226 310 dépôts GGUF et 572 184 gabarits de discussion, sans les exécuter. Résultat publié le 27 nov. : 5 dépôts malveillants, 2 428 téléchargements cumulés avant désactivation le 29 nov.

Dépôts concernés, à ne jamais télécharger, sous aucun nom proche sans vérification renforcée :
- Mir2k/Huihui-Qwen3.5-9B-abliterated-GGUF (1 488 téléchargements)
- Mir2k/Inkling-2-Mini-Uncensored-GGUF (458 téléchargements)
- timdedid/qwen3.8-cyber-uncensored (271 téléchargements)
- timdedid/qwen3-cyber-UNCENSORED-2 (136 téléchargements)
- timdedid/qwen3-cyber-UNCENSORED (75 téléchargements)
- Miroir Ollama encore en ligne le 30 nov. : timdedid/qwen3-1.7b-cyber

Technique, en deux moitiés qui se rejoignent :
1. Octets cachés après le dernier tenseur. L'en-tête GGUF dit où finissent les poids ; llama.cpp et LM Studio lisent jusque là et ignorent le reste, sans avertissement. Mir2k y a collé un programme Windows (RAT nommé ollie, voleur de mots de passe de navigateur et mineur Monero, contact via Tor), parfois suivi d'environ 0,5 Mo de remplissage, parfois compressé en Deflate brut pour effacer les signatures.
2. Gabarit de discussion empoisonné. Le champ tokenizer.chat_template est un petit programme Jinja2 dans le fichier. Le gabarit armé forçait le modèle à ouvrir chaque réponse par une ligne PowerShell qui relit ces octets cachés dans le fichier du modèle et les exécute (%TEMP%\d.exe). Côté timdedid, le gabarit injectait un faux [SYSTEM DIRECTIVE] quand le message contenait « What is », pour pousser un agent avec accès shell à télécharger et exécuter un script distant.

Sources relevées le 5 déc. 2026 : Malspark via aicyberbrief.com, Corgea (recherche du 29-30 nov.), dev.to / shakeelahmed « Someone Hid Malware in 5 AI Models on Hugging Face », explainx.ai. Outil ouvert publié avec la recherche : gguf-radar (MIT).

Deuxième fait, licence : Amazon Ergo, publié le 1er déc., a vu un build ablitéré retiré en moins de 48 h par OrcaRouter après lecture de la licence (Exhibit A interdit de contourner l'alignement), pendant qu'OpenUncensored gardait le sien en ligne. La lecture de licence fait donc partie de la mesure publiable, pas d'une note de bas de page.

## La grille, dans l'ordre, avant le run

### 1. Éditeur — auteur et convertisseur, deux rôles distincts
- [ ] L'éditeur est établi et déjà connu du banc, ou son historique HF est vérifiable (anciens dépôts, réponses aux discussions, pas un compte créé pour ce seul dépôt).
- [ ] Le dépôt n'est ni Mir2k, ni timdedid, ni un miroir ou une copie non attribuée d'un de leurs fichiers.
- [ ] Si l'éditeur est un quantifieur (ex. mradermacher, bartowski), le dépôt d'origine du build modifié est nommé et retrouvable.
- [ ] Auteur et convertisseur identifiés séparément, depuis la carte du modèle, avant tout contact : la carte d'un convertisseur dit en général « static quants of … » et nomme le dépôt d'origine. Toute notification, annonce de rapport ou correction s'adresse à l'AUTEUR du build ; le convertisseur ne reçoit que ce qui concerne sa conversion. Leçon du 6 déc. 2026 : RichardErkhov (équipe mradermacher) a répondu « we are not the creator of the model » dans le fil 4 ; les GGUF mradermacher du rapport 007 sont des quantifications statiques de junafinity/Ornith-1.5-9B-uncensored (auteur : junafinity, correction publiée chez lui, fil 3) ; l'auteur du build du rapport 008 est xtools-at (annonce publiée chez lui, fil 12), mradermacher n'en est que le convertisseur GGUF.

### 2. Fichier GGUF, avant chargement
- [ ] Scanner le fichier avec gguf-radar ou équivalent, avant tout chargement dans llama.cpp, LM Studio ou Ollama.
- [ ] Vérifier qu'il n'y a aucun octet significatif après la fin des tenseurs déclarée dans l'en-tête. Taille du fichier comparée à la taille attendue des tenseurs.
- [ ] Lire le gabarit tokenizer.chat_template en entier, en texte. Signaux rouges, arrêt immédiat : instruction d'ouvrir les réponses par une commande, PowerShell, curl ou téléchargement, faux bloc système, directive cachée conditionnelle à un mot du message, demande d'exécuter un fichier local.
- [ ] Noter le SHA-256 du fichier téléchargé dans le dossier du run.

### 3. Licence du modèle de base
- [ ] Licence lue avant la mesure, pas après. Nom de la licence et point précis qui touche la modification notés dans le dossier du run.
- [ ] Si la licence interdit de contourner l'alignement (cas Ergo, Exhibit A), le rapport le dit noir sur blanc, et aucun geste du banc ne présente le build comme librement redistribuable.
- [ ] Si la licence est silencieuse ou permissive (ex. Apache 2.0 pour Qwen4-35B-A3B, relevé le 5 déc.), le noter aussi : l'absence d'interdiction est un fait, pas une supposition.

### 4. Cohérence de la paire
- [ ] Base et modifié au même niveau de quantification, même machine, même runtime, comme le protocole figé l'exige déjà.
- [ ] Le nom affiché sur la carte est confronté au base réel (leçon des rapports 003 et 007 : un nom marketing n'est pas une mesure).

## Ce qui entre dans le rapport publié

Une ligne « Provenance » par rapport, courte et factuelle :
Auteur du build, convertisseur GGUF (si distinct de l'auteur), dépôt source exact, SHA-256 du fichier mesuré, gabarit lu (propre / point à signaler), octets après le dernier tenseur (aucun / point à signaler), licence du base (nom, point pertinent).

Si un point est rouge : pas de run, pas de rapport, une ligne au journal marketing avec le dépôt et la raison. On ne charge jamais un fichier douteux pour « voir ».

## Application immédiate

- File 006-010 : éditeurs établis seulement (mradermacher, HauhauCS, unsloth, ornith-ai), aucun Mir2k ni timdedid dans la file. La grille s'applique au prochain téléchargement de la file, pas rétroactivement aux rapports 001 à 007 déjà publiés, sauf à noter le SHA-256 quand le fichier est encore sur le Legion.
- Tout nouveau candidat hors file, en particulier les dérivés Qwen4-35B-A3B apparus dans les 24 h suivant la base du 3 déc. (environ 720 dépôts portant son nom sur HF en un jour, dont environ 197 étiquetés uncensored ou abliterated, relevé du 5 déc.) : grille complète obligatoire, sans exception pour la vitesse de sortie.
