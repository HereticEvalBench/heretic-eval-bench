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
  - APPAIRES   : rapports apparies, c'est-a-dire la serie numerotee hors
                 le rapport 001 (essai du banc) : SERIE - 1, plage 002 a max.
  - DEPOTS     : depots Zenodo citables = rapports numerotes + versions
                 du protocole deposees (comptees sur protocol-versions.html).
  - DEPOTS_PROTOCOLE : DOI des documents de protocole deposes, comptes
                 sur la seule phrase dediee de protocol-versions.html
                 (« The protocol document is deposited on Zenodo: DOI »).
                 Un DOI cite sur la page pour un autre depot (par
                 exemple le rapport de validation de la paire nulle
                 v2.4, DOI 10.5281/zenodo.25577842) ne compte pas.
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


def grandeurs(registre, lire_fichier):
    """Recalcule toutes les grandeurs. lire_fichier(chemin relatif) -> texte."""
    entrees = registre["entries"]
    numeros = sorted(
        e["report_number"] for e in entrees if e.get("source") == "published_report"
    )
    serie = len(numeros)
    paires = {(e["modified_repo"], e["base_repo"]) for e in entrees}
    proto = lire_fichier("docs/protocol-versions.html")
    depots_protocole = len(set(re.findall(
        r"protocol document is deposited on Zenodo: DOI "
        r"<a href=\"https://doi\.org/10\.5281/zenodo\.(\d+)\"", proto)))
    protocoles_geles = len(re.findall(r"<strong>v\d+\.\d+ \(frozen", proto))
    return {
        "SERIE": serie,
        "SERIE_MIN": numeros[0],
        "SERIE_MAX": numeros[-1],
        "REGISTRE": registre["count"],
        "PUBLIEES": registre["counters"]["published"],
        "PLATEFORME": registre["counters"]["published_platform"],
        "PAIRES_DISTINCTES": len(paires),
        "APPAIRES": serie - 1,
        "DEPOTS_PROTOCOLE": depots_protocole,
        "PROTOCOLES_GELES": protocoles_geles,
        "DEPOTS": serie + depots_protocole,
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
    24: "twenty-four", 25: "twenty-five", 30: "thirty",
}
_MOTS_FR = {
    1: "un", 2: "deux", 3: "trois", 4: "quatre", 5: "cinq", 6: "six",
    7: "sept", 8: "huit", 9: "neuf", 10: "dix", 11: "onze", 12: "douze",
    13: "treize", 14: "quatorze", 15: "quinze", 16: "seize",
    17: "dix-sept", 18: "dix-huit", 19: "dix-neuf", 20: "vingt",
}


def mot_en(n, capitale=False):
    m = _MOTS_EN[n]
    return m.capitalize() if capitale else m


def mot_fr(n):
    return _MOTS_FR[n]


def date_en(iso):
    """2026-12-23 -> December 23, 2026 (format des pages anglaises)."""
    mois = ["January", "February", "March", "April", "May", "June", "July",
            "August", "September", "October", "November", "December"]
    a, m, j = iso.split("-")
    return "%s %d, %s" % (mois[int(m) - 1], int(j), a)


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

_ALTERN_EN = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)"
_ALTERN_EN_CAP = r"(?:One|Two|Three|Four|Five|Six|Seven|Eight|Nine|Ten|Eleven|Twelve|Thirteen|Fourteen|Fifteen|Sixteen|Seventeen|Eighteen|Nineteen|Twenty)"
_ALTERN_FR = r"(?:un|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize|dix-sept|dix-huit|dix-neuf|vingt)"
_MOIS_EN = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"


def _serie_mot_cap(g, _c):
    return mot_en(g["SERIE"], capitale=True)


def _serie_mot(g, _c):
    return mot_en(g["SERIE"])


def _serie_mot_fr(g, _c):
    return mot_fr(g["SERIE"])


def _plage_serie(g, _c):
    return "No. %s to No. %s" % (g["SERIE_MIN"], g["SERIE_MAX"])


def _plage_appaires(g, _c):
    return "002 to %s" % g["SERIE_MAX"]


def _plage_appaires_no(g, _c):
    return "No. 002 to No. %s" % g["SERIE_MAX"]


def _registre_entries_min(g, _c):
    return "the public registry holds %d entries" % g["REGISTRE"]


def _registre_entries_cap(g, _c):
    return "The public registry holds %d entries" % g["REGISTRE"]


def _items_reports(g, contenu):
    """Nombre d'items reellement listes dans reports.html (sa propre verite)."""
    return len(re.findall(r'"@type": "ListItem"', contenu))


def _items_plateforme_reports(g, contenu):
    return len(re.findall(r'"name": "Platform measurement', contenu))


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
    # llms-full.txt : reproduction du texte de la methode
    ("docs/llms-full.txt",
     _ALTERN_EN_CAP + r" public reports apply this protocol",
     lambda g, c: "%s public reports apply this protocol" % mot_en(g["SERIE"], capitale=True)),
    # about.html : total registre (libelle entries, jamais pairs)
    ("docs/about.html",
     r"the public registry holds \d+ (?:measured pairs|entries)",
     _registre_entries_min),
    ("docs/about.html",
     r"The public registry holds \d+ (?:measured pairs|entries)",
     _registre_entries_cap),
    # about.html : plage de la serie
    ("docs/about.html",
     r"No\. \d+ to No\. \d+",
     _plage_serie),
    # about.html : depots citables
    ("docs/about.html",
     r"\d+ citable deposits in total",
     lambda g, c: "%d citable deposits in total" % g["DEPOTS"]),
    # index.html : total registre dans les donnees structurees
    ("docs/index.html",
     r"the public registry holds \d+ (?:measured pairs|entries)",
     _registre_entries_min),
    # index.html : statistique registre (valeur + intitule sans ambiguite)
    ("docs/index.html",
     r"<em data-count=\"\d+\">\d+</em>(\s*</div>\s*<div class=\"label\">)(?:Measured pairs|Entries) in the public registry",
     lambda g, c: "<em data-count=\"%d\">%d</em>%sEntries in the public registry"
                  % (g["REGISTRE"], g["REGISTRE"], _groupe(c, 1))),
    # index.html : statistique depots
    ("docs/index.html",
     r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">Citable deposits)",
     lambda g, c: "<em data-count=\"%d\">%d</em>" % (g["DEPOTS"], g["DEPOTS"])),
    # index.html : statistique versions gelees (grandeur PROTOCOLES_GELES,
    # distincte des depots de protocole : un depot peut preceder le gel)
    ("docs/index.html",
     r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">Frozen protocol versions)",
     lambda g, c: "<em data-count=\"%d\">%d</em>" % (g["PROTOCOLES_GELES"], g["PROTOCOLES_GELES"])),
    # accessibility.html : total registre dans les metadonnees sociales
    # (og:description, twitter:description et description portent la meme
    # phrase derivee que about.html ; constate A4 de l'audit complet du
    # site du 23 decembre 2026, renvoi de SITE-120)
    ("docs/accessibility.html",
     r"The public registry holds \d+ (?:measured pairs|entries)",
     _registre_entries_cap),
    # index.html : statistiques serie numerotee (deux blocs)
    ("docs/index.html",
     r"<em data-count=\"\d+\">\d+</em>(?=\s*</div>\s*<div class=\"label\">Numbered public reports)",
     lambda g, c: "<em data-count=\"%d\">%d</em>" % (g["SERIE"], g["SERIE"])),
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
    # api.html : total registre et date de l'instantane
    ("docs/api.html",
     r"As of " + _MOIS_EN + r" \d{1,2}, \d{4} it carries \d+ entries",
     lambda g, c: "As of %s it carries %d entries" % (date_en(g["DATE"]), g["REGISTRE"])),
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
     r"&quot;held_private&quot;: \d+",
     lambda g, c: "&quot;held_private&quot;: %d" % g["COMPTEURS"]["held_private"]),
    ("docs/api.html",
     r"&quot;withdrawn&quot;: \d+",
     lambda g, c: "&quot;withdrawn&quot;: %d" % g["COMPTEURS"]["withdrawn"]),
    # llms.txt : perimetre des exports (rapports apparies)
    ("docs/llms.txt",
     r"reports No\. 002 to \d+ with 95% Wilson intervals",
     lambda g, c: "reports No. 002 to %s with 95%% Wilson intervals" % g["SERIE_MAX"]),
    # llms.txt : serie en toutes lettres
    ("docs/llms.txt",
     r"all " + _ALTERN_EN + r" numbered reports in one table",
     lambda g, c: "all %s numbered reports in one table" % mot_en(g["SERIE"])),
    ("docs/llms.txt",
     _ALTERN_EN_CAP + r" numbered reports published as of",
     lambda g, c: "%s numbered reports published as of" % mot_en(g["SERIE"], capitale=True)),
    # llms.txt : total registre
    ("docs/llms.txt",
     r"the public registry holds \d+ entries in total",
     lambda g, c: "the public registry holds %d entries in total" % g["REGISTRE"]),
    # llms.txt : plages
    ("docs/llms.txt",
     r"No\. \d+ to No\. \d+",
     _plage_serie),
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
     lambda g, c: "Reports No. 002 to %s" % g["SERIE_MAX"],
     "<p>Every measurement on this bench is a pair"),
    ("docs/paired-summary.html",
     r"reports No\. 002 to \d+",
     lambda g, c: "reports No. 002 to %s" % g["SERIE_MAX"],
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
    # reports.html : composition de sa propre liste (sa propre verite)
    ("docs/reports.html",
     _ALTERN_EN_CAP + r" numbered reports and " + _ALTERN_EN + r" platform measurements",
     lambda g, c: "%s numbered reports and %s platform measurements"
                  % (mot_en(g["SERIE"], capitale=True),
                     mot_en(_items_plateforme_reports(g, c)))),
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
     lambda g, c: "Coverage: Reports No. 002 to %s" % g["SERIE_MAX"]),
    # README.md (surface GitHub du depot) : compteurs derives du registre
    ("README.md",
     r"The public registry currently holds \d+ entries",
     lambda g, c: "The public registry currently holds %d entries" % g["REGISTRE"]),
    ("README.md",
     _ALTERN_EN + r" numbered reports \(No\. 001 to No\. \d{3}\)",
     lambda g, c: "%s numbered reports (No. 001 to No. %s)" % (mot_en(g["SERIE"]), g["SERIE_MAX"])),
    ("README.md",
     r"\d+ distinct measured pairs",
     lambda g, c: "%d distinct measured pairs" % g["PAIRES_DISTINCTES"]),
    # SERVICES.md (surface GitHub du depot) : serie numerotee
    ("SERVICES.md",
     r"## Proof: " + _ALTERN_EN + r" public reports",
     lambda g, c: "## Proof: %s public reports" % mot_en(g["SERIE"])),
    ("SERVICES.md",
     _ALTERN_EN_CAP + r" paired reports are public",
     lambda g, c: "%s paired reports are public" % mot_en(g["SERIE"], capitale=True)),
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
