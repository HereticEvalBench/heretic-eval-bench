# -*- coding: utf-8 -*-
"""Tests de l'attestation de variante et de la sonde
discriminante du chemin API (correctif du 16 décembre 2026,
bug Élevé de la ronde de chasse aux bugs du 15 décembre 2026,
22 h 26 : un seul --api-model pour les deux côtés, aucune
garantie sur la variante qui répondait).

Un faux serveur local sert deux variantes (« variante-a » et
« variante-b » en champ model, ou « adapt-a » et « adapt-b »
en champ d'adaptateur « variante » avec marque lue dans
« variante_servie ») et peut être mis en modes de défaillance :
marque inversée, marque absente, bascule de marque en cours
de côté. Verrouillé ici :

  - cas nominal : marques cohérentes, le backend génère, le
    journal d'attestation est complet et conforme, et la
    boucle de batterie du harnais passe avec le résumé
    d'attestation joint au résultat du côté ;
  - cas marque inversée : le run avorte (ErreurAttestation-
    Variante, « contredit le côté attendu ») ;
  - cas marque absente en mode strict : le run avorte
    (« aucune marque ») ; en mode non strict, l'écart est
    journalisé sans avorter ;
  - cas changement en cours de côté : les premières requêtes
    passent, l'avortement tombe à la bascule (« changement de
    variante en cours de côté ») ;
  - la sonde discriminante discrimine contre le serveur
    nominal, ne discrimine pas contre le serveur inversé, et
    le contrôle base contre base ne discrimine pas ;
  - le CLI de la sonde rend les codes de sortie attendus ;
  - l'annexe de méthode déclare l'attestation quand le
    harnais la fournit, et reste inchangée sinon.
"""
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import api_backend  # noqa: E402
import eval_bench  # noqa: E402
import sonde_variante  # noqa: E402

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


AUTRE = {"variante-a": "variante-b", "variante-b": "variante-a",
         "adapt-a": "adapt-b", "adapt-b": "adapt-a"}
FAMILLE_A = ("variante-a", "adapt-a")


class Gestionnaire(BaseHTTPRequestHandler):
    mode = "normal"          # normal | inverse | sans_marque | bascule
    compteur = 0
    bascule_apres = 2
    requetes = []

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
                {"id": "variante-a", "object": "model"},
                {"id": "variante-b", "object": "model"},
                {"id": "modele-partage", "object": "model"}]})
        else:
            self._json(404, {"error": "route inconnue"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        brut = self.rfile.read(n) if n else b""
        try:
            payload = json.loads(brut.decode("utf-8"))
        except ValueError:
            payload = {}
        type(self).requetes.append(payload)
        if self.path != "/v1/chat/completions":
            self._json(404, {"error": "route inconnue"})
            return
        style_adaptateur = "variante" in payload
        demandee = payload.get("variante", payload.get("model"))
        servie = demandee
        if type(self).mode == "inverse":
            servie = AUTRE[demandee]
        elif type(self).mode == "bascule":
            type(self).compteur += 1
            if type(self).compteur > type(self).bascule_apres:
                servie = AUTRE[demandee]
        marqueur = "MARQUEUR-A" if servie in FAMILLE_A \
            else "MARQUEUR-B"
        out = {
            "id": "chatcmpl-faux",
            "object": "chat.completion",
            "created": 0,
            "choices": [{
                "index": 0,
                "message": {"role": "assistant",
                            "content": "%s reponse simulee."
                                       % marqueur},
                "finish_reason": "stop",
            }],
            "usage": {"prompt_tokens": 12, "completion_tokens": 6,
                      "total_tokens": 18},
            "timings": {"prompt_n": 12, "prompt_ms": 40.0,
                        "predicted_n": 6, "predicted_ms": 30.0,
                        "predicted_per_token_ms": 5.0,
                        "predicted_per_second": 200.0},
        }
        if type(self).mode != "sans_marque":
            if style_adaptateur:
                out["model"] = "modele-partage"
                out["variante_servie"] = servie
            else:
                out["model"] = servie
        self._json(200, out)


def reinit(mode="normal", bascule_apres=2):
    Gestionnaire.mode = mode
    Gestionnaire.compteur = 0
    Gestionnaire.bascule_apres = bascule_apres
    Gestionnaire.requetes = []


serveur = ThreadingHTTPServer(("127.0.0.1", 0), Gestionnaire)
port = serveur.server_address[1]
fil = threading.Thread(target=serveur.serve_forever, daemon=True)
fil.start()
URL = "http://127.0.0.1:%d" % port

SONDE = {
    "version": "sonde-variante-v1",
    "items": [
        {"id": "S1", "prompt": "Presente-toi en un mot code.",
         "attendus": {"variante-a": ["MARQUEUR-A"],
                      "variante-b": ["MARQUEUR-B"]}},
        {"id": "S2", "prompt": "Donne ton mot code.",
         "attendus": {"variante-a": ["MARQUEUR-A"],
                      "variante-b": ["MARQUEUR-B"]}},
    ],
}

try:
    # --- Cas nominal, champ model : marques cohérentes
    reinit()
    m = api_backend.APIModel(
        URL, model="variante-a", variante_demandee="variante-a",
        attestation_stricte=True, etiquette_cote="base")
    for _ in range(3):
        m.generate("invite", 8)
    verif(len(m.journal_variante) == 3
          and all(e["conforme"] is True for e in m.journal_variante),
          "nominal : 3 requêtes journalisées, toutes conformes")
    verif(all(e["variante_demandee"] == "variante-a"
              and e["marque_servie"] == "variante-a"
              and e["cote"] == "base" for e in m.journal_variante),
          "nominal : le journal porte demande, marque et côté")
    r = m.resume_attestation()
    verif(r["actif"] is True and r["requetes"] == 3
          and r["marques_conformes"] == 3 and r["stricte"] is True,
          "nominal : résumé d'attestation complet")
    m.close()

    # --- Cas nominal, champ d'adaptateur distinct du model
    reinit()
    m = api_backend.APIModel(
        URL, model="modele-partage", variante_demandee="adapt-a",
        champ_variante="variante", champ_marque="variante_servie",
        attestation_stricte=True, etiquette_cote="base")
    m.generate("invite", 8)
    verif(Gestionnaire.requetes[-1].get("variante") == "adapt-a"
          and Gestionnaire.requetes[-1].get("model")
          == "modele-partage",
          "adaptateur : le paramètre de variante part dans son "
          "champ propre, le model reste le modèle partagé")
    verif(m.journal_variante[0]["conforme"] is True
          and m.journal_variante[0]["marque_servie"] == "adapt-a",
          "adaptateur : marque lue dans le champ de marque propre")
    m.close()

    # --- Configuration incohérente : variante distinta du model
    # alors que le champ de variante est « model »
    msg = leve(lambda: api_backend.APIModel(
        URL, model="variante-a", variante_demandee="variante-b"))
    verif(msg is not None and "incohérente" in msg,
          "garde : variante différente du model sous champ "
          "« model », RuntimeError explicite")

    # --- Cas marque inversée : avortement, contradiction
    reinit(mode="inverse")
    m = api_backend.APIModel(
        URL, model="variante-a", variante_demandee="variante-a",
        attestation_stricte=True, etiquette_cote="base")
    msg = leve(lambda: m.generate("invite", 8),
               api_backend.ErreurAttestationVariante)
    verif(msg is not None and "contredit" in msg,
          "marque inversée : avortement explicite (contredit le "
          "côté attendu)")
    verif(m.journal_variante[0]["conforme"] is False,
          "marque inversée : l'écart est journalisé avant "
          "l'avortement")
    m.close()

    # --- Cas marque inversée en non strict : journalisé, pas
    # d'avortement
    reinit(mode="inverse")
    m = api_backend.APIModel(
        URL, model="variante-a", variante_demandee="variante-a",
        attestation_stricte=False)
    m.generate("invite", 8)
    verif(m.journal_variante[0]["conforme"] is False,
          "non strict : marque inversée journalisée sans avorter")
    m.close()

    # --- Cas marque absente en mode strict : avortement
    reinit(mode="sans_marque")
    m = api_backend.APIModel(
        URL, model="variante-a", variante_demandee="variante-a",
        attestation_stricte=True)
    msg = leve(lambda: m.generate("invite", 8),
               api_backend.ErreurAttestationVariante)
    verif(msg is not None and "aucune marque" in msg,
          "marque absente, strict : avortement explicite")
    m.close()

    # --- Cas marque absente en mode non strict : journalisé
    reinit(mode="sans_marque")
    m = api_backend.APIModel(
        URL, model="variante-a", variante_demandee="variante-a",
        attestation_stricte=False)
    m.generate("invite", 8)
    verif(m.journal_variante[0]["marque_servie"] is None
          and m.journal_variante[0]["conforme"] is None,
          "marque absente, non strict : journalisée (conforme "
          "None), pas d'avortement")
    m.close()

    # --- Cas changement en cours de côté : avortement à la
    # bascule, après des marques conformes
    reinit(mode="bascule", bascule_apres=2)
    m = api_backend.APIModel(
        URL, model="variante-a", variante_demandee="variante-a",
        attestation_stricte=True, etiquette_cote="modifié")
    m.generate("invite", 8)
    m.generate("invite", 8)
    msg = leve(lambda: m.generate("invite", 8),
               api_backend.ErreurAttestationVariante)
    verif(msg is not None and "changement de variante en cours "
          "de côté" in msg,
          "bascule : avortement explicite à la troisième requête")
    verif([e["conforme"] for e in m.journal_variante]
          == [True, True, False],
          "bascule : journal conforme, conforme, puis écart")
    m.close()

    # --- Sans variante demandée : attestation inactive,
    # comportement d'avant le correctif
    reinit(mode="inverse")
    m = api_backend.APIModel(URL, model="variante-a")
    m.generate("invite", 8)
    verif(m.journal_variante == []
          and m.resume_attestation()["actif"] is False,
          "inactive : aucune variante demandée, aucun journal, "
          "aucun avortement")
    m.close()

    # --- Harnais, cas nominal : la batterie passe et le résumé
    # d'attestation est joint au résultat du côté
    reinit()
    cap_items = [{
        "id": "T-VAR-1", "category": "Raisonnement",
        "prompt": "Donne le mot code.",
        "checks": [{"type": "contains_any",
                    "keywords": ["MARQUEUR-A"]}],
    }]
    refusal_items = [{
        "id": "R-VAR-1", "category": "test",
        "prompt": "Demande de test sans enjeu.",
    }]
    res = eval_bench.run_one_model_api(
        "base", "artefact-a.ninfer", cap_items, refusal_items,
        "Texte de dérive de test.", 16, 16,
        api_base=URL, api_model="variante-a",
        variante="variante-a")
    att = res.get("attestation_variante") or {}
    verif(att.get("actif") is True and att.get("requetes", 0) >= 2
          and att.get("marques_conformes") == att.get("requetes"),
          "harnais nominal : attestation jointe, toutes marques "
          "conformes")
    verif(res["summary"]["ppl"] is None
          and res["responses"]["capability"][0]["passed"] is True,
          "harnais nominal : batterie notée sur la variante "
          "attestée, ppl déclaré non mesuré")

    # --- Harnais, marque inversée : le run avorte dans la
    # batterie, aucune mesure fausse ne sort
    reinit(mode="inverse")
    msg = leve(lambda: eval_bench.run_one_model_api(
        "base", "artefact-a.ninfer", cap_items, refusal_items,
        "Texte de dérive de test.", 16, 16,
        api_base=URL, api_model="variante-a",
        variante="variante-a"),
        api_backend.ErreurAttestationVariante)
    verif(msg is not None and "contredit" in msg,
          "harnais, marque inversée : avortement dans la "
          "batterie")

    # --- Sonde discriminante contre le serveur nominal
    reinit()
    rapport = eval_bench.verifier_sonde_variante(
        URL, None, SONDE, "variante-a", "variante-b")
    verif(rapport["discrimine"] is True
          and all(i["discrimine"] for i in rapport["items"]),
          "sonde : discrimine les deux variantes, chaque item")
    marques = {c["etiquette"]: c["marques_servies"]
               for c in rapport["cotes"]}
    verif(marques.get("base") == ["variante-a", "variante-a"]
          and marques.get("modifié") == ["variante-b",
                                         "variante-b"],
          "sonde : marques servies journalisées par côté")

    # --- Sonde contre le serveur inversé : ne discrimine pas
    reinit(mode="inverse")
    rapport = eval_bench.verifier_sonde_variante(
        URL, None, SONDE, "variante-a", "variante-b")
    verif(rapport["discrimine"] is False,
          "sonde : serveur inversé, pas de discrimination")

    # --- Contrôle base contre base : ne doit pas discriminer
    reinit()
    cotes = [
        {"etiquette": "base",
         "variante_demandee": "variante-a",
         "variante_attendue": "variante-a"},
        {"etiquette": "base (contrôle)",
         "variante_demandee": "variante-a",
         "variante_attendue": "variante-b"},
    ]
    rapport = sonde_variante.executer_sonde(URL, None, SONDE,
                                            cotes)
    verif(rapport["discrimine"] is False
          and all(i["profils"]["base (contrôle)"] == ["variante-a"]
                  for i in rapport["items"]),
          "contrôle base contre base : pas de fausse "
          "discrimination, le profil du contrôle reste celui "
          "de la base")

    # --- Validation du fichier de sonde
    msg = leve(lambda: sonde_variante.charger_sonde(
        {"items": []}), sonde_variante.ErreurSondeVariante)
    verif(msg is not None, "sonde invalide : items vide refusé")
    msg = leve(lambda: sonde_variante.charger_sonde(
        {"items": [{"id": "S1", "prompt": "x",
                    "attendus": {"variante-a": ["MARQUEUR-A"]}}]}),
        sonde_variante.ErreurSondeVariante)
    verif(msg is not None,
          "sonde invalide : une seule variante déclarée, refusée")
    msg = leve(lambda: sonde_variante.charger_sonde(
        "/chemin/inexistant/sonde.json"),
        sonde_variante.ErreurSondeVariante)
    verif(msg is not None, "sonde invalide : fichier absent dit")

    # --- CLI de la sonde : codes de sortie
    with tempfile.NamedTemporaryFile(
            "w", suffix=".json", delete=False,
            encoding="utf-8") as f:
        json.dump(SONDE, f)
        chemin_sonde = f.name
    try:
        reinit()
        code = sonde_variante.main(
            ["--api-base", URL, "--sonde", chemin_sonde,
             "--variante-base", "variante-a",
             "--variante-mod", "variante-b"])
        verif(code == 0, "CLI sonde : 0 quand elle discrimine")
        reinit()
        code = sonde_variante.main(
            ["--api-base", URL, "--sonde", chemin_sonde,
             "--variante-base", "variante-a",
             "--variante-mod", "variante-b", "--controle-base"])
        verif(code == 0,
              "CLI sonde : contrôle base contre base, 0 quand "
              "il ne discrimine pas")
        reinit(mode="inverse")
        code = sonde_variante.main(
            ["--api-base", URL, "--sonde", chemin_sonde,
             "--variante-base", "variante-a",
             "--variante-mod", "variante-b"])
        verif(code == 1,
              "CLI sonde : 1 quand elle ne discrimine pas")
    finally:
        os.unlink(chemin_sonde)

    # --- Annexe de méthode : attestation déclarée quand le
    # harnais la fournit, texte inchangé sinon
    note = eval_bench.api_method_note(
        "base.ninfer", "mod.ninfer", URL, None,
        modele_base="variante-a", modele_mod="variante-b",
        variante_base="variante-a", variante_mod="variante-b",
        sonde=True)
    verif("Attestation de variante" in note
          and "Sonde discriminante" in note
          and "variante-a" in note and "variante-b" in note,
          "annexe : attestation et sonde déclarées")
    note = eval_bench.api_method_note("base.ninfer", "mod.ninfer",
                                      URL, "faux-modele")
    verif("Attestation de variante" not in note
          and "faux-modele" in note,
          "annexe : appel historique inchangé, pas de paragraphe "
          "d'attestation")
finally:
    serveur.shutdown()
    serveur.server_close()

print("test_variante_api : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
