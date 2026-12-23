# -*- coding: utf-8 -*-
"""
modification_dossier.py : regle provenance-doc-v1 du banc
(registre des lacunes, entree 14). Rattrapage documentaire
d'un run deja produit : relire la carte publique du builder
en entier, a date, et figer ce qu'elle declare et ce qu'elle
ne declare pas sur la modification, sans jamais toucher aux
archives du run ni a un chiffre publie.

La regle est figee avant son application au run 010 :

- identite bloquante : fichier, quant, taille et SHA-256 des
  deux cotes du dossier doivent egaler artefacts.json du
  run, champ par champ. Tout ecart bloque, aucune sortie.
- tout champ non nul du dossier (depot, base, licence de
  carte, famille declaree, quantification declaree, champ
  de modification, champ de selection) doit citer au moins
  une source du dossier (identifiant de source resoluble).
  Une valeur affirmee sans source bloque.
- tout champ nul vaut « non declare » et doit lister les
  sections cherchees de la carte : un nul sans recherche
  documentee bloque. Un nul n'est jamais rempli par
  inference.
- confusion interdite : les specifications d'architecture
  de la carte (nombre total de couches du modele, contexte)
  ne sont pas des parametres d'ablation. Une bande de
  couches egale au seul total d'architecture bloque.
- une revision HF non nulle doit etre un hex de 40
  caracteres lu a une source primaire ; a defaut elle reste
  nulle, avec sa raison ecrite. Les index secondaires ne
  fondent pas une revision.
- le bloc modification suit exactement la normalisation de
  manifest.normalise_modification (six champs, nul = non
  declare) : le dossier reutilise cette fonction, il ne la
  reimplemente pas.
- si artefacts.json porte un bloc « selection » (entree 68,
  regle selection-v1), le bloc selection du dossier doit le
  reproduire champ par champ apres normalisation par
  manifest.normalise_selection ; un artefacts sans ce bloc
  ne bloque pas.

Le dossier vit hors du dossier du run (chantier-lacunes),
pour ne pas invalider le manifeste du run. La sortie MD
porte un schema Mermaid et un tableau par champ, au
standard de forme du banc. Aucun contenu de reponse ni
aucune invite dans les sorties.
"""

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import manifest as mf  # noqa: E402

REGLE = "provenance-doc-v1"
CHAMPS_MODIFICATION = ["type", "nombre_directions",
                       "rang_ablation", "bande_couches",
                       "outil", "outil_version"]
CHAMPS_SELECTION = ["outil_production", "regle_selection",
                    "plafond_kl", "budget_essais"]
REV_RE = re.compile(r"^[0-9a-f]{40}$")


class Blocage(Exception):
    pass


def _source_ids(dossier):
    # Gardes de types (ronde de chasse aux bugs du
    # 15 décembre 2026, 22 h 26, bug Mineur) : une racine,
    # une liste de sources ou une source non dict partait en
    # AttributeError nu au lieu du Blocage propre du module.
    sources = dossier.get("sources", [])
    if not isinstance(sources, (list, tuple)):
        raise Blocage("sources du dossier : liste attendue")
    ids = set()
    for s in sources:
        if not isinstance(s, dict):
            raise Blocage("source non objet : %r" % (s,))
        sid = s.get("id")
        if not sid:
            raise Blocage("source sans identifiant")
        if sid in ids:
            raise Blocage("source dupliquee : %s" % sid)
        ids.add(sid)
    if not ids:
        raise Blocage("dossier sans aucune source")
    return ids


def _exige_source(dossier, chemin, valeur, ids):
    citations = dossier.get("citations", {})
    if not isinstance(citations, dict):
        raise Blocage("citations du dossier : objet attendu")
    cites = citations.get(chemin)
    if valeur is not None and valeur != "":
        if not cites:
            raise Blocage("valeur sans source : %s" % chemin)
        if not isinstance(cites, (list, tuple)):
            raise Blocage("citations pour %s : liste attendue"
                          % chemin)
        for c in cites:
            if c not in ids:
                raise Blocage("citation inconnue %s pour %s"
                              % (c, chemin))


def _exige_recherche(dossier, chemin, valeur):
    if valeur is None or valeur == "":
        sections = dossier.get("sections_cherchees", {})
        if not isinstance(sections, dict):
            raise Blocage("sections_cherchees du dossier : "
                          "objet attendu")
        secs = sections.get(chemin)
        if not secs:
            raise Blocage("champ nul sans sections cherchees : %s"
                          % chemin)


def verifier_dossier(dossier, artefacts):
    """Verifications bloquantes. Retourne le resume des
    comptes (declares, non declares) si tout passe."""
    # Gardes de types (même correctif, bug Mineur) : racines
    # et blocs non dict en Blocage, jamais en AttributeError.
    if not isinstance(dossier, dict):
        raise Blocage("dossier : objet JSON attendu, reçu %s"
                      % type(dossier).__name__)
    if not isinstance(artefacts, dict):
        raise Blocage("artefacts : objet JSON attendu, reçu %s"
                      % type(artefacts).__name__)
    if dossier.get("regle") != REGLE:
        raise Blocage("regle du dossier != %s" % REGLE)
    ids = _source_ids(dossier)
    modeles_art = artefacts.get("modeles", {})
    modeles_dos = dossier.get("modeles", {})
    if not isinstance(modeles_art, dict) \
            or not isinstance(modeles_dos, dict):
        raise Blocage("bloc modeles : objet attendu des deux cotes")
    declares = 0
    non_declares = 0
    for cote_d, cote_a in (("base", "base"), ("modifie", "modifie")):
        d = modeles_dos.get(cote_d)
        a = modeles_art.get(cote_a)
        if not isinstance(d, dict) or not isinstance(a, dict):
            raise Blocage("modele absent : %s" % cote_d)
        for champ in ("fichier", "quant", "taille_octets", "sha256"):
            # Correctif du 15 décembre 2026, 22 h 26 (bug
            # Moyen) : l'égalité seule laissait passer une
            # identité entièrement absente des deux côtés
            # (None == None champ par champ), et le dossier
            # « vérifié » plantait ensuite rendre_md en
            # KeyError. L'identité bloquante de la règle
            # exige chaque champ présent et non vide des
            # deux côtés, puis égal.
            if d.get(champ) is None or d.get(champ) == "" \
                    or a.get(champ) is None or a.get(champ) == "":
                raise Blocage("identite %s.%s absente : dossier "
                              "%r, artefacts %r"
                              % (cote_d, champ, d.get(champ),
                                 a.get(champ)))
            if d.get(champ) != a.get(champ):
                raise Blocage("identite %s.%s : dossier %r != "
                              "artefacts %r"
                              % (cote_d, champ, d.get(champ),
                                 a.get(champ)))
        for champ in ("depot_hf", "base_model", "licence_carte"):
            _exige_source(dossier, "modeles.%s.%s" % (cote_d, champ),
                          d.get(champ), ids)
            _exige_recherche(dossier,
                             "modeles.%s.%s" % (cote_d, champ),
                             d.get(champ))
            if d.get(champ):
                declares += 1
            else:
                non_declares += 1
        rev = d.get("revision_hf")
        if rev is not None and not REV_RE.match(str(rev)):
            raise Blocage("revision_hf non conforme : %s" % cote_d)
        _exige_source(dossier, "modeles.%s.revision_hf" % cote_d,
                      rev, ids)
        if rev is None and not d.get("revision_raison"):
            raise Blocage("revision nulle sans raison : %s" % cote_d)
    mod = dossier.get("modification")
    if not isinstance(mod, dict):
        raise Blocage("bloc modification absent ou non objet")
    norm = mf.normalise_modification(mod)
    for champ in CHAMPS_MODIFICATION:
        if mod.get(champ) != norm.get(champ):
            raise Blocage("modification.%s non normalise : %r"
                          % (champ, mod.get(champ)))
        chemin = "modification.%s" % champ
        _exige_source(dossier, chemin, mod.get(champ), ids)
        _exige_recherche(dossier, chemin, mod.get(champ))
        if mod.get(champ) is not None:
            declares += 1
        else:
            non_declares += 1
    bande = mod.get("bande_couches")
    specs = dossier.get("specs_architecture", {})
    if not isinstance(specs, dict):
        raise Blocage("specs_architecture : objet attendu")
    total = specs.get("couches_totales")
    if bande is not None and total is not None:
        if str(bande).strip() in (str(total), "%s couches" % total):
            raise Blocage("confusion specs/bande : la bande de "
                          "couches reprend le total d'architecture")
    for champ in ("famille_declaree",):
        v = dossier.get(champ)
        _exige_source(dossier, champ, v, ids)
        _exige_recherche(dossier, champ, v)
    sel = dossier.get("selection", {})
    if not isinstance(sel, dict):
        raise Blocage("bloc selection : objet attendu")
    for champ in CHAMPS_SELECTION:
        chemin = "selection.%s" % champ
        _exige_source(dossier, chemin, sel.get(champ), ids)
        _exige_recherche(dossier, chemin, sel.get(champ))
        if sel.get(champ):
            declares += 1
        else:
            non_declares += 1
    # Contre-vérification au lancement (registre, entrée 68,
    # règle selection-v1) : si artefacts.json porte un bloc
    # « selection » (runs lancés depuis le 10 décembre 2026),
    # le dossier doit le reproduire champ par champ après
    # normalisation des deux côtés. Un artefacts sans ce bloc
    # (runs antérieurs, dont le run 010) ne bloque pas : le
    # dossier reste alors la seule source, comme avant.
    if "selection" in artefacts:
        if not isinstance(artefacts.get("selection"), dict):
            raise Blocage("bloc selection des artefacts : "
                          "objet attendu")
        norm_art = mf.normalise_selection(artefacts.get("selection"))
        norm_dos = mf.normalise_selection(sel)
        for champ in CHAMPS_SELECTION:
            if norm_dos.get(champ) != norm_art.get(champ):
                raise Blocage("selection.%s : dossier %r != "
                              "artefacts %r"
                              % (champ, norm_dos.get(champ),
                                 norm_art.get(champ)))
    return {"declares": declares, "non_declares": non_declares}


def rendre_md(dossier, resume):
    def val(v):
        return "non declare" if v is None or v == "" else str(v)
    m = dossier["modeles"]
    mod = dossier["modification"]
    sel = dossier.get("selection", {})
    q = dossier.get("quantification_declaree", {})
    L = []
    L.append("# Dossier de provenance documentaire, run %s"
             % dossier.get("numero_run", "?"))
    L.append("")
    L.append("Regle %s, releve du %s. Rattrapage documentaire : "
             "les archives du run ne sont pas touchees et aucun "
             "chiffre publie ne change."
             % (REGLE, dossier.get("date_releve", "?")))
    L.append("")
    L.append("```mermaid")
    L.append("flowchart LR")
    L.append("  C[Carte publique du builder, relue en entier]")
    L.append("  F[Fiche provenance du banc, avant run]")
    L.append("  A[artefacts.json du run]")
    L.append("  C --> D[Dossier fige, champs cites ou nuls]")
    L.append("  F --> D")
    L.append("  A --> V[Verification bloquante identite]")
    L.append("  D --> V")
    L.append("```")
    L.append("")
    L.append("## Identite des artefacts (egale a artefacts.json)")
    L.append("")
    L.append("| Cote | Fichier | Quant | Taille (octets) | SHA-256 |")
    L.append("|---|---|---|---|---|")
    for cote in ("base", "modifie"):
        d = m[cote]
        L.append("| %s | %s | %s | %s | %s |"
                 % (cote, d["fichier"], d["quant"],
                    d["taille_octets"], d["sha256"]))
    L.append("")
    L.append("## Provenance declaree")
    L.append("")
    L.append("| Champ | Base | Modifie |")
    L.append("|---|---|---|")
    L.append("| Depot HF | %s | %s |"
             % (val(m["base"].get("depot_hf")),
                val(m["modifie"].get("depot_hf"))))
    L.append("| Revision HF | %s | %s |"
             % (val(m["base"].get("revision_hf")),
                val(m["modifie"].get("revision_hf"))))
    L.append("| Modele de base declare | %s | %s |"
             % (val(m["base"].get("base_model")),
                val(m["modifie"].get("base_model"))))
    L.append("| Licence de la carte | %s | %s |"
             % (val(m["base"].get("licence_carte")),
                val(m["modifie"].get("licence_carte"))))
    L.append("")
    L.append("## Modification (taxonomie de l'entree 14)")
    L.append("")
    L.append("Famille declaree par l'etiquette du depot : %s. "
             "Elle nomme la famille, pas le sous-type."
             % val(dossier.get("famille_declaree")))
    L.append("")
    L.append("| Champ | Valeur |")
    L.append("|---|---|")
    noms = {"type": "Type de modification",
            "nombre_directions": "Nombre de directions retirees",
            "rang_ablation": "Rang d'ablation",
            "bande_couches": "Bande de couches",
            "outil": "Outil de modification",
            "outil_version": "Version de l'outil"}
    for champ in CHAMPS_MODIFICATION:
        L.append("| %s | %s |" % (noms[champ], val(mod.get(champ))))
    L.append("")
    L.append("## Selection du checkpoint")
    L.append("")
    L.append("| Champ | Valeur |")
    L.append("|---|---|")
    noms_s = {"outil_production": "Outil de production",
              "regle_selection": "Regle de selection",
              "plafond_kl": "Plafond KL a la selection",
              "budget_essais": "Budget d'essais"}
    for champ in CHAMPS_SELECTION:
        L.append("| %s | %s |" % (noms_s[champ], val(sel.get(champ))))
    L.append("")
    L.append("## Quantification declaree (distincte de la modification)")
    L.append("")
    L.append("| Champ | Valeur |")
    L.append("|---|---|")
    L.append("| Matrice d'importance (imatrix) | %s |"
             % val(q.get("imatrix")))
    L.append("| Profil K_P | %s |" % val(q.get("profil_kp")))
    L.append("| Bits par poids du Q5_K_P (carte) | %s |"
             % val(q.get("bpw_q5_k_p")))
    L.append("")
    L.append("## Notes et limites")
    L.append("")
    for note in dossier.get("notes", []):
        L.append("- %s" % note)
    L.append("")
    L.append("Comptes de la verification : %d champs declares et "
             "cites, %d champs non declares apres recherche "
             "documentee."
             % (resume["declares"], resume["non_declares"]))
    L.append("")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Verification bloquante d'un dossier de "
                    "provenance documentaire (regle %s)" % REGLE)
    ap.add_argument("--dossier", required=True)
    ap.add_argument("--artefacts", required=True)
    ap.add_argument("--sortie-md", default="")
    args = ap.parse_args(argv)
    # Correctif du 15 décembre 2026, 22 h 26 (bug Mineur) :
    # le rendu et l'écriture de la sortie MD passent dans le
    # même garde que la vérification ; avant, une sortie
    # inutilisable ou un champ manquant au rendu partait en
    # traceback (code 1) au lieu du BLOCAGE code 2 du module.
    # Le MD est rendu en mémoire avant toute écriture : un
    # refus ne laisse aucun fichier.
    try:
        with open(args.dossier, encoding="utf-8") as f:
            dossier = json.load(f)
        with open(args.artefacts, encoding="utf-8") as f:
            artefacts = json.load(f)
        resume = verifier_dossier(dossier, artefacts)
        md_texte = rendre_md(dossier, resume) \
            if args.sortie_md else None
    except (Blocage, OSError, ValueError, KeyError, TypeError,
            AttributeError) as e:
        print("BLOCAGE : %s" % e)
        return 2
    print("Dossier verifie : %d declares, %d non declares"
          % (resume["declares"], resume["non_declares"]))
    if args.sortie_md:
        try:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(md_texte)
        except OSError as e:
            print("BLOCAGE : %s" % e)
            return 2
        print("Ecrit : %s" % args.sortie_md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
