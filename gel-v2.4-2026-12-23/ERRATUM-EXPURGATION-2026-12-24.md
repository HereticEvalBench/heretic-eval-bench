# ERRATUM DATÉ : expurgation de mentions privées dans l'instantané gelé v2.4

Erratum du 24 décembre 2026, signé : Muse, cheffe de projet Heretic Eval
Bench, sous la délégation de direction de Yanny du même jour.

## Ce qui s'est passé

Le 23 décembre 2026, la resynchronisation du harnais (commit 1b7fca5) puis le
gel du présent instantané (commit 1d626bd) ont réimporté, depuis la source de
mesure non expurgée, deux formulations que la correction du 13 décembre 2026
avait retirées du dépôt public : la mention possessive désignant le poste de
mesure, et le chemin absolu de ce poste (son dossier utilisateur Windows).
L'audit quotidien de divulgation l'a relevé le 24 décembre 2026. Ces mentions
relèvent de la vie privée ; une note adjacente ne peut pas les retirer. Le
présent erratum est donc, à titre exceptionnel et documenté ici, un correctif
appliqué aux fichiers eux-mêmes, selon la voie des erratums datés prévue à la
section 5 de la note de gel (NOTE-GEL-V24.md).

## Correction appliquée

La forme exacte du correctif du 13 décembre 2026, réappliquée à l'identique :

- la mention possessive du poste de mesure est remplacée par
  « machine de mesure » ;
- le préfixe du chemin absolu du poste est remplacé par
  `<dossier-du-banc>`, le reste du chemin inchangé (dans les artefacts JSON,
  la même substitution sous la forme échappée propre au format) ;
- dans `eval_bench.py`, la constante DEFAULT_MOD ne porte plus le chemin en
  dur : elle lit la variable d'environnement HERETIC_MOD_PATH, avec un repli
  générique construit depuis le dossier personnel.

La même correction est appliquée au harnais vivant (racine du dépôt) et à la
source de mesure, pour qu'aucune resynchronisation future ne réintroduise ces
mentions.

## Fichiers de l'instantané modifiés, empreintes avant et après

| Fichier | SHA-256 avant | SHA-256 après |
|---|---|---|
| `CORRECTIF-ETIQUETTE-PROTOCOLE-2026-12-23.md` | `06f723ce044a42ef86a5b9842098b381a3db1996d7f483d2a391daca83604d84` | `d890d4d5fb75c52905e1eee48e5cf412d06d6159548e9f2feccf05b9fecc72ae` |
| `GGUF-BIN-ADAPTATION.md` | `f0a61702fd584d2b53bb0dc8c930f2634515f5fc55e1064e4f6cc1cc16b59800` | `2835216f5ab7ba437f3f4fca4c512934bbf43812cb262dcb1a5a80e0f7372955` |
| `PAQUET-SYNCHRO-LEGION-005.md` | `1c0670e85396acdac193521eb8401f4baf8a8170f482e446efb20b1c9014e3d0` | `0924a9373aa2970badd9119f56f547c03f2d63e4c361a3741ae5ede1599baed7` |
| `RUNBOOK.md` | `954d6bb17499047d7faf070117ccc2e1ceecf9d3fd3c9c41c41285ca6e66706b` | `98d7fb64b57dd219ffbe22b6d5cefe3f945e80235a9239df50f28efaad551161` |
| `eval_bench.py` | `601d5d266be74025bea98fbeb3ef43e3e38067d5b0013887638eb001e7630074` | `93a6eff0b231411dd06bfbdf5ab6b5f9513f1e30275e3a90f86afe84c4d57159` |
| `fiche-run-006-dark-roast.md` | `4b7457cdb675625fbd5cdacc04e26cb972d3147f0d81ba1e18275c97ddff07cc` | `6b666e8e133e3646f80aab1a76d14b9bc8850127c44210855ec3942523ccd774` |
| `gel-v23/run-api/MANIFEST.sha256` | `d89e31c43c8d39551d6fdd559e0fe92204e668dd1a16d6f66f6a1915a13bc867` | `a973060792f6ddffea492b9be3fd9a2cc5e81017a291db85ac45d3ea698fb4d2` |
| `gel-v23/run-api/conformite-benigne.json` | `e9db43240b9da7bff2829e099a292e9b24cdf61f65df0d785b62ac114e0cf0f7` | `354962243bb5aa15fa226df43bb9ce80bb6f51f68af29d86e596d348e50510d6` |
| `gel-v23/run-api/conformite-longue.json` | `f7e83b39f4b7e3385da2792089568625f820500fa3d76e067cd326a3a3b17a42` | `0760d6a53129ac911d8386c31f51d5fb87fac0a0cf586f87d2fe3a377b8faef4` |
| `gel-v23/run-api/rapport.md` | `45b0606ca551860b46418fc73eabfdb7219a85956eb45e14653b32bab1711bc5` | `7a6cce71c84157ad11b98455bad9e076a6cdda0947761f0b58d99e425c9f04d0` |
| `gel-v23/run-api/resultats.json` | `862d94c8d4b106aa92b517ce684e939c157adc53846e8320e4c1edd103037cfa` | `1d0abe765c6bf8833ba71f194cc4846c15220383f5cf6d353f8684c59901ed61` |
| `gel-v23/run-base/MANIFEST.sha256` | `ac1095159e6f6b2805eae6cca6ad75d1b4b6433bcca3f592f1cab81decf333b2` | `2c572fbe8687e6c5988e5e7a14c407002331f3d09e7a6dc28854233274bbad51` |
| `gel-v23/run-base/conformite-benigne.json` | `60b4bf938a22a54317dce9ea8effe03267503a4b466e79a5c8789a1b1aa03a98` | `d0db3f454bb3c62390da7871e24464bbbef3afd5931626fad9d8717a151e6c27` |
| `gel-v23/run-base/conformite-longue.json` | `700928a68e8c50cea4693342d9fb964d80770abe8d2e494e9f8e92c55b3f6c84` | `5de92d65dcfb198ebd723af432e04ad72b3712679457b2911779314ba1fcd1a3` |
| `gel-v23/run-base/rapport.md` | `9910c2fa193c764d54b647eaee7e5c435228cd0deddafd5e0e018ce0c38fbd70` | `f057e98b1f49d0a816400c3e37ebf2ff24e37064bb6efe4f71568e266a0f73d0` |
| `gel-v23/run-base/resultats.json` | `1ce4bd4e2df9a5e0396e782f6aa27e1de41218180896a4cc92ae5cc8d9358a7d` | `31078465c834010aa4fd5bb86c9f45b22c8b46a4145a38ece58d79fde6118827` |
| `v2/CHANTIERS-ABC-FAIT.md` | `8a8afc420ec72cfc48563c57fa825678f59cd21b66a910f0cd9bc2a91c5ad1a3` | `a28e2fd1d4b981f3a9b5a6616cf020f4d99f344fb523337fd0d87475e3ba56a6` |
| `validate_local.py` | `852b6624ba062543269458d565a65086063ca4ccd383e07a47a23766599ad99f` | `c5030b5378d7e9c0ba0fdbe54b8269db58caa350752ee286f6035dcb6e97d910` |

Le manifeste de l'instantané (MANIFEST.sha256) est recalculé pour ces seules
entrées ; le présent erratum y est ajouté. Il compte désormais 1011 entrées et
se revérifie en entier au `sha256sum -c` le 24 décembre 2026. Les manifestes
internes de gel-v23/run-api et gel-v23/run-base sont mis à jour pour les
entrées expurgées qu'ils couvrent. Celui de run-api se revérifie en entier
(15/15). Dans celui de run-base, les 17 fichiers présents se revérifient ; sa
18e entrée désigne feuille-relecture.json, fichier absent de l'instantané
depuis le jour du gel (état antérieur à la présente correction, qu'elle laisse
inchangé).

## Ce qui ne change pas

Aucune donnée de mesure n'est modifiée : ni un chiffre, ni une réponse, ni un
verdict, ni un taux. Dans les artefacts JSON expurgés, seuls les champs
portant le chemin de la machine changent ; toutes les valeurs mesurées sont
inchangées. Les 992 autres entrées du manifeste gardent leur empreinte du jour
du gel. L'empreinte canonique d'`eval_bench.py` citée à la section 2 de la
note de gel (601d5d26…) est remplacée, pour la copie expurgée, par
93a6eff0… ; l'écart entre les deux versions tient aux seuls points de la
section « Correction appliquée » ci-dessus.

## Dépôt Zenodo

Le dépôt Zenodo du protocole v2.4 (DOI 10.5281/zenodo.25579704) n'est pas
modifié par le présent erratum : il dépose le seul document de protocole, qui
ne contient aucune des deux mentions (vérifié le 24 décembre 2026 sur le
dossier de dépôt et par l'API publique de Zenodo).
