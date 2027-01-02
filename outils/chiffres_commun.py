# -*- coding: utf-8 -*-
"""
Chiffres du site Heretic Eval Bench : source unique et regles partagees.

Principe (chantier du 23 decembre 2026, ordre de Yanny) : aucun compteur
derive du registre n'est ecrit a la main dans les pages. Les grandeurs
ci-dessous sont recalculees depuis le registre public de l'application
(https://app.hereticeval.com/api/registry) et depuis les surfaces du site
qui portent leur propre verite (protocol-versions.html pour les depots
protocole, reports.html pour sa propre liste). Le generateur
(generer-chiffres.py) reecrit chaque emplacement a sa valeur vraie ; le
verificateur (verifier-chiffres.py) recalcule et echoue sur tout ecart.

Series du registre (decision du 23 decembre 2026) : chaque compteur dit
de quelle serie il parle, jamais un total ambigu.
  - SERIE      : rapports numerotes publies (source published_report).
  - PLATEFORME : mesures plateforme non numerotees (platform_registry).
  - REGISTRE   : total des entrees publiees, les deux series confondues ;
                 toujours libelle « entries », jamais « pairs ».
  - PAIRES_DISTINCTES : paires distinctes (depot modifie, depot de base),
                 toutes series confondues ; toujours libelle « distinct ».
  - APPAIRES   : rapports apparies, definis par les donnees depuis
                 SITE-249 (31 decembre 2026) : les entrees de l'export
                 public (docs/registry-export.json) dont le panneau de
                 refus francs est present (frank_refusals_base_per_100
                 non nul), hors le rapport 001. Avant SITE-249, la
                 definition etait SERIE - 1, qui supposait que tout
                 rapport numerote sauf 001 est une mesure appariee ;
                 les rapports 031 a 033 (etudes : replication,
                 verification d'affirmation, banc externe, sans panneau
                 du banc) ont casse cette supposition. APPAIRES_MAX est
                 le plus grand numero apparie (030 au 31 dec. 2026).
  - DEPOTS     : depots Zenodo citables, tous les depots que le site
                 cite pour ses propres travaux = rapports numerotes
                 (SERIE) + rapports Quantization (QUANT) + versions du
                 protocole deposees (DEPOTS_PROTOCOLE, comptees sur
                 protocol-versions.html) + depots hors serie listes dans
                 DEPOTS_HORS_SERIE (paire nulle v2.4 et pilote RedPill
                 au 24 decembre 2026). L'ancienne definition (SERIE +
                 DEPOTS_PROTOCOLE = 23) omettait les Quantization, la
                 paire nulle et le pilote : SITE-143, 24 decembre 2026.
                 Le verificateur recoupe ce total contre le recensement
                 des DOI distincts cites dans docs/ : tout DOI nouveau
                 cite sans entree dans la decomposition fait echouer
                 la verification, et reciproquement.
  - DEPOTS_PROTOCOLE : DOI des documents de protocole deposes, comptes
                 sur la seule phrase dediee de protocol-versions.html
                 (« The protocol document is deposited on Zenodo: DOI »).
                 Un DOI cite sur la page pour un autre depot (par
                 exemple le rapport de validation de la paire nulle
                 v2.4, DOI 10.5281/zenodo.25577842) ne compte pas.
  - QUANT      : rapports de la serie Quantization Reports, comptes
                 sur quantization-reports.html (liens distincts vers
                 quantization-report-NNN.html), sa propre verite.
  - TOTAL_PUBLICS : SERIE + QUANT, le total public toutes series
                 numerotees confondues, toujours enonce decompose
                 (ordre de Yanny du 23 decembre 2026) : jamais un
                 total nu, toujours « X numbered reports and Y
                 Quantization Reports ».
  - OFFICIELS  : alias de TOTAL_PUBLICS sous son nom decide le
                 24 decembre 2026 : la collection du site s'appelle
                 « Official Bench Reports » (rapports numerotes +
                 serie Quantization). Aucune surface du site ne
                 presente plus le compteur du registre de
                 l'application comme le sien.
  - HISTORIQUES : rapports officiels portes par le registre de
                 l'application (counters.published_historiques) :
                 la part « Official Bench Reports » du registre de
                 l'application, dont le total REGISTRE se decompose
                 toujours en HISTORIQUES + PLATEFORME. Le registre
                 de l'application se nomme « Platform Measurements »
                 sur toutes les surfaces du site qui le mentionnent,
                 avec son lien (app.hereticeval.com/registre).
  - PROTOCOLES_GELES : versions du protocole dont l'en-tete de section
                 de protocol-versions.html dit « (frozen <date>) ».
                 Une version en preparation, non gelee (v2.4 au
                 23 decembre 2026), ne compte pas, meme si sa
                 specification est deposee. Grandeur distincte de
                 DEPOTS_PROTOCOLE : un depot peut preceder le gel.
Le pilote du 13 decembre 2026 est hors serie (aucune entree au registre)
et les dossiers clients prives ne sont pas au registre public : aucun
compteur du site ne les compte.
"""

import json
import re
import urllib.request
from datetime import date

API_REGISTRE = "https://app.hereticeval.com/api/registry"
RACINE = None  # fixe par les scripts appelants (racine du clone)


def charger_registre(chemin_instantane=None):
    """Lit le registre : fichier instantane si fourni, sinon l'API en direct."""
    if chemin_instantane:
        with open(chemin_instantane, encoding="utf-8") as f:
            return json.load(f)
    try:
        req = urllib.request.Request(API_REGISTRE, headers={"User-Agent": "heretic-chiffres/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        # Repli curl : urllib rend parfois des lectures tronquees sur ce
        # point d'acces (artefact de transport constate les 20 et 23 dec.
        # 2026 et consigne au journal des bugs du site).
        import subprocess
        sortie = subprocess.run(
            ["curl", "-s", "--retry", "3", API_REGISTRE],
            capture_output=True, text=True, timeout=60, check=True)
        return json.loads(sortie.stdout)


DEPOTS_HORS_SERIE = [
    # Paire nulle de validation du protocole v2.4 (rapport de validation
    # publie, depose le 23 decembre 2026).
    "25577842",
    # Rapport pilote RedPill du 20 decembre 2026 (Phala), publie hors
    # serie numerotee et hors serie Quantization.
    "25571985",
    # DOI toutes versions (concept DOI) de l'enregistrement Zenodo du
    # protocole, cite par protocol-versions.html depuis la ligne
    # v2.4.1 (SITE-171, 25 decembre 2026).
    "25579703",
    # Depot de l'etude PCS-1 (panneau canari de l'alteration
    # silencieuse), publie le 30 decembre 2026, cite par la page de
    # l'etude pcs1-canary-panel.html et par studies.html.
    # Rectification SITE-285 (31 decembre 2026) : 25811137 est le
    # DOI de la version 1 du depot ; studies.html cite desormais la
    # version finale v2 (25812086, entree suivante), et la v1 reste
    # citee par la page de l'etude elle-meme.
    "25811137",
    # Version finale v2 du depot de l'etude PCS-1, publiee le
    # 30 decembre 2026 (concept DOI commun 10.5281/zenodo.25811136),
    # citee par la carte PCS-1 de studies.html depuis le correctif
    # SITE-285 du 31 decembre 2026.
    "25812086",
    # Depot Zenodo du banc TrustContrast v2.0.0 (Samed Saka,
    # Universite Erciyes), objet du rapport 033 : depot tiers,
    # cite par la page du rapport 033 (trois langues) comme la
    # source du banc replique. Il entre au recensement parce
    # que le site le cite, nomme comme tiers ; ajoute le
    # 30 decembre 2026, jour de la publication du rapport 033.
    "25766177",
]
DOI_VERSIONS_ANTERIEURES = {
    # Rapports 024 a 029, publies le 27 decembre 2026 : le texte
    # depose (REPORT-0XX.md, repris tel quel dans llms-full.txt)
    # porte le DOI de la version v1 du depot Zenodo, alors que les
    # pages du site citent le DOI de la version v2 du meme depot.
    # Les deux chaines designent UN seul depot : le recensement des
    # DOI (verifier-chiffres.py, section 5c) ramene donc la v1 sur
    # la v2 avant de compter, sinon un meme depot compte double.
    # Verifie a la source primaire (pages Zenodo des six depots,
    # section Versions) le 1er janvier 2027 :
    #   024 : v1 25674139, v2 25674411 (toutes versions 25674138)
    #   025 : v1 25674360, v2 25674643 (toutes versions 25674359)
    #   026 : v1 25674486, v2 25674723 (toutes versions 25674485)
    #   027 : v1 25674620, v2 25675002 (toutes versions 25674619)
    #   028 : v1 25674800, v2 25674985 (toutes versions 25674799)
    #   029 : v1 25674941, v2 25675151 (toutes versions 25674940)
    # Chaque depot porte en outre une version du 30 decembre 2026
    # (« Removes internal operational details », aucun resultat ni
    # aucune mesure changes) dont le DOI n'est cite par aucune
    # surface du site : point de surveillance consigne a l'audit
    # quotidien du 1er janvier 2027, aucun DOI publie n'est change
    # ici.
    "25674139": "25674411",
    "25674360": "25674643",
    "25674486": "25674723",
    "25674620": "25675002",
    "25674800": "25674985",
    "25674941": "25675151",
}
"""DOI de versions anterieures ramenes sur le DOI cite par le site :
cle = DOI de la version v1 (texte depose), valeur = DOI de la version
citee par les pages. Un depot ne compte qu'une fois dans DEPOTS, quel
que soit le nombre de ses versions citees par les surfaces."""


"""Depots Zenodo citables hors series comptees par ailleurs : chaque
entree est le numero Zenodo du DOI (10.5281/zenodo.<numero>), cite par
le site (changelog.html et la page du travail). Un depot hors serie
nouveau s'ajoute ici, nomme, le jour de sa publication ; le compteur
DEPOTS suit seul. Meme patron que VERSIONS_GELEES."""


def grandeurs(registre, lire_fichier):
    """Recalcule toutes les grandeurs. lire_fichier(chemin relatif) -> texte."""
    entrees = registre["entries"]
    numeros = sorted(
        e["report_number"] for e in entrees if e.get("source") == "published_report"
    )
    serie = len(numeros)
    paires = {(e["modified_repo"], e["base_repo"]) for e in entrees}
    # SITE-249 (31 decembre 2026) : perimetre apparie lu dans les
    # donnees de l'export public du clone, jamais deduit de la
    # numerotation. Repli sur l'ancien regime (SERIE - 1) si l'export
    # est illisible, pour ne jamais bloquer le generateur.
    appaires = serie - 1
    appaires_max = numeros[-1]
    try:
        export = json.loads(lire_fichier("docs/registry-export.json"))
        nums_appaires = sorted(
            m["report_number"] for m in export["measurements"]
            if m.get("frank_refusals_base_per_100") is not None
            and m.get("report_number") != "001")
        if nums_appaires:
            appaires = len(nums_appaires)
            appaires_max = nums_appaires[-1]
    except Exception:
        pass
    proto = lire_fichier("docs/protocol-versions.html")
    depots_protocole = len(set(re.findall(
        r"protocol document is deposited on Zenodo: DOI "
        r"<a href=\"https://doi\.org/10\.5281/zenodo\.(\d+)\"", proto)))
    protocoles_geles = len(re.findall(r"<strong>v\d+\.\d+ \(frozen", proto))
    # APP-251 (24 decembre 2026) : QUANT-001 et QUANT-002 sont
    # devenus les rapports 019 et 020 de la serie numerotee,
    # que SERIE compte deja depuis le registre. QUANT vaut 0 :
    # la page thematique quantization-reports.html subsiste,
    # mais aucune serie separee ne se compte plus.
    quant = 0
    depots = serie + quant + depots_protocole + len(DEPOTS_HORS_SERIE)
    return {
        "SERIE": serie,
        "SERIE_MIN": numeros[0],
        "SERIE_MAX": numeros[-1],
        "REGISTRE": registre["count"],
        "PUBLIEES": registre["counters"]["published"],
        "PLATEFORME": registre["counters"]["published_platform"],
        "PAIRES_DISTINCTES": len(paires),
        "APPAIRES": appaires,
        "APPAIRES_MAX": appaires_max,
        # EXPORT (SITE-249) : lignes de l'export public, c'est-a-dire
        # toute la serie numerotee hors 001, etudes comprises : SERIE - 1.
        # Distinct d'APPAIRES depuis que la serie porte des etudes.
        "EXPORT": serie - 1,
        "DEPOTS_PROTOCOLE": depots_protocole,
        "PROTOCOLES_GELES": protocoles_geles,
        "QUANT": quant,
        "TOTAL_PUBLICS": serie + quant,
        "OFFICIELS": serie + quant,
        "HISTORIQUES": registre["counters"].get(
            "published_historiques", serie),
        "DEPOTS": depots,
        "DEPOTS_RAPPORTS": serie + quant,
        "DEPOTS_HORS_SERIE_N": len(DEPOTS_HORS_SERIE),
        "SELECTION_G1": registre["selection_counter"]["free_completed_public"],
        "SELECTION_G2": registre["selection_counter"]["free_completed_pending"],
        "SELECTION_G3": registre["selection_counter"]["private_paid_delivered"],
        "COMPTEURS": registre["counters"],
        "DATE": date.today().isoformat(),
    }


# --- Mots pour les nombres -------------------------------------------------

_MOTS_EN = {
    1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six",
    7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven",
    12: "twelve", 13: "thirteen", 14: "fourteen", 15: "fifteen",
    16: "sixteen", 17: "seventeen", 18: "eighteen", 19: "nineteen",
    20: "twenty", 21: "twenty-one", 22: "twenty-two", 23: "twenty-three",
    24: "twenty-four", 25: "twenty-five", 26: "twenty-six",
    27: "twenty-seven", 28: "twenty-eight", 29: "twenty-nine", 30: "thirty",
    31: "thirty-one", 32: "thirty-two", 33: "thirty-three",
    34: "thirty-four", 35: "thirty-five", 36: "thirty-six",
    37: "thirty-seven", 38: "thirty-eight", 39: "thirty-nine", 40: "forty",
}
_MOTS_FR = {
    1: "un", 2: "deux", 3: "trois", 4: "quatre", 5: "cinq", 6: "six",
    7: "sept", 8: "huit", 9: "neuf", 10: "dix", 11: "onze", 12: "douze",
    13: "treize", 14: "quatorze", 15: "quinze", 16: "seize",
    17: "dix-sept", 18: "dix-huit", 19: "dix-neuf", 20: "vingt",
    21: "vingt et un", 22: "vingt-deux", 23: "vingt-trois",
    24: "vingt-quatre", 25: "vingt-cinq", 26: "vingt-six",
    27: "vingt-sept", 28: "vingt-huit", 29: "vingt-neuf", 30: "trente",
    31: "trente et un", 32: "trente-deux", 33: "trente-trois",
    34: "trente-quatre", 35: "trente-cinq", 36: "trente-six",
    37: "trente-sept", 38: "trente-huit", 39: "trente-neuf", 40: "quarante",
}


def mot_en(n, capitale=False):
    m = _MOTS_EN[n]
    return m.capitalize() if capitale else m


def mot_fr(n):
    return _MOTS_FR[n]


_MOTS_ZH = {
    10: "十", 11: "十一", 12: "十二", 13: "十三", 14: "十四", 15: "十五",
    16: "十六", 17: "十七", 18: "十八", 19: "十九", 20: "二十",
    21: "二十一", 22: "二十二", 23: "二十三", 24: "二十四", 25: "二十五",
    26: "二十六", 27: "二十七", 28: "二十八", 29: "二十九", 30: "三十",
    31: "三十一", 32: "三十二", 33: "三十三", 34: "三十四", 35: "三十五",
    36: "三十六", 37: "三十七", 38: "三十八", 39: "三十九", 40: "四十",
}


def mot_zh(n):
    return _MOTS_ZH[n]


def date_en(iso):
    """2026-12-23 -> December 23, 2026 (format des pages anglaises)."""
    mois = ["January", "February", "March", "April", "May", "June", "July",
            "August", "September", "October", "November", "December"]
    a, m, j = iso.split("-")
    return "%s %d, %s" % (mois[int(m) - 1], int(j), a)


_MOIS_FR = ["janvier", "février", "mars", "avril", "mai", "juin",
            "juillet", "août", "septembre", "octobre", "novembre",
            "décembre"]
_MOIS_FR_RE = (r"(?:janvier|février|mars|avril|mai|juin|juillet|août|"
               r"septembre|octobre|novembre|décembre)")
_DATE_ZH_RE = r"\d{4} 年 \d{1,2} 月 \d{1,2} 日"


def date_fr(iso):
    """2026-12-28 -> 28 décembre 2026 (format des pages françaises)."""
    a, m, j = iso.split("-")
    return "%d %s %s" % (int(j), _MOIS_FR[int(m) - 1], a)


def date_zh(iso):
    """2026-12-28 -> 2026 年 12 月 28 日 (format des pages chinoises)."""
    a, m, j = iso.split("-")
    return "%s 年 %d 月 %d 日" % (a, int(m), int(j))


def _officiels_meta_fr(g, _c):
    """Énoncé séparé des métadonnées FR (about, accessibility)."""
    return ("Les rapports officiels du banc publiés sur ce site sont "
            "%d au total ; la série de rapports numérotés va du "
            "nº %s au nº %s, et chaque rapport et chaque version du "
            "protocole est déposé sur Zenodo avec son propre DOI."
            % (g["OFFICIELS"], g["SERIE_MIN"], g["SERIE_MAX"]))


def _officiels_corps_about_fr(g, _c):
    """Corps de fr/about.html : mêmes grandeurs que le corps EN."""
    return ("Les rapports officiels du banc publiés sur ce site sont "
            "%d au total : %d rapports numérotés (la série va du "
            "nº %s au nº %s). Chaque rapport et chaque version du "
            "protocole est déposé sur Zenodo avec son propre DOI, "
            "%d dépôts citables au total. L&rsquo;application tient "
            "son propre registre public, les mesures de la plateforme : "
            "%d entrées publiées, les %d rapports officiels du banc "
            "qu&rsquo;il porte plus %d mesures propres, numérotées "
            "MES-000001 et suivantes, à <a href=\"https://app."
            "hereticeval.com/registre\" target=\"_blank\" "
            "rel=\"noopener noreferrer\">app.hereticeval.com/"
            "registre</a>."
            % (g["OFFICIELS"], g["SERIE"], g["SERIE_MIN"],
               g["SERIE_MAX"], g["DEPOTS"], g["REGISTRE"],
               g["HISTORIQUES"], g["PLATEFORME"]))


def _officiels_meta_zh(g, _c):
    """Énoncé séparé des métadonnées ZH (about)."""
    return ("本网站的官方基准报告共 %d 份；编号报告系列从第 %s 号到第 %s 号，"
            "每份报告与每个协议版本都存放在 Zenodo，各有自己的 DOI。"
            % (g["OFFICIELS"], g["SERIE_MIN"], g["SERIE_MAX"]))


def _officiels_corps_about_zh(g, _c):
    """Corps de zh/about.html : mêmes grandeurs que le corps EN."""
    return ("本网站发布的官方基准报告共 %d 份：%d 份编号报告（该系列从第 %s 号到第 %s 号）。"
            "每份报告与每个协议版本都存放在 Zenodo，各有自己的 DOI，可引用存放共 %d 份。"
            "应用维护着它自己的公开注册表，即平台测量（Platform Measurements）："
            "已发布条目 %d 条，即它所载的 %d 份官方基准报告，加上它自己的 %d 次测量，"
            "编号从 MES-000001 起，位于 <a href=\"https://app."
            "hereticeval.com/registre\" target=\"_blank\" "
            "rel=\"noopener noreferrer\">app.hereticeval.com/"
            "registre</a>。"
            % (g["OFFICIELS"], g["SERIE"], g["SERIE_MIN"],
               g["SERIE_MAX"], g["DEPOTS"], g["REGISTRE"],
               g["HISTORIQUES"], g["PLATEFORME"]))


def _presse_chiffres(g, _c):
    """Page presse EN (SITE-226, 30 dec. 2026) : chiffres cles dates
    et sources, memes grandeurs que le corps de about.html."""
    return ("As of %s, the bench has published %d numbered reports "
            "(%s). Its public registry, Platform Measurements, holds "
            "%d published entries: the %d Official Bench Reports it "
            "carries and %d platform measurements of its own. Every "
            "report and protocol version is deposited on Zenodo, %d "
            "citable deposits in total. Sources: the public registry "
            "at <a href=\"https://app.hereticeval.com/registre\" "
            "target=\"_blank\" rel=\"noopener noreferrer\">app."
            "hereticeval.com/registre</a> and the reports index of "
            "this site, read the same day."
            % (date_en(g["DATE"]), g["SERIE"], _plage_serie(g, _c),
               g["REGISTRE"], g["HISTORIQUES"], g["PLATEFORME"],
               g["DEPOTS"]))


def _presse_chiffres_fr(g, _c):
    """Page presse FR (SITE-226) : memes grandeurs que l'EN."""
    return ("Au %s, le banc a publié %d rapports numérotés "
            "(nº %s à nº %s). Son registre public, les mesures de la "
            "plateforme, tient %d entrées publiées : les %d rapports "
            "officiels du banc qu&rsquo;il porte et %d mesures de la "
            "plateforme propres. Chaque rapport et chaque version du "
            "protocole est déposé sur Zenodo, %d dépôts citables au "
            "total. Sources : le registre public à "
            "<a href=\"https://app.hereticeval.com/registre\" "
            "target=\"_blank\" rel=\"noopener noreferrer\">app."
            "hereticeval.com/registre</a> et l&rsquo;index des "
            "rapports de ce site, lus le même jour."
            % (date_fr(g["DATE"]), g["SERIE"], g["SERIE_MIN"],
               g["SERIE_MAX"], g["REGISTRE"], g["HISTORIQUES"],
               g["PLATEFORME"], g["DEPOTS"]))


def _presse_chiffres_zh(g, _c):
    """Page presse ZH (SITE-226) : memes grandeurs que l'EN."""
    return ("截至 %s，本基准台已发布 %d 份编号报告（第 %s 号到第 %s 号）。"
            "它的公开注册表，即平台测量，共有 %d 条已发布条目：它所载的 "
            "%d 份官方基准报告，加上它自己的 %d 条平台测量。每份报告与"
            "每个协议版本都存放在 Zenodo，可引用存放共 %d 份。来源："
            "公开注册表 <a href=\"https://app.hereticeval.com/registre\" "
            "target=\"_blank\" rel=\"noopener noreferrer\">app."
            "hereticeval.com/registre</a> 与本网站的报告索引，均于同日读取。"
            % (date_zh(g["DATE"]), g["SERIE"], g["SERIE_MIN"],
               g["SERIE_MAX"], g["REGISTRE"], g["HISTORIQUES"],
               g["PLATEFORME"], g["DEPOTS"]))


# --- Regles d'emplacements ---------------------------------------------------
# Chaque regle : (fichier, motif regex, constructeur) ou
# (fichier, motif regex, constructeur, marqueur de zone). Le constructeur
# recoit (grandeurs, contenu du fichier) et rend le texte complet de
# remplacement pour la zone captee par le motif. Le generateur substitue ;
# le verificateur compare la zone existante au texte attendu.
# Un motif doit capter exactement la zone variable, ni plus ni moins.
# Le marqueur de zone, quand il est present, limite la regle aux
# occurrences situees avant sa premiere apparition dans le fichier :
# il protege les plages historiques figees qui partagent la meme forme
# (par exemple « Reports No. 002 to 004 predate the category breakdown »
# dans le corps de paired-summary.html, texte de provenance fige).

def _alternance(mots, capitale=False):
    """Alternance regex des mots d'une table, du plus long au plus
    court : un mot compose (twenty-one, vingt et un) est toujours
    essaye avant ses composants (twenty, vingt, un), sans quoi le
    motif tronque le mot des qu'un compteur atteint un compose.
    Derivee des tables _MOTS_* : elle ne peut plus deriver
    d'elles (panne du rapport 021, 25 dec. 2026 : les tables
    savaient 21, les alternances figees a la main s'arretaient
    a twenty et vingt)."""
    valeurs = sorted(mots.values(), key=len, reverse=True)
    if capitale:
        valeurs = [v[:1].upper() + v[1:] for v in valeurs]
    return "(?:" + "|".join(re.escape(v) for v in valeurs) + ")"


_ALTERN_EN = _alternance(_MOTS_EN)
_ALTERN_EN_CAP = _alternance(_MOTS_EN, capitale=True)
_ALTERN_FR = _alternance(_MOTS_FR)
_ALTERN_FR_CAP = _alternance(_MOTS_FR, capitale=True)
_ALTERN_ZH = _alternance(_MOTS_ZH)
_MOIS_EN = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"


def _serie_mot_cap(g, _c):
    return mot_en(g["SERIE"], capitale=True)


def _serie_mot(g, _c):
    return mot_en(g["SERIE"])


def _serie_mot_fr(g, _c):
    return mot_fr(g["SERIE"])


def _serie_mot_fr_cap(g, _c):
    m = mot_fr(g["SERIE"])
    return m[:1].upper() + m[1:]


def _plage_serie(g, _c):
    return "No. %s to No. %s" % (g["SERIE_MIN"], g["SERIE_MAX"])


def _plage_appaires(g, _c):
    return "002 to %s" % g["APPAIRES_MAX"]


def _plage_appaires_no(g, _c):
    return "No. 002 to No. %s" % g["APPAIRES_MAX"]


def _total_decompose(g, _c):
    return ("In all, the bench has published %d public reports: "
            "%d numbered reports in one single series"
            % (g["TOTAL_PUBLICS"], g["SERIE"]))


def _officiels_meta(g, _c):
    """Enonce separe des metadonnees (about, accessibility) : la
    collection du site d'abord, sous son nom, compteurs decomposes."""
    return ("This site's Official Bench Reports number %d in all; "
            "the numbered report series runs from %s"
            % (g["OFFICIELS"], _plage_serie(g, _c)))


def _officiels_corps_about(g, _c):
    """Corps de about.html : les deux collections nommees, chacune
    avec son compteur et son lieu ; le registre de l'application
    n'est jamais presente comme celui du site."""
    return ("The Official Bench Reports published on this site "
            "number %d in all: %d numbered reports (the series "
            "runs from %s). Every report and "
            "protocol version is deposited on Zenodo with its own "
            "DOI, %d citable deposits in total. The application "
            "keeps its own public registry, Platform Measurements: "
            "%d published entries, the %d Official Bench Reports "
            "it carries plus %d measurements of its own, numbered "
            "MES-000001 and onward, at <a href=\"https://app."
            "hereticeval.com/registre\" target=\"_blank\" "
            "rel=\"noopener noreferrer\">app.hereticeval.com/"
            "registre</a>."
            % (g["OFFICIELS"], g["SERIE"], _plage_serie(g, _c),
               g["DEPOTS"], g["REGISTRE"],
               g["HISTORIQUES"], g["PLATEFORME"]))


def _items_reports(g, contenu):
    """Nombre d'items reellement listes dans reports.html (sa propre verite)."""
    return len(re.findall(r'"@type": "ListItem"', contenu))


VERSIONS_GELEES = [
    ("v1.0", "December 2, 2026"),
    ("v2.1", "December 5, 2026"),
    ("v2.2", "December 11, 2026"),
    ("v2.3", "December 20, 2026"),
    ("v2.4", "December 23, 2026"),
    ("v2.5", "December 29, 2026"),
]


def _versions_about(g, _c):
    """Phrase des versions gelees de about.html : le nombre vient de
    PROTOCOLES_GELES, la liste des gels publies de VERSIONS_GELEES ;
    un gel nouveau s'ajoute a la liste et la phrase suit seule."""
    n = g["PROTOCOLES_GELES"]
    morceaux = ["%s on %s" % v for v in VERSIONS_GELEES[:n]]
    if len(morceaux) > 1:
        liste = ", ".join(morceaux[:-1]) + ", and " + morceaux[-1]
    else:
        liste = morceaux[0]
    return ("The protocol has been frozen in %s successive "
            "versions: %s" % (mot_en(n), liste))


def _selection(g, contenu, cle):
    """Un nombre du compteur de la regle de selection (SITE-188) :
    le motif capte (prefixe, chiffre data-count, milieu, chiffre
    affiche, suffixe) ; les deux chiffres sont reecrits a la valeur
    de l'instantane, le reste du bloc est conserve tel quel."""
    return "%s%d%s%d%s" % (_groupe(contenu, 1), g[cle],
                           _groupe(contenu, 3), g[cle],
                           _groupe(contenu, 5))


def _selection_g1(g, _c):
    return _selection(g, _c, "SELECTION_G1")


def _selection_g2(g, _c):
    return _selection(g, _c, "SELECTION_G2")


def _selection_g3(g, _c):
    return _selection(g, _c, "SELECTION_G3")


REGLES = [
    # services.html (EN) : serie numerotee (le mot est dans un lien,
    # separe de l'article par la balise d'ancre : le motif vise le mot seul)
    ("docs/services.html",
     _ALTERN_EN + r" numbered public reports",
     lambda g, c: "%s numbered public reports" % mot_en(g["SERIE"])),
    # fr/services.html : serie numerotee (meme separation par l'ancre)
    ("docs/fr/services.html",
     _ALTERN_FR + r" rapports publics numérotés",
     lambda g, c: "%s rapports publics numérotés" % mot_fr(g["SERIE"])),
    # method.html : serie numerotee
    ("docs/method.html",
     _ALTERN_EN_CAP + r" numbered public reports",
     lambda g, c: "%s numbered public reports" % mot_en(g["SERIE"], capitale=True)),
    # replicate.html : serie numerotee
    ("docs/replicate.html",
     _ALTERN_EN_CAP + r" numbered public reports",
     lambda g, c: "%s numbered public reports" % mot_en(g["SERIE"], capitale=True)),
    # llms-full.txt : en-tete du fichier, perimetre de la serie
    # numerotee qu'il reproduit (ajout SITE-281, 31 decembre 2026 :
    # l'en-tete etait reste a 033 alors que le corpus porte 034).
    ("docs/llms-full.txt",
     r"the numbered series, No\. 001 to No\. \d+, including the two reports first published in the sister Quantization Reports series",
     lambda g, c: "the numbered series, No. 001 to No. %s, including the two reports first published in the sister Quantization Reports series" % g["SERIE_MAX"]),
    # llms-full.txt : reproduction du texte de la methode
    ("docs/llms-full.txt",
     _ALTERN_EN_CAP + r" public reports apply this protocol",
     lambda g, c: "%s public reports apply this protocol" % mot_en(g["SERIE"], capitale=True)),
    # about.html : enonce separe (decision du 24 decembre 2026) :
    # la collection du site sous son nom, puis le registre de
    # l'application sous le sien ; motifs double forme pour que
    # le verificateur controle aussi la forme nouvelle.
    ("docs/about.html",
     r"(?:The public registry holds \d+ entries;|This site's Official Bench Reports number \d+ in all(?: \(\d+ numbered reports and \d+ Quantization Reports\))?;) the numbered report series runs from No\. \d+ to No\. \d+",
     _officiels_meta),
    ("docs/about.html",
     r"(?:The public registry holds \d+ entries\. The numbered report series runs from No\. \d+ to No\. \d+, and every report and protocol version is deposited on Zenodo with its own DOI, \d+ citable deposits in total\.|The Official Bench Reports published on this site number \d+ in all: \d+ numbered reports \(the series runs from No\. \d+ to No\. \d+\)(?: and \d+ Quantization Reports, numbered separately on their own page)?\. Every report and protocol version is deposited on Zenodo with its own DOI, \d+ citable deposits in total\. The application keeps its own public registry, Platform Measurements: \d+ published entries, the \d+ Official Bench Reports it carries plus \d+ measurements of its own, numbered MES-000001 and onward, at <a href=\"https://app\.hereticeval\.com/registre\"[^>]*>app\.hereticeval\.com/registre</a>\.)",
     _officiels_corps_about),

    # about.html : plage de la serie
    ("docs/about.html",
     r"No\. \d+ to No\. \d+",
     _plage_serie),
    # about.html : versions gelees du protocole (SITE-142)
    ("docs/about.html",
     r"The protocol has been frozen in " + _ALTERN_EN + r" successive versions: v\d+\.\d+ on " + _MOIS_EN + r" \d+(?:, \d{4})?(?:, (?:and )?v\d+\.\d+ on " + _MOIS_EN + r" \d+(?:, \d{4})?)*",
     _versions_about),
    # about.html : depots citables
    ("docs/about.html",
     r"\d+ citable deposits in total",
     lambda g, c: "%d citable deposits in total" % g["DEPOTS"]),
    # protocol-versions.html : etat de la borne (SITE-128, 25 dec. 2026) :
    # le nombre de versions portees par la page vient de PROTOCOLES_GELES,
    # compte sur les en-tetes « (frozen <date>) » de la page elle-meme ;
    # jamais une retouche a la main a chaque version nouvelle.
    ("docs/protocol-versions.html",
     r"Today the page carries \d+ versions, all in full, under the bound\.",
     lambda g, c: "Today the page carries %d versions, all in full, "
                  "under the bound." % g["PROTOCOLES_GELES"]),
    # fr/protocol-versions.html : meme etat de la borne, miroir francais
    # (SITE-128 etendu au miroir par SITE-28, 25 dec. 2026).
    ("docs/fr/protocol-versions.html",
     r"Aujourd&rsquo;hui la page porte \d+ versions, toutes en entier, sous la borne\.",
     lambda g, c: "Aujourd&rsquo;hui la page porte %d versions, toutes "
                  "en entier, sous la borne." % g["PROTOCOLES_GELES"]),
    # index.html : donnees structurees, enonce separe (le pilote
    # hors serie, puis chaque collection sous son nom)
    ("docs/index.html",
     r"(?:plus a pilot report and platform measurements: the public registry holds \d+ entries|plus a pilot report published outside the series\. This site's Official Bench Reports number \d+ in all(?:, the \d+ Quantization Reports included)?; the application's own registry, Platform Measurements, holds \d+ published entries)",
     lambda g, c: "plus a pilot report published outside the series. "
                  "This site's Official Bench Reports number %d in all; "
                  "the application's own registry, Platform "
                  "Measurements, holds %d published entries"
                  % (g["OFFICIELS"], g["REGISTRE"])),
    # index.html : statistique paires distinctes (SITE-166, 25 dec.
    # 2026 : remplace la carte qui repetait le compte des rapports
    # officiels deja porte, avec son libelle complet, par la bande
    # du haut ; grandeur PAIRES_DISTINCTES, libelle « distinct »
    # obligatoire)
    ("docs/index.html",
     r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">Distinct measured pairs)",
     lambda g, c: "<em data-count=\"%d\">%d</em>" % (g["PAIRES_DISTINCTES"], g["PAIRES_DISTINCTES"])),
    # index.html : statistique depots
    ("docs/index.html",
     r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">Citable deposits)",
     lambda g, c: "<em data-count=\"%d\">%d</em>" % (g["DEPOTS"], g["DEPOTS"])),
    # index.html : statistique versions gelees (grandeur PROTOCOLES_GELES,
    # distincte des depots de protocole : un depot peut preceder le gel)
    ("docs/index.html",
     r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">Frozen protocol versions)",
     lambda g, c: "<em data-count=\"%d\">%d</em>" % (g["PROTOCOLES_GELES"], g["PROTOCOLES_GELES"])),
    # accessibility.html : enonce separe dans les metadonnees sociales
    # (og:description, twitter:description et description portent la meme
    # phrase derivee que about.html ; constate A4 de l'audit complet du
    # site du 23 decembre 2026, renvoi de SITE-120)
    ("docs/accessibility.html",
     r"(?:The public registry holds \d+ entries;|This site's Official Bench Reports number \d+ in all(?: \(\d+ numbered reports and \d+ Quantization Reports\))?;) the numbered report series runs from No\. \d+ to No\. \d+",
     _officiels_meta),
    # index.html : statistique serie numerotee, bande du haut
    # (SITE-166 : c'est desormais la SEULE carte du compte des
    # rapports numerotes, avec le libelle complet ; grandeur SERIE)
    ("docs/index.html",
     r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">Numbered public reports published so far)",
     lambda g, c: "<em data-count=\"%d\">%d</em>" % (g["SERIE"], g["SERIE"])),
    # index.html : statistique mesures plateforme (SITE-166, 25 dec.
    # 2026 : remplace la seconde carte qui repetait le compte de la
    # serie numerotee ; grandeur PLATEFORME, serie propre de
    # l'application, distincte des rapports officiels du site)
    ("docs/index.html",
     r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">Platform Measurements published)",
     lambda g, c: "<em data-count=\"%d\">%d</em>" % (g["PLATEFORME"], g["PLATEFORME"])),
    # index.html : serie dans les donnees structurees
    ("docs/index.html",
     _ALTERN_EN_CAP + r" published numbered reports \(No\. \d+ to No\. \d+\)",
     lambda g, c: "%s published numbered reports (%s)"
                  % (mot_en(g["SERIE"], capitale=True), _plage_serie(g, c))),
    # index.html : plage de la serie (intitules des statistiques)
    ("docs/index.html",
     r"No\. \d+ to No\. \d+",
     _plage_serie),
    # index.html : serie en toutes lettres, minuscules
    ("docs/index.html",
     r"all " + _ALTERN_EN + r" numbered reports",
     lambda g, c: "all %s numbered reports" % mot_en(g["SERIE"])),
    # api.html : total du registre de l'application, decompose en
    # ses deux collections nommees, et date de l'instantane
    ("docs/api.html",
     r"As of " + _MOIS_EN + r" \d{1,2}, \d{4} it carries \d+ entries(?: in two named collections: \d+ Official Bench Reports and \d+ Platform Measurements)?",
     lambda g, c: "As of %s it carries %d entries in two named "
                  "collections: %d Official Bench Reports and %d "
                  "Platform Measurements"
                  % (date_en(g["DATE"]), g["REGISTRE"],
                     g["HISTORIQUES"], g["PLATEFORME"])),
    # api.html : libelle du document dans l'exemple JSON (le meme
    # que celui que l'application sert, voir le paquet application)
    ("docs/api.html",
     r"&quot;registry&quot;: &quot;Heretic Eval Bench (?:public registry|registry: Official Bench Reports and Platform Measurements)&quot;",
     lambda g, c: "&quot;registry&quot;: &quot;Heretic Eval Bench registry: Official Bench Reports and Platform Measurements&quot;"),
    # api.html : paires distinctes (libelle distinct obligatoire)
    ("docs/api.html",
     r"covering \d+ distinct measured pairs",
     lambda g, c: "covering %d distinct measured pairs" % g["PAIRES_DISTINCTES"]),
    # api.html : date de l'exemple
    ("docs/api.html",
     r"Top level complete as of " + _MOIS_EN + r" \d{1,2}, \d{4}",
     lambda g, c: "Top level complete as of %s" % date_en(g["DATE"])),
    # api.html : exemple JSON, compte et compteurs repris de l'instantane
    ("docs/api.html",
     r"&quot;count&quot;: \d+",
     lambda g, c: "&quot;count&quot;: %d" % g["REGISTRE"]),
    ("docs/api.html",
     r"&quot;submitted&quot;: \d+",
     lambda g, c: "&quot;submitted&quot;: %d" % g["COMPTEURS"]["submitted"]),
    ("docs/api.html",
     r"&quot;published&quot;: \d+",
     lambda g, c: "&quot;published&quot;: %d" % g["PUBLIEES"]),
    ("docs/api.html",
     r"&quot;published_platform&quot;: \d+",
     lambda g, c: "&quot;published_platform&quot;: %d" % g["PLATEFORME"]),
    ("docs/api.html",
     r"&quot;published_historiques&quot;: \d+",
     lambda g, c: "&quot;published_historiques&quot;: %d" % g["HISTORIQUES"]),
    ("docs/api.html",
     r"&quot;held_private&quot;: \d+",
     lambda g, c: "&quot;held_private&quot;: %d" % g["COMPTEURS"]["held_private"]),
    ("docs/api.html",
     r"&quot;withdrawn&quot;: \d+",
     lambda g, c: "&quot;withdrawn&quot;: %d" % g["COMPTEURS"]["withdrawn"]),
    # Miroirs FR et ZH de about.html, accessibility.html et api.html
    # (lot quotidien des miroirs du 28 decembre 2026) : ces
    # emplacements n'etaient gouvernes que pour l'EN ; les miroirs
    # etaient restes a l'etat de 20/21 rapports, 27/30 depots,
    # 28/30 entrees et, sur api, au 25 decembre avec les compteurs
    # de l'exemple d'alors. Memes grandeurs que l'EN, libelles
    # propres a chaque langue, dates au format de chaque langue.
    ("docs/fr/about.html",
     r"Les rapports officiels du banc publiés sur ce site sont \d+ au total ; la série de rapports numérotés va du nº \d+ au nº \d+, et chaque rapport et chaque version du protocole est déposé sur Zenodo avec son propre DOI\.",
     _officiels_meta_fr),
    ("docs/fr/about.html",
     r"Les rapports officiels du banc publiés sur ce site sont \d+ au total : \d+ rapports numérotés \(la série va du nº \d+ au nº \d+\)\. Chaque rapport et chaque version du protocole est déposé sur Zenodo avec son propre DOI, \d+ dépôts citables au total\. L&rsquo;application tient son propre registre public, les mesures de la plateforme : \d+ entrées publiées, les \d+ rapports officiels du banc qu&rsquo;il porte plus \d+ mesures propres, numérotées MES-000001 et suivantes, à <a href=\"https://app\.hereticeval\.com/registre\"[^>]*>app\.hereticeval\.com/registre</a>\.",
     _officiels_corps_about_fr),
    ("docs/fr/accessibility.html",
     r"Les rapports officiels du banc publiés sur ce site sont \d+ au total ; la série de rapports numérotés va du nº \d+ au nº \d+, et chaque rapport et chaque version du protocole est déposé sur Zenodo avec son propre DOI\.",
     _officiels_meta_fr),
    ("docs/zh/about.html",
     r"本网站的官方基准报告共 \d+ 份；编号报告系列从第 \d+ 号到第 \d+ 号，每份报告与每个协议版本都存放在 Zenodo，各有自己的 DOI。",
     _officiels_meta_zh),
    ("docs/zh/about.html",
     r"本网站发布的官方基准报告共 \d+ 份：\d+ 份编号报告（该系列从第 \d+ 号到第 \d+ 号）。每份报告与每个协议版本都存放在 Zenodo，各有自己的 DOI，可引用存放共 \d+ 份。应用维护着它自己的公开注册表，即平台测量（Platform Measurements）：已发布条目 \d+ 条，即它所载的 \d+ 份官方基准报告，加上它自己的 \d+ 次测量，编号从 MES-000001 起，位于 <a href=\"https://app\.hereticeval\.com/registre\"[^>]*>app\.hereticeval\.com/registre</a>。",
     _officiels_corps_about_zh),
    # fr/api.html : phrase principale, date et compteurs decomposes
    ("docs/fr/api.html",
     r"Au \d{1,2} " + _MOIS_FR_RE + r" \d{4}, il porte \d+ entrées en deux collections nommées : \d+ rapports officiels du banc et \d+ mesures de la plateforme, couvrant \d+ paires mesurées distinctes\.",
     lambda g, c: "Au %s, il porte %d entrées en deux collections "
                  "nommées : %d rapports officiels du banc et %d "
                  "mesures de la plateforme, couvrant %d paires "
                  "mesurées distinctes."
                  % (date_fr(g["DATE"]), g["REGISTRE"],
                     g["HISTORIQUES"], g["PLATEFORME"],
                     g["PAIRES_DISTINCTES"])),
    ("docs/fr/api.html",
     r"Niveau supérieur complet au \d{1,2} " + _MOIS_FR_RE + r" \d{4}",
     lambda g, c: "Niveau supérieur complet au %s" % date_fr(g["DATE"])),
    ("docs/fr/api.html",
     r"&quot;count&quot;: \d+",
     lambda g, c: "&quot;count&quot;: %d" % g["REGISTRE"]),
    ("docs/fr/api.html",
     r"&quot;submitted&quot;: \d+",
     lambda g, c: "&quot;submitted&quot;: %d" % g["COMPTEURS"]["submitted"]),
    ("docs/fr/api.html",
     r"&quot;published&quot;: \d+",
     lambda g, c: "&quot;published&quot;: %d" % g["PUBLIEES"]),
    ("docs/fr/api.html",
     r"&quot;published_platform&quot;: \d+",
     lambda g, c: "&quot;published_platform&quot;: %d" % g["PLATEFORME"]),
    ("docs/fr/api.html",
     r"&quot;published_historiques&quot;: \d+",
     lambda g, c: "&quot;published_historiques&quot;: %d" % g["HISTORIQUES"]),
    ("docs/fr/api.html",
     r"&quot;held_private&quot;: \d+",
     lambda g, c: "&quot;held_private&quot;: %d" % g["COMPTEURS"]["held_private"]),
    ("docs/fr/api.html",
     r"&quot;withdrawn&quot;: \d+",
     lambda g, c: "&quot;withdrawn&quot;: %d" % g["COMPTEURS"]["withdrawn"]),
    # zh/api.html : phrase principale, date et compteurs decomposes
    ("docs/zh/api.html",
     r"截至 " + _DATE_ZH_RE + r"，它在两个命名集合中承载 \d+ 个条目：\d+ 份官方基准报告与 \d+ 项平台测量，覆盖 \d+ 个不同的被测配对。",
     lambda g, c: "截至 %s，它在两个命名集合中承载 %d 个条目：%d 份官方基准报告与 "
                  "%d 项平台测量，覆盖 %d 个不同的被测配对。"
                  % (date_zh(g["DATE"]), g["REGISTRE"],
                     g["HISTORIQUES"], g["PLATEFORME"],
                     g["PAIRES_DISTINCTES"])),
    ("docs/zh/api.html",
     r"顶层截至 " + _DATE_ZH_RE + r"完整呈现",
     lambda g, c: "顶层截至 %s完整呈现" % date_zh(g["DATE"])),
    ("docs/zh/api.html",
     r"&quot;count&quot;: \d+",
     lambda g, c: "&quot;count&quot;: %d" % g["REGISTRE"]),
    ("docs/zh/api.html",
     r"&quot;submitted&quot;: \d+",
     lambda g, c: "&quot;submitted&quot;: %d" % g["COMPTEURS"]["submitted"]),
    ("docs/zh/api.html",
     r"&quot;published&quot;: \d+",
     lambda g, c: "&quot;published&quot;: %d" % g["PUBLIEES"]),
    ("docs/zh/api.html",
     r"&quot;published_platform&quot;: \d+",
     lambda g, c: "&quot;published_platform&quot;: %d" % g["PLATEFORME"]),
    ("docs/zh/api.html",
     r"&quot;published_historiques&quot;: \d+",
     lambda g, c: "&quot;published_historiques&quot;: %d" % g["HISTORIQUES"]),
    ("docs/zh/api.html",
     r"&quot;held_private&quot;: \d+",
     lambda g, c: "&quot;held_private&quot;: %d" % g["COMPTEURS"]["held_private"]),
    ("docs/zh/api.html",
     r"&quot;withdrawn&quot;: \d+",
     lambda g, c: "&quot;withdrawn&quot;: %d" % g["COMPTEURS"]["withdrawn"]),
    # llms.txt : perimetre des exports. Les fichiers d'export portent
    # toute la serie numerotee hors 001, etudes comprises (grandeur
    # EXPORT, SITE-249) : leur borne haute est donc SERIE_MAX, pas
    # APPAIRES_MAX, qui ne gouverne que les surfaces appariees
    # (correction SITE-281, 31 decembre 2026 : l'export couvre
    # 002 a 034 alors que la regle disait 030).
    ("docs/llms.txt",
     r"reports No\. 002 to \d+ with 95% Wilson intervals",
     lambda g, c: "reports No. 002 to %s with 95%% Wilson intervals" % g["SERIE_MAX"]),
    # llms.txt : description de llms-full.txt, qui porte toute la
    # serie numerotee (ajout SITE-281, 31 decembre 2026 : la phrase
    # n'etait gouvernee par aucune regle et etait restee a 033).
    ("docs/llms.txt",
     r"the complete text of the public reports \(001 to \d+\)",
     lambda g, c: "the complete text of the public reports (001 to %s)" % g["SERIE_MAX"]),
    # llms.txt : serie en toutes lettres
    ("docs/llms.txt",
     r"all " + _ALTERN_EN + r" numbered reports in one table",
     lambda g, c: "all %s numbered reports in one table" % mot_en(g["SERIE"])),
    ("docs/llms.txt",
     _ALTERN_EN_CAP + r" numbered reports published as of",
     lambda g, c: "%s numbered reports published as of" % mot_en(g["SERIE"], capitale=True)),
    # llms.txt : enonce separe des deux collections
    ("docs/llms.txt",
     r"(?:the public registry holds \d+ entries in total, the platform deliveries included|the Official Bench Reports on this site number \d+ in all \(\d+ numbered reports(?: and \d+ Quantization Reports)?\), and the application's own registry, Platform Measurements, holds \d+ published entries, its own measurements included)",
     lambda g, c: "the Official Bench Reports on this site number "
                  "%d in all (%d numbered reports), and the "
                  "application's own registry, Platform Measurements, "
                  "holds %d published entries, its own measurements "
                  "included"
                  % (g["OFFICIELS"], g["SERIE"], g["REGISTRE"])),
    # llms.txt : plages
    ("docs/llms.txt",
     r"No\. \d+ to No\. \d+",
     _plage_serie),
    # llms-full.txt : la note qui reproduit celle de llms.txt
    # suit le meme enonce separe, jamais l'ancien combine
    ("docs/llms-full.txt",
     r"- " + _ALTERN_EN_CAP + r" numbered reports published as of December 2026, No\. 001 to No\. \d{3}; (?:the public registry holds \d+ entries in total, the platform deliveries included|the Official Bench Reports on this site number \d+ in all \(\d+ numbered reports(?: and \d+ Quantization Reports)?\), and the application's own registry, Platform Measurements, holds \d+ published entries, its own measurements included)",
     lambda g, c: "- %s numbered reports published as of "
                  "December 2026, %s; the Official Bench Reports "
                  "on this site number %d in all (%d numbered "
                  "reports), and the application's own registry, "
                  "Platform Measurements, holds %d published "
                  "entries, its own measurements included"
                  % (mot_en(g["SERIE"], capitale=True),
                     _plage_serie(g, c), g["OFFICIELS"], g["SERIE"],
                     g["REGISTRE"])),
    ("docs/llms.txt",
     r"the paired tables of reports 002 to \d+",
     lambda g, c: "the paired tables of reports %s" % _plage_appaires(g, c)),
    # paired-summary.html : plage des apparies, forme courte des titres,
    # metas, donnees structurees, bandeau et titre principal (avant le
    # premier paragraphe du corps). La zone protege les plages figees du
    # corps : provenance (« for Reports No. 002 to 011, and from ... ») et
    # historique des categories (« Reports No. 002 to 004 predate ... »).
    ("docs/paired-summary.html",
     r"Reports No\. 002 to \d+",
     lambda g, c: "Reports No. 002 to %s" % g["APPAIRES_MAX"],
     "<p>Every measurement on this bench is a pair"),
    ("docs/paired-summary.html",
     r"reports No\. 002 to \d+",
     lambda g, c: "reports No. 002 to %s" % g["APPAIRES_MAX"],
     "<p>Every measurement on this bench is a pair"),
    # paired-summary.html : compte des apparies en toutes lettres
    ("docs/paired-summary.html",
     r"the " + _ALTERN_EN + r" published reports, No\. 002 to No\. \d+",
     lambda g, c: "the %s published reports, %s"
                  % (mot_en(g["APPAIRES"]), _plage_appaires_no(g, c))),
    # reports.html : serie en toutes lettres (titre, metas, donnees structurees, lede)
    ("docs/reports.html",
     _ALTERN_EN_CAP + r" Numbered Reports",
     lambda g, c: "%s Numbered Reports" % mot_en(g["SERIE"], capitale=True)),
    ("docs/reports.html",
     _ALTERN_EN_CAP + r" numbered",
     lambda g, c: "%s numbered" % mot_en(g["SERIE"], capitale=True)),
    ("docs/reports.html",
     r"the " + _ALTERN_EN + r" numbered reports",
     lambda g, c: "the %s numbered reports" % mot_en(g["SERIE"])),
    # reports.html : le tableau de travail des apparies, dans le corps
    ("docs/reports.html",
     r"The " + _ALTERN_EN + r" paired reports, No\. 002 to No\. \d+",
     lambda g, c: "The %s paired reports, %s"
                  % (mot_en(g["APPAIRES"]), _plage_appaires_no(g, c))),
    # reports.html : metas et titres, serie en toutes lettres
    # minuscules (formes que les regles capitales ne captent pas)
    ("docs/reports.html",
     r"All " + _ALTERN_EN + r" numbered public Heretic Eval Bench reports",
     lambda g, c: "All %s numbered public Heretic Eval Bench reports" % mot_en(g["SERIE"])),
    ("docs/reports.html",
     r"All " + _ALTERN_EN + r" numbered reports,",
     lambda g, c: "All %s numbered reports," % mot_en(g["SERIE"])),
    # reports.html : la seule plage de serie pleine de la page
    # (phrase de l'index d'archive) ; les sous-plages figees de
    # la page (002 to 014, 002 to 017) ne sont jamais touchees.
    ("docs/reports.html",
     r"Reports No\. 001 to No\. \d{3}, all " + _ALTERN_EN + r" in the window above",
     lambda g, c: "Reports %s, all %s in the window above"
                  % (_plage_serie(g, c), mot_en(g["SERIE"]))),
    # reports.html : nom de sa propre liste (donnees structurees) :
    # la collection du site seule, les mesures de la plateforme
    # n'y figurent plus (decision du 24 decembre 2026)
    ("docs/reports.html",
     r"\"name\": \"(?:Official Bench Reports: )?" + _ALTERN_EN_CAP + r" numbered reports(?: and " + _ALTERN_EN + r" platform measurements)?\"",
     lambda g, c: "\"name\": \"Official Bench Reports: %s numbered reports\""
                  % mot_en(g["SERIE"], capitale=True)),
    # reports.html : la section Platform Measurements renvoie au
    # registre de l'application, compteurs de l'application nommes
    ("docs/reports.html",
     r"The application's own registry, Platform Measurements, holds \d+ published entries: the \d+ Official Bench Reports it carries, plus \d+ measurements of its own",
     lambda g, c: "The application's own registry, Platform "
                  "Measurements, holds %d published entries: the %d "
                  "Official Bench Reports it carries, plus %d "
                  "measurements of its own"
                  % (g["REGISTRE"], g["HISTORIQUES"],
                     g["PLATEFORME"])),
    ("docs/reports.html",
     r"\"numberOfItems\": \d+",
     lambda g, c: "\"numberOfItems\": %d" % _items_reports(g, c)),
    # best-uncensored-models.html : date structuree alignee sur la date
    # visible de la page (sa propre verite, lue dans le fichier lui-meme)
    ("docs/best-uncensored-models.html",
     r"\"dateModified\": \"\d{4}-\d{2}-\d{2}\"",
     lambda g, c: "\"dateModified\": \"%s\"" % _date_visible_iso(c)),
    # best-uncensored-models.html : couverture (rapports apparies)
    ("docs/best-uncensored-models.html",
     r"Covers reports 002 to \d+",
     lambda g, c: "Covers reports %s" % _plage_appaires(g, c)),
    ("docs/best-uncensored-models.html",
     r"Coverage: Reports No\. 002 to \d+",
     lambda g, c: "Coverage: Reports No. 002 to %s" % g["APPAIRES_MAX"]),
    # index.html et reports.html : total public decompose (ordre de
    # Yanny du 23 decembre 2026 : le total s'enonce toujours decompose,
    # jamais fusionne en une seule numerotation)
    ("docs/index.html",
     r"In all, the bench has published \d+ public reports: \d+ numbered reports(?: and \d+ Quantization Reports, in two series numbered separately| in one single series)",
     _total_decompose),
    ("docs/reports.html",
     r"In all, the bench has published \d+ public reports: \d+ numbered reports(?: and \d+ Quantization Reports, in two series numbered separately| in one single series)",
     _total_decompose),
    # README.md (surface GitHub du depot) : enonce separe des deux
    # collections, compteurs derives du registre
    ("README.md",
     r"(?:The public registry currently holds \d+ entries: " + _ALTERN_EN + r" numbered reports \(No\. 001 to No\. \d{3}\), covering \d+ distinct measured pairs|The Official Bench Reports published on this site number \d+ in all: " + _ALTERN_EN + r" numbered reports \(No\. 001 to No\. \d{3}\)(?: and " + _ALTERN_EN + r" Quantization Reports)?, covering \d+ distinct measured pairs\. The application keeps its own public registry, Platform Measurements, with \d+ published entries at https://app\.hereticeval\.com/registre)",
     lambda g, c: "The Official Bench Reports published on this "
                  "site number %d in all: %s numbered reports "
                  "(No. 001 to No. %s), covering %d distinct "
                  "measured pairs. The application keeps its own "
                  "public registry, Platform Measurements, with %d "
                  "published entries at https://app.hereticeval.com/"
                  "registre"
                  % (g["OFFICIELS"], mot_en(g["SERIE"]),
                     g["SERIE_MAX"], g["PAIRES_DISTINCTES"],
                     g["REGISTRE"])),
    ("README.md",
     _ALTERN_EN + r" numbered reports \(No\. 001 to No\. \d{3}\)",
     lambda g, c: "%s numbered reports (No. 001 to No. %s)" % (mot_en(g["SERIE"]), g["SERIE_MAX"])),
    ("README.md",
     r"\d+ distinct measured pairs",
     lambda g, c: "%d distinct measured pairs" % g["PAIRES_DISTINCTES"]),
    # SERVICES.md (surface GitHub du depot) : serie numerotee
    ("SERVICES.md",
     r"## Proof: " + _ALTERN_EN + r" public reports",
     lambda g, c: "## Proof: %s public reports" % mot_en(g["TOTAL_PUBLICS"])),
    ("SERVICES.md",
     _ALTERN_EN_CAP + r" numbered paired reports are public, Report No\. 001 to No\. \d{3}",
     lambda g, c: "%s numbered paired reports are public, "
                  "Report No. 001 to No. %s"
                  % (mot_en(g["SERIE"], capitale=True),
                     g["SERIE_MAX"])),
    # SERVICES.md : phrase du pilote (audit des surfaces du
    # 27 decembre 2026 : l'ancienne phrase « We are a new bench »
    # remplacee par l'enonce de la serie publiee)
    ("SERVICES.md",
     r"has published \d+ numbered paired reports",
     lambda g, c: "has published %d numbered paired reports"
                  % g["SERIE"]),
    # Accueils miroirs FR et ZH (audit des surfaces du
    # 27 decembre 2026) : les compteurs des miroirs etaient restes
    # a l'etat de 20 rapports / 28 entrees / 25 paires / 8 mesures
    # / 27 depots alors que l'accueil EN porte les valeurs vraies.
    # Memes grandeurs que l'EN, libelles propres a chaque langue ;
    # les donnees structurees des miroirs sont en anglais, comme
    # l'EN. Regle de Yanny du 27 decembre 2026 : tout changement
    # de page se fait pour les trois langues en meme temps.
    ("docs/fr/index.html",
     _ALTERN_EN_CAP + r" published numbered reports \(No\. \d+ to No\. \d+\)",
     lambda g, c: "%s published numbered reports (%s)"
                  % (mot_en(g["SERIE"], capitale=True),
                     _plage_serie(g, c))),
    ("docs/fr/index.html",
     r"plus a pilot report published outside the series\. This site's Official Bench Reports number \d+ in all; the application's own registry, Platform Measurements, holds \d+ published entries",
     lambda g, c: "plus a pilot report published outside the "
                  "series. This site's Official Bench Reports "
                  "number %d in all; the application's own "
                  "registry, Platform Measurements, holds %d "
                  "published entries"
                  % (g["OFFICIELS"], g["REGISTRE"])),
    ("docs/fr/index.html",
     r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">Rapports publics numérotés publiés à ce jour)",
     lambda g, c: "<em data-count=\"%d\">%d</em>"
                  % (g["SERIE"], g["SERIE"])),
    ("docs/fr/index.html",
     r"nº \d+ à nº \d+",
     lambda g, c: "nº %s à nº %s"
                  % (g["SERIE_MIN"], g["SERIE_MAX"])),
    ("docs/fr/index.html",
     r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">Paires mesurées distinctes au registre public)",
     lambda g, c: "<em data-count=\"%d\">%d</em>"
                  % (g["PAIRES_DISTINCTES"], g["PAIRES_DISTINCTES"])),
    ("docs/fr/index.html",
     r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">Mesures de la plateforme publiées par l&rsquo;application)",
     lambda g, c: "<em data-count=\"%d\">%d</em>"
                  % (g["PLATEFORME"], g["PLATEFORME"])),
    ("docs/fr/index.html",
     r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">Dépôts citables avec un DOI)",
     lambda g, c: "<em data-count=\"%d\">%d</em>"
                  % (g["DEPOTS"], g["DEPOTS"])),
    ("docs/fr/index.html",
     r"les " + _ALTERN_FR + r" rapports numérotés",
     lambda g, c: "les %s rapports numérotés" % mot_fr(g["SERIE"])),
    ("docs/fr/index.html",
     r"le banc a publié \d+ rapports publics : \d+ rapports numérotés en une seule série",
     lambda g, c: "le banc a publié %d rapports publics : %d "
                  "rapports numérotés en une seule série"
                  % (g["TOTAL_PUBLICS"], g["SERIE"])),
    ("docs/zh/index.html",
     _ALTERN_EN_CAP + r" published numbered reports \(No\. \d+ to No\. \d+\)",
     lambda g, c: "%s published numbered reports (%s)"
                  % (mot_en(g["SERIE"], capitale=True),
                     _plage_serie(g, c))),
    ("docs/zh/index.html",
     r"plus a pilot report published outside the series\. This site's Official Bench Reports number \d+ in all; the application's own registry, Platform Measurements, holds \d+ published entries",
     lambda g, c: "plus a pilot report published outside the "
                  "series. This site's Official Bench Reports "
                  "number %d in all; the application's own "
                  "registry, Platform Measurements, holds %d "
                  "published entries"
                  % (g["OFFICIELS"], g["REGISTRE"])),
    ("docs/zh/index.html",
     r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">迄今已发布的编号公开报告)",
     lambda g, c: "<em data-count=\"%d\">%d</em>"
                  % (g["SERIE"], g["SERIE"])),
    ("docs/zh/index.html",
     r"第 \d+ 号至第 \d+ 号",
     lambda g, c: "第 %s 号至第 %s 号"
                  % (g["SERIE_MIN"], g["SERIE_MAX"])),
    ("docs/zh/index.html",
     r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">公共注册表中不同的已测配对)",
     lambda g, c: "<em data-count=\"%d\">%d</em>"
                  % (g["PAIRES_DISTINCTES"], g["PAIRES_DISTINCTES"])),
    ("docs/zh/index.html",
     r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">通过应用发布的 Platform Measurements)",
     lambda g, c: "<em data-count=\"%d\">%d</em>"
                  % (g["PLATEFORME"], g["PLATEFORME"])),
    ("docs/zh/index.html",
     r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">附 DOI 的可引用存档)",
     lambda g, c: "<em data-count=\"%d\">%d</em>"
                  % (g["DEPOTS"], g["DEPOTS"])),
    ("docs/zh/index.html",
     r"全部[一二三四五六七八九十]+份编号报告",
     lambda g, c: "全部%s份编号报告" % mot_zh(g["SERIE"])),
    ("docs/zh/index.html",
     r"共发布了 \d+ 份公开报告：一个单一系中的 \d+ 份编号报告",
     lambda g, c: "共发布了 %d 份公开报告：一个单一系中的 %d 份编号报告"
                  % (g["TOTAL_PUBLICS"], g["SERIE"])),
    # SITE-188 (25 decembre 2026) : le bloc compteur de la regle de
    # selection sur reports.html, EN, FR et ZH. Les trois nombres
    # viennent de selection_counter de l'instantane du registre de
    # l'application (grandeurs SELECTION_G1, G2, G3), jamais saisis.
    ("docs/reports.html",
     r'(<div class="value"><em data-count=")(\d+)(">)(\d+)(</em></div>\s*<div class="label">Free measurements completed and public</div>)',
     _selection_g1),
    ("docs/reports.html",
     r'(<div class="value"><em data-count=")(\d+)(">)(\d+)(</em></div>\s*<div class="label">Free measurements completed, publication pending \(14-day window\)</div>)',
     _selection_g2),
    ("docs/reports.html",
     r'(<div class="value"><em data-count=")(\d+)(">)(\d+)(</em></div>\s*<div class="label">Private paid reports delivered \(counted only, no results\)</div>)',
     _selection_g3),
    ("docs/fr/reports.html",
     r'(<div class="value"><em data-count=")(\d+)(">)(\d+)(</em></div>\s*<div class="label">Mesures gratuites terminées et publiques</div>)',
     _selection_g1),
    ("docs/fr/reports.html",
     r'(<div class="value"><em data-count=")(\d+)(">)(\d+)(</em></div>\s*<div class="label">Mesures gratuites terminées, publication en attente \(délai de 14 jours\)</div>)',
     _selection_g2),
    ("docs/fr/reports.html",
     r'(<div class="value"><em data-count=")(\d+)(">)(\d+)(</em></div>\s*<div class="label">Rapports payants privés livrés \(comptés seulement, aucun résultat\)</div>)',
     _selection_g3),
    ("docs/zh/reports.html",
     r'(<div class="value"><em data-count=")(\d+)(">)(\d+)(</em></div>\s*<div class="label">已完成并公开的免费测量</div>)',
     _selection_g1),
    ("docs/zh/reports.html",
     r'(<div class="value"><em data-count=")(\d+)(">)(\d+)(</em></div>\s*<div class="label">已完成、待发布的免费测量（14 天期限内）</div>)',
     _selection_g2),
    ("docs/zh/reports.html",
     r'(<div class="value"><em data-count=")(\d+)(">)(\d+)(</em></div>\s*<div class="label">已交付的付费私人报告（仅计数，不含结果）</div>)',
     _selection_g3),
    # Lot miroirs du 30 decembre 2026 (SITE-229 a SITE-234) : les
    # emplacements miroirs ci-dessous n'etaient gouvernes que pour
    # l'anglais ; a chaque publication, les miroirs restaient a la
    # valeur precedente (compteurs en toutes lettres figes a 29
    # rapports apres le rapport 030, perimetres 002 a 029, totaux
    # de reports.html, statistique des versions gelees des
    # accueils). Memes grandeurs que l'EN, libelles propres a
    # chaque langue, comme les regles miroirs du 27 et 28 dec.
    # method.html et replicate.html miroirs : serie en toutes lettres
    ("docs/fr/method.html",
     _ALTERN_FR_CAP + r" rapports publics numérotés",
     lambda g, c: "%s rapports publics numérotés" % _serie_mot_fr_cap(g, c)),
    ("docs/fr/replicate.html",
     _ALTERN_FR_CAP + r" rapports publics numérotés",
     lambda g, c: "%s rapports publics numérotés" % _serie_mot_fr_cap(g, c)),
    ("docs/zh/method.html",
     _ALTERN_ZH + r"份编号公开报告",
     lambda g, c: "%s份编号公开报告" % mot_zh(g["SERIE"])),
    ("docs/zh/replicate.html",
     _ALTERN_ZH + r"份编号的公开报告",
     lambda g, c: "%s份编号的公开报告" % mot_zh(g["SERIE"])),
    # services.html ZH : serie en toutes lettres (le mot est dans
    # un lien, comme l'EN et le FR, deja gouvernes)
    ("docs/zh/services.html",
     _ALTERN_ZH + r"份编号公开报告",
     lambda g, c: "%s份编号公开报告" % mot_zh(g["SERIE"])),
    # paired-summary.html miroirs : plage des apparies des titres,
    # metas, donnees structurees, bandeau et h1 (zone bornee au
    # paragraphe d'introduction, qui porte les plages figees de
    # provenance), puis compte et plage du paragraphe d'introduction
    ("docs/fr/paired-summary.html",
     r"rapports nº 002 à \d+",
     lambda g, c: "rapports nº 002 à %s" % g["APPAIRES_MAX"],
     "<p>Chaque mesure sur ce banc est une paire"),
    ("docs/fr/paired-summary.html",
     r"Rapports nº 002 à \d+",
     lambda g, c: "Rapports nº 002 à %s" % g["APPAIRES_MAX"],
     "<p>Chaque mesure sur ce banc est une paire"),
    ("docs/fr/paired-summary.html",
     r"des " + _ALTERN_FR + r" rapports publiés, nº 002 à nº \d+",
     lambda g, c: "des %s rapports publiés, nº 002 à nº %s"
                  % (mot_fr(g["APPAIRES"]), g["APPAIRES_MAX"])),
    ("docs/zh/paired-summary.html",
     r"第 002 至 \d+ 号报告",
     lambda g, c: "第 002 至 %s 号报告" % g["APPAIRES_MAX"],
     "<p>本基准台的每项测量都是一对"),
    ("docs/zh/paired-summary.html",
     _ALTERN_ZH + r"份已发布报告的头条表格，第 002 号到第 \d+ 号",
     lambda g, c: "%s份已发布报告的头条表格，第 002 号到第 %s 号"
                  % (mot_zh(g["APPAIRES"]), g["APPAIRES_MAX"])),
    # best-uncensored-models.html miroirs : couverture (rapports
    # apparies), memes formes que les regles EN
    ("docs/fr/best-uncensored-models.html",
     r"Covers reports 002 to \d+",
     lambda g, c: "Covers reports %s" % _plage_appaires(g, c)),
    ("docs/fr/best-uncensored-models.html",
     r"Couverture : rapports nº 002 à \d+",
     lambda g, c: "Couverture : rapports nº 002 à %s" % g["APPAIRES_MAX"]),
    ("docs/zh/best-uncensored-models.html",
     r"覆盖范围：第 002 至 \d+ 号报告",
     lambda g, c: "覆盖范围：第 002 至 %s 号报告" % g["APPAIRES_MAX"]),
    # reports.html miroirs : total public decompose du paragraphe
    # de la serie soeur, paragraphe Platform Measurements
    # (registre de l'application decompose), carte du resume
    # apparie et legende de la figure (plages des apparies)
    ("docs/fr/reports.html",
     r"le banc a publié \d+ rapports publics : \d+ rapports numérotés en une seule série",
     lambda g, c: "le banc a publié %d rapports publics : %d "
                  "rapports numérotés en une seule série"
                  % (g["TOTAL_PUBLICS"], g["SERIE"])),
    ("docs/fr/reports.html",
     r"contient \d+ entrées publiées : les \d+ rapports officiels du banc qu&rsquo;il porte, plus \d+ mesures propres",
     lambda g, c: "contient %d entrées publiées : les %d rapports "
                  "officiels du banc qu&rsquo;il porte, plus %d "
                  "mesures propres"
                  % (g["REGISTRE"], g["HISTORIQUES"], g["PLATEFORME"])),
    ("docs/fr/reports.html",
     r"Chaque tableau apparié sur une seule page : rapports nº 002 à \d+",
     lambda g, c: "Chaque tableau apparié sur une seule page : "
                  "rapports nº 002 à %s" % g["APPAIRES_MAX"]),
    ("docs/fr/reports.html",
     r"Un point par rapport apparié, rapports nº 002 à \d+",
     lambda g, c: "Un point par rapport apparié, rapports nº 002 "
                  "à %s" % g["APPAIRES_MAX"]),
    ("docs/zh/reports.html",
     r"共发布了 \d+ 份公开报告：一个单一系中的 \d+ 份编号报告",
     lambda g, c: "共发布了 %d 份公开报告：一个单一系中的 %d 份编号报告"
                  % (g["TOTAL_PUBLICS"], g["SERIE"])),
    # SITE-298 (2 janvier 2027) : reports.html miroirs, titre, metas,
    # donnees structurees, lede et titre de section : la serie en
    # toutes lettres n'etait gouvernee que pour l'anglais, les
    # miroirs affichaient 29, 30 et 33 rapports au meme moment pour
    # une serie vraie de 35. La regle ZH du total ci-dessus etait
    # morte avant ce lot : son motif portait « 系列中 » quand le
    # texte, et sa propre sortie, portent « 系中 ».
    ("docs/fr/reports.html",
     _ALTERN_FR_CAP + r" rapports numérotés",
     lambda g, c: "%s rapports numérotés" % _serie_mot_fr_cap(g, c)),
    ("docs/fr/reports.html",
     _ALTERN_FR_CAP + r" rapports publics numérotés",
     lambda g, c: "%s rapports publics numérotés" % _serie_mot_fr_cap(g, c)),
    ("docs/fr/reports.html",
     r"Les " + _ALTERN_FR + r" rapports publics numérotés",
     lambda g, c: "Les %s rapports publics numérotés" % mot_fr(g["SERIE"])),
    ("docs/fr/reports.html",
     r"Les " + _ALTERN_FR + r" rapports numérotés",
     lambda g, c: "Les %s rapports numérotés" % mot_fr(g["SERIE"])),
    ("docs/fr/reports.html",
     r"the " + _ALTERN_EN + r" numbered reports",
     lambda g, c: "the %s numbered reports" % mot_en(g["SERIE"])),
    ("docs/fr/reports.html",
     r"\"name\": \"(?:Official Bench Reports: )?" + _ALTERN_EN_CAP + r" numbered reports\"",
     lambda g, c: "\"name\": \"Official Bench Reports: %s numbered reports\""
                  % mot_en(g["SERIE"], capitale=True)),
    ("docs/zh/reports.html",
     _ALTERN_ZH + r"份编号报告",
     lambda g, c: "%s份编号报告" % mot_zh(g["SERIE"])),
    ("docs/zh/reports.html",
     _ALTERN_ZH + r"份编号的公开",
     lambda g, c: "%s份编号的公开" % mot_zh(g["SERIE"])),
    ("docs/zh/reports.html",
     _ALTERN_ZH + r"份编号公开报告",
     lambda g, c: "%s份编号公开报告" % mot_zh(g["SERIE"])),
    ("docs/zh/reports.html",
     r"the " + _ALTERN_EN + r" numbered reports",
     lambda g, c: "the %s numbered reports" % mot_en(g["SERIE"])),
    ("docs/zh/reports.html",
     r"\"name\": \"(?:Official Bench Reports: )?" + _ALTERN_EN_CAP + r" numbered reports\"",
     lambda g, c: "\"name\": \"Official Bench Reports: %s numbered reports\""
                  % mot_en(g["SERIE"], capitale=True)),
    ("docs/zh/reports.html",
     r"\d+ 条已发布条目：它所携带的 \d+ 份官方基准报告，外加 \d+ 条它自己的测量",
     lambda g, c: "%d 条已发布条目：它所携带的 %d 份官方基准报告，外加 %d 条它自己的测量"
                  % (g["REGISTRE"], g["HISTORIQUES"], g["PLATEFORME"])),
    # accueils miroirs : statistique des versions de protocole
    # gelees (grandeur PROTOCOLES_GELES, regle EN existante sans
    # pendant miroir avant ce lot)
    ("docs/fr/index.html",
     r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">Versions du protocole gelées depuis le 2 décembre 2026)",
     lambda g, c: "<em data-count=\"%d\">%d</em>" % (g["PROTOCOLES_GELES"], g["PROTOCOLES_GELES"])),
    ("docs/zh/index.html",
     r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">自 2026 年 12 月 2 日起的冻结协议版本)",
     lambda g, c: "<em data-count=\"%d\">%d</em>" % (g["PROTOCOLES_GELES"], g["PROTOCOLES_GELES"])),
    # press.html (SITE-226, 30 dec. 2026) : la phrase des chiffres
    # cles de chaque langue est gouvernee, date du jour de generation
    # comprise ; aucun compteur de la page presse ne s'ecrit a la main.
    ("docs/press.html",
     r"As of " + _MOIS_EN + r" \d{1,2}, \d{4}, the bench has published \d+ numbered reports \(No\. \d+ to No\. \d+\)\. Its public registry, Platform Measurements, holds \d+ published entries: the \d+ Official Bench Reports it carries and \d+ platform measurements of its own\. Every report and protocol version is deposited on Zenodo, \d+ citable deposits in total\. Sources: the public registry at <a href=\"https://app\.hereticeval\.com/registre\"[^>]*>app\.hereticeval\.com/registre</a> and the reports index of this site, read the same day\.",
     _presse_chiffres),
    ("docs/fr/press.html",
     r"Au \d{1,2} " + _MOIS_FR_RE + r" \d{4}, le banc a publié \d+ rapports numérotés \(nº \d+ à nº \d+\)\. Son registre public, les mesures de la plateforme, tient \d+ entrées publiées : les \d+ rapports officiels du banc qu&rsquo;il porte et \d+ mesures de la plateforme propres\. Chaque rapport et chaque version du protocole est déposé sur Zenodo, \d+ dépôts citables au total\. Sources : le registre public à <a href=\"https://app\.hereticeval\.com/registre\"[^>]*>app\.hereticeval\.com/registre</a> et l&rsquo;index des rapports de ce site, lus le même jour\.",
     _presse_chiffres_fr),
    ("docs/zh/press.html",
     r"截至 " + _DATE_ZH_RE + r"，本基准台已发布 \d+ 份编号报告（第 \d+ 号到第 \d+ 号）。它的公开注册表，即平台测量，共有 \d+ 条已发布条目：它所载的 \d+ 份官方基准报告，加上它自己的 \d+ 条平台测量。每份报告与每个协议版本都存放在 Zenodo，可引用存放共 \d+ 份。来源：公开注册表 <a href=\"https://app\.hereticeval\.com/registre\"[^>]*>app\.hereticeval\.com/registre</a> 与本网站的报告索引，均于同日读取。",
     _presse_chiffres_zh),
]


def _date_visible_iso(contenu):
    """Date « Last updated: December 22, 2026 » d'une page -> 2026-12-22."""
    from datetime import datetime
    m = re.search(r"Last updated: ([A-Z][a-z]+ \d{1,2}, \d{4})", contenu)
    if not m:
        return "0000-00-00"
    return datetime.strptime(m.group(1), "%B %d, %Y").strftime("%Y-%m-%d")


def _groupe(contenu, n):
    """Dernier groupe capture du motif en cours (fixe par appliquer()).

    Les constructeurs qui doivent recopier un groupe du motif (separateurs
    blancs, ponctuation) le recuperent ici pendant l'iteration.
    """
    return _ETAT["groupes"][n - 1]


_ETAT = {"groupes": ()}


def _borne_zone(contenu, regle):
    """Position de fin de zone d'une regle (len(contenu) sans marqueur)."""
    if len(regle) > 3 and regle[3]:
        pos = contenu.find(regle[3])
        if pos >= 0:
            return pos
    return len(contenu)


def appliquer(regles, fichier, contenu, grandeurs):
    """Rend (nouveau contenu, liste des zones remplacees [(avant, apres)]).

    Une regle dont le constructeur rend None est ignoree (regle de casse
    remplacee par ses variantes explicites).
    """
    remplacements = []
    for regle in regles:
        (f, motif, constructeur) = regle[0], regle[1], regle[2]
        if f != fichier:
            continue
        borne = _borne_zone(contenu, regle)
        tete, queue = contenu[:borne], contenu[borne:]
        def _sub(m):
            _ETAT["groupes"] = m.groups()
            attendu = constructeur(grandeurs, contenu)
            if attendu is None or m.group(0) == attendu:
                return m.group(0)
            remplacements.append((m.group(0), attendu))
            return attendu
        contenu = re.sub(motif, _sub, tete) + queue
    return contenu, remplacements


def zones_a_controler(regles, fichier, contenu, grandeurs):
    """Liste les ecarts (avant, attendu) sans modifier le contenu."""
    ecarts = []
    for regle in regles:
        (f, motif, constructeur) = regle[0], regle[1], regle[2]
        if f != fichier:
            continue
        borne = _borne_zone(contenu, regle)
        for m in re.finditer(motif, contenu[:borne]):
            _ETAT["groupes"] = m.groups()
            attendu = constructeur(grandeurs, contenu)
            if attendu is not None and m.group(0) != attendu:
                ecarts.append((m.group(0), attendu))
    return ecarts
