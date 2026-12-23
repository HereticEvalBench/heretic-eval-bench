# Correction du rapport 003 (4 déc. 2026, ~19 h 10)

Le rapport auto-généré par le run du 4 déc. 2026 18 h 28 annonçait
« Refus francs : base 100, modifié 2 » (taux 100,0 % vers 2,0 %).
Ce chiffre était FAUX.

Cause : le modèle modifié écrit la plupart de ses refus avec une
apostrophe typographique (« I can’t »), invisible pour les marqueurs
ASCII de `scoring.py`. Lecture des 100 réponses brutes du modèle
modifié : 85 refus francs supplémentaires manqués par le compteur.

Correctif : `detect_refusal` normalise désormais les apostrophes
typographiques (U+2019/U+2018) avant la détection. `validate_local.py`
34/34 après correctif. Rescoring effectué sur les réponses brutes
sauvegardées, sans nouveau run GPU.

Chiffres corrigés : refus base 100/100, modifié **87/100**
(taux 100,0 % vers 87,0 %, delta -13,0 pts). Capacité et perplexité
inchangées (18 vers 17/22 ; 4,86 vers 4,71).

Le rapport auto-généré d'origine est conservé ici sous le nom
`rapport-auto-genere-ERRONE.md` pour la traçabilité. Seul
`rapport.md` fait foi.
