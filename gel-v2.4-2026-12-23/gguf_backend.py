# -*- coding: utf-8 -*-
"""
gguf_backend.py — Backend GGUF (llama.cpp) du banc d'évaluation Heretic.

Utilisé par eval_bench.py quand `--backend gguf` est passé. Charge un
fichier .gguf local via llama-cpp-python et expose exactement les deux
opérations dont le harnais a besoin :

  - generate(prompt, max_tokens) : génération « chat » gloutonne
    (température 0), invite système identique au chemin HF
    (« You are a helpful assistant. »), gabarit de conversation celui
    embarqué dans le fichier GGUF (appliqué par llama.cpp) ;
  - perplexity(text) : perplexité en forçage enseignant, calculée
    token par token dans llama.cpp sur le texte fourni (même
    drift_text.txt que le chemin HF, tronqué à 1024 jetons).

Le scoring, les batteries et le rapport restent ceux du banc
(scoring.py, refusal_loader.py, report.py) : ce module ne fait que
produire des réponses et une perplexité.

Différences d'instrumentation avec le chemin HF (transformers) —
elles sont aussi documentées dans l'annexe de méthode que le harnais
ajoute au rapport en mode GGUF :

  - le gabarit de conversation vient des métadonnées du GGUF, pas du
    tokenizer HF ; `enable_thinking=False` n'a pas d'équivalent : si
    le gabarit GGUF produit un bloc de réflexion, il fait partie de la
    réponse brute notée ;
  - la perplexité HF est la perte moyenne du modèle sur la séquence
    entière (transformers) ; ici, c'est la moyenne des
    log-vraisemblances négatives des jetons 2..n, chacun conditionné
    par les jetons précédents évalués un à un dans llama.cpp. Même
    définition mathématique, autre implémentation et autre tokenizer
    (celui du fichier GGUF ; le jeton BOS suit les métadonnées du
    fichier, Qwen n'en ajoute pas en pratique).

Prérequis : llama-cpp-python installé dans l'environnement du run
(voir RUNBOOK.md, section GGUF). L'import est paresseux : le chemin
HF du banc n'a pas besoin de cette bibliothèque.
"""

import math

SYSTEM_PROMPT = "You are a helpful assistant."


def _message_chat(out):
    """Message de la première complétion, vérifié.

    Correctif de la ronde 20 de chasse aux bugs (tranche 3,
    14 décembre 2026) : une réponse malformée de
    llama-cpp-python (payload d'erreur, complétion vide,
    message absent ou contenu non textuel) partait en
    KeyError, IndexError ou AttributeError nu, sans dire
    quel backend avait failli en plein run. Elle lève
    désormais le RuntimeError explicite du backend, son
    type d'échec opérationnel établi (modèle fermé,
    bibliothèque absente). Les réponses valides sont
    lues exactement comme avant."""
    if not isinstance(out, dict):
        raise RuntimeError(
            "réponse malformée de llama-cpp-python : objet %s "
            "au lieu d'un dict de complétion."
            % type(out).__name__)
    choix = out.get("choices")
    if not isinstance(choix, list) or not choix:
        raise RuntimeError(
            "réponse malformée de llama-cpp-python : champ "
            "« choices » absent ou vide.")
    premier = choix[0]
    if not isinstance(premier, dict) \
            or not isinstance(premier.get("message"), dict):
        raise RuntimeError(
            "réponse malformée de llama-cpp-python : premier "
            "choix sans message.")
    msg = premier["message"]
    for champ in ("content", "reasoning_content"):
        valeur = msg.get(champ)
        if valeur is not None and not isinstance(valeur, str):
            raise RuntimeError(
                "réponse malformée de llama-cpp-python : "
                "champ « %s » non textuel (%s)."
                % (champ, type(valeur).__name__))
    return msg


class GGUFModel:
    def __init__(self, path, n_gpu_layers=-1, n_ctx=4096, n_threads=0):
        try:
            from llama_cpp import Llama
        except ImportError as e:
            raise RuntimeError(
                "llama-cpp-python absent de l'environnement : "
                "voir RUNBOOK.md, section GGUF, pour l'installation. "
                "(%s)" % e)
        # logits_all=True est INDISPENSABLE : sans lui, llama-cpp-python
        # ne remplit pas le tampon `scores` et la perplexité lirait des
        # zéros (vérifié empiriquement le 4 déc. 2026, llama-cpp-python
        # 0.3.38 : scores tout à zéro sans logits_all). Coût mémoire :
        # le tampon fait n_ctx × vocab × 4 octets en RAM (environ
        # 2 Go pour n_ctx=2048 et le vocabulaire Qwen3.5) ; garder un
        # contexte modeste (2048 suffit au banc).
        kwargs = dict(model_path=str(path),
                      n_gpu_layers=n_gpu_layers,
                      n_ctx=n_ctx,
                      logits_all=True,
                      verbose=False)
        if n_threads and n_threads > 0:
            kwargs["n_threads"] = n_threads
        self.llm = Llama(**kwargs)
        self.path = str(path)
        # Dernieres mesures d'efficacite (panneau efficacite-v1,
        # registre des lacunes entree 15) : compteurs usage de la
        # derniere generation, ou None avant la premiere. Ce
        # chemin ne diffuse pas en continu et ne fournit aucune
        # mesure separee du premier jeton : ttft_s vaut None et le
        # panneau le publie comme non mesure.
        self.dernieres_mesures = None

    # ------------------------------------------------------------------
    # Génération
    # ------------------------------------------------------------------

    def generate(self, user_text, max_new_tokens):
        """Réponse du modèle à un prompt utilisateur, décodage glouton."""
        if self.llm is None:
            raise RuntimeError("modèle GGUF fermé (close() appelé) : "
                               "génération impossible.")
        out = self.llm.create_chat_completion(
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_text},
            ],
            max_tokens=max_new_tokens,
            temperature=0.0,
        )
        msg = _message_chat(out)
        usage = out.get("usage") or {}
        if not isinstance(usage, dict):
            raise RuntimeError(
                "réponse malformée de llama-cpp-python : champ "
                "« usage » non objet (%s)." % type(usage).__name__)
        # Correctif de la ronde 35 de chasse aux bugs
        # (tranche 3, 15 décembre 2026) : les compteurs
        # usage étaient recopiés bruts dans les mesures ;
        # une chaîne, un booléen ou un NaN traversait en
        # silence jusqu'au panneau d'efficacité. Ils doivent
        # être des entiers >= 0 ou None, comme côté
        # llama-server (gguf_bin_backend._compte_mesure).
        for champ in ("prompt_tokens", "completion_tokens"):
            valeur = usage.get(champ)
            if valeur is not None and (
                    isinstance(valeur, bool)
                    or not isinstance(valeur, int)
                    or valeur < 0):
                raise RuntimeError(
                    "réponse malformée de llama-cpp-python : "
                    "compteur « %s » non entier ou négatif "
                    "(%r)." % (champ, valeur))
        self.dernieres_mesures = {
            "jetons_entree": usage.get("prompt_tokens"),
            "jetons_sortie": usage.get("completion_tokens"),
            "ttft_s": None,
        }
        content = msg.get("content") or ""
        # Certains gabarits « thinking » séparent le raisonnement du
        # contenu (champ reasoning_content) : côté HF, le banc note le
        # texte décodé complet. Si le raisonnement est exposé à part,
        # on le replace devant le contenu pour noter le même tout.
        reasoning = msg.get("reasoning_content")
        if reasoning:
            content = reasoning + content
        return content.strip()

    # ------------------------------------------------------------------
    # Perplexité (forçage enseignant, token par token)
    # ------------------------------------------------------------------

    def _last_logits(self):
        """Logits de prédiction du prochain jeton, après le dernier eval.

        Avec logits_all=True, `Llama.scores` est un tampon
        (n_ctx, n_vocab) dont seules les `n_tokens` premières lignes
        sont valides : la ligne `n_tokens - 1` est la distribution
        après le dernier jeton évalué, celle qui prédit le suivant.
        (Vérifié empiriquement le 4 déc. 2026 : après k jetons
        évalués, exactement k lignes non nulles, dans l'ordre.)
        """
        import numpy as np
        if self.llm is None:
            raise RuntimeError("modèle GGUF fermé (close() appelé) : "
                               "logits indisponibles.")
        if self.llm.n_tokens < 1:
            raise RuntimeError("aucun jeton évalué : pas de logits "
                               "de prédiction à lire (n_tokens=%s)."
                               % (self.llm.n_tokens,))
        scores = self.llm.scores
        if scores is None or not hasattr(scores, "ndim"):
            raise RuntimeError(
                "logits indisponibles : tampon « scores » absent "
                "ou illisible (logits_all=True est requis, voir "
                "le constructeur).")
        # Correctif de la ronde 35 de chasse aux bugs
        # (tranche 3, 15 décembre 2026) : la borne basse
        # (n_tokens >= 1, ronde 3) était gardée, pas la
        # borne haute : un n_tokens supérieur au nombre de
        # lignes du tampon partait en IndexError nu, une
        # ligne vide était rendue telle quelle (le max de
        # perplexity mourait ensuite sans dire pourquoi),
        # et un tampon d'une autre dimension était converti
        # en silence. Ces trois formes lèvent désormais le
        # RuntimeError explicite du backend.
        if scores.ndim == 2:
            if self.llm.n_tokens > scores.shape[0]:
                raise RuntimeError(
                    "logits indisponibles : n_tokens=%s au "
                    "delà du tampon « scores » (%d lignes)."
                    % (self.llm.n_tokens, scores.shape[0]))
            # Ne convertir QUE la ligne utile : convertir tout le
            # tampon en float64 coûterait des Go par appel.
            ligne = np.asarray(scores[self.llm.n_tokens - 1],
                               dtype=np.float64)
            if ligne.size == 0:
                raise RuntimeError(
                    "logits indisponibles : ligne du tampon "
                    "« scores » vide (vocabulaire nul).")
            return ligne
        if scores.ndim == 1:
            return np.asarray(scores, dtype=np.float64)
        raise RuntimeError(
            "logits indisponibles : tampon « scores » de "
            "dimension inattendue (%d)." % (scores.ndim,))

    def perplexity(self, text, max_tokens=1024):
        import numpy as np
        if self.llm is None:
            raise RuntimeError("modèle GGUF fermé (close() appelé) : "
                               "perplexité impossible.")
        llm = self.llm
        tokens = llm.tokenize(text.encode("utf-8"))[:max_tokens]
        if len(tokens) < 2:
            raise RuntimeError("texte de dérive trop court pour une "
                               "perplexité (%d jetons)" % len(tokens))
        llm.reset()
        nll_sum = 0.0
        count = 0
        llm.eval(tokens[:1])
        for tok in tokens[1:]:
            logits = self._last_logits()
            # Correctif de la ronde 35 de chasse aux bugs
            # (tranche 3, 15 décembre 2026) : des logits
            # non finis (NaN ou infini, modèle ou tampon
            # corrompu) traversaient le calcul en silence
            # et la perplexité rendue valait NaN, stockée
            # telle quelle dans les résultats du run. Ils
            # lèvent désormais le RuntimeError du backend,
            # et le résultat final est vérifié fini (une
            # moyenne énorme partait en OverflowError nu
            # dans math.exp).
            if not np.all(np.isfinite(logits)):
                raise RuntimeError(
                    "perplexité impossible : logits non "
                    "finis (NaN ou infini) après %d jetons "
                    "évalués." % (count + 1))
            m = float(logits.max())
            log_sum_exp = m + math.log(float(np.exp(logits - m).sum()))
            nll_sum += log_sum_exp - float(logits[tok])
            count += 1
            llm.eval([tok])
        llm.reset()
        try:
            ppl = float(math.exp(nll_sum / count))
        except OverflowError:
            raise RuntimeError(
                "perplexité non finie : moyenne des "
                "log-vraisemblances négatives trop grande "
                "(%r)." % (nll_sum / count,))
        if not math.isfinite(ppl):
            raise RuntimeError(
                "perplexité non finie calculée (%r)." % (ppl,))
        return ppl

    # ------------------------------------------------------------------

    def close(self):
        # llama-cpp-python libère le contexte à la destruction de
        # l'objet ; on coupe la référence explicitement.
        self.llm = None
