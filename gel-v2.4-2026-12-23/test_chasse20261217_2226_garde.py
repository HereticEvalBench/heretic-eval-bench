# -*- coding: utf-8 -*-
"""Verrouillage de la ronde de chasse aux bugs du
17 décembre 2026, 22 h 26 (ronde dédiée 5x, modules hors
tranches : api_backend.py, module d'authentification par clé
API du 17 décembre 2026, jamais chassé en ronde dédiée).

Bugs verrouillés (sonde
chantier-lacunes/chasse-bugs-20261217-2226/sonde_chasse2226b.py,
copie d'avant correction dans le même dossier, avant/) :

  1. (Mineur) délai invalide accepté par le constructeur
     (chaîne, négatif, NaN, infini, booléen, None) puis
     TypeError, ValueError ou OverflowError nu dans
     generate(), attente infinie ou délai d'une seconde :
     refus RuntimeError au constructeur.
  2. (Moyen) clé API malformée : TypeError nu si non chaîne,
     et ValueError nu de http.client REPRENANT LA CLÉ en
     clair si elle porte un saut de ligne, contre la promesse
     du module (jamais reprise dans un message d'erreur) :
     refus RuntimeError qui ne cite jamais la clé.
  3. (Mineur) champ_variante ou champ_marque non chaîne :
     TypeError nu (liste non hachable) dans generate() ou
     champ absurde « 123 » envoyé en silence : refus
     RuntimeError au constructeur.
  4. (Mineur) generate() envoyait une invite non textuelle
     telle quelle (réponse notée contre un serveur tolérant)
     et un plafond de jetons invalide brut (NaN émis comme
     jeton NaN, JSON invalide) : refus RuntimeError avant
     tout envoi, et sérialisation JSON stricte
     (allow_nan=False) dans _post_json.

Chemin sain inchangé : construction et génération nominales,
avec et sans clé, attestation de variante nominale, délai
flottant valide accepté. Faux serveur local seulement,
aucune vraie clé.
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


def refus_runtime(fn, nom, interdit=None):
    """fn doit lever RuntimeError (et jamais citer interdit)."""
    try:
        fn()
    except RuntimeError as e:
        verif(interdit is None or interdit not in str(e), nom)
        return
    except Exception as e:  # noqa: BLE001 - le type fait le bug
        verif(False, "%s (mauvais type: %s)" % (nom, type(e).__name__))
        return
    verif(False, "%s (aucun refus)" % nom)


COMPLETION = {
    "id": "chatcmpl-faux", "model": "faux-modele",
    "choices": [{"index": 0,
                 "message": {"role": "assistant", "content": "391",
                             "reasoning_content": "17 x 23 = "},
                 "finish_reason": "stop"}],
    "usage": {"prompt_tokens": 38, "completion_tokens": 16},
    "timings": {"prompt_n": 38, "prompt_ms": 429.3,
                "predicted_n": 16, "predicted_ms": 359.8,
                "predicted_per_token_ms": 24.0,
                "predicted_per_second": 41.7},
}

corps_post = []


class Gestionnaire(BaseHTTPRequestHandler):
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
        if self.path == "/v1/models":
            self._json(200, {"object": "list", "data": [
                {"id": "faux-modele", "object": "model"}]})
        else:
            self._json(404, {"error": "route inconnue"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        corps_post.append(self.rfile.read(n) if n else b"")
        if self.path == "/v1/chat/completions":
            self._json(200, COMPLETION)
        else:
            self._json(404, {"error": "route inconnue"})


serveur = ThreadingHTTPServer(("127.0.0.1", 0), Gestionnaire)
port = serveur.server_address[1]
threading.Thread(target=serveur.serve_forever, daemon=True).start()
URL = "http://127.0.0.1:%d" % port
os.environ.pop(api_backend.NOM_VARIABLE_CLE, None)


def mk(**kw):
    return api_backend.APIModel(URL, model="faux-modele", **kw)


try:
    # --- Bug 1 : délais invalides refusés au constructeur
    for valeur in ("600", -1, -0.5, 0, float("nan"),
                   float("inf"), True, None):
        refus_runtime(lambda v=valeur: mk(timeout=v),
                      "bug1: timeout %r refusé" % (valeur,))
    m = mk(timeout=2.5)
    verif(m.generate("Combien font 17 x 23 ?", 16) == "17 x 23 = 391",
          "bug1: délai flottant valide, génération nominale")
    m.close()

    # --- Bug 2 : clé malformée refusée, jamais citée
    refus_runtime(lambda: mk(api_key=123),
                  "bug2: clé entière refusée")
    refus_runtime(lambda: mk(api_key=b"cle-en-octets"),
                  "bug2: clé en octets refusée")
    refus_runtime(lambda: mk(api_key="cle\nX-Injecte: 1"),
                  "bug2: clé avec saut de ligne refusée, non citée",
                  interdit="X-Injecte")
    refus_runtime(lambda: mk(api_key=" cle avec espaces "),
                  "bug2: clé avec blancs refusée, non citée",
                  interdit="cle avec espaces")
    os.environ[api_backend.NOM_VARIABLE_CLE] = "mauvaise\ncle"
    refus_runtime(lambda: mk(),
                  "bug2: clé d'environnement avec saut de ligne "
                  "refusée, non citée", interdit="mauvaise")
    os.environ.pop(api_backend.NOM_VARIABLE_CLE, None)
    m = mk(api_key="cle-valide_123")
    verif(m.generate("Combien font 17 x 23 ?", 16) == "17 x 23 = 391",
          "bug2: clé valide, génération nominale")
    m.close()

    # --- Bug 3 : noms de champs de variante refusés
    refus_runtime(lambda: mk(variante_demandee="v1",
                             champ_variante=["adapter"]),
                  "bug3: champ_variante liste refusé")
    refus_runtime(lambda: mk(variante_demandee="faux-modele",
                             champ_marque=["model"]),
                  "bug3: champ_marque liste refusé")
    refus_runtime(lambda: mk(variante_demandee="v1",
                             champ_variante=123),
                  "bug3: champ_variante entier refusé")
    refus_runtime(lambda: mk(variante_demandee=["v1"]),
                  "bug3: variante liste refusée")
    refus_runtime(lambda: mk(variante_demandee=""),
                  "bug3: variante vide refusée")
    m = mk(variante_demandee="faux-modele",
           attestation_stricte=True, etiquette_cote="base")
    verif(m.generate("Combien font 17 x 23 ?", 16) == "17 x 23 = 391",
          "bug3: attestation nominale inchangée")
    verif(m.resume_attestation()["marques_conformes"] == 1,
          "bug3: marque conforme comptée")
    m.close()

    # --- Bug 4 : entrées de generate() refusées avant envoi
    m = mk()
    avant = len(corps_post)
    for invite in (None, 123, ["x"], {"p": 1}):
        refus_runtime(lambda i=invite: m.generate(i, 16),
                      "bug4: invite %r refusée" % (invite,))
    for plafond in (None, -5, 0, True, 1.5, float("nan")):
        refus_runtime(lambda p=plafond: m.generate("bonjour", p),
                      "bug4: plafond %r refusé" % (plafond,))
    verif(len(corps_post) == avant,
          "bug4: aucun envoi pour les entrées refusées")
    refus_runtime(lambda: m._post_json(
        "/v1/chat/completions", {"x": float("nan")}),
        "bug4: NaN dans la charge utile refusé en JSON strict")
    verif(m.generate("Combien font 17 x 23 ?", 16) == "17 x 23 = 391",
          "bug4: génération nominale inchangée")
    m.close()
finally:
    serveur.shutdown()
    serveur.server_close()

print("test_chasse20261217_2226_garde : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
