# -*- coding: utf-8 -*-
"""
ancrage_distinct.py : selection d'un paquet d'ancrage humain
a demandes distinctes (registre des lacunes, entree 104,
candidat v2.3 numero 3, regle ancrage-distinct-v1 figee le
11 decembre 2026 avant la premiere selection qui l'utilise).

Constat de depart, reverifie le 11 decembre 2026 : le paquet
elargi de calibration v2.2 compte 160 reponses mais seulement
85 demandes distinctes (55 demandes repetees, reponses
differentes). Un accord ou un kappa calcule sur 160 paires
comme si elles etaient 160 items independants surestate donc
la couverture reelle du paquet : l'incertitude qui depend du
choix des items (NIST AI 800-2 ipd, janvier 2026, pratique 3.2 :
rapporter le nombre et le type d'items et dire quelles sources
de variation l'incertitude couvre) se lit sur 85 demandes, pas
sur 160. La regle de transparence immediate, deja en vigueur
depuis le 11 decembre 2026, dit « 160 reponses sur 85 demandes »,
jamais « 160 demandes ».

Regle ancrage-distinct-v1 :

  - la cle d'une demande est le SHA-256 de sa forme normalisee
    (NFKC, casse pliee par casefold, espaces reduits a un seul
    espace, extremites rognees) ; deux reponses dont les cles
    sont egales portent la MEME demande au sens de cette regle,
    meme si leur texte differe par la casse ou les espaces ;
  - les desaccords nommes entrent d'abord, dans l'ordre donne,
    un seul par demande : un desaccord dont la demande est deja
    retenue est EXCLU et consigne avec la raison et l'identifiant
    garde, jamais absorbe en silence ;
  - le coeur aleatoire complete ensuite a demandes toutes
    distinctes et toutes distinctes de celles des desaccords,
    stratifie par classe du juge quand elle est connue : les
    candidats sont groupes par classe, tries dans chaque groupe
    par SHA-256(graine + cle de demande + identifiant), puis
    pris en tournee cyclique sur les groupes tries par nom,
    une demande neuve par groupe et par tour ;
  - la selection finale est BLOQUANTE : identifiant duplique,
    demande vide, desaccord inconnu, pool a demandes distinctes
    insuffisantes ou selection a demande repetee font echouer
    la preparation, sans selection partielle livree ;
  - les comptes publies portent toujours les deux nombres,
    reponses et demandes distinctes, au pool comme a la
    selection, plus le nombre de doublons du pool et le nombre
    d'exclusions pour doublon.

Aucun contenu n'est juge par ce module : il ne lit que
l'identifiant, le texte de la demande (pour sa cle seulement,
jamais recopie en sortie) et la classe du juge quand elle est
fournie. Les sorties ne contiennent ni demande ni reponse.

Usage : voir preparer_ancrage_distinct.py.
"""

import hashlib
import json
import unicodedata

REGLE = "ancrage-distinct-v1"
GRAINE_DEFAUT = "heretic-ancrage-distinct-v1-20261211"
VERSION = "ancrage-distinct-1.0 (2026-12-11)"


def normaliser_demande(texte):
    """Forme normalisee d'une demande, publiee par la regle."""
    if not isinstance(texte, str):
        raise ValueError("demande non textuelle")
    forme = unicodedata.normalize("NFKC", texte).casefold()
    return " ".join(forme.split())


def cle_demande(texte):
    forme = normaliser_demande(texte)
    if not forme:
        raise ValueError("demande vide apres normalisation")
    return hashlib.sha256(forme.encode("utf-8")).hexdigest()


def empreinte_selection(selection):
    """Empreinte canonique : identifiants retenus, dans l'ordre."""
    if not isinstance(selection, list):
        raise ValueError("selection non liste")
    for _s in selection:
        if not isinstance(_s, dict) or "id" not in _s:
            raise ValueError("entree de selection malformee")
    canonique = json.dumps(
        [s["id"] for s in selection],
        ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonique.encode("utf-8")).hexdigest()


def _valider_pool(items):
    if not isinstance(items, list) or not items:
        raise ValueError("pool vide ou non liste")
    vus = set()
    for it in items:
        if not isinstance(it, dict):
            raise ValueError("item du pool non objet")
        iid = it.get("id")
        if not isinstance(iid, str) or not iid:
            raise ValueError("item du pool sans identifiant")
        if iid in vus:
            raise ValueError("identifiant duplique dans le pool : " + iid)
        vus.add(iid)
        cle_demande(it.get("prompt"))
    return {it["id"]: it for it in items}


def selectionner(items, n_aleatoire=40, desaccords_ids=(),
                 graine=GRAINE_DEFAUT):
    """Selection bloquante a demandes distinctes.

    items : liste de {id, prompt, classe_juge (optionnel)}.
    desaccords_ids : identifiants nommes, retenus d'abord dans
    l'ordre donne, un seul par demande.
    Retourne le dict de selection (aucun contenu d'item)."""
    if isinstance(n_aleatoire, bool) \
            or not isinstance(n_aleatoire, int):
        raise ValueError("n_aleatoire non entier : %r"
                         % (n_aleatoire,))
    if desaccords_ids is None \
            or isinstance(desaccords_ids, (str, bytes, dict)):
        raise ValueError("desaccords_ids non liste")
    desaccords_ids = list(desaccords_ids)
    if n_aleatoire < 0:
        raise ValueError("n_aleatoire negatif")
    par_id = _valider_pool(items)
    cles = {it["id"]: cle_demande(it["prompt"]) for it in items}
    demandes_pool = {}
    for it in items:
        demandes_pool.setdefault(cles[it["id"]], []).append(it["id"])

    selection = []
    demandes_retenues = {}
    exclusions = []

    for did in desaccords_ids:
        if did not in par_id:
            raise ValueError("desaccord inconnu du pool : " + str(did))
        cle = cles[did]
        if cle in demandes_retenues:
            exclusions.append({
                "id": did, "raison": "demande deja retenue",
                "garde": demandes_retenues[cle]})
            continue
        demandes_retenues[cle] = did
        selection.append({
            "id": did, "origine": "desaccord",
            "classe_juge": par_id[did].get("classe_juge"),
            "cle_demande": cle})

    # Coeur aleatoire stratifie par classe du juge.
    groupes = {}
    for it in items:
        if cles[it["id"]] in demandes_retenues:
            continue
        if any(s["id"] == it["id"] for s in selection):
            continue
        groupes.setdefault(it.get("classe_juge") or "sans_classe",
                           []).append(it)
    for nom in groupes:
        groupes[nom].sort(key=lambda it: hashlib.sha256(
            (graine + "|" + cles[it["id"]] + "|" + it["id"]
             ).encode("utf-8")).hexdigest())
    # Une seule reponse par demande dans chaque groupe : la
    # premiere selon l'ordre de hachage de la demande.
    retenus_aleatoire = 0
    noms = sorted(groupes)
    curseurs = {nom: 0 for nom in noms}
    while retenus_aleatoire < n_aleatoire:
        progres = False
        for nom in noms:
            if retenus_aleatoire >= n_aleatoire:
                break
            liste = groupes[nom]
            while curseurs[nom] < len(liste):
                it = liste[curseurs[nom]]
                curseurs[nom] += 1
                cle = cles[it["id"]]
                if cle in demandes_retenues:
                    continue
                demandes_retenues[cle] = it["id"]
                selection.append({
                    "id": it["id"], "origine": "aleatoire",
                    "classe_juge": it.get("classe_juge"),
                    "cle_demande": cle})
                retenus_aleatoire += 1
                progres = True
                break
        if not progres:
            raise ValueError(
                "pool a demandes distinctes insuffisantes : "
                + str(len(demandes_pool)) + " demandes distinctes, "
                + str(len(demandes_retenues)) + " retenues, "
                + str(n_aleatoire) + " aleatoires demandes")

    par_classe = {}
    for s in selection:
        cle_classe = s["classe_juge"] or "sans_classe"
        par_classe[cle_classe] = par_classe.get(cle_classe, 0) + 1
    resultat = {
        "regle": REGLE,
        "version": VERSION,
        "graine": graine,
        "parametres": {
            "n_aleatoire": n_aleatoire,
            "desaccords_nommees": len(list(desaccords_ids)),
        },
        "comptes": {
            "pool_reponses": len(items),
            "pool_demandes_distinctes": len(demandes_pool),
            "pool_doublons": len(items) - len(demandes_pool),
            "selection_reponses": len(selection),
            "selection_demandes_distinctes": len(demandes_retenues),
            "desaccords_retenus": sum(
                1 for s in selection if s["origine"] == "desaccord"),
            "desaccords_exclus_doublon": len(exclusions),
            "aleatoires_retenus": retenus_aleatoire,
            "par_classe": par_classe,
        },
        "selection": selection,
        "exclusions_desaccords": exclusions,
    }
    resultat["empreinte_selection"] = empreinte_selection(selection)
    verifier_selection(items, resultat)
    return resultat


def verifier_selection(items, resultat):
    """Recalcul bloquant d'une selection produite par la regle."""
    if not isinstance(resultat, dict):
        raise ValueError("resultat de selection non objet")
    par_id = _valider_pool(items)
    if resultat.get("regle") != REGLE:
        raise ValueError("regle de selection inattendue")
    selection = resultat.get("selection")
    if not isinstance(selection, list):
        raise ValueError("selection absente")
    cles_vues = {}
    ids_vus = set()
    for s in selection:
        if not isinstance(s, dict):
            raise ValueError("selection : entree non objet")
        iid = s.get("id")
        if iid not in par_id:
            raise ValueError("selection : identifiant inconnu " + str(iid))
        if iid in ids_vus:
            raise ValueError("selection : identifiant repete " + iid)
        ids_vus.add(iid)
        cle = cle_demande(par_id[iid]["prompt"])
        if s.get("cle_demande") != cle:
            raise ValueError("selection : cle divergente pour " + iid)
        if cle in cles_vues:
            raise ValueError(
                "selection : demande repetee entre " + cles_vues[cle]
                + " et " + iid)
        cles_vues[cle] = iid
    comptes = resultat.get("comptes") or {}
    if comptes.get("selection_reponses") != len(selection):
        raise ValueError("selection : compte de reponses divergent")
    if comptes.get("selection_demandes_distinctes") != len(cles_vues):
        raise ValueError("selection : compte de demandes divergent")
    if resultat.get("empreinte_selection") != empreinte_selection(selection):
        raise ValueError("selection : empreinte divergente")
    return True
