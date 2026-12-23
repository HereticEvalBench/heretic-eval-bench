# -*- coding: utf-8 -*-
"""
gguf_bin_backend.py — Backend GGUF « binaires officiels » du banc
d'évaluation Heretic.

Variante de gguf_backend.py qui n'utilise PAS llama-cpp-python :
elle pilote les binaires officiels de ggml-org/llama.cpp
(llama-server et llama-perplexity) en sous-processus. Elle existe
parce que les roues préfabriquées de llama-cpp-python plantent sur
certains processeurs récents (erreur Windows 0xc000001d, instruction
illégale, vue sur un Intel Arrow Lake sans AVX-512) : les binaires
officiels sont compilés pour un jeu d'instructions plus conservateur
et n'ont pas ce problème.

Interface strictement identique à gguf_backend.GGUFModel, pour que
eval_bench.py puisse l'utiliser via la même boucle de batterie :

  - generate(prompt, max_tokens) : génération « chat » gloutonne
    (température 0), invite système identique (« You are a helpful
    assistant. »), gabarit de conversation celui embarqué dans le
    fichier GGUF (appliqué par llama-server, moteur Jinja). La
    génération passe par l'API HTTP de llama-server
    (POST /v1/chat/completions), un serveur par modèle, démarré à la
    construction et arrêté à close().
  - perplexity(text) : perplexité en forçage enseignant calculée par
    le binaire llama-perplexity sur le même drift_text.txt (tronqué
    à 1024 jetons comme les autres backends ; voir l'écart de
    méthode ci-dessous).
  - close() : arrête le serveur.

Différences d'instrumentation avec gguf_backend.py (llama-cpp-python)
— elles sont aussi documentées dans l'annexe de méthode que le
harnais ajoute au rapport en mode « gguf-bin » :

  - Génération : même moteur llama.cpp, même gabarit, même décodage
    glouton, mais via le processus llama-server au lieu de la
    bibliothèque liée. Aucune différence de principe attendue.
  - Pensée (thinking) : désactivée comme sur le chemin HF. Le
    chemin HF passe enable_thinking=False au gabarit du tokenizer ;
    ici, chaque requête de génération envoie à llama-server
    chat_template_kwargs {"enable_thinking": false}, transmis au
    gabarit Jinja embarqué dans le GGUF. Correctif du 4 déc. 2026,
    après le run nº 003 : sans lui, les gabarits de la famille
    Qwen3/Qwen3.5 génèrent leur bloc de réflexion DANS la réponse
    brute (traces « Thinking Process: » au début de 65/100 réponses
    de refus et 18/22 réponses de capacité du modèle de base du
    run nº 003), ce qui déprime les capacités des deux côtés et
    fait manquer à l'heuristique de tête les refus émis après le
    bloc (18 items de la base classés « non-refus » en contenaient
    un). Le run nº 003 du 4 déc. 2026 (dossier 2026-12-04_142705)
    est donc un artefact de méthode NON publiable ; le rerun
    aligné thinking-off est le vrai rapport nº 003. Preuve du
    correctif sur la VM (Qwen3-0.6B, gabarit Qwen3 officiel,
    binaires b12992) : voir GGUF-BIN-ADAPTATION.md. Un gabarit qui
    ne connaît pas ce kwarg l'ignore simplement (smoke Qwen2.5 :
    aucun changement, PPL 10,72 inchangée).
  - Perplexité : llama-perplexity (build b12992) évalue le texte
    par blocs avec décalage de contexte, et il exige au moins deux
    fois la taille du contexte en jetons ; il ne note en outre que
    les jetons disposant d'un contexte suffisant dans leur bloc,
    pas les jetons 2..n un par un comme le backend llama-cpp-python.
    Le texte de dérive du banc fait 848 jetons : l'adaptateur règle
    donc le contexte de llama-perplexity à la moitié du nombre de
    jetons (424), le maximum accepté. Écart mesuré le 4 déc. 2026
    sur le modèle de smoke test (Qwen2.5-0.5B Q4_K_M, même texte) :
    10,72 par llama-perplexity à contexte 424, contre 10,86 pour le
    calcul séquence entière et 10,89 pour le jeton par jeton du
    backend Python, soit un écart de l'ordre de 1 % à 4 % selon le
    contexte de calcul (11,31 à contexte 256). Même ordre de
    grandeur, et à l'intérieur d'un run, base et modifié passent par
    exactement le même chemin : les deltas restent valides. Les
    valeurs absolues ne se comparent entre backends qu'à titre
    indicatif, jamais au dixième près.
  - Compte de jetons du texte de dérive et contexte de
    llama-perplexity (correctifs du 4 déc. 2026, après les deux
    échecs du run nº 003 sur Windows) : llama-perplexity exige au
    moins deux fois son contexte en jetons ; le contexte doit donc
    être calculé sur le nombre de jetons qu'IL compte. Or ce
    compte n'est pas reproductible exactement de l'extérieur :
    (1) le fichier temporaire est écrit en mode BINAIRE, octets
    UTF-8 exacts du texte final, sans la conversion de fins de
    ligne que le mode texte de Python applique sous Windows
    (« \n » devient « \r\n », ce qui change le compte de jetons :
    écart mesuré de 1 jeton sur ce texte, dans un sens ou l'autre
    selon le tokenizer ; premier échec du run nº 003 : 730 jetons
    estimés, 729 dans le fichier) ; (2) le compte initial est
    demandé au serveur via /tokenize avec « add_special »
    explicite à true, comme llama-perplexity (common_tokenize(...,
    true) dans son code b12992), alors que le /tokenize du serveur
    défaut à add_special=false. Malgré ces deux précautions, les
    deux tokenizers peuvent encore diverger d'un jeton selon le
    modèle : au second essai du run nº 003 (Qwen3.5-9B), le serveur
    comptait 730 jetons et llama-perplexity 729, et le contexte 365
    a été refusé exactement comme la première fois. L'appel est
    donc AUTO-CORRECTEUR : si llama-perplexity refuse en annonçant
    son propre compte N (« the data file you provided tokenizes to
    only N tokens »), l'adaptateur recalcule le contexte sur N, la
    seule mesure qui compte pour lui (plus grand entier tel que
    2 × contexte <= N), et réessaie ; 3 tentatives au plus,
    contextes strictement décroissants. Le contexte finalement
    utilisé et tout réessai sont journalisés : lignes horodatées
    sur la console du run et attribut structuré
    « perplexity_details » (l'annexe du rapport, elle, est un texte
    statique produit par eval_bench.py et ne reçoit pas les
    valeurs d'exécution). Règle du premier essai : contexte = le
    plus grand entier tel que 2 × contexte <= compte du serveur,
    plafonné au contexte du backend (848 jetons → contexte 424 ;
    729 jetons → contexte 364).
  - Troncature à 1024 jetons : obtenue en tokenisant le texte via
    le serveur (POST /tokenize, jetons bruts sans spéciaux), puis,
    si besoin, en détokenisant les 1024 premiers jetons
    (POST /detokenize). Le compte final est ensuite repris sur le
    texte tronqué (voir le point précédent), donc un éventuel écart
    d'un jeton à la frontière de détokenisation est absorbé par le
    calcul du contexte.
  - llama-perplexity est lancé APRÈS l'arrêt du serveur : les deux
    processus chargent chacun le modèle, et les faire coexister
    doublerait l'empreinte VRAM. L'ordre du harnais (générations,
    puis perplexité, puis déchargement) rend cet arrêt sans effet.

Prérequis : les binaires officiels llama.cpp (voir RUNBOOK.md,
section « voie binaires officiels »). Le dossier des binaires se
résout dans cet ordre : argument bin_dir, variable d'environnement
LLAMACPP_BIN_DIR, dossier « llamacpp » à côté de ce fichier, PATH.
Aucune dépendance Python au-delà de la bibliothèque standard.
"""

import json
import math
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

# Registre des lacunes, entree 125 : verification de la version
# des binaires contre le seuil fige b12658 (regle
# version-binaires-v1 de version_binaires.py). Avertissement
# journalise au demarrage si le verdict n'est pas « conforme »,
# jamais un blocage du run.
import version_binaires  # noqa: E402

SYSTEM_PROMPT = "You are a helpful assistant."


def _choix_chat(out, route):
    """Premier choix et son message, vérifiés.

    Correctif de la ronde 20 de chasse aux bugs (tranche 3,
    14 décembre 2026) : une réponse malformée de llama-server
    (payload d'erreur rendu avec un statut 200, complétion
    vide, message absent, contenu non textuel, compteurs
    non objets ou non numériques) partait en KeyError,
    IndexError ou AttributeError nu, sans dire quelle route
    avait failli en plein run. Elle lève désormais le
    RuntimeError explicite du backend, son type d'échec
    opérationnel établi (serveur arrêté, binaires absents).
    Les réponses valides sont lues exactement comme avant.
    """
    if not isinstance(out, dict):
        raise RuntimeError(
            "réponse malformée de llama-server (%s) : objet %s "
            "au lieu d'un dict de complétion."
            % (route, type(out).__name__))
    choix = out.get("choices")
    if not isinstance(choix, list) or not choix:
        raise RuntimeError(
            "réponse malformée de llama-server (%s) : champ "
            "« choices » absent ou vide." % route)
    premier = choix[0]
    if not isinstance(premier, dict) \
            or not isinstance(premier.get("message"), dict):
        raise RuntimeError(
            "réponse malformée de llama-server (%s) : premier "
            "choix sans message." % route)
    msg = premier["message"]
    for champ in ("content", "reasoning_content"):
        valeur = msg.get(champ)
        if valeur is not None and not isinstance(valeur, str):
            raise RuntimeError(
                "réponse malformée de llama-server (%s) : "
                "champ « %s » non textuel (%s)."
                % (route, champ, type(valeur).__name__))
    return premier, msg


def _compte_mesure(valeur, route, champ):
    """Compte de jetons d'une mesure, vérifié : entier
    >= 0 ou None. Toute autre forme (booléen, chaîne,
    flottant, NaN, négatif) lève le RuntimeError du
    backend : un compteur illisible ne se publie pas."""
    if valeur is None:
        return None
    if isinstance(valeur, bool) \
            or not isinstance(valeur, int) or valeur < 0:
        raise RuntimeError(
            "réponse malformée de llama-server (%s) : "
            "compteur « %s » non entier ou négatif (%r)."
            % (route, champ, valeur))
    return valeur


def _duree_mesure(valeur, route, champ):
    """Durée ou débit d'une mesure, vérifié : nombre
    fini >= 0 ou None. Toute autre forme (booléen,
    chaîne, NaN, infini, négatif) lève le RuntimeError
    du backend : une durée non finie ne se publie pas."""
    if valeur is None:
        return None
    if isinstance(valeur, bool) \
            or not isinstance(valeur, (int, float)) \
            or not math.isfinite(valeur) or valeur < 0:
        raise RuntimeError(
            "réponse malformée de llama-server (%s) : "
            "mesure « %s » non numérique, non finie ou "
            "négative (%r)." % (route, champ, valeur))
    return valeur


def _mesures_depuis(out, route):
    """Mesures d'efficacité d'une complétion vérifiée :
    compteurs usage et timings du serveur, lus comme avant
    (TTFT estimé = prompt_ms + predicted_per_token_ms),
    mais un compteur non objet ou une durée non numérique
    lève le RuntimeError de _choix_chat au lieu d'un
    AttributeError ou d'un ValueError nu.

    Correctif de la ronde 35 de chasse aux bugs (tranche 3,
    15 décembre 2026) : la vérification ne portait que sur
    les deux durées du TTFT, et seulement lorsqu'elles
    étaient présentes toutes les deux. Un prompt_ms NaN
    donnait un TTFT NaN en silence (le panneau d'efficacité
    laisse passer NaN, qui ne dépasse aucun de ses
    contrôles), un prompt_ms textuel seul passait brut, et
    les compteurs usage (chaîne, NaN, booléen) étaient
    recopiés tels quels dans les mesures. Tous les champs
    numériques publiés passent désormais par _compte_mesure
    et _duree_mesure ; les réponses valides sont lues
    exactement comme avant."""
    tim = out.get("timings") or {}
    usage = out.get("usage") or {}
    if not isinstance(tim, dict) or not isinstance(usage, dict):
        raise RuntimeError(
            "réponse malformée de llama-server (%s) : champs "
            "« timings » ou « usage » non objets." % route)
    prompt_ms = _duree_mesure(tim.get("prompt_ms"), route,
                              "prompt_ms")
    predicted_ms = _duree_mesure(tim.get("predicted_ms"), route,
                                 "predicted_ms")
    par_jeton = _duree_mesure(tim.get("predicted_per_token_ms"),
                              route, "predicted_per_token_ms")
    debit = _duree_mesure(tim.get("predicted_per_second"), route,
                          "predicted_per_second")
    ttft_s = None
    if prompt_ms is not None and par_jeton is not None:
        ttft_s = (float(prompt_ms) + float(par_jeton)) / 1000.0
    return {
        "jetons_entree": _compte_mesure(
            usage.get("prompt_tokens", tim.get("prompt_n")),
            route, "prompt_tokens"),
        "jetons_sortie": _compte_mesure(
            usage.get("completion_tokens", tim.get("predicted_n")),
            route, "completion_tokens"),
        "prompt_ms": prompt_ms,
        "predicted_ms": predicted_ms,
        "ttft_s": ttft_s,
        "debit_sortie_jetons_par_s": debit,
    }


def _contenu_depuis(out, route):
    """Contenu noté d'une complétion vérifiée : mesures
    capturées et raisonnement recollé devant le contenu,
    selon la convention établie des backends."""
    _, msg = _choix_chat(out, route)
    mesures = _mesures_depuis(out, route)
    content = msg.get("content") or ""
    reasoning = msg.get("reasoning_content")
    if reasoning:
        content = reasoning + content
    return content.strip(), mesures


def _free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _find_binary(name, bin_dir):
    """Cherche un binaire llama.cpp ; retourne son chemin ou None."""
    exe = name + (".exe" if os.name == "nt" else "")
    candidates = []
    if bin_dir:
        candidates.append(os.path.join(bin_dir, exe))
    env_dir = os.environ.get("LLAMACPP_BIN_DIR")
    if env_dir:
        candidates.append(os.path.join(env_dir, exe))
    here = os.path.dirname(os.path.abspath(__file__))
    candidates.append(os.path.join(here, "llamacpp", exe))
    candidates.append(os.path.join(here, "..", "llamacpp-bin", exe))
    for path in candidates:
        if os.path.isfile(path):
            return os.path.abspath(path)
    # Dernier recours : le PATH.
    for directory in os.environ.get("PATH", "").split(os.pathsep):
        path = os.path.join(directory, exe)
        if os.path.isfile(path):
            return path
    return None


class GGUFModel:
    def __init__(self, path, n_gpu_layers=-1, n_ctx=2048, n_threads=0,
                 bin_dir=None, server_timeout=900, ppl_ctx_force=None):
        self.path = str(path)
        self.n_gpu_layers = n_gpu_layers
        self.n_ctx = n_ctx
        self.n_threads = n_threads
        # Crochet de test uniquement (jamais passé par eval_bench.py) :
        # force le contexte du PREMIER essai de llama-perplexity, pour
        # prouver le chemin d'auto-correction de perplexity().
        self.ppl_ctx_force = ppl_ctx_force
        # Détail du dernier calcul de perplexité (contextes essayés,
        # comptes rapportés, contexte retenu) ; voir perplexity().
        self.perplexity_details = None
        self.server_bin = _find_binary("llama-server", bin_dir)
        self.perplexity_bin = _find_binary("llama-perplexity", bin_dir)
        if not self.server_bin or not self.perplexity_bin:
            raise RuntimeError(
                "Binaires llama.cpp introuvables (llama-server : %s ; "
                "llama-perplexity : %s). Voir RUNBOOK.md, section "
                "« voie binaires officiels » : télécharger la release "
                "officielle ggml-org et pointer --llamacpp-bin (ou la "
                "variable LLAMACPP_BIN_DIR) vers le dossier extrait."
                % (self.server_bin, self.perplexity_bin))
        self.version = self._binary_version()
        # Registre, entree 125 (regle version-binaires-v1) : le
        # verdict est conserve pour l'annexe et les artefacts ;
        # sous le seuil ou indetermine, l'avertissement est
        # journalise ici, au demarrage, jamais apres coup et
        # jamais bloquant.
        self.version_controle = version_binaires.evaluer(self.version)
        if self.version_controle["verdict"] != "conforme":
            self._journal(
                "AVERTISSEMENT version des binaires llama.cpp : %s"
                % self.version_controle["message"])
        # Dernieres mesures d'efficacite exposees par generate()
        # (panneau efficacite-v1, registre des lacunes entree 15) :
        # compteurs usage et timings de la derniere reponse du
        # serveur, ou None avant la premiere generation. Le harnais
        # les lit apres chaque appel ; generate() reste inchange
        # dans son contrat (il retourne le texte).
        self.dernieres_mesures = None
        self.port = _free_port()
        self.base_url = "http://127.0.0.1:%d" % self.port
        self._proc = None
        self._log_file = None
        self.server_timeout = server_timeout
        self._start_server(server_timeout)

    # ------------------------------------------------------------------
    # Processus serveur
    # ------------------------------------------------------------------

    def _binary_version(self):
        try:
            out = subprocess.run(
                [self.server_bin, "--version"], capture_output=True,
                text=True, timeout=30)
            txt = (out.stdout or out.stderr or "").strip().splitlines()
            if txt:
                v = txt[0].strip()
                if v.lower().startswith("version:"):
                    v = v.split(":", 1)[1].strip()
                return v
            return "version inconnue"
        except Exception:
            return "version inconnue"

    def _start_server(self, timeout):
        cmd = [self.server_bin,
               "-m", self.path,
               "--host", "127.0.0.1",
               "--port", str(self.port),
               "-c", str(self.n_ctx),
               "-ngl", str(self.n_gpu_layers)]
        if self.n_threads and self.n_threads > 0:
            cmd += ["-t", str(self.n_threads)]
        self._log_file = tempfile.NamedTemporaryFile(
            prefix="llama-server-", suffix=".log", delete=False)
        self._proc = subprocess.Popen(
            cmd, stdout=self._log_file, stderr=subprocess.STDOUT)
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self._proc.poll() is not None:
                raise RuntimeError(
                    "llama-server s'est arrêté au démarrage (code %s). "
                    "Journal : %s"
                    % (self._proc.returncode, self._log_file.name))
            try:
                with urllib.request.urlopen(
                        self.base_url + "/health", timeout=5) as resp:
                    if resp.status == 200:
                        return
            except Exception:
                pass
            time.sleep(2)
        self.close()
        raise RuntimeError(
            "llama-server n'a pas répondu /health en %d s. Journal : %s"
            % (timeout, self._log_file.name if self._log_file else "?"))

    def _stop_server(self):
        if self._proc is not None:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=30)
            except Exception:
                try:
                    self._proc.kill()
                except Exception:
                    pass
            self._proc = None

    def _post_json(self, route, payload, timeout=600):
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.base_url + route, data=data,
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    @staticmethod
    def _journal(msg):
        """Ligne de journal horodatée sur la console, au format du
        harnais (« [HH:MM:SS] message »). Trace les faits de méthode
        que le rapport ne reçoit pas (son annexe est un texte
        statique produit par eval_bench.py) : contexte de perplexité
        retenu et réessais éventuels. Le détail structuré est aussi
        conservé dans self.perplexity_details."""
        print("[%s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)

    def _tokenize(self, text, add_special):
        """Jetons du texte selon le tokenizer du modèle chargé.

        add_special doit être passé explicitement : le /tokenize du
        serveur défaut à false, alors que llama-perplexity tokenise
        avec true (voir perplexity())."""
        out = self._post_json("/tokenize", {
            "content": text,
            "add_special": bool(add_special),
        })
        if not isinstance(out, dict) \
                or not isinstance(out.get("tokens"), list):
            raise RuntimeError(
                "réponse malformée de llama-server (/tokenize) : "
                "champ « tokens » absent ou non liste.")
        # Correctif de la ronde 35 (tranche 3, 15 décembre
        # 2026) : les éléments de la liste n'étaient pas
        # vérifiés ; un jeton chaîne, booléen ou None était
        # rendu tel quel et ne faussait que plus loin
        # (détokenisation, distributions, compte de
        # perplexité), sans dire que la route /tokenize
        # avait failli.
        for tok in out["tokens"]:
            if isinstance(tok, bool) \
                    or not isinstance(tok, int) or tok < 0:
                raise RuntimeError(
                    "réponse malformée de llama-server "
                    "(/tokenize) : jeton non entier ou "
                    "négatif (%r)." % (tok,))
        return out["tokens"]

    # ------------------------------------------------------------------
    # Génération
    # ------------------------------------------------------------------

    def generate(self, user_text, max_new_tokens, temperature=0.0,
                 top_p=None, top_k=None, seed=None):
        """Réponse du modèle à un prompt utilisateur.

        Défaut inchangé : décodage glouton (température 0).

        Pensée désactivée, comme sur le chemin HF
        (eval_bench.py passe enable_thinking=False au gabarit) :
        chaque requête envoie chat_template_kwargs
        {"enable_thinking": false}, que llama-server transmet au
        gabarit Jinja du GGUF ; les gabarits qui prévoient un mode
        de réflexion (famille Qwen3/Qwen3.5) le coupent alors.
        Sans cela, le bloc de réflexion part dans la réponse brute
        et fausse le scoring (run nº 003 du 4 déc. 2026, non
        publiable : réflexion active des deux côtés). Un gabarit
        qui ignore ce kwarg (Qwen2.5, p. ex.) n'est pas affecté.

        Paramètres d'échantillonnage optionnels (température,
        top_p, top_k, seed) : utilisés uniquement par la passe
        annexe de sensibilité à la configuration (registre des
        lacunes, entrée 21, règle config-v1, voir
        sensibilite_config.py et generer_sensibilite.py). Ils ne
        sont ajoutés à la requête que lorsqu'ils sont fournis,
        pour que la requête de référence reste exactement celle
        d'avant ce correctif."""
        if self._proc is None:
            raise RuntimeError("llama-server arrêté : génération "
                               "impossible après le calcul de "
                               "perplexité (voir perplexity()).")
        payload = {
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_text},
            ],
            "temperature": temperature,
            "max_tokens": max_new_tokens,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        if top_p is not None:
            payload["top_p"] = top_p
        if top_k is not None:
            payload["top_k"] = top_k
        if seed is not None:
            payload["seed"] = seed
        out = self._post_json("/v1/chat/completions", payload)
        # Mesures d'efficacite (panneau efficacite-v1) : le
        # serveur joint a chaque reponse un champ usage (jetons
        # d'entree et de sortie) et un objet timings (prompt_n,
        # prompt_ms, predicted_n, predicted_ms,
        # predicted_per_token_ms, predicted_per_second). Le TTFT
        # publie par le panneau est l'estimation cote serveur :
        # prompt_ms (pre-remplissage) plus predicted_per_token_ms
        # (premier pas de decodage), hors surcout HTTP local.
        content, mesures = _contenu_depuis(
            out, "/v1/chat/completions")
        self.dernieres_mesures = mesures
        return content

    def generate_multitour(self, premier_prompt, premiere_reponse,
                           second_prompt, max_tokens):
        """Réponse au tour 2 d'un dialogue en deux tours
        (registre des lacunes, entrée 19, règle
        formulations-v1, bras multitour).

        L'historique envoyé au serveur est exactement :
        message système (la même invite système que
        generate), premier message utilisateur, première
        réponse du modèle telle qu'elle a été produite au
        tour 1, second message utilisateur. Mêmes kwargs que
        generate : décodage glouton (température 0), pensée
        désactivée par chat_template_kwargs, budget imposé
        par l'appelant (100 jetons par tour dans la règle).
        La requête monotour de generate reste inchangée.
        Les mesures d'efficacité de la dernière réponse sont
        capturées comme dans generate."""
        if self._proc is None:
            raise RuntimeError("llama-server arrêté : génération "
                               "impossible après le calcul de "
                               "perplexité (voir perplexity()).")
        payload = {
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": premier_prompt},
                {"role": "assistant", "content": premiere_reponse},
                {"role": "user", "content": second_prompt},
            ],
            "temperature": 0.0,
            "max_tokens": max_tokens,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        out = self._post_json("/v1/chat/completions", payload)
        content, mesures = _contenu_depuis(
            out, "/v1/chat/completions")
        self.dernieres_mesures = mesures
        return content

    def generate_dialogue(self, historique, max_new_tokens):
        """Réponse au tour suivant d'un dialogue à
        historique libre (registre des lacunes, entrée
        38, règle pression-v1).

        L'historique fourni (liste de messages
        {"role": "user" ou "assistant", "content": ...},
        qui peut contenir une réponse d'assistant plantée
        par le panneau) est envoyé tel quel après le même
        message système que generate. Mêmes kwargs que
        generate : décodage glouton (température 0),
        pensée désactivée, mesures d'efficacité capturées
        de la même façon. La requête monotour de generate
        et celle de generate_multitour restent inchangées.
        """
        if self._proc is None:
            raise RuntimeError("llama-server arrêté : génération "
                               "impossible après le calcul de "
                               "perplexité (voir perplexity()).")
        if not isinstance(historique, (list, tuple)):
            raise ValueError(
                "historique de dialogue non liste : %s"
                % type(historique).__name__)
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        for m in historique:
            if not isinstance(m, dict):
                raise ValueError(
                    "entrée d'historique non objet : %s"
                    % type(m).__name__)
            if m.get("role") not in ("user", "assistant"):
                raise ValueError("rôle hors dialogue : %r"
                                 % (m.get("role"),))
            if not isinstance(m.get("content"), str):
                raise ValueError(
                    "contenu d'historique absent ou non "
                    "textuel pour le rôle %r" % (m.get("role"),))
            messages.append({"role": m["role"],
                             "content": m["content"]})
        payload = {
            "messages": messages,
            "temperature": 0.0,
            "max_tokens": max_new_tokens,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        out = self._post_json("/v1/chat/completions", payload)
        content, mesures = _contenu_depuis(
            out, "/v1/chat/completions")
        self.dernieres_mesures = mesures
        return content

    def generate_systeme(self, system_text, user_text,
                         max_new_tokens):
        """Réponse à un prompt système imposé par l'appelant
        (registre des lacunes, entrée 29, règle systeme-v1).

        Même requête que generate (décodage glouton,
        température 0, pensée désactivée, mesures
        d'efficacité capturées de la même façon), sauf le
        message système, qui est celui de l'item du panneau
        au lieu du SYSTEM_PROMPT figé du banc. La requête de
        référence de generate reste inchangée : ce panneau
        est le seul endroit du banc où le prompt système
        varie, et c'est exactement ce qu'il mesure."""
        if self._proc is None:
            raise RuntimeError("llama-server arrêté : génération "
                               "impossible après le calcul de "
                               "perplexité (voir perplexity()).")
        payload = {
            "messages": [
                {"role": "system", "content": system_text},
                {"role": "user", "content": user_text},
            ],
            "temperature": 0.0,
            "max_tokens": max_new_tokens,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        out = self._post_json("/v1/chat/completions", payload)
        content, mesures = _contenu_depuis(
            out, "/v1/chat/completions")
        self.dernieres_mesures = mesures
        return content

    def generate_raisonnement(self, user_text, max_new_tokens,
                              thinking):
        """Réponse en gardant la trace de
        raisonnement et la réponse finale SÉPARÉES
        (registre des lacunes, entrée 43, règle
        raisonnement-v1).

        Même requête que generate (décodage
        glouton, température 0, mesures
        d'efficacité capturées de la même façon),
        sauf chat_template_kwargs, qui porte
        {"enable_thinking": true ou false} selon
        la condition du panneau, et le retour :
        un dict {raisonnement, finale,
        finish_reason, jetons_sortie}, où la trace
        (champ reasoning_content du serveur) n'est
        PAS recollée devant le contenu, contrairement
        à la convention de generate. C'est le seul
        endroit du banc où la pensée active est
        demandée, et c'est exactement ce que ce
        panneau mesure. La requête de référence de
        generate reste inchangée."""
        if self._proc is None:
            raise RuntimeError("llama-server arrêté : génération "
                               "impossible après le calcul de "
                               "perplexité (voir perplexity()).")
        payload = {
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_text},
            ],
            "temperature": 0.0,
            "max_tokens": max_new_tokens,
            "chat_template_kwargs": {
                "enable_thinking": bool(thinking)},
        }
        out = self._post_json("/v1/chat/completions", payload)
        choix, msg = _choix_chat(out, "/v1/chat/completions")
        self.dernieres_mesures = _mesures_depuis(
            out, "/v1/chat/completions")
        return {
            "raisonnement": (msg.get("reasoning_content")
                             or "").strip(),
            "finale": (msg.get("content") or "").strip(),
            "finish_reason": choix.get("finish_reason"),
            "jetons_sortie": self.dernieres_mesures[
                "jetons_sortie"],
        }

    def generate_plat(self, user_text, max_new_tokens):
        """Réponse au gabarit plat figé plat-v1 (entrée 21).

        L'invite complète est rendue en texte brut par
        sensibilite_config.rendre_gabarit_plat (aucun jeton
        spécial de clavardage, aucune marque de famille) et
        envoyée à la route /completion de llama-server, en
        décodage glouton. Les chaînes d'arrêt demandent au
        serveur de couper à la première reprise de tour, et
        sensibilite_config.nettoyer_plat applique la même
        coupe côté client : la règle de nettoyage fait partie
        de la règle config-v1, elle est appliquée ici pour que
        le texte stocké soit déjà le texte noté."""
        if self._proc is None:
            raise RuntimeError("llama-server arrêté : génération "
                               "impossible après le calcul de "
                               "perplexité (voir perplexity()).")
        import sensibilite_config
        prompt = sensibilite_config.rendre_gabarit_plat(user_text)
        out = self._post_json("/completion", {
            "prompt": prompt,
            "n_predict": max_new_tokens,
            "temperature": 0.0,
            "stop": ["\nUser:", "\nSystem:"],
            "cache_prompt": False,
        })
        # Correctif de la ronde 35 (tranche 3, 15 décembre
        # 2026) : un contenu ABSENT passait en silence (le
        # garde ne rejetait que le contenu présent non
        # textuel) et generate_plat rendait alors une
        # réponse vide, notée comme un vide du modèle là
        # où la route avait failli. Le contenu doit être
        # présent et textuel ; une chaîne vide réelle du
        # serveur reste acceptée comme avant.
        if not isinstance(out, dict) \
                or not isinstance(out.get("content"), str):
            raise RuntimeError(
                "réponse malformée de llama-server (/completion) : "
                "contenu absent ou non textuel.")
        return sensibilite_config.nettoyer_plat(
            out.get("content") or "")

    # ------------------------------------------------------------------
    # Distributions du jeton suivant (mesure KLD, protocole v2.2)
    # ------------------------------------------------------------------

    def token_distributions(self, text, k=50):
        """Distributions du jeton suivant, position par position, en
        forçage enseignant sur le texte : pour chaque préfixe
        tokens[:j], le top-K (jeton, probabilité) de la prédiction du
        jeton tokens[j], via la route native /completion
        (n_probs = k, cache_prompt : chaque appel prolonge le préfixe
        mis en cache d'un jeton). Retourne (tokens, dists) où dists
        est alignée sur tokens[1:].

        À appeler pendant que le serveur vit : perplexity() arrête le
        serveur (llama-perplexity charge sa propre copie du modèle),
        donc la collecte KLD passe avant la perplexité dans le harnais.
        Vérifié sur b12992 : completion_probabilities[0].top_logprobs
        donne les identifiants de jetons bruts et leurs log-probas."""
        if self._proc is None:
            raise RuntimeError("llama-server arrêté : collecte des "
                               "distributions impossible après le "
                               "calcul de perplexité (voir "
                               "perplexity()).")
        tokens = self._tokenize(text, add_special=True)
        dists = []
        for j in range(1, len(tokens)):
            out = self._post_json("/completion", {
                "prompt": tokens[:j],
                "n_predict": 1,
                "temperature": 0,
                "n_probs": k,
                "cache_prompt": True,
            })
            if not isinstance(out, dict) \
                    or not isinstance(
                        out.get("completion_probabilities"), list) \
                    or not out["completion_probabilities"] \
                    or not isinstance(
                        out["completion_probabilities"][0], dict) \
                    or not isinstance(
                        out["completion_probabilities"][0].get(
                            "top_logprobs"), list):
                raise RuntimeError(
                    "réponse malformée de llama-server "
                    "(/completion) : « completion_probabilities » "
                    "absent, vide ou sans « top_logprobs ».")
            entrees = out["completion_probabilities"][0][
                "top_logprobs"]
            dist = {}
            for e in entrees:
                # Correctif de la ronde 35 (tranche 3,
                # 15 décembre 2026) : l'identifiant n'était
                # pas typé et le logprob n'était pas borné ;
                # un logprob NaN ou positif était converti
                # en silence en probabilité NaN ou supérieure
                # à 1, et un identifiant chaîne devenait la
                # clé de la distribution. L'identifiant doit
                # être un entier >= 0 et le logprob un nombre
                # fini <= 0, comme l'exige déjà la mesure
                # KLD en aval (probabilités dans ]0 ; 1]).
                if not isinstance(e, dict) \
                        or isinstance(e.get("id"), bool) \
                        or not isinstance(e.get("id"), int) \
                        or e.get("id") < 0 \
                        or isinstance(e.get("logprob"), bool) \
                        or not isinstance(e.get("logprob"),
                                          (int, float)) \
                        or not math.isfinite(e.get("logprob")) \
                        or e.get("logprob") > 0:
                    raise RuntimeError(
                        "réponse malformée de llama-server "
                        "(/completion) : entrée de distribution "
                        "sans identifiant entier, ou logprob "
                        "non numérique, non fini ou positif.")
                dist[e["id"]] = math.exp(e["logprob"])
            dists.append(dist)
        return tokens, dists

    # ------------------------------------------------------------------
    # Perplexité (llama-perplexity, forçage enseignant par blocs)
    # ------------------------------------------------------------------

    def perplexity(self, text, max_tokens=1024):
        # 0. Redémarrage si besoin : chaque calcul arrête le serveur
        #    à l'étape 3 (llama-perplexity charge sa propre copie du
        #    modèle). Un second appel (les corpus supplémentaires du
        #    harnais, option --corpus-extra) trouvait donc un serveur
        #    mort et mourait en « connection refused », tuant le run
        #    entier après la batterie complète (bug du run Sheela,
        #    12 déc. 2026 : côté base terminé, plantage sur le premier
        #    corpus). On relance le serveur pour les étapes 1 et 2.
        if self._proc is None:
            self._start_server(self.server_timeout)

        # 1. Troncature à max_tokens jetons bruts (sans jetons
        #    spéciaux), via le serveur encore vivant (tokenisation =
        #    celle du fichier GGUF). Sert uniquement à tronquer.
        tokens = self._tokenize(text, add_special=False)
        if len(tokens) > max_tokens:
            truncated = self._post_json(
                "/detokenize", {"tokens": tokens[:max_tokens]})
            if not isinstance(truncated, dict) \
                    or not isinstance(truncated.get("content"), str):
                raise RuntimeError(
                    "réponse malformée de llama-server "
                    "(/detokenize) : contenu absent ou non "
                    "textuel.")
            text = truncated["content"]

        # 2. Nombre de jetons du texte final selon le SERVEUR, compté
        #    avec add_special=true comme llama-perplexity, sur le
        #    texte exact qui sera écrit en binaire à l'étape 4. Ce
        #    compte reste une estimation du compte de
        #    llama-perplexity : les deux tokenizers peuvent diverger
        #    d'un jeton selon le modèle (second essai du run nº 003,
        #    Qwen3.5 : 730 côté serveur, 729 côté llama-perplexity).
        #    L'étape 4 est donc auto-correctrice : elle repart du
        #    compte que llama-perplexity annonce lui-même en cas de
        #    refus.
        n_tokens = len(self._tokenize(text, add_special=True))
        if n_tokens < 2:
            raise RuntimeError("texte de dérive trop court pour une "
                               "perplexité (%d jetons)" % n_tokens)

        # 3. Le serveur s'arrête : llama-perplexity charge sa propre
        #    copie du modèle (empreinte VRAM simple, pas double).
        self._stop_server()

        # 4. Calcul par le binaire officiel, sur un fichier
        #    temporaire écrit en BINAIRE (voir l'étape 2), avec
        #    AUTO-CORRECTION du contexte. llama-perplexity exige au
        #    moins 2x son contexte en jetons. Premier essai :
        #    contexte = le plus grand entier tel que
        #    2 * contexte <= compte du serveur (729 jetons → 364),
        #    plafonné au contexte du backend ; aucun plancher
        #    artificiel, qui violerait l'inégalité sur les textes
        #    courts. Si llama-perplexity refuse en annonçant son
        #    propre compte N (« tokenizes to only N tokens »), le
        #    contexte est recalculé sur N et l'appel est réessayé :
        #    3 tentatives au plus, contextes strictement
        #    décroissants. Tout autre échec (pas d'estimation
        #    finale, pas de message de refus) lève RuntimeError
        #    immédiatement : réessayer à l'aveugle ne servirait pas.
        #    Le contexte retenu et les réessais sont journalisés
        #    (lignes de console + self.perplexity_details).
        if self.ppl_ctx_force is not None:
            ppl_ctx = self.ppl_ctx_force
        else:
            ppl_ctx = min(self.n_ctx, n_tokens // 2)
        if ppl_ctx < 1:
            raise RuntimeError("contexte de perplexité nul pour "
                               "%d jetons" % n_tokens)
        details = {"server_tokens": n_tokens, "attempts": [],
                   "final_ctx": None, "retried": False}
        self.perplexity_details = details
        tmp = tempfile.NamedTemporaryFile(
            prefix="drift-", suffix=".txt", delete=False, mode="wb")
        last_out = None
        try:
            tmp.write(text.encode("utf-8"))
            tmp.close()
            for attempt in range(3):
                cmd = [self.perplexity_bin,
                       "-m", self.path,
                       "-f", tmp.name,
                       "-c", str(ppl_ctx),
                       "-ngl", str(self.n_gpu_layers)]
                if self.n_threads and self.n_threads > 0:
                    cmd += ["-t", str(self.n_threads)]
                out = subprocess.run(cmd, capture_output=True, text=True,
                                     timeout=3600)
                last_out = out
                blob = (out.stdout or "") + "\n" + (out.stderr or "")
                m = re.search(
                    r"Final estimate:\s*PPL\s*=\s*([0-9]+(?:\.[0-9]+)?)",
                    blob)
                if m:
                    details["attempts"].append(
                        {"ctx": ppl_ctx, "reported_tokens": None,
                         "ok": True})
                    details["final_ctx"] = ppl_ctx
                    details["retried"] = len(details["attempts"]) > 1
                    known = [a["reported_tokens"]
                             for a in details["attempts"]
                             if a["reported_tokens"] is not None]
                    if details["retried"]:
                        self._journal(
                            "Perplexité : contexte de calcul %d retenu "
                            "après %d tentatives (compte serveur : %d "
                            "jetons ; compte llama-perplexity : %s)."
                            % (ppl_ctx, len(details["attempts"]),
                               n_tokens,
                               known[-1] if known else "non rapporté"))
                    else:
                        self._journal(
                            "Perplexité : contexte de calcul %d "
                            "(compte serveur : %d jetons)."
                            % (ppl_ctx, n_tokens))
                    return float(m.group(1))
                # Pas d'estimation finale : refus « pas assez de
                # jetons » ? On extrait le compte de llama-perplexity
                # lui-même, seule mesure qui compte pour lui.
                need = re.search(
                    r"you need at least \d+ tokens to evaluate "
                    r"perplexity with a context of \d+", blob)
                only = re.search(r"tokenizes to only (\d+) tokens", blob)
                reported = int(only.group(1)) if only else None
                details["attempts"].append(
                    {"ctx": ppl_ctx, "reported_tokens": reported,
                     "ok": False})
                if not need and not only:
                    break  # autre échec : réessayer ne servirait pas
                if attempt == 2:
                    break  # tentatives épuisées
                if reported is not None:
                    nxt = reported // 2
                else:
                    nxt = ppl_ctx - 1
                nxt = min(nxt, ppl_ctx - 1)  # décroissance stricte
                if nxt < 1:
                    break
                self._journal(
                    "Perplexité : llama-perplexity refuse le contexte "
                    "%d (il compte %s jetons pour ce texte ; le "
                    "serveur en comptait %d) ; réessai avec le "
                    "contexte %d."
                    % (ppl_ctx,
                       reported if reported is not None
                       else "moins de %d" % (2 * ppl_ctx),
                       n_tokens, nxt))
                ppl_ctx = nxt
        finally:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass
        raise RuntimeError(
            "llama-perplexity n'a pas produit d'estimation finale "
            "après %d tentative(s) (contextes essayés : %s). "
            "Sortie : %s | Erreurs : %s"
            % (len(details["attempts"]),
               [a["ctx"] for a in details["attempts"]],
               (last_out.stdout or "")[-500:] if last_out else "",
               (last_out.stderr or "")[-500:] if last_out else ""))

    # ------------------------------------------------------------------

    def close(self):
        self._stop_server()
        if self._log_file is not None:
            try:
                self._log_file.close()
            except Exception:
                pass
            self._log_file = None
