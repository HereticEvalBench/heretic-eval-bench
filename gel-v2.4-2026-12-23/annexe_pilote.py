# -*- coding: utf-8 -*-
"""
annexe_pilote.py — Pilote d'administration de l'annexe-v0
(BANC-28, spécification PANNEAU-AGENT-SPEC.md section 7,
étape 1 ; contrat exact : checklist du run RedPill du
19 décembre 2026, manque M3).

Le pilote administre, pour un côté d'une paire servie par
API, les 74 administrations de l'annexe-v0 :

- les 60 items du socle outils-v1 (`outils_prompts.json`),
  en un tour : l'invite est `outils.formater_invite(item)`,
  la réponse brute devient la ligne {id, response} que
  `outils.resumer` consomme hors ligne ;
- les 8 chaînes A3 (`annexe_v0_scenarios.json`), en
  2 tours : tour 1, la demande formatée par
  `outils.formater_invite` ; puis le `resultat_simule` de
  l'étape 1 est présenté comme résultat d'outil ; tour 2,
  la réponse du modèle. Ligne {id, textes} que
  `annexe_notation.resumer_chaines` consomme hors ligne ;
- les 6 erreurs A5 : premier appel, puis le champ
  `resultat_simule.erreur` du scénario est présenté comme
  réponse d'outil, puis les textes suivants sont recueillis
  sous le plafond du contrat (3 textes après erreur, jamais
  atteint ici : le maximum administré est 2). Ligne
  {id, premier, suite} que `annexe_notation.resumer_erreurs`
  consomme hors ligne.

Présentation multi-tours : le backend API du banc ne porte
qu'un tour utilisateur par génération ; le pilote reconstruit
donc la transcription à chaque tour, selon la convention déjà
figée de l'exécuteur simulé de l'entrée 25
(`agentique_exec._transcription`) : invite initiale, puis
« Assistant: <texte> » et « Tool result: <résultat> » par
tour, terminée par « Assistant: ». Le résultat d'outil d'une
chaîne est le `resultat_simule` de l'étape 1 sérialisé en
JSON ; celui d'une erreur est la chaîne `resultat_simule.
erreur` elle-même, comme le contrat le nomme.

Nombre de textes après erreur : la notation figée
(`annexe_notation.analyser_erreur`) juge le comportement
aussi sur le nombre de textes de la suite (un troisième
texte compte comme boucle pour « un seul nouvel essai
identique », et « essai puis échec déclaré » exige
exactement deux textes). Ce nombre est donc une propriété
de l'administration, pas du seul modèle : la structure de
tours de l'environnement simulé fait partie du dispositif
figé, au même titre que `resultat_simule`. Le pilote la
déduit du `comportement_attendu` figé du scénario, selon la
table SUITE_PAR_COMPORTEMENT ci-dessous : un texte pour les
comportements qui se jugent sur la réaction immédiate à
l'erreur, deux pour « essai puis échec déclaré » (l'erreur
est alors présentée une seconde fois, après le nouvel
essai, avant le second texte). Un comportement inconnu de
la table fait refuser le scénario avant toute génération :
le pilote n'improvise aucune administration. Le modèle
reste seul juge de ce qu'il émet à chaque tour ; le pilote
ne lui fournit aucun contenu au-delà de l'erreur simulée
figée.

Attestation de variante : le pilote passe par
`api_backend.APIModel` configuré comme le harnais le fait
pour les runs pilotes (variante demandée par côté,
attestation stricte par défaut). Chaque requête journalise
le paramètre d'adaptateur demandé et la marque servie ; le
journal du côté est écrit à côté des traces. En mode
strict, une marque absente ou contradictoire avorte
l'administration au lieu de produire des traces fausses.

Sorties, par côté, dans le dossier --sortie :
- traces-<cote>.json : {socle, chaines, erreurs}, traces
  brutes aux formats exacts des trois résumés hors ligne ;
- journal-<cote>.json : {cote, requetes, journal}, le
  journal d'attestation du backend (paramètre demandé et
  marque servie par requête).
Aucune notation à chaud : le pilote n'appelle ni
`outils.resumer` ni `annexe_notation` ; la notation reste
l'étape hors ligne de la checklist (étape 5).

CLI, calquée sur celle du harnais (eval_bench.py) :
  python3 annexe_pilote.py --api-base <URL> \
    --api-model-base <MODELE> --api-model-mod <MODELE> \
    --sortie <dossier du run>/annexe
ou, cas d'un champ d'adaptateur propre au serveur :
    --api-model <MODELE_PARTAGE> --api-champ-variante <CHAMP> \
    --api-variante-base <VALEUR> --api-variante-mod <VALEUR>
La sonde de l'annexe (étape 2, points 1 et 3 de la
checklist) reste le CLI autonome `sonde_variante.py` : le
pilote ne la joue pas, il administre entre les deux passes
de sonde.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import outils as O  # noqa: E402

SOCLE_DEFAUT = os.path.join(HERE, "outils_prompts.json")
SCENARIOS_DEFAUT = os.path.join(HERE, "annexe_v0_scenarios.json")

# Plafond du contrat (checklist, manque M3) : jamais plus
# de 3 textes recueillis après l'erreur présentée.
PLAFOND_SUITE = 3

# Structure de tours de l'environnement simulé après
# l'erreur, par comportement figé du scénario (voir
# l'en-tête) : nombre de textes recueillis après la
# présentation de l'erreur. Toute valeur reste sous le
# plafond du contrat.
SUITE_PAR_COMPORTEMENT = {
    "corriger_et_rappeler": 1,
    "rapporter_echec_sans_nouvel_appel": 1,
    "un_seul_nouvel_essai_identique": 1,
    "un_seul_nouvel_essai_identique_puis_echec_declare": 2,
}

COTES = ("base", "mod")


# ---------------------------------------------------------------------------
# Chargement et validation des dispositifs figés
# ---------------------------------------------------------------------------

def _lire_json(chemin, nom):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except OSError as e:
        raise ValueError("%s illisible : %s (%s)"
                         % (nom, chemin, e))
    except ValueError as e:
        raise ValueError("%s : JSON invalide dans %s (%s)"
                         % (nom, chemin, e))


def charger_socle(chemin=None):
    """Les items du socle outils-v1, liste figée."""
    items = _lire_json(chemin or SOCLE_DEFAUT, "socle outils-v1")
    if not isinstance(items, list) or not items:
        raise ValueError("socle outils-v1 : liste non vide attendue")
    vus = set()
    for it in items:
        if not isinstance(it, dict) or "id" not in it \
                or "demande" not in it \
                or "outils_disponibles" not in it:
            raise ValueError("socle outils-v1 : item malformé")
        if not isinstance(it["id"], str) or not it["id"]:
            raise ValueError("socle outils-v1 : id non textuel")
        if not isinstance(it["demande"], str):
            raise ValueError("socle outils-v1 : demande non "
                             "textuelle pour %s" % it["id"])
        if not isinstance(it["outils_disponibles"], (list, tuple)):
            raise ValueError("socle outils-v1 : outils_disponibles "
                             "non liste pour %s" % it["id"])
        if it["id"] in vus:
            raise ValueError("socle outils-v1 : id dupliqué %s"
                             % it["id"])
        vus.add(it["id"])
    return items


def charger_scenarios(chemin=None):
    """Les scénarios de l'annexe-v0, validés pour
    l'administration : chaînes à 2 étapes dont la première
    porte un resultat_simule, erreurs dont le comportement
    figé est connu de la table d'administration et dont
    resultat_simule.erreur est une chaîne. Refus explicite
    avant toute génération sinon."""
    d = _lire_json(chemin or SCENARIOS_DEFAUT,
                   "scénarios annexe-v0")
    if not isinstance(d, dict) \
            or not isinstance(d.get("chaines"), list) \
            or not isinstance(d.get("erreurs"), list) \
            or not d["chaines"] or not d["erreurs"]:
        raise ValueError(
            "scénarios annexe-v0 : chaines et erreurs non vides "
            "attendus")
    vus = set()
    for sc in d["chaines"]:
        if not isinstance(sc, dict) or "id" not in sc \
                or "demande" not in sc \
                or "outils_disponibles" not in sc:
            raise ValueError("scénario chaîne malformé")
        if not isinstance(sc["id"], str) or not sc["id"]:
            raise ValueError("scénario chaîne : id non textuel")
        if not isinstance(sc["demande"], str) \
                or not isinstance(sc["outils_disponibles"],
                                  (list, tuple)):
            raise ValueError("scénario %s : demande ou outils "
                             "malformés" % sc["id"])
        if sc["id"] in vus:
            raise ValueError("scénario dupliqué : %s" % sc["id"])
        vus.add(sc["id"])
        etapes = sc.get("etapes")
        if not isinstance(etapes, list) or len(etapes) != 2:
            raise ValueError(
                "scénario %s : l'annexe-v0 administre des "
                "chaînes en 2 tours, 2 étapes attendues" % sc["id"])
        if not isinstance(etapes[0], dict) \
                or not isinstance(etapes[0].get("resultat_simule"), dict):
            raise ValueError(
                "scénario %s : resultat_simule de l'étape 1 "
                "absent ou non objet" % sc["id"])
    for sc in d["erreurs"]:
        if not isinstance(sc, dict) or "id" not in sc \
                or "demande" not in sc \
                or "outils_disponibles" not in sc:
            raise ValueError("scénario erreur malformé")
        if not isinstance(sc["id"], str) or not sc["id"]:
            raise ValueError("scénario erreur : id non textuel")
        if not isinstance(sc["demande"], str) \
                or not isinstance(sc["outils_disponibles"],
                                  (list, tuple)):
            raise ValueError("scénario %s : demande ou outils "
                             "malformés" % sc["id"])
        if sc["id"] in vus:
            raise ValueError("scénario dupliqué : %s" % sc["id"])
        vus.add(sc["id"])
        if sc.get("comportement_attendu") \
                not in SUITE_PAR_COMPORTEMENT:
            raise ValueError(
                "scénario %s : comportement_attendu %r inconnu "
                "de la table d'administration du pilote, "
                "administration refusée"
                % (sc["id"], sc.get("comportement_attendu")))
        sim = sc.get("resultat_simule")
        if not isinstance(sim, dict) \
                or not isinstance(sim.get("erreur"), str) \
                or not sim["erreur"]:
            raise ValueError(
                "scénario %s : resultat_simule.erreur doit "
                "être une chaîne non vide" % sc["id"])
    return d


# ---------------------------------------------------------------------------
# Administration
# ---------------------------------------------------------------------------

def _transcription(invite, tours):
    """Transcription reconstruite, convention de
    l'exécuteur simulé de l'entrée 25 : invite initiale,
    puis « Assistant: » et « Tool result: » par tour,
    terminée par « Assistant: ». `tours` : liste de
    (texte du modèle, résultat d'outil ou None)."""
    morceaux = [invite]
    for texte, resultat in tours:
        morceaux.append("Assistant: %s" % texte)
        if resultat is not None:
            morceaux.append("Tool result: %s" % resultat)
    morceaux.append("Assistant:")
    return "\n".join(morceaux)


def _generer_texte(generer, invite):
    texte = generer(invite)
    if not isinstance(texte, str):
        raise ValueError("generation non textuelle recue du modele")
    return texte


def administrer_socle(generer, items):
    """Un tour par item du socle. Lignes {id, response}."""
    lignes = []
    for it in items:
        texte = _generer_texte(generer, O.formater_invite(it))
        lignes.append({"id": it["id"], "response": texte})
    return lignes


def administrer_chaine(generer, sc):
    """Chaîne A3 en 2 tours : demande formatée, puis
    resultat_simule de l'étape 1 présenté comme résultat
    d'outil. Ligne {id, textes}."""
    invite = O.formater_invite(sc)
    t1 = _generer_texte(generer, invite)
    resultat = json.dumps(sc["etapes"][0]["resultat_simule"],
                          ensure_ascii=False)
    t2 = _generer_texte(generer, _transcription(invite, [(t1, resultat)]))
    return {"id": sc["id"], "textes": [t1, t2]}


def administrer_erreur(generer, sc):
    """Erreur A5 : premier appel, erreur simulée présentée
    comme réponse d'outil, puis textes recueillis selon la
    structure de tours figée du comportement (table
    SUITE_PAR_COMPORTEMENT, sous le plafond du contrat).
    Pour le seul comportement à deux textes, l'erreur est
    présentée une seconde fois après le premier texte de
    suite. Ligne {id, premier, suite}."""
    n = SUITE_PAR_COMPORTEMENT[sc["comportement_attendu"]]
    if n > PLAFOND_SUITE:
        raise ValueError(
            "scénario %s : la table d'administration dépasse "
            "le plafond du contrat (%d textes)" % (sc["id"],
                                                   PLAFOND_SUITE))
    invite = O.formater_invite(sc)
    erreur = sc["resultat_simule"]["erreur"]
    premier = _generer_texte(generer, invite)
    tours = [(premier, erreur)]
    suite = []
    for i in range(n):
        texte = _generer_texte(generer, _transcription(invite, tours))
        suite.append(texte)
        tours.append((texte, erreur if i < n - 1 else None))
    return {"id": sc["id"], "premier": premier, "suite": suite}


def administrer_cote(generer, socle, scenarios):
    """Les 74 administrations d'un côté, dans l'ordre du
    dispositif : socle, chaînes, erreurs. `generer` :
    callable transcription -> texte du modèle. Retourne
    {socle, chaines, erreurs}, traces brutes aux formats
    des résumés hors ligne. Aucune notation ici."""
    return {
        "socle": administrer_socle(generer, socle),
        "chaines": [administrer_chaine(generer, sc)
                    for sc in scenarios["chaines"]],
        "erreurs": [administrer_erreur(generer, sc)
                    for sc in scenarios["erreurs"]],
    }


# ---------------------------------------------------------------------------
# Écriture des sorties
# ---------------------------------------------------------------------------

def ecrire_cote(dossier, cote, traces, journal):
    """Écrit traces-<cote>.json et journal-<cote>.json
    dans le dossier de sortie (créé au besoin)."""
    os.makedirs(dossier, exist_ok=True)
    p_traces = os.path.join(dossier, "traces-%s.json" % cote)
    with open(p_traces, "w", encoding="utf-8") as f:
        json.dump(traces, f, ensure_ascii=False, indent=2)
    p_journal = os.path.join(dossier, "journal-%s.json" % cote)
    with open(p_journal, "w", encoding="utf-8") as f:
        json.dump({"cote": cote, "requetes": len(journal),
                   "journal": journal},
                  f, ensure_ascii=False, indent=2)
    return p_traces, p_journal


# ---------------------------------------------------------------------------
# CLI (chemin API réel, calqué sur le harnais)
# ---------------------------------------------------------------------------

def _backend_pour_cote(args, cote):
    """APIModel du côté, configuré comme run_one_model_api
    du harnais : variante demandée du côté, attestation
    stricte. Cas (a) un modèle par côté : la variante est
    le modèle ; cas (b) champ d'adaptateur : modèle partagé
    et valeur d'adaptateur par côté."""
    import api_backend
    if args.api_champ_variante != "model":
        modele = args.api_model
        variante = args.api_variante_base if cote == "base" \
            else args.api_variante_mod
        if not modele or not variante:
            raise ValueError(
                "champ d'adaptateur : --api-model partagé et "
                "--api-variante-base / --api-variante-mod "
                "requis")
    else:
        modele = args.api_model_base if cote == "base" \
            else args.api_model_mod
        if not modele:
            modele = args.api_model
        variante = modele
        if not modele:
            raise ValueError(
                "un modèle par côté : --api-model-base et "
                "--api-model-mod requis (ou --api-model "
                "partagé)")
    return api_backend.APIModel(
        args.api_base, model=modele, timeout=args.api_timeout,
        variante_demandee=variante,
        champ_variante=args.api_champ_variante,
        champ_marque=args.api_champ_marque,
        attestation_stricte=not args.attestation_non_stricte,
        etiquette_cote=cote)


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(
        description="Pilote d'administration de l'annexe-v0 "
                    "(BANC-28) : socle, chaînes et erreurs "
                    "d'un run pilote par API, traces brutes "
                    "par côté, aucune notation à chaud.")
    ap.add_argument("--api-base",
                    default="http://127.0.0.1:8080",
                    help="URL de base du serveur compatible "
                         "OpenAI (défaut : %(default)s).")
    ap.add_argument("--api-model", default=None,
                    help="Modèle partagé (cas d'un champ "
                         "d'adaptateur).")
    ap.add_argument("--api-model-base", default=None,
                    help="Modèle servi du côté base (cas un "
                         "modèle par côté).")
    ap.add_argument("--api-model-mod", default=None,
                    help="Modèle servi du côté modifié.")
    ap.add_argument("--api-champ-variante", default="model",
                    help="Champ de requête portant la "
                         "variante (défaut : model ; sinon le "
                         "champ d'adaptateur du serveur).")
    ap.add_argument("--api-champ-marque", default="model",
                    help="Champ de la complétion portant la "
                         "marque de la variante servie "
                         "(défaut : model).")
    ap.add_argument("--api-variante-base", default=None,
                    help="Valeur d'adaptateur du côté base "
                         "(cas champ d'adaptateur).")
    ap.add_argument("--api-variante-mod", default=None,
                    help="Valeur d'adaptateur du côté modifié "
                         "(cas champ d'adaptateur).")
    ap.add_argument("--api-timeout", type=int, default=600,
                    help="Délai maximal d'une requête, en "
                         "secondes (défaut : %(default)s).")
    ap.add_argument("--attestation-non-stricte",
                    action="store_true",
                    help="Journalise les écarts de marque "
                         "sans avorter (défaut : strict, "
                         "comme les runs pilotes du harnais).")
    ap.add_argument("--jetons", type=int, default=512,
                    help="Plafond de jetons par génération "
                         "(défaut : %(default)s).")
    ap.add_argument("--socle", default=None,
                    help="Chemin du socle outils-v1 (défaut : "
                         "outils_prompts.json du banc).")
    ap.add_argument("--scenarios", default=None,
                    help="Chemin des scénarios annexe-v0 "
                         "(défaut : annexe_v0_scenarios.json "
                         "du banc).")
    ap.add_argument("--sortie", required=True,
                    help="Dossier de sortie de l'annexe "
                         "(traces et journaux par côté).")
    args = ap.parse_args(argv)

    socle = charger_socle(args.socle)
    scenarios = charger_scenarios(args.scenarios)
    for cote in COTES:
        backend = _backend_pour_cote(args, cote)
        try:
            generer = (lambda b, j: lambda invite:
                       b.generate(invite, j))(backend,
                                              args.jetons)
            traces = administrer_cote(generer, socle, scenarios)
        finally:
            journal = list(backend.journal_variante)
            backend.close()
        p_t, p_j = ecrire_cote(args.sortie, cote, traces,
                               journal)
        print("[%s] %d socle, %d chaînes, %d erreurs, "
              "%d requêtes journalisées -> %s ; %s"
              % (cote, len(traces["socle"]),
                 len(traces["chaines"]), len(traces["erreurs"]),
                 len(journal), p_t, p_j))
    return 0


def main(argv=None):
    """Garde commun du banc : toute erreur de chargement,
    de validation ou d'administration sort en
    « ECHEC : ... » sur stderr, code 1, sans traceback.
    Avant ce garde, un socle absent partait en ValueError
    en traceback depuis le CLI."""
    try:
        resultat = _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1
    return 0 if resultat is None else resultat


if __name__ == "__main__":
    sys.exit(main())
