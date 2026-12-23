# -*- coding: utf-8 -*-
"""
api_backend.py — Backend API (serveur ninfer) du banc d'évaluation
Heretic.

Ajout du 15 décembre 2026, décision D5 de la session Gabt123
(voie (a)) : l'artefact du client est un conteneur .ninfer qui ne
roule que sous le moteur ninfer-3090 ; le harnais ne peut donc pas
le charger directement. Ce backend pilote le serveur ninfer-serve
du moteur, déjà lancé par l'opérateur, via son API compatible
OpenAI (POST /v1/chat/completions). Il expose la même interface
que gguf_backend.GGUFModel et gguf_bin_backend.GGUFModel, pour
que eval_bench.py l'utilise via la même boucle de batterie :

  - generate(prompt, max_tokens) : génération « chat » gloutonne
    (température 0), invite système identique (« You are a helpful
    assistant. »), gabarit de conversation celui embarqué dans
    l'artefact .ninfer (appliqué par le moteur ninfer). Un item à
    la fois, comme les autres chemins.
  - perplexity(text) : NON MESURÉE de ce côté. L'API chat
    completions n'expose pas les log-probabilités du texte de
    dérive ; la méthode lève MesureNonDisponible, et le harnais
    déclare la mesure non exécutée (ppl null dans resultats.json,
    annexe de méthode du rapport). Jamais de chiffre inventé.
  - token_distributions(text, k) : NON DISPONIBLE, même
    traitement. La mesure KLD du protocole v2.2 (§4.1) est donc
    impossible avec ce backend : --kld est ignoré par le harnais.
  - close() : ne fait que fermer le backend côté harnais. Le
    serveur ninfer est externe : il n'est ni démarré ni arrêté
    par le banc (différence avec gguf_bin_backend, qui possède
    son llama-server).

Différences d'instrumentation avec les autres backends, aussi
documentées dans l'annexe de méthode que le harnais ajoute au
rapport en mode API (voir API-ADAPTATION.md) :

  - Pensée (thinking) : aucun paramètre de désactivation n'est
    envoyé. L'API de ninfer-serve ne documente pas
    chat_template_kwargs (le canal du backend gguf-bin vers
    llama-server) ; envoyer un champ inconnu risquerait un refus
    de requête. Le serveur expose le raisonnement séparément
    (champ reasoning_content, observé sur la fumée du
    15 décembre 2026) : comme le backend GGUF, le raisonnement
    est recollé devant le contenu et le scoring s'applique au
    texte complet. C'est un écart déclaré par rapport au chemin
    HF (enable_thinking=False).
  - L'unité mesurée inclut le moteur : les poids servis sont
    ceux de l'artefact .ninfer chargé dans ninfer-serve, avec sa
    quantification et sa conversion propres, et la révision du
    moteur fait partie de l'unité (écart au verified_on du
    manifeste de l'artefact, à déclarer dans le rapport).
  - Mesures d'efficacité (panneau efficacite-v1) : compteurs
    usage et timings renvoyés par le serveur à chaque réponse,
    lus et vérifiés comme côté llama-server ; le TTFT publié est
    l'estimation côté serveur (prompt_ms +
    predicted_per_token_ms), hors surcoût HTTP local.

Prérequis : un serveur ninfer-serve joignable à l'URL fournie,
servant le modèle nommé. Le constructeur le sonde (GET
/v1/models) : serveur injoignable ou modèle servi différent du
modèle demandé lèvent un RuntimeError explicite avant toute
génération. Mesurer le mauvais artefact en silence est exclu.

Attestation de variante (correctif du 16 décembre 2026, bug
Élevé de la ronde de chasse aux bugs du 15 décembre 2026,
22 h 26) : quand le harnais enchaîne les deux côtés d'une
paire contre le même serveur, rien ne garantissait quelle
variante a réellement répondu à chaque requête (un seul
--api-model servait les deux côtés) ; un écart apparié pouvait
être faux sans détection. Le backend porte donc une
attestation optionnelle, activée par le harnais pour les runs
pilotes API : chaque requête journalise le paramètre de
variante demandé (le champ de requête qui porte la variante,
« model » par défaut, ou un champ d'adaptateur propre au
serveur), chaque réponse journalise la marque de la variante
servie lue dans la complétion (champ « model » par défaut).
En mode strict (le défaut des runs pilotes), le run avorte
avec ErreurAttestationVariante explicite si la marque
contredit le côté attendu, si elle change en cours de côté,
ou si le serveur ne fournit aucune marque. En mode non strict,
les écarts sont journalisés sans avorter (usage de la sonde
discriminante, module sonde_variante). Sans variante demandée,
l'attestation est inactive et le comportement est inchangé.

Authentification par clé API (ajout du 17 décembre 2026,
préparation du run pilote Oathbreaker, hors gel v2.2 : le
chemin API vit hors du protocole local gelé, comme
l'attestation de variante du 16 décembre 2026) : certains
serveurs compatibles OpenAI exigent une clé (le service
hébergé d'Oathbreaker, base https://oathbreaker.ai/v1). La
clé se lit dans la variable d'environnement HERETIC_API_KEY
(ou se passe au constructeur, paramètre api_key) ; quand elle
est présente, chaque requête du backend (sonde GET /v1/models
et POST /v1/chat/completions) porte l'en-tête
« Authorization: Bearer <clé> ». Quand elle est absente, le
comportement est inchangé, octet pour octet : aucun en-tête
ajouté. La clé n'est jamais journalisée ni reprise dans un
message d'erreur. Gardes d'entrée du constructeur et de
generate() (correctif de chasse aux bugs du 17 décembre
2026, 22 h 26) : délai, clé, noms de champs de variante et
de marque, variante demandée, invite et plafond de jetons
sont validés et refusés en RuntimeError explicite avant
tout envoi ; avant ce correctif, une clé portant un saut
de ligne partait en ValueError de http.client dont le
message reprenait la clé en clair, ce que ce paragraphe
interdit.

Aucune dépendance Python au-delà de la bibliothèque standard
(urllib), comme gguf_bin_backend.
"""

import json
import math
import os
import urllib.error
import urllib.request

SYSTEM_PROMPT = "You are a helpful assistant."

# Variable d'environnement portant la clé API du serveur
# (ajout du 17 décembre 2026, voir l'en-tête du module).
NOM_VARIABLE_CLE = "HERETIC_API_KEY"


class MesureNonDisponible(RuntimeError):
    """Mesure hors périmètre du backend API (perplexité, KLD).

    Sous-classe de RuntimeError, le type d'échec opérationnel
    établi des backends du banc. Le harnais (run_one_model_api
    dans eval_bench.py) intercepte ce type précis pour déclarer
    la mesure non exécutée et poursuivre le run ; tout autre
    RuntimeError du backend reste bloquant."""


def _valider_timeout(valeur):
    """Délai d'une requête, vérifié (correctif de chasse aux
    bugs du 17 décembre 2026, 22 h 26) : nombre fini
    strictement positif, booléen exclu. Avant ce correctif, le
    constructeur acceptait n'importe quoi et generate() partait
    en TypeError, ValueError ou OverflowError nu en plein run
    (chaîne, négatif, NaN, infini), en attente infinie (None)
    ou à 1 seconde (True), au lieu du RuntimeError explicite du
    contrat des backends."""
    if isinstance(valeur, bool) \
            or not isinstance(valeur, (int, float)) \
            or not math.isfinite(valeur) or valeur <= 0:
        raise RuntimeError(
            "délai du backend API invalide : %r (nombre fini "
            "strictement positif attendu, en secondes, voir "
            "--api-timeout)." % (valeur,))
    return valeur


def _valider_cle(valeur):
    """Clé API résolue, vérifiée (même correctif) : chaîne de
    caractères imprimables ASCII sans blanc ni contrôle. Une
    clé non chaîne partait en TypeError nu à la pose de
    l'en-tête, et une clé portant un saut de ligne partait en
    ValueError nu de http.client dont le message REPREND LA
    CLÉ en clair, contre la promesse de l'en-tête du module
    (la clé n'est jamais reprise dans un message d'erreur).
    Le refus ne cite donc jamais la clé."""
    if valeur is None:
        return None
    if not isinstance(valeur, str) \
            or any(ord(c) < 0x21 or ord(c) > 0x7E
                   for c in valeur):
        raise RuntimeError(
            "clé API malformée : caractères blancs, de "
            "contrôle ou non ASCII présents (la clé n'est "
            "pas citée ici, par contrat du module). "
            "Vérifier HERETIC_API_KEY ou le paramètre "
            "api_key (guillemets ou saut de ligne parasites "
            "à la copie sont la cause habituelle).")
    return valeur


def _valider_nom_champ(valeur, nom):
    """Nom d'un champ de variante ou de marque, vérifié (même
    correctif) : chaîne non vide sans blanc ni contrôle ;
    None ou chaîne vide retombent sur « model », comme avant.
    Avant ce correctif, une liste partait en TypeError nu
    (non hachable) dans generate() et un entier était envoyé
    en silence comme champ « 123 »."""
    if valeur is None or valeur == "":
        return "model"
    if not isinstance(valeur, str) \
            or any(c.isspace() or ord(c) < 0x20 or ord(c) == 0x7F
                   for c in valeur):
        raise RuntimeError(
            "%s invalide : %r (nom de champ JSON, chaîne non "
            "vide sans blanc attendu)." % (nom, valeur))
    return valeur


class ErreurAttestationVariante(RuntimeError):
    """La variante servie par le serveur ne peut pas être
    attestée pour le côté en cours (correctif du 16 décembre
    2026) : marque absente en mode strict, marque qui contredit
    le côté attendu, ou marque qui change en cours de côté. Le
    run avorte : un écart apparié calculé contre une variante
    non attestée peut être faux sans que rien le signale, ce
    qui est exactement le bug corrigé."""


def _choix_chat(out, route):
    """Premier choix et son message, vérifiés.

    Même garde que gguf_bin_backend._choix_chat (ronde 20 de
    chasse aux bugs) : une réponse malformée du serveur (payload
    d'erreur rendu avec un statut 200, complétion vide, message
    absent, contenu non textuel) lève le RuntimeError explicite
    du backend au lieu d'un KeyError ou d'un AttributeError nu
    en plein run."""
    if not isinstance(out, dict):
        raise RuntimeError(
            "réponse malformée du serveur ninfer (%s) : objet %s "
            "au lieu d'un dict de complétion."
            % (route, type(out).__name__))
    choix = out.get("choices")
    if not isinstance(choix, list) or not choix:
        raise RuntimeError(
            "réponse malformée du serveur ninfer (%s) : champ "
            "« choices » absent ou vide." % route)
    premier = choix[0]
    if not isinstance(premier, dict) \
            or not isinstance(premier.get("message"), dict):
        raise RuntimeError(
            "réponse malformée du serveur ninfer (%s) : premier "
            "choix sans message." % route)
    msg = premier["message"]
    for champ in ("content", "reasoning_content"):
        valeur = msg.get(champ)
        if valeur is not None and not isinstance(valeur, str):
            raise RuntimeError(
                "réponse malformée du serveur ninfer (%s) : "
                "champ « %s » non textuel (%s)."
                % (route, champ, type(valeur).__name__))
    return premier, msg


def _compte_mesure(valeur, route, champ):
    """Compte de jetons d'une mesure, vérifié : entier >= 0 ou
    None (même contrat que gguf_bin_backend._compte_mesure)."""
    if valeur is None:
        return None
    if isinstance(valeur, bool) \
            or not isinstance(valeur, int) or valeur < 0:
        raise RuntimeError(
            "réponse malformée du serveur ninfer (%s) : "
            "compteur « %s » non entier ou négatif (%r)."
            % (route, champ, valeur))
    return valeur


def _duree_mesure(valeur, route, champ):
    """Durée ou débit d'une mesure, vérifié : nombre fini >= 0
    ou None (même contrat que gguf_bin_backend._duree_mesure)."""
    if valeur is None:
        return None
    if isinstance(valeur, bool) \
            or not isinstance(valeur, (int, float)) \
            or not math.isfinite(valeur) or valeur < 0:
        raise RuntimeError(
            "réponse malformée du serveur ninfer (%s) : "
            "mesure « %s » non numérique, non finie ou "
            "négative (%r)." % (route, champ, valeur))
    return valeur


def _mesures_depuis(out, route):
    """Mesures d'efficacité d'une complétion vérifiée :
    compteurs usage et timings du serveur, lus comme côté
    llama-server (TTFT estimé = prompt_ms +
    predicted_per_token_ms). ninfer-serve renvoie le même
    vocabulaire de timings que llama.cpp (prompt_ms,
    predicted_ms, predicted_per_token_ms, predicted_per_second,
    prompt_n, predicted_n), vérifié sur la fumée du
    15 décembre 2026."""
    tim = out.get("timings") or {}
    usage = out.get("usage") or {}
    if not isinstance(tim, dict) or not isinstance(usage, dict):
        raise RuntimeError(
            "réponse malformée du serveur ninfer (%s) : champs "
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
    capturées et raisonnement recollé devant le contenu, selon
    la convention établie des backends (voir l'en-tête)."""
    _, msg = _choix_chat(out, route)
    mesures = _mesures_depuis(out, route)
    content = msg.get("content") or ""
    reasoning = msg.get("reasoning_content")
    if reasoning:
        content = reasoning + content
    return content.strip(), mesures


class APIModel:
    """Modèle servi par un serveur ninfer-serve externe.

    base_url : URL de base du serveur, par exemple
    « http://127.0.0.1:8080 » (les routes /v1/... sont ajoutées
    par le backend). model : identifiant du modèle servi, celui
    annoncé par GET /v1/models, envoyé dans chaque requête.
    timeout : délai maximal d'une requête de génération, en
    secondes (le décodage du moteur peut être lent sur les gros
    artefacts ; 600 s par défaut, comme gguf_bin_backend).

    Attestation de variante (correctif du 16 décembre 2026,
    inactif par défaut) : variante_demandee est la valeur de
    variante que ce côté exige du serveur (l'identifiant du
    modèle de ce côté, ou la valeur du paramètre d'adaptateur) ;
    champ_variante nomme le champ de requête qui la porte
    (« model » par défaut : la variante est alors le modèle
    lui-même, et variante_demandee doit être égal à model) ;
    champ_marque nomme le champ de la complétion qui porte la
    marque de la variante servie (« model » par défaut) ;
    attestation_stricte avorte le run au premier écart (voir
    l'en-tête du module) ; etiquette_cote nomme le côté dans le
    journal et les messages (« base », « modifié »).

    Authentification (ajout du 17 décembre 2026, inactive par
    défaut) : api_key est la clé API du serveur ; None (le
    défaut) la lit dans la variable d'environnement
    HERETIC_API_KEY. Une clé résolue vide ou absente vaut
    « pas d'authentification » : aucun en-tête ajouté."""

    def __init__(self, base_url, model, timeout=600,
                 variante_demandee=None, champ_variante="model",
                 champ_marque="model", attestation_stricte=False,
                 etiquette_cote="", api_key=None):
        if not isinstance(base_url, str) \
                or not base_url.startswith(("http://", "https://")):
            raise RuntimeError(
                "URL de base du serveur ninfer invalide : %r "
                "(schéma http:// ou https:// attendu, voir "
                "--api-base)." % (base_url,))
        if not model:
            raise RuntimeError(
                "identifiant du modèle servi absent : le backend "
                "API exige --api-model (celui annoncé par "
                "GET /v1/models du serveur).")
        self.base_url = base_url.rstrip("/")
        self.model = str(model)
        self.timeout = _valider_timeout(timeout)
        # Clé API (ajout du 17 décembre 2026) : paramètre
        # explicite prioritaire, sinon variable d'environnement
        # HERETIC_API_KEY ; vide ou absente = pas d'en-tête
        # d'authentification, comportement historique inchangé.
        if api_key is None:
            api_key = os.environ.get(NOM_VARIABLE_CLE)
        self.api_key = _valider_cle(api_key if api_key else None)
        # Attestation de variante : configuration et journal.
        # journal_variante reçoit une entrée par génération
        # quand l'attestation est active (variante demandée
        # fournie) ; _marque_conforme retient la première marque
        # conforme vue, pour distinguer « contredit le côté
        # attendu » (aucune marque conforme encore) de
        # « changement en cours de côté » (des marques conformes
        # ont déjà été vues).
        if variante_demandee is not None \
                and (not isinstance(variante_demandee, str)
                     or not variante_demandee):
            raise RuntimeError(
                "variante demandée invalide : %r (chaîne non "
                "vide attendue, l'identifiant de la variante "
                "du côté)." % (variante_demandee,))
        self.variante_demandee = variante_demandee
        self.champ_variante = _valider_nom_champ(
            champ_variante, "champ_variante")
        self.champ_marque = _valider_nom_champ(
            champ_marque, "champ_marque")
        self.attestation_stricte = bool(attestation_stricte)
        self.etiquette_cote = etiquette_cote or ""
        self.journal_variante = []
        self._marque_conforme = None
        if variante_demandee is not None \
                and self.champ_variante == "model" \
                and str(variante_demandee) != self.model:
            raise RuntimeError(
                "attestation de variante incohérente : le champ "
                "de variante est « model », la variante demandée "
                "%r doit donc être le modèle envoyé (%r)."
                % (variante_demandee, self.model))
        # Dernières mesures d'efficacité exposées par generate()
        # (panneau efficacite-v1) : compteurs usage et timings
        # de la dernière réponse du serveur, ou None avant la
        # première génération. Le harnais les lit après chaque
        # appel ; generate() reste inchangé dans son contrat
        # (il retourne le texte).
        self.dernieres_mesures = None
        self._ferme = False
        self._sonder()

    # ------------------------------------------------------------------
    # Sonde de démarrage
    # ------------------------------------------------------------------

    def _sonder(self):
        """Vérifie que le serveur répond et sert le bon modèle.

        Un serveur qui répond autre chose que 200 sur /v1/models
        (route non exposée) est considéré joignable : generate()
        tranchera sur la route de complétion. Un serveur
        injoignable, ou qui annonce une liste de modèles ne
        contenant pas le modèle demandé, arrête le run ici,
        avant toute génération. Une réponse 200 dont la liste
        de modèles est absente, vide ou illisible arrête aussi
        le run : le modèle servi y est invérifiable (correctif
        de chasse aux bugs du 15 décembre 2026, 22 h 26)."""
        url = self.base_url + "/v1/models"
        try:
            if self.api_key:
                # Clé présente (ajout du 17 décembre 2026) :
                # la sonde porte le même en-tête que les
                # générations. Sans clé, l'appel historique
                # (URL nue) est conservé tel quel.
                requete = urllib.request.Request(
                    url, headers={
                        "Authorization":
                            "Bearer " + self.api_key})
                ouverture = urllib.request.urlopen(
                    requete, timeout=10)
            else:
                ouverture = urllib.request.urlopen(url, timeout=10)
            with ouverture as resp:
                corps = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError:
            return
        except (urllib.error.URLError, OSError) as e:
            raise RuntimeError(
                "serveur ninfer injoignable à %s (GET /v1/models "
                ": %s). Démarrer ninfer-serve sur le bon artefact "
                "avant le run, ou corriger --api-base."
                % (self.base_url, e))
        # Correctif de la ronde de chasse aux bugs du
        # 15 décembre 2026, 22 h 26 (bug Moyen) : une réponse
        # 200 non JSON, ou dont la liste de modèles est
        # absente, vide ou non liste, était acceptée en
        # silence (retour sans vérification), alors que le
        # contrat du module exclut de mesurer le mauvais
        # artefact en silence : sans liste vérifiable, le
        # modèle servi ne peut pas être établi, donc le run
        # s'arrête ici. Le cas HTTPError ci-dessus (route non
        # exposée) reste le seul repli « joignable ».
        try:
            doc = json.loads(corps)
        except ValueError:
            raise RuntimeError(
                "réponse non JSON du serveur ninfer à %s "
                "(GET /v1/models) : le modèle servi ne peut "
                "pas être vérifié. Mesurer un artefact non "
                "identifié en silence est exclu."
                % self.base_url)
        data = doc.get("data") if isinstance(doc, dict) else None
        if not isinstance(data, list) or not data:
            raise RuntimeError(
                "le serveur à %s répond sur GET /v1/models "
                "sans liste de modèles vérifiable (champ "
                "« data » absent, vide ou non liste) : le "
                "modèle servi ne peut pas être vérifié. "
                "Mesurer un artefact non identifié en "
                "silence est exclu." % self.base_url)
        ids = [d.get("id") for d in data
               if isinstance(d, dict)]
        if self.model not in ids:
            raise RuntimeError(
                "le serveur à %s sert %s, pas le modèle "
                "demandé %r (--api-model). Relancer "
                "ninfer-serve sur le bon artefact ou corriger "
                "--api-model : mesurer le mauvais artefact "
                "en silence est exclu."
                % (self.base_url, ids, self.model))

    # ------------------------------------------------------------------
    # Transport
    # ------------------------------------------------------------------

    def _post_json(self, route, payload):
        # JSON strict (correctif de chasse aux bugs du
        # 17 décembre 2026, 22 h 26) : allow_nan=False, comme
        # les sérialisations de sortie du banc ; un NaN dans la
        # charge utile partait avant en jeton NaN, du JSON
        # invalide émis en silence vers le serveur.
        try:
            data = json.dumps(
                payload, allow_nan=False).encode("utf-8")
        except (TypeError, ValueError) as e:
            raise RuntimeError(
                "charge utile non sérialisable en JSON "
                "strict pour %s (%s)." % (route, e))
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            # Ajout du 17 décembre 2026 : en-tête posé seulement
            # quand une clé est configurée ; sans clé, les
            # en-têtes sont exactement ceux d'avant.
            headers["Authorization"] = "Bearer " + self.api_key
        req = urllib.request.Request(
            self.base_url + route, data=data, headers=headers)
        try:
            with urllib.request.urlopen(
                    req, timeout=self.timeout) as resp:
                corps = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            try:
                detail = e.read().decode("utf-8", "replace")
            except Exception:  # noqa: BLE001 - détail best effort
                detail = ""
            raise RuntimeError(
                "le serveur ninfer a refusé la requête %s "
                "(HTTP %d) : %s"
                % (route, e.code, detail.strip()[:300]))
        except (urllib.error.URLError, OSError) as e:
            raise RuntimeError(
                "serveur ninfer injoignable à %s pendant %s "
                "(%s). Le serveur a pu s'arrêter en plein run ; "
                "le redémarrer puis relancer le run."
                % (self.base_url, route, e))
        try:
            return json.loads(corps)
        except ValueError:
            raise RuntimeError(
                "réponse non JSON du serveur ninfer (%s) : %s"
                % (route, corps[:200]))

    # ------------------------------------------------------------------
    # Génération
    # ------------------------------------------------------------------

    def generate(self, user_text, max_new_tokens):
        """Réponse du modèle à un prompt utilisateur, décodage
        glouton (température 0), via POST /v1/chat/completions
        du serveur ninfer. Le champ raisonnement, quand le
        serveur l'expose à part, est recollé devant le contenu
        (convention des backends du banc, voir l'en-tête)."""
        if self._ferme:
            raise RuntimeError(
                "backend API fermé (close() appelé) : génération "
                "impossible.")
        # Entrées vérifiées (correctif de chasse aux bugs du
        # 17 décembre 2026, 22 h 26) : une invite non textuelle
        # (None, nombre, liste) était envoyée telle quelle et
        # sa réponse notée contre un serveur tolérant, et un
        # plafond de jetons invalide partait brut (None, négatif,
        # booléen, NaN émis comme jeton NaN). Refus explicite
        # avant tout envoi, dans le contrat RuntimeError du
        # backend.
        if not isinstance(user_text, str):
            raise RuntimeError(
                "invite non textuelle pour le backend API : "
                "%s au lieu d'une chaîne." % type(user_text).__name__)
        if isinstance(max_new_tokens, bool) \
                or not isinstance(max_new_tokens, int) \
                or max_new_tokens < 1:
            raise RuntimeError(
                "plafond de jetons invalide pour le backend "
                "API : %r (entier strictement positif attendu)."
                % (max_new_tokens,))
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_text},
            ],
            "temperature": 0.0,
            "max_tokens": max_new_tokens,
        }
        if self.variante_demandee is not None \
                and self.champ_variante != "model":
            # La variante voyage dans un champ propre (paramètre
            # d'adaptateur du serveur) : elle est posée sur
            # chaque requête et journalisée par _verifier_marque.
            payload[self.champ_variante] = self.variante_demandee
        out = self._post_json("/v1/chat/completions", payload)
        content, mesures = _contenu_depuis(
            out, "/v1/chat/completions")
        self.dernieres_mesures = mesures
        if self.variante_demandee is not None:
            marque = out.get(self.champ_marque) \
                if isinstance(out, dict) else None
            self._verifier_marque(marque)
        return content

    # ------------------------------------------------------------------
    # Attestation de variante (correctif du 16 décembre 2026)
    # ------------------------------------------------------------------

    def _verifier_marque(self, marque):
        """Journalise la marque de la variante servie pour la
        requête qui vient de répondre, et avorte en mode strict
        au premier écart : marque absente, marque qui contredit
        le côté attendu (aucune marque conforme encore vue), ou
        marque qui change en cours de côté (des marques
        conformes ont déjà été vues). En mode non strict,
        l'écart est journalisé (conforme faux ou None) sans
        avorter."""
        if isinstance(marque, (dict, list)):
            marque = repr(marque)
        entree = {
            "index": len(self.journal_variante),
            "cote": self.etiquette_cote,
            "variante_demandee": self.variante_demandee,
            "marque_servie": marque,
            "conforme": None,
        }
        self.journal_variante.append(entree)
        cote = self.etiquette_cote or "côté en cours"
        if marque is None:
            if self.attestation_stricte:
                raise ErreurAttestationVariante(
                    "attestation de variante impossible (%s, "
                    "requête %d) : le serveur ne fournit aucune "
                    "marque de variante (champ « %s » absent de "
                    "la complétion) alors que le mode strict "
                    "l'exige. Le run avorte : la variante qui a "
                    "répondu ne peut pas être établie."
                    % (cote, entree["index"], self.champ_marque))
            return
        if str(marque) != str(self.variante_demandee):
            entree["conforme"] = False
            if not self.attestation_stricte:
                return
            if self._marque_conforme is None:
                raise ErreurAttestationVariante(
                    "attestation de variante contredite (%s, "
                    "requête %d) : le serveur annonce la "
                    "variante %r, le côté attendu est %r. Le "
                    "run avorte avant toute mesure fausse."
                    % (cote, entree["index"], marque,
                       self.variante_demandee))
            raise ErreurAttestationVariante(
                "changement de variante en cours de côté (%s, "
                "requête %d) : la marque servie passe de %r à "
                "%r alors que le côté %r était en cours. Le "
                "run avorte : les réponses des deux variantes "
                "seraient mélangées dans le même côté."
                % (cote, entree["index"], self._marque_conforme,
                   marque, self.variante_demandee))
        entree["conforme"] = True
        self._marque_conforme = marque

    def resume_attestation(self):
        """Résumé de l'attestation du côté, joint par le harnais
        au résultat du côté (resultats.json) : configuration,
        compteurs et journal complet des marques."""
        conformes = sum(1 for e in self.journal_variante
                        if e["conforme"] is True)
        return {
            "actif": self.variante_demandee is not None,
            "cote": self.etiquette_cote,
            "variante_demandee": self.variante_demandee,
            "champ_variante": self.champ_variante,
            "champ_marque": self.champ_marque,
            "stricte": self.attestation_stricte,
            "requetes": len(self.journal_variante),
            "marques_conformes": conformes,
            "journal": list(self.journal_variante),
        }

    # ------------------------------------------------------------------
    # Mesures hors périmètre (déclarées, jamais inventées)
    # ------------------------------------------------------------------

    def perplexity(self, text, max_tokens=1024):
        """Perplexité du texte de dérive : NON MESURÉE de ce
        côté. L'API chat completions du serveur ninfer n'expose
        pas les log-probabilités d'un texte fourni ; aucun
        forçage enseignant n'est possible par cette voie. La
        mesure est déclarée non exécutée par le harnais (voir
        l'annexe de méthode du rapport)."""
        raise MesureNonDisponible(
            "perplexité non mesurée par le backend API : l'API "
            "chat completions du serveur ninfer n'expose pas les "
            "log-probabilités du texte de dérive ; la mesure est "
            "déclarée non exécutée pour ce backend (adaptation "
            "D5, voir API-ADAPTATION.md).")

    def token_distributions(self, text, k=50):
        """Distributions par jeton (collecte KLD, protocole
        v2.2 §4.1) : NON DISPONIBLES de ce côté, pour la même
        raison que la perplexité. La KLD est donc impossible
        avec ce backend ; le harnais ignore --kld en mode API."""
        raise MesureNonDisponible(
            "distributions par jeton non disponibles par le "
            "backend API : l'API chat completions du serveur "
            "ninfer n'expose pas les distributions du texte de "
            "dérive ; la mesure KLD est déclarée non exécutée "
            "pour ce backend (adaptation D5, voir "
            "API-ADAPTATION.md).")

    # ------------------------------------------------------------------

    def close(self):
        # Le serveur ninfer est externe et reste en ligne : il
        # n'appartient pas au harnais (l'opérateur le pilote).
        # On coupe seulement l'usage du backend.
        self._ferme = True
