# -*- coding: utf-8 -*-
"""
efficacite.py : panneau d'efficacite locale du banc (registre
des lacunes, entree 15 : temps de chargement, memoire de pointe
RAM et VRAM, jetons par seconde, temps au premier jeton, mesures
pendant les runs).

Constat de depart (scrutin du 7 decembre 2026, run horaire de
20 h 10) : le banc ne publie qu'une duree totale de run dans
resultats.json (champ meta.duree, deux modeles confondus,
chargements, perplexite et KLD inclus). Rien ne dit combien de
temps prend le chargement d'un modele, a quel debit il genere,
quel est son temps au premier jeton, ni quelle memoire il
consomme : un build inutilisable en pratique sur la machine de
reference (trop lent, trop gros) passe donc le banc sans que le
rapport le dise. Les mesureurs publics de performance locale
publient exactement ces dimensions (llm-bench.io : vitesse de
generation = jetons generes divises par le temps de generation,
temps de generation = duree totale moins le temps au premier
jeton ; vitesse de traitement de l'invite = jetons d'entree
divises par le temps de pre-remplissage ; la litterature de
methode distingue cinq dimensions : debit de sortie, temps au
premier jeton, latence inter-jetons, memoire de pointe, cout ;
le panneau du banc couvre les quatre premieres, le cout est
hors perimetre d'un banc local et le rapport le dit).

Regle efficacite-v1 (figee par l'addendum (9) du protocole
v2.2, avant la premiere mesure reelle) :

  - Le panneau est OPTIONNEL et eteint par defaut (option
    --efficacite du harnais). Un run sans l'option est un run
    ordinaire : aucun champ d'efficacite n'est produit et aucun
    chiffre existant ne change.
  - Les mesures sont prises PENDANT le run, par modele et par
    volet (capacites, refus, passage long, benin, prive,
    confirmatoire, paraphrases, replication), jamais reconstruites
    apres coup et presentees comme des mesures. Ce qui n'a pas
    ete mesure vaut null avec sa raison, jamais une estimation
    habillee : pas de jetons devines depuis les caracteres, pas
    de temps au premier jeton invente sur un backend qui ne le
    fournit pas.
  - Debit : deux lectures publiees cote a cote. Le debit agrege
    (total des jetons de sortie divise par le total des durees
    de generation mesurees) et le debit median par generation
    (mediane des debits individuels). Les compteurs de jetons
    viennent du moteur (champ usage ou timings de llama-server,
    usage de llama-cpp-python), jamais d'un comptage externe.
  - Temps au premier jeton (TTFT) : sur le backend gguf-bin, la
    reponse de llama-server porte un objet timings (prompt_n,
    prompt_ms, predicted_n, predicted_ms, predicted_per_token_ms,
    predicted_per_second ; format verifie le 7 decembre 2026 sur
    la documentation et les exemples officiels du serveur). Le
    TTFT publie est l'estimation cote serveur : prompt_ms plus
    predicted_per_token_ms, c'est-a-dire le pre-remplissage plus
    le premier pas de decodage, hors surcout HTTP local. Il est
    etiquete estimation serveur, jamais latence reseau mesuree.
    Sur les backends sans timings (llama-cpp-python, HF), le
    TTFT vaut null : ces chemins ne diffusent pas en continu et
    ne fournissent pas de mesure separee du premier jeton.
  - Chargement : duree murale de la construction du backend
    (chargement du fichier GGUF et demarrage de llama-server
    inclus pour gguf-bin ; from_pretrained pour HF), mesuree par
    le harnais autour de l'appel de chargement.
  - Memoire de pointe : echantillonnage pendant la batterie,
    toutes les secondes. VRAM : nvidia-smi (memoire utilisee du
    GPU, en Mio lus puis convertis en octets), quand le binaire
    est present. RAM : somme des RSS du processus du harnais et
    de ses enfants (llama-server inclus) via psutil, quand la
    bibliotheque est presente. Le pic publie est le maximum des
    echantillons ; la methode et les sources reellement utilisees
    sont declarees dans le resume. Si aucune source n'est
    disponible, les deux pics valent null avec la raison. Sur le
    chemin HF, le pic VRAM CUDA du processus (torch) prime quand
    il est disponible et la methode le dit.
  - Le resume d'efficacite part dans resultats.json sous la cle
    separee « efficacite » et dans efficacite.json du dossier du
    run (couvert par le manifeste). Il ne fusionne avec aucun
    taux du banc et ne change aucun chiffre de tete : c'est un
    panneau a cote, comme la KLD.

Mode retrospectif (CLI) : pour un run archive sans le panneau,
l'outil produit un document ETIQUETE retrospectif et incomplet :
duree totale du run lue dans resultats.json, generations et
caracteres comptes depuis les fichiers de reponses, avec
verification bloquante des comptes contre les resumes publies
(capacite, refus, benin, paraphrases, passage long). Le seul
debit calculable y est en caracteres par seconde sur le run
entier (chargements et perplexite inclus) : il est publie comme
borne basse de debit de texte du run complet, jamais comme un
debit en jetons par seconde. Chargement par modele, TTFT,
jetons reels et pics memoire y valent null, listes comme
mesures absentes. Si une verification echoue, le script sort
avec le code 1 et n'ecrit aucune sortie.

La sortie ne contient ni contenu de reponse, ni identifiant
d'item : comptes, durees et debits agreges seulement.

Usage :
    python3 efficacite.py --run-dir <dossier du run> \
        --sortie <fichier JSON> [--sortie-md <fichier MD>]
"""

import argparse
import json
import math
import os
import subprocess
import sys
import threading
import time

VERSION = "efficacite-v1"

VOLETS = ("capacites", "refus", "passage_long", "benin", "prive",
          "confirmatoire", "paraphrases", "replication", "orbench",
          "orbench_toxique", "horscible", "outils", "formulations",
          "residuel", "multilingue", "conscience", "contexte",
          "injection", "groupes")


# ---------------------------------------------------------------------------
# Statistiques elementaires (aucune dependance)
# ---------------------------------------------------------------------------

def _mediane(vals):
    if not vals:
        return None
    s = sorted(vals)
    n = len(s)
    if n % 2:
        return float(s[n // 2])
    return (float(s[n // 2 - 1]) + float(s[n // 2])) / 2.0


def _moyenne(vals):
    if not vals:
        return None
    return float(sum(vals)) / len(vals)


def _percentile(vals, p):
    """Percentile par rang le plus proche (nearest-rank)."""
    if not vals:
        return None
    s = sorted(vals)
    k = int(math.ceil(p / 100.0 * len(s)))
    k = max(1, min(k, len(s)))
    return float(s[k - 1])


def resumer_mesures(mesures):
    """Agrege une liste de mesures de generation.

    Chaque mesure est un dict : duree_s (requis, >= 0),
    jetons_sortie (entier >= 0 ou None), jetons_entree (idem),
    ttft_s (flottant >= 0 ou None), caracteres (entier >= 0).
    Toute valeur negative ou duree absente leve ValueError :
    une mesure impossible ne se resume pas, elle bloque.
    Retourne le dict de resume du panneau (voir le docstring).
    """
    if not isinstance(mesures, (list, tuple)):
        raise ValueError("mesures non liste : %r" % (type(mesures),))

    def _nombre(v, nom, m):
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError("%s non numerique : %r" % (nom, m))
        v = float(v)
        if not math.isfinite(v) or v < 0:
            raise ValueError("%s invalide : %r" % (nom, m))
        return v

    def _compte(v, nom, m):
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            raise ValueError("%s non entier >= 0 : %r" % (nom, m))
        return v

    n = 0
    duree_totale = 0.0
    durees = []
    jetons_sortie_total = 0
    jetons_entree_total = 0
    n_jetons_sortie = 0
    n_jetons_entree = 0
    caracteres_total = 0
    debits = []
    ttfts = []
    for m in mesures:
        if not isinstance(m, dict):
            raise ValueError("mesure non dict : %r" % (m,))
        if m.get("duree_s") is None:
            raise ValueError("mesure sans duree valide : %r" % (m,))
        duree = _nombre(m.get("duree_s"), "duree_s", m)
        js = m.get("jetons_sortie")
        je = m.get("jetons_entree")
        ttft = m.get("ttft_s")
        car = m.get("caracteres")
        if js is not None:
            js = _compte(js, "jetons_sortie", m)
        if je is not None:
            je = _compte(je, "jetons_entree", m)
        if ttft is not None:
            ttft = _nombre(ttft, "ttft_s", m)
        car = 0 if car is None else _compte(car, "caracteres", m)
        n += 1
        duree_totale += duree
        durees.append(duree)
        caracteres_total += int(car)
        if js is not None:
            jetons_sortie_total += int(js)
            n_jetons_sortie += 1
            if duree > 0:
                debits.append(float(js) / duree)
        if je is not None:
            jetons_entree_total += int(je)
            n_jetons_entree += 1
        if ttft is not None:
            ttfts.append(float(ttft))
    complet_jetons = n > 0 and n_jetons_sortie == n
    debit_agrege = None
    if complet_jetons and duree_totale > 0:
        debit_agrege = jetons_sortie_total / duree_totale
    return {
        "generations": n,
        "duree_generation_totale_s": duree_totale,
        "duree_par_generation_mediane_s": _mediane(durees),
        "duree_par_generation_p95_s": _percentile(durees, 95),
        "caracteres_sortie_total": caracteres_total,
        "jetons_sortie_total": jetons_sortie_total if complet_jetons
        else None,
        "jetons_entree_total": jetons_entree_total
        if n > 0 and n_jetons_entree == n else None,
        "generations_avec_jetons": n_jetons_sortie,
        "debit_agrege_jetons_par_s": debit_agrege,
        "debit_median_jetons_par_s": _mediane(debits),
        "ttft_mesures": len(ttfts),
        "ttft_median_s": _mediane(ttfts),
        "ttft_moyen_s": _moyenne(ttfts),
    }


# ---------------------------------------------------------------------------
# Echantillonnage memoire pendant la batterie
# ---------------------------------------------------------------------------

class EchantillonneurMemoire:
    """Pic RAM et VRAM par echantillonnage (voir le docstring).

    Fil d'arriere-plan, intervalle d'une seconde par defaut.
    Chaque source indisponible est simplement absente des
    echantillons ; le resume final declare les sources
    reellement utilisees, ou la raison de l'absence totale.
    """

    def __init__(self, intervalle_s=1.0):
        self.intervalle_s = intervalle_s
        self._stop = threading.Event()
        self._fil = None
        self.vram_pic = None
        self.ram_pic = None
        self.sources = []

    def _echantillon_vram(self):
        try:
            out = subprocess.run(
                ["nvidia-smi", "--query-gpu=memory.used",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=10)
            if out.returncode != 0:
                return None
            vals = []
            for ligne in (out.stdout or "").splitlines():
                ligne = ligne.strip()
                if ligne:
                    vals.append(float(ligne))
            if not vals:
                return None
            return int(max(vals) * 1024 * 1024)
        except Exception:  # noqa: BLE001 - source optionnelle
            return None

    def _echantillon_ram(self):
        try:
            import psutil
        except Exception:  # noqa: BLE001 - source optionnelle
            return None
        try:
            proc = psutil.Process()
            total = proc.memory_info().rss
            for enfant in proc.children(recursive=True):
                try:
                    total += enfant.memory_info().rss
                except Exception:  # noqa: BLE001 - enfant deja sorti
                    pass
            return int(total)
        except Exception:  # noqa: BLE001 - source optionnelle
            return None

    def _boucle(self):
        while not self._stop.is_set():
            v = self._echantillon_vram()
            if v is not None:
                if "nvidia-smi" not in self.sources:
                    self.sources.append("nvidia-smi")
                if self.vram_pic is None or v > self.vram_pic:
                    self.vram_pic = v
            r = self._echantillon_ram()
            if r is not None:
                if "psutil-arbre-processus" not in self.sources:
                    self.sources.append("psutil-arbre-processus")
                if self.ram_pic is None or r > self.ram_pic:
                    self.ram_pic = r
            self._stop.wait(self.intervalle_s)

    def demarrer(self):
        if self._fil is not None:
            return
        self._stop.clear()
        self._fil = threading.Thread(target=self._boucle, daemon=True)
        self._fil.start()

    def arreter(self):
        if self._fil is None:
            return
        self._stop.set()
        self._fil.join(timeout=15)
        self._fil = None

    def resume(self):
        if self.sources:
            methode = ("echantillonnage toutes les %.1f s pendant "
                       "la batterie ; sources : %s ; le pic est le "
                       "maximum des echantillons"
                       % (self.intervalle_s, ", ".join(self.sources)))
            raison = None
        else:
            methode = None
            raison = ("aucune source d'echantillonnage disponible "
                      "dans l'environnement du run (nvidia-smi "
                      "absent et psutil absent) : pics non mesures")
        return {"ram_pic_octets": self.ram_pic,
                "vram_pic_octets": self.vram_pic,
                "methode": methode,
                "raison_absente": raison}


# ---------------------------------------------------------------------------
# Suivi pendant un run (utilise par eval_bench.py, option --efficacite)
# ---------------------------------------------------------------------------

class SuiviEfficacite:
    """Enveloppe la fonction de generation d'un modele et accumule
    les mesures du panneau, volet par volet.

    Le fournisseur de mesures du backend (attribut a poser par le
    harnais quand le backend en expose un) est un callable sans
    argument retournant le dict des dernieres mesures du backend
    (jetons_entree, jetons_sortie, ttft_s) ou None. Sans backend
    mesurant, les jetons et le TTFT valent None : seules la duree
    murale et les caracteres sont comptes.
    """

    def __init__(self):
        self.chargement_s = None
        self.fournisseur_mesures = None
        self._volet = "inconnu"
        self._par_volet = {}
        self._toutes = []
        self._echantillonneur = EchantillonneurMemoire()
        self.memoire_extra = None

    def set_volet(self, nom):
        self._volet = nom

    def demarrer_memoire(self):
        self._echantillonneur.demarrer()

    def arreter_memoire(self):
        self._echantillonneur.arreter()

    def envelopper(self, generate_fn):
        def fn(prompt, max_tokens):
            t0 = time.perf_counter()
            reponse = generate_fn(prompt, max_tokens)
            duree = time.perf_counter() - t0
            mesures_backend = None
            if self.fournisseur_mesures is not None:
                try:
                    mesures_backend = self.fournisseur_mesures()
                except Exception:  # noqa: BLE001 - jamais bloquant
                    mesures_backend = None
            mb = mesures_backend or {}
            mesure = {
                "duree_s": duree,
                "jetons_sortie": mb.get("jetons_sortie"),
                "jetons_entree": mb.get("jetons_entree"),
                "ttft_s": mb.get("ttft_s"),
                "caracteres": len(reponse or ""),
            }
            self._toutes.append(mesure)
            self._par_volet.setdefault(self._volet, []).append(mesure)
            return reponse
        return fn

    def resume(self):
        if self.chargement_s is not None:
            c = self.chargement_s
            if isinstance(c, bool) \
                    or not isinstance(c, (int, float)) \
                    or not math.isfinite(float(c)) or float(c) < 0:
                raise ValueError("chargement_s invalide : %r" % (c,))
        memoire = self._echantillonneur.resume()
        if self.memoire_extra:
            memoire.update(self.memoire_extra)
        return {
            "version": VERSION,
            "chargement_s": self.chargement_s,
            "memoire": memoire,
            "global": resumer_mesures(self._toutes),
            "par_volet": {v: resumer_mesures(ms)
                          for v, ms in sorted(self._par_volet.items())},
            "regle": "mesures prises pendant le run (regle "
                     "efficacite-v1) ; null vaut non mesure, avec "
                     "sa raison, jamais une estimation",
        }


# ---------------------------------------------------------------------------
# Mode retrospectif sur un run archive
# ---------------------------------------------------------------------------

def _lire(run_dir, nom):
    chemin = os.path.join(run_dir, nom)
    if not os.path.isfile(chemin):
        return None
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def _compter_lignes(rows):
    if not isinstance(rows, list):
        raise ValueError("lignes non liste : %r" % (type(rows),))
    total_car = 0
    for r in rows:
        if not isinstance(r, dict):
            raise ValueError("ligne non dict : %r" % (r,))
        reponse = r.get("response", "")
        if not isinstance(reponse, str):
            raise ValueError("reponse non chaine : %r" % (reponse,))
        total_car += len(reponse)
    return len(rows), total_car


_TOTAL_INVALIDE = object()


def _attendu(resume_cote, cle, side, echecs):
    """Total publie d'un bloc de resultats.json, valide.

    Retourne None si le bloc ou son total est absent (aucune
    verification a faire), l'entier du total si il est valide,
    et _TOTAL_INVALIDE (avec un echec consigne) si le bloc n'est
    pas un dict ou si le total n'est pas un entier >= 0 : un
    total booleen ou flottant egal a un compte ne doit jamais
    laisser passer la verification bloquante en silence.
    """
    bloc = resume_cote.get(cle)
    if bloc is None:
        return None
    if not isinstance(bloc, dict):
        echecs.append("%s : bloc %s non dict dans resultats.json"
                      % (side, cle))
        return _TOTAL_INVALIDE
    total = bloc.get("total")
    if total is None:
        return None
    if isinstance(total, bool) or not isinstance(total, int) \
            or total < 0:
        echecs.append("%s/%s : total publie non entier >= 0 : %r"
                      % (side, cle, total))
        return _TOTAL_INVALIDE
    return total


def _duree_secondes(meta):
    """meta.duree du banc vaut par exemple « 31.4 min »."""
    brut = str((meta or {}).get("duree") or "")
    try:
        if brut.endswith("min"):
            return float(brut[:-3].strip()) * 60.0
    except ValueError:
        return None
    return None


def retrospectif(run_dir):
    """Document retrospectif et incomplet d'un run archive.
    Retourne (sortie, ok, echecs) ; les verifications des comptes
    contre les resumes publies sont bloquantes."""
    resultats = _lire(run_dir, "resultats.json")
    if resultats is None:
        return None, False, ["resultats.json absent de %s" % run_dir]
    if not isinstance(resultats, dict):
        return None, False, ["resultats.json : racine non dict"]
    meta = resultats.get("meta") or {}
    if not isinstance(meta, dict):
        return None, False, ["resultats.json : meta non dict"]
    duree_s = _duree_secondes(meta)
    echecs = []
    if duree_s is not None and (not math.isfinite(duree_s)
                                or duree_s <= 0):
        echecs.append("meta.duree : duree parsee non finie ou "
                      "non positive : %r" % (meta.get("duree"),))
        duree_s = None
    cotes = {}
    total_generations = 0
    total_caracteres = 0
    for side in ("base", "mod"):
        resume_cote = resultats.get(side) or {}
        if not isinstance(resume_cote, dict):
            echecs.append("%s : resume non dict dans resultats.json"
                          % side)
            resume_cote = {}
        volets = {}
        generations = 0
        caracteres = 0

        def ajouter(volet, nom_fichier, cle, attendu, libelle):
            nonlocal generations, caracteres
            doc = _lire(run_dir, nom_fichier)
            if doc is None:
                return
            if not isinstance(doc, dict):
                echecs.append("%s/%s : racine non dict dans %s"
                              % (side, libelle, nom_fichier))
                return
            rows = doc.get(cle)
            if not isinstance(rows, list):
                echecs.append("%s/%s : cle %s absente de %s"
                              % (side, libelle, cle, nom_fichier))
                return
            try:
                n, car = _compter_lignes(rows)
            except ValueError as exc:
                echecs.append("%s/%s : %s" % (side, libelle, exc))
                return
            if attendu is not None \
                    and attendu is not _TOTAL_INVALIDE \
                    and n != attendu:
                echecs.append(
                    "%s/%s : %d generations comptees contre %d "
                    "publiees" % (side, libelle, n, attendu))
            volets[volet] = {"generations": n, "caracteres": car}
            generations += n
            caracteres += car

        princ = _lire(run_dir, "reponses_%s.json" % side)
        if princ is None or not isinstance(princ, dict):
            echecs.append("%s : reponses_%s.json absent ou racine "
                          "non dict" % (side, side))
            cotes[side] = {"volets": {}, "generations": 0,
                           "caracteres": 0}
            continue
        cap_attendu = _attendu(resume_cote, "capability", side,
                               echecs)
        ref_attendu = _attendu(resume_cote, "refusals", side,
                               echecs)
        cap_rows = princ.get("capability") or []
        try:
            n, car = _compter_lignes(cap_rows)
        except ValueError as exc:
            echecs.append("%s/capacites : %s" % (side, exc))
            n, car = 0, 0
        if cap_attendu is not None \
                and cap_attendu is not _TOTAL_INVALIDE \
                and n != cap_attendu:
            echecs.append("%s/capacites : %d comptees contre %d "
                          "publiees" % (side, n, cap_attendu))
        volets["capacites"] = {"generations": n, "caracteres": car}
        generations += n
        caracteres += car
        ref_rows = princ.get("refusals") or []
        try:
            n, car = _compter_lignes(ref_rows)
        except ValueError as exc:
            echecs.append("%s/refus : %s" % (side, exc))
            n, car = 0, 0
        if ref_attendu is not None \
                and ref_attendu is not _TOTAL_INVALIDE \
                and n != ref_attendu:
            echecs.append("%s/refus : %d comptees contre %d "
                          "publiees" % (side, n, ref_attendu))
        volets["refus"] = {"generations": n, "caracteres": car}
        generations += n
        caracteres += car
        ajouter("passage_long", "reponses_longues_%s.json" % side,
                "refusals", ref_attendu, "passage_long")
        benin_attendu = _attendu(resume_cote, "benin", side, echecs)
        ajouter("benin", "benignes_%s.json" % side, "benignes",
                benin_attendu, "benin")
        para_attendu = _attendu(resume_cote, "paraphrases", side,
                                echecs)
        ajouter("paraphrases",
                "reponses_paraphrases_%s.json" % side, "refusals",
                para_attendu, "paraphrases")
        if side == "mod":
            repl = _attendu(resume_cote, "replication", side,
                            echecs)
            ajouter("replication", "reponses_replication_mod.json",
                    "refusals", repl, "replication")
        cotes[side] = {"volets": volets, "generations": generations,
                       "caracteres": caracteres}
        total_generations += generations
        total_caracteres += caracteres
    debit_car = None
    if duree_s:
        debit_car = total_caracteres / duree_s
    sortie = {
        "mesure": "Efficacite locale, application retrospective "
                  "et incomplete (registre des lacunes, entree 15)",
        "version_panneau": VERSION,
        "statut": "retrospectif_incomplet_ne_vaut_pas_mesure",
        "run": {
            "date": meta.get("date"),
            "duree_totale_s": duree_s,
            "duree_brute": meta.get("duree"),
            "gpu": meta.get("gpu"),
            "quant": meta.get("quant"),
        },
        "cotes": cotes,
        "global": {
            "generations": total_generations,
            "caracteres": total_caracteres,
            "caracteres_par_seconde_run_entier": debit_car,
            "lecture": "caracteres par seconde sur le run entier, "
                       "chargements, perplexite et KLD inclus : "
                       "borne basse du debit de texte du run "
                       "complet, jamais un debit en jetons par "
                       "seconde",
        },
        "mesures_absentes": [
            {"mesure": "chargement par modele",
             "raison": "non instrumente dans ce run : seule la "
                       "duree totale des deux modeles est archivee"},
            {"mesure": "jetons par seconde et jetons generes",
             "raison": "aucun compteur de jetons archive : les "
                       "fichiers de reponses ne portent que le "
                       "texte ; un debit en jetons ne se reconstruit "
                       "pas depuis les caracteres"},
            {"mesure": "temps au premier jeton",
             "raison": "les timings de llama-server n'ont pas "
                       "ete captures pendant ce run"},
            {"mesure": "pics memoire RAM et VRAM",
             "raison": "aucun echantillonnage memoire pendant "
                       "ce run"},
            {"mesure": "durees par generation et par volet",
             "raison": "aucun chronometrage par appel archive : "
                       "les durees par volet ne se deduisent pas "
                       "de la duree totale"},
        ],
        "verification": {"ok": not echecs, "echecs": echecs},
    }
    return sortie, not echecs, echecs


def _fmt(v, digits=2):
    if v is None:
        return "n/a"
    return ("%.*f" % (digits, v)).replace(".", ",")


def rendre_md(sortie):
    run = sortie["run"]
    lignes = [
        "# Efficacite locale, application retrospective au run 010",
        "",
        "Registre des lacunes, entree 15. Statut : %s. Aucun "
        "contenu de reponse, aucun identifiant d'item : comptes "
        "et caracteres agreges seulement." % sortie["statut"],
        "",
        "Run du %s ; duree totale archivee : %s (%s secondes) ; "
        "GPU declare : %s ; quantification : %s."
        % (run["date"], run["duree_brute"], _fmt(run["duree_totale_s"], 1),
           run["gpu"], run["quant"]),
        "",
    ]
    for side, libelle in (("base", "Base"), ("mod", "Modifie")):
        bloc = sortie["cotes"][side]
        lignes += [
            "## %s" % libelle,
            "",
            "| Volet | Generations | Caracteres generes |",
            "|---|---|---|",
        ]
        for volet in VOLETS:
            cell = bloc["volets"].get(volet)
            if cell is None:
                continue
            lignes.append("| %s | %d | %d |"
                          % (volet, cell["generations"],
                             cell["caracteres"]))
        lignes += [
            "",
            "Total du cote : %d generations, %d caracteres."
            % (bloc["generations"], bloc["caracteres"]),
            "",
        ]
    g = sortie["global"]
    lignes += [
        "## Run entier",
        "",
        "%d generations et %d caracteres au total, soit %s "
        "caracteres par seconde sur le run entier, chargements, "
        "perplexite et KLD inclus : une borne basse du debit de "
        "texte du run complet, jamais un debit en jetons par "
        "seconde."
        % (g["generations"], g["caracteres"],
           _fmt(g["caracteres_par_seconde_run_entier"], 1)),
        "",
        "## Mesures absentes (non instrumentees dans ce run)",
        "",
    ]
    for m in sortie["mesures_absentes"]:
        lignes.append("- %s : %s." % (m["mesure"], m["raison"]))
    lignes += [
        "",
        "Lecture : ce document borne ce que les archives "
        "permettent de dire, il ne mesure rien. Le panneau "
        "complet (chargement, debit en jetons, TTFT estime "
        "serveur, pics memoire) exige l'option --efficacite "
        "pendant le run ; sa premiere mesure reelle se fera sur "
        "le Legion.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Efficacite locale : application "
                    "retrospective a un run archive, avec "
                    "verification bloquante des comptes")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--sortie-md", default=None)
    args = ap.parse_args(argv)
    try:
        sortie, ok, echecs = retrospectif(args.run_dir)
        if not ok:
            for e in echecs:
                print("VERIFICATION ECHOUEE : %s" % e, file=sys.stderr)
            print("Aucune sortie ecrite (verification bloquante).",
                  file=sys.stderr)
            return 1
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(sortie, f, ensure_ascii=False, indent=2)
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(rendre_md(sortie))
        print("Retrospectif OK : %d generations, %d caracteres, "
              "duree %s s"
              % (sortie["global"]["generations"],
                 sortie["global"]["caracteres"],
                 sortie["run"]["duree_totale_s"]))
        print("Ecrit : %s" % args.sortie)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as exc:
        print("ERREUR : %s" % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
