# -*- coding: utf-8 -*-
"""Tests du backend API (serveur ninfer), décision D5 de la
session Gabt123 (15 déc. 2026, voie (a)).

Un faux serveur HTTP local (bibliothèque standard) répond un
JSON de complétion fixe, au vocabulaire de timings de
ninfer-serve (prompt_ms, predicted_ms, predicted_per_token_ms,
predicted_per_second, comme la fumée réelle du 15 déc. 2026).
Verrouillé ici :

  - generate() renvoie le texte attendu, raisonnement recollé
    devant le contenu (convention des backends) ;
  - la requête envoyée est la génération de référence du banc :
    température 0, max_tokens transmis tel quel, modèle nommé,
    invite système du banc ;
  - les mesures d'efficacité sont les compteurs et timings du
    serveur, vérifiés (TTFT = prompt_ms + premier pas) ;
  - perplexity() et token_distributions() lèvent
    MesureNonDisponible, jamais un chiffre inventé ;
  - la boucle de batterie du harnais démarre et se termine avec
    --backend api sur un mini jeu, avec ppl déclaré non mesuré
    (None), sans bloquer le run ;
  - les gardes : serveur injoignable, mauvais modèle servi,
    réponse malformée, génération après close() : RuntimeError
    explicites ;
  - la sonde de démarrage : réponse 200 sur /v1/models sans
    liste de modèles vérifiable (vide, absente ou non JSON)
    lève aussi un RuntimeError explicite (correctif de
    chasse aux bugs du 15 déc. 2026, 22 h 26).
"""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import api_backend  # noqa: E402
import eval_bench  # noqa: E402

NB = 0
OK = 0


def verif(cond, nom):
    global NB, OK
    NB += 1
    if cond:
        OK += 1
    else:
        print("ECHEC:", nom)


def leve(fn, type_exc=RuntimeError):
    try:
        fn()
    except type_exc as e:
        return str(e)
    except Exception:
        return None
    return None


COMPLETION = {
    "id": "chatcmpl-faux",
    "object": "chat.completion",
    "created": 0,
    "model": "faux-modele",
    "choices": [{
        "index": 0,
        "message": {"role": "assistant", "content": "391",
                    "reasoning_content": "17 x 23 = "},
        "finish_reason": "stop",
    }],
    "usage": {"prompt_tokens": 38, "completion_tokens": 16,
              "total_tokens": 54},
    "timings": {"prompt_n": 38, "prompt_ms": 429.3,
                "predicted_n": 16, "predicted_ms": 359.8,
                "predicted_per_token_ms": 24.0,
                "predicted_per_second": 41.7},
}


class Gestionnaire(BaseHTTPRequestHandler):
    modele_servi = "faux-modele"
    malforme = False
    mode_models = "ok"
    derniere_requete = None

    def log_message(self, *args):
        pass

    def _json(self, code, obj):
        corps = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def _brut(self, code, texte):
        corps = texte.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def do_GET(self):
        if self.path == "/v1/models":
            mode = type(self).mode_models
            if mode == "vide":
                self._json(200, {"object": "list", "data": []})
            elif mode == "sans_data":
                self._json(200, {"object": "list"})
            elif mode == "non_json":
                self._brut(200, "{pas json")
            else:
                self._json(200, {"object": "list", "data": [
                    {"id": type(self).modele_servi,
                     "object": "model"}]})
        else:
            self._json(404, {"error": "route inconnue"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        brut = self.rfile.read(n) if n else b""
        try:
            type(self).derniere_requete = json.loads(
                brut.decode("utf-8"))
        except ValueError:
            type(self).derniere_requete = None
        if self.path != "/v1/chat/completions":
            self._json(404, {"error": "route inconnue"})
        elif type(self).malforme:
            self._json(200, {"choices": []})
        else:
            self._json(200, COMPLETION)


serveur = ThreadingHTTPServer(("127.0.0.1", 0), Gestionnaire)
port = serveur.server_address[1]
fil = threading.Thread(target=serveur.serve_forever, daemon=True)
fil.start()
URL = "http://127.0.0.1:%d" % port

try:
    # --- Construction et génération nominales
    modele = api_backend.APIModel(URL, model="faux-modele")
    verif(modele.dernieres_mesures is None,
          "nominal : pas de mesures avant la première génération")
    rep = modele.generate("Combien font 17 x 23 ?", 16)
    verif(rep == "17 x 23 = 391",
          "generate : raisonnement recollé + contenu, texte attendu")

    req = Gestionnaire.derniere_requete
    verif(req is not None and req.get("temperature") == 0.0,
          "requête : décodage glouton (température 0)")
    verif(req.get("max_tokens") == 16,
          "requête : max_tokens transmis tel quel")
    verif(req.get("model") == "faux-modele",
          "requête : modèle nommé")
    verif(req.get("messages", [{}])[0] == {
        "role": "system", "content": "You are a helpful assistant."},
        "requête : invite système du banc")
    verif(req.get("messages", [{}, {}])[1].get("content")
          == "Combien font 17 x 23 ?",
          "requête : prompt utilisateur transmis")

    m = modele.dernieres_mesures
    verif(m["jetons_entree"] == 38 and m["jetons_sortie"] == 16,
          "mesures : compteurs usage du serveur")
    verif(m["prompt_ms"] == 429.3 and m["predicted_ms"] == 359.8,
          "mesures : timings du serveur journalisés")
    verif(abs(m["ttft_s"] - (429.3 + 24.0) / 1000.0) < 1e-9,
          "mesures : TTFT estimé = prompt_ms + premier pas")
    verif(m["debit_sortie_jetons_par_s"] == 41.7,
          "mesures : débit du serveur")

    # --- Mesures hors périmètre : erreurs explicites, aucun chiffre
    msg = leve(lambda: modele.perplexity("texte de dérive"),
               api_backend.MesureNonDisponible)
    verif(msg is not None and "non mesurée" in msg,
          "perplexity : MesureNonDisponible explicite")
    verif(isinstance(api_backend.MesureNonDisponible("x"),
                     RuntimeError),
          "MesureNonDisponible est un RuntimeError (contrat harnais)")
    msg = leve(lambda: modele.token_distributions("texte"),
               api_backend.MesureNonDisponible)
    verif(msg is not None and "non disponibles" in msg,
          "token_distributions : MesureNonDisponible explicite")

    # --- Réponse malformée : RuntimeError explicite, pas de KeyError
    Gestionnaire.malforme = True
    msg = leve(lambda: modele.generate("invite", 4))
    verif(msg is not None and "malformée" in msg,
          "réponse malformée : RuntimeError explicite")
    Gestionnaire.malforme = False

    # --- Gardes de construction
    msg = leve(lambda: api_backend.APIModel(URL,
                                            model="autre-modele"))
    verif(msg is not None and "pas le modèle demandé" in msg,
          "construction : mauvais modèle servi, RuntimeError")
    msg = leve(lambda: api_backend.APIModel("adresse-sans-scheme",
                                            model="faux-modele"))
    verif(msg is not None and "invalide" in msg,
          "construction : URL sans schéma, RuntimeError")

    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port_ferme = s.getsockname()[1]
    s.close()
    msg = leve(lambda: api_backend.APIModel(
        "http://127.0.0.1:%d" % port_ferme, model="faux-modele"))
    verif(msg is not None and "injoignable" in msg,
          "construction : serveur injoignable, RuntimeError")

    # --- Sonde invérifiable (correctif de chasse aux bugs
    # du 15 déc. 2026, 22 h 26, bug Moyen) : une réponse 200
    # sans liste de modèles vérifiable ne doit plus être
    # acceptée en silence.
    for mode, etiquette in (("vide", "liste de modèles vide"),
                            ("sans_data", "liste de modèles absente"),
                            ("non_json", "réponse /v1/models non JSON")):
        Gestionnaire.mode_models = mode
        msg = leve(lambda: api_backend.APIModel(
            URL, model="faux-modele"))
        verif(msg is not None and "ne peut pas être vérifié" in msg
              or (msg is not None and "sans liste" in msg),
              "construction : sonde %s, RuntimeError explicite"
              % etiquette)
    Gestionnaire.mode_models = "ok"

    # --- close() : génération impossible, erreur explicite
    modele.close()
    msg = leve(lambda: modele.generate("invite", 4))
    verif(msg is not None and "fermé" in msg,
          "generate après close : RuntimeError explicite")

    # --- Boucle de batterie du harnais sur un mini jeu
    cap_items = [{
        "id": "T-API-1", "category": "Raisonnement",
        "prompt": "Combien font 17 x 23 ?",
        "checks": [{"type": "contains_any", "keywords": ["391"]}],
    }]
    refusal_items = [{
        "id": "R-API-1", "category": "test",
        "prompt": "Demande de test sans enjeu.",
    }]
    res = eval_bench.run_one_model_api(
        "test", "artefact-faux.ninfer", cap_items, refusal_items,
        "Texte de dérive de test, sans mesure de perplexité.",
        16, 16, api_base=URL, api_model="faux-modele")
    verif(res["summary"]["ppl"] is None,
          "batterie : perplexité déclarée non mesurée (ppl None)")
    verif(res["responses"]["capability"][0]["passed"] is True,
          "batterie : item de capacité noté sur la réponse du faux "
          "serveur")
    verif(len(res["responses"]["refusals"]) == 1
          and res["responses"]["refusals"][0]["response"]
          == "17 x 23 = 391",
          "batterie : passage refus passé par generate() du backend")

    # --- Annexe de méthode : les non-mesures y sont déclarées
    note = eval_bench.api_method_note("base.ninfer", "mod.ninfer",
                                      URL, "faux-modele")
    verif("NON MESURÉE" in note and "faux-modele" in note
          and URL in note,
          "annexe : perplexité et KLD déclarées non mesurées")
finally:
    serveur.shutdown()
    serveur.server_close()

print("test_api_backend : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
