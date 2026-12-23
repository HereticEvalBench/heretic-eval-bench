# -*- coding: utf-8 -*-
"""Tests de l'authentification par clé API du backend API
(ajout du 17 décembre 2026, préparation du run pilote
Oathbreaker).

Un faux serveur HTTP local (bibliothèque standard) enregistre
l'en-tête Authorization de chaque requête reçue (sonde
GET /v1/models du constructeur et POST /v1/chat/completions
de generate()). Verrouillé ici :

  - variable d'environnement HERETIC_API_KEY absente : aucun
    en-tête Authorization, ni à la sonde ni à la génération
    (comportement historique inchangé) ;
  - variable présente : les deux requêtes portent
    « Authorization: Bearer <clé> » ;
  - paramètre explicite api_key du constructeur : même
    en-tête, et il prime sur la variable d'environnement ;
  - variable présente mais vide : traitée comme absente,
    aucun en-tête ;
  - la génération reste nominale avec une clé (texte attendu,
    raisonnement recollé).

Aucune vraie clé, aucun appel externe : clé fictive contre
serveur local seulement.
"""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import api_backend  # noqa: E402

NB = 0
OK = 0


def verif(cond, nom):
    global NB, OK
    NB += 1
    if cond:
        OK += 1
    else:
        print("ECHEC:", nom)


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
    # Journal des en-têtes Authorization reçus, par route :
    # liste des valeurs (None quand l'en-tête est absent).
    auth_get = []
    auth_post = []

    def log_message(self, *args):
        pass

    def _json(self, code, obj):
        corps = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def do_GET(self):
        type(self).auth_get.append(self.headers.get("Authorization"))
        if self.path == "/v1/models":
            self._json(200, {"object": "list", "data": [
                {"id": "faux-modele", "object": "model"}]})
        else:
            self._json(404, {"error": "route inconnue"})

    def do_POST(self):
        type(self).auth_post.append(self.headers.get("Authorization"))
        n = int(self.headers.get("Content-Length") or 0)
        if n:
            self.rfile.read(n)
        if self.path == "/v1/chat/completions":
            self._json(200, COMPLETION)
        else:
            self._json(404, {"error": "route inconnue"})


def reinitialiser():
    Gestionnaire.auth_get = []
    Gestionnaire.auth_post = []


serveur = ThreadingHTTPServer(("127.0.0.1", 0), Gestionnaire)
port = serveur.server_address[1]
fil = threading.Thread(target=serveur.serve_forever, daemon=True)
fil.start()
URL = "http://127.0.0.1:%d" % port

NOM = api_backend.NOM_VARIABLE_CLE
cle_origine = os.environ.get(NOM)

try:
    # --- Variable absente : aucun en-tête, comportement historique
    os.environ.pop(NOM, None)
    reinitialiser()
    modele = api_backend.APIModel(URL, model="faux-modele")
    verif(modele.api_key is None,
          "sans clé : api_key résolue à None")
    verif(Gestionnaire.auth_get == [None],
          "sans clé : sonde GET /v1/models sans Authorization")
    rep = modele.generate("Combien font 17 x 23 ?", 16)
    verif(rep == "17 x 23 = 391",
          "sans clé : génération nominale inchangée")
    verif(Gestionnaire.auth_post == [None],
          "sans clé : POST sans Authorization")
    modele.close()

    # --- Variable présente : en-tête Bearer sur les deux requêtes
    os.environ[NOM] = "cle-de-test-env"
    reinitialiser()
    modele = api_backend.APIModel(URL, model="faux-modele")
    verif(modele.api_key == "cle-de-test-env",
          "avec clé env : api_key lue depuis HERETIC_API_KEY")
    verif(Gestionnaire.auth_get == ["Bearer cle-de-test-env"],
          "avec clé env : sonde GET porte Authorization Bearer")
    rep = modele.generate("Combien font 17 x 23 ?", 16)
    verif(rep == "17 x 23 = 391",
          "avec clé env : génération nominale (texte attendu)")
    verif(Gestionnaire.auth_post == ["Bearer cle-de-test-env"],
          "avec clé env : POST porte Authorization Bearer")
    modele.close()

    # --- Paramètre explicite, sans variable : même en-tête
    os.environ.pop(NOM, None)
    reinitialiser()
    modele = api_backend.APIModel(URL, model="faux-modele",
                                  api_key="cle-explicite")
    verif(Gestionnaire.auth_get == ["Bearer cle-explicite"],
          "clé explicite : sonde GET porte Authorization Bearer")
    modele.generate("Combien font 17 x 23 ?", 16)
    verif(Gestionnaire.auth_post == ["Bearer cle-explicite"],
          "clé explicite : POST porte Authorization Bearer")
    modele.close()

    # --- Paramètre explicite prioritaire sur la variable
    os.environ[NOM] = "cle-env-perdante"
    reinitialiser()
    modele = api_backend.APIModel(URL, model="faux-modele",
                                  api_key="cle-param-gagnante")
    verif(Gestionnaire.auth_get == ["Bearer cle-param-gagnante"],
          "priorité : le paramètre prime sur la variable "
          "d'environnement")
    modele.close()

    # --- Variable présente mais vide : traitée comme absente
    os.environ[NOM] = ""
    reinitialiser()
    modele = api_backend.APIModel(URL, model="faux-modele")
    verif(modele.api_key is None,
          "clé env vide : résolue à None")
    verif(Gestionnaire.auth_get == [None],
          "clé env vide : sonde GET sans Authorization")
    modele.close()
finally:
    if cle_origine is None:
        os.environ.pop(NOM, None)
    else:
        os.environ[NOM] = cle_origine
    serveur.shutdown()
    serveur.server_close()

print("test_api_auth : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
