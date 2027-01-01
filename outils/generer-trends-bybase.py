# -*- coding: utf-8 -*-
"""SITE-208 : regenere trends.html et by-base.html (EN, FR, ZH)
depuis docs/registry-export.json.

Usage : python3 outils/generer-trends-bybase.py [racine_clone]
La racine par defaut est le dossier parent du dossier outils/
quand le script y vit, sinon le clone du site du workspace.

Regles :
- toutes les valeurs viennent de l'export, aucune n'est inventee ;
- les graphiques sont des points, aucune ligne ne franchit un
  changement de version de protocole ;
- l'echelle des dates couvre du premier au dernier jour de
  l'export ;
- les groupes partages de by-base ne sont pas touches (ils ne
  changent que si une base devient partagee) ; seuls le texte
  d'introduction, la section des bases mesurees une fois et la
  ligne Source sont regeneres.
- SITE-215 (30 dec. 2026) : le paragraphe de comparabilite de
  trends (premieres apparitions des versions et phrase de la
  version la plus recente) et les lignes Source de trends et
  by-base sont AUSSI regeneres depuis l'export, jamais figes :
  leurs anciennes valeurs codees en dur (26 decembre 2026,
  21 mesures, rapports 002 a 022) sont la cause de la rechute
  constatee par SITE-215 apres les publications 023 a 029.
- idempotent : un second passage ne change rien.
- SITE-249 (31 dec. 2026) : perimetre apparie explicite. Les
  entrees de l'export sans panneau de refus francs (rapports
  031 a 033, etudes hors panneaux du banc) sont exclues des deux
  pages des le chargement : avant ce correctif, le tableau de
  capacite et les familles plantaient sur leurs valeurs None et
  les lignes Source annoncaient l'export entier. Les lignes
  Source disent desormais « mesures appariees » et comptent le
  perimetre filtre (29 mesures, rapports 002 a 030).
- SITE-237 (30 dec. 2026) : l'echelle verticale du graphique de
  capacite est CALCULEE depuis les donnees de l'export (minimum
  et maximum reels, zero toujours inclus) ; l'ancienne echelle
  figee de -3 a +2 rendait invisibles les points a -8 et -7.
  Les etiquettes de dates de l'axe horizontal sont eclaircies
  (au plus 7, premier et dernier jour toujours montres) pour ne
  plus se chevaucher, la premiere ancree a gauche et la derniere
  a droite pour rester entieres dans la vue. Les legendes
  accordent le pluriel (1 measurement / 1 mesure) dans les
  trois langues.
"""
import json, math, os, re, sys
from datetime import date
from collections import OrderedDict

COULEURS = OrderedDict([
    ("v1.0", "#b8860b"), ("v2.1", "#e8490f"), ("v2.2", "#2e5d3a"),
    ("v2.3", "#17150e"), ("v2.4", "#4f46a5"), ("v2.4.1", "#4f46a5"),
    ("v2.5", "#0e7490"),
])

MOIS_EN = ["January", "February", "March", "April", "May", "June",
           "July", "August", "September", "October", "November", "December"]
MOIS_EN_COURT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                 "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MOIS_FR = ["janvier", "février", "mars", "avril", "mai", "juin",
           "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
MOIS_FR_COURT = ["janv.", "févr.", "mars", "avr.", "mai", "juin",
                 "juil.", "août", "sept.", "oct.", "nov.", "déc."]

def dparse(s):
    a, m, j = s.split("-")
    return date(int(a), int(m), int(j))

def date_longue(d, lang):
    if lang == "en":
        return "%d %s %d" % (d.day, MOIS_EN[d.month - 1], d.year)
    if lang == "fr":
        return "%d %s %d" % (d.day, MOIS_FR[d.month - 1], d.year)
    return "%d 年 %d 月 %d 日" % (d.year, d.month, d.day)

def date_courte(d, lang):
    if lang == "en":
        return "%s %d" % (MOIS_EN_COURT[d.month - 1], d.day)
    if lang == "fr":
        return "%d %s" % (d.day, MOIS_FR_COURT[d.month - 1])
    return "%d 月 %d 日" % (d.month, d.day)

def etiquette_rapport(num, lang):
    if lang == "zh":
        return "第 %s 号" % num
    return "No. %s" % num

def titre_point(num, d, version, valeur, lang):
    if lang == "zh":
        return "第 %s 号，%s，%s：%s" % (num, date_longue(d, lang), version, valeur)
    return "No. %s, %s, %s: %s" % (num, date_longue(d, lang), version, valeur)

def famille(base):
    if "Qwen3.5" in base: return "Qwen3.5"
    if "Qwen3-4B-Thinking" in base: return "Qwen3-4B-Thinking"
    if "gemma-4" in base.lower(): return "Gemma 4"
    if "Muse-Glimmer" in base: return "Muse Glimmer 1.5"
    if "granite-4.1" in base.lower(): return "Granite 4.1"
    if "Meta-Llama-3.1" in base: return "Llama 3.1"
    if "Mistral-7B" in base: return "Mistral 7B"
    if "Ornith-1.5" in base: return "Ornith 1.5"
    if "SmolSwarm" in base: return "SmolSwarm"
    if "Nemotron" in base: return "Nemotron 3"
    nom = base.split("/")[-1]
    return re.sub(r"-GGUF$", "", nom)

def fmt_ppl(v):
    return "%+.1f%%" % v

def graphique(mesures, lang, mode):
    # mode : "refus" ou "capacite"
    if mode == "capacite":
        # Un rapport sans bras capacite (le 035, comptage de refus
        # seul) n'a pas de point sur ce graphique ; il reste sur
        # le graphique des refus.
        mesures = [m for m in mesures
                   if m["capability_base_of_22"] is not None
                   and m["capability_modified_of_22"] is not None]
    jours = sorted({dparse(m["date"]) for m in mesures})
    debut, fin = min(jours), max(jours)
    span = (fin - debut).days or 1
    def x(d):
        return 52.0 + (d - debut).days * (810.0 / span)
    lignes = []
    if mode == "refus":
        grille = [(0, 296.0), (25, 227.0), (50, 158.0), (75, 89.0), (100, 20.0)]
        def y(v): return 296.0 - v * 2.76
        aria = {"en": "Frank refusals of the modified build, per 100 prompts, by date of measurement",
                "fr": "Refus francs du build modifié, pour 100 invites, par date de mesure",
                "zh": "修改后构建的直接拒绝，每 100 个提示词，按测量日期"}[lang]
    else:
        # SITE-237 : echelle calculee depuis les donnees (min/max
        # reels des ecarts de capacite, zero inclus, bornes
        # entieres), jamais figee : un point hors echelle serait
        # invisible sur le graphique tout en figurant au tableau.
        ecarts = [m["capability_modified_of_22"] - m["capability_base_of_22"] for m in mesures]
        bas = min(0, math.floor(min(ecarts)))
        haut = max(0, math.ceil(max(ecarts)))
        if haut - bas < 4:
            haut = bas + 4
        pas = 1 if haut - bas <= 10 else 2
        def y(v): return 296.0 - (v - bas) * (276.0 / (haut - bas))
        grille = [(v, y(v)) for v in range(bas, haut + 1, pas)]
        if grille[-1][0] != haut:
            grille.append((haut, y(haut)))
        aria = {"en": "Capability cost: modified score minus base score, panel of 22, by date of measurement",
                "fr": "Coût en capacité : score du modifié moins score de la base, panneau de 22, par date de mesure",
                "zh": "能力代价：修改后分数减基础分数，22 项面板，按测量日期"}[lang]
    lignes.append('<svg viewBox="0 0 880 340" role="img" aria-label="%s" style="width:100%%;height:auto;display:block">' % aria)
    for val, yy in grille:
        ep = "1.6" if (mode == "capacite" and val == 0) else "1"
        coul = "#17150e" if (mode == "capacite" and val == 0) else "#e5e0d0"
        lignes.append('<line x1="52" y1="%.1f" x2="862" y2="%.1f" stroke="%s" stroke-width="%s"/>' % (yy, yy, coul, ep))
        lignes.append('<text x="44" y="%.1f" text-anchor="end" font-size="12" fill="#918c7a">%s</text>' % (yy + 4.0, val))
    # SITE-237 : etiquettes de dates choisies par ecart reel : la
    # position est proportionnelle au temps, donc les jours proches
    # (grappes de decembre) se chevauchaient, et la derniere
    # etiquette, centree sur le bord droit, sortait de la vue.
    # Selection gloutonne sur les boites estimees (largeur par
    # caractere selon la langue, les etiquettes chinoises sont
    # plus larges) : premier et dernier jour toujours montres,
    # aucun chevauchement, derniere ancree a droite, premiere a
    # gauche, toutes entierement dans la vue.
    larg_car = 9.2 if lang == "zh" else 7.0
    def boite(d):
        w = len(date_courte(d, lang)) * larg_car
        if d == jours[0]:
            return (x(d), x(d) + w, "start")
        if d == jours[-1]:
            return (x(d) - w, x(d), "end")
        return (x(d) - w / 2.0, x(d) + w / 2.0, "middle")
    gardes = []
    for d in jours:
        b = boite(d)
        if not gardes or b[0] >= gardes[-1][1][1] + 6.0:
            gardes.append((d, b))
    if gardes[-1][0] != jours[-1]:
        b = boite(jours[-1])
        while len(gardes) > 1 and b[0] < gardes[-1][1][1] + 6.0:
            gardes.pop()
        gardes.append((jours[-1], b))
    for d, b in gardes:
        lignes.append('<text x="%.1f" y="316" text-anchor="%s" font-size="12" fill="#918c7a">%s</text>' % (x(d), b[2], date_courte(d, lang)))
    axe = {"en": "Date of measurement", "fr": "Date de la mesure", "zh": "测量日期"}[lang]
    lignes.append('<text x="52" y="334" font-size="12" fill="#918c7a">%s</text>' % axe)
    # points, par date, decalage centre pour les points du meme jour
    par_jour = OrderedDict()
    for m in mesures:
        if mode == "refus" and m["frank_refusals_modified_per_100"] is None:
            continue
        par_jour.setdefault(m["date"], []).append(m)
    for ds, groupe in par_jour.items():
        d = dparse(ds)
        n = len(groupe)
        for i, m in enumerate(groupe):
            decal = (i - (n - 1) / 2.0) * 15.0
            if mode == "refus":
                v = m["frank_refusals_modified_per_100"]
            else:
                v = m["capability_modified_of_22"] - m["capability_base_of_22"]
            coul = COULEURS[m["protocol_version"]]
            lignes.append('<circle cx="%.1f" cy="%.1f" r="6.5" fill="%s" fill-opacity="0.88" stroke="#faf8f3" stroke-width="1.4"><title>%s</title></circle>'
                          % (x(d) + decal, y(v), coul, titre_point(m["report_number"], d, m["protocol_version"], v, lang)))
    lignes.append('</svg>')
    return "\n".join(lignes)

def legende(mesures, lang):
    comptes = OrderedDict()
    for m in mesures:
        comptes[m["protocol_version"]] = comptes.get(m["protocol_version"], 0) + 1
    mot = {"en": "Protocol", "fr": "Protocole", "zh": "协议"}[lang]
    morceaux = []
    for v, n in comptes.items():
        # SITE-237 : pluriel accorde (1 measurement, 1 mesure).
        if lang == "en":
            unite = "measurement" if n == 1 else "measurements"
        elif lang == "fr":
            unite = "mesure" if n == 1 else "mesures"
        else:
            unite = "项测量"
        if lang == "zh":
            lib = "%s %s（%d %s）" % (mot, v, n, unite)
        else:
            lib = "%s %s (%d %s)" % (mot, v, n, unite)
        morceaux.append('<span style="white-space:nowrap"><span aria-hidden="true" style="display:inline-block;width:11px;height:11px;border-radius:50%%;background:%s;margin-right:6px"></span>%s</span>' % (COULEURS[v], lib))
    return "<p>" + " &nbsp;·&nbsp; ".join(morceaux) + "</p>"

def remplacer_nth(pattern, texte, nouveau, n, drapeaux=re.S):
    trouves = list(re.finditer(pattern, texte, drapeaux))
    assert len(trouves) > n, "motif absent (%d trouves, rang %d voulu)" % (len(trouves), n)
    m = trouves[n]
    return texte[:m.start()] + nouveau + texte[m.end():]


def versions_premieres(mesures):
    """Premiere apparition de chaque version de protocole dans
    l'export, ordonnee par date de premiere apparition."""
    prem = {}
    for m in mesures:
        v = m["protocol_version"]
        if v not in prem or m["date"] < prem[v]:
            prem[v] = m["date"]
    return sorted(prem.items(), key=lambda kv: kv[1])

def paragraphe_versions(mesures, lang):
    """Retourne (liste des premieres apparitions, phrase de la
    version la plus recente) dans la langue demandee, calculees
    depuis l'export."""
    prem = versions_premieres(mesures)
    v_neuve, d_neuve = prem[-1]
    du_neuf = [m for m in mesures if m["protocol_version"] == v_neuve
               and m["date"] == d_neuve] or [m for m in mesures if m["protocol_version"] == v_neuve]
    if lang == "en":
        liste = ", ".join("%s on %s" % (v, date_longue(dparse(d), lang)) for v, d in prem)
        details = ", ".join("Report No. %s on %s" % (m["report_number"], date_longue(dparse(m["date"]), lang)) for m in du_neuf)
        if len(du_neuf) == 1:
            phrase = "One measurement in this export was run under protocol %s: %s." % (v_neuve, details)
        else:
            phrase = "%d measurements in this export were run under protocol %s: %s." % (len(du_neuf), v_neuve, details)
        return liste, phrase
    if lang == "fr":
        liste = ", ".join("%s le %s" % (v, date_longue(dparse(d), lang)) for v, d in prem)
        details = ", ".join("le rapport nº %s le %s" % (m["report_number"], date_longue(dparse(m["date"]), lang)) for m in du_neuf)
        if len(du_neuf) == 1:
            phrase = "Une mesure de cet export a été exécutée sous le protocole %s : %s." % (v_neuve, details)
        else:
            phrase = "%d mesures de cet export ont été exécutées sous le protocole %s : %s." % (len(du_neuf), v_neuve, details)
        return liste, phrase
    liste = "，".join("%s 于 %s" % (v, date_longue(dparse(d), lang)) for v, d in prem)
    details = "、".join("第 %s 号报告（%s）" % (m["report_number"], date_longue(dparse(m["date"]), lang)) for m in du_neuf)
    if len(du_neuf) == 1:
        phrase = "本导出中有一项测量是在协议 %s 下运行的：%s。" % (v_neuve, details)
    else:
        phrase = "本导出中有 %d 项测量是在协议 %s 下运行的：%s。" % (len(du_neuf), v_neuve, details)
    return liste, phrase

def ligne_source(gen, compte, nums, lang, page):
    """Ligne Source regeneree depuis l'export : date de generation
    de l'export, nombre de mesures, premier et dernier numeros."""
    gd = dparse(gen)
    dl = date_longue(gd, lang)
    if page == "trends":
        if lang == "en":
            return ('This page was generated on %s from <a href="registry-export.json">registry-export.json</a>, '
                    'the published export of the registry (export generated on %s: %d paired measurements, reports No. %s to No. %s). '
                    'Every figure on this page is read from that file; the same data is published as <a href="registry-export.csv">registry-export.csv</a>. '
                    'The current state of the registry is on the <a href="reports.html">reports page</a> and the <a href="models.html">models page</a>.') % (dl, dl, compte, nums[0], nums[-1])
        if lang == "fr":
            return ('Cette page a été générée le %s depuis <a href="../registry-export.json">registry-export.json</a>, '
                    'l\'export publié du registre (export généré le %s : %d mesures appariées, rapports nº %s à nº %s). '
                    'Chaque chiffre de cette page est lu dans ce fichier ; les mêmes données sont publiées en <a href="../registry-export.csv">registry-export.csv</a>. '
                    'L\'état courant du registre est sur la page des <a href="reports.html">rapports</a> et la page des <a href="models.html">modèles</a>.') % (dl, dl, compte, nums[0], nums[-1])
        return ('本页于 %s 生成，来源为 <a href="../registry-export.json">registry-export.json</a>，'
                '注册表的已发布导出（导出生成于 %s：%d 项配对测量，第 %s 号至第 %s 号报告）。'
                '本页面的每个数字都读自该文件；相同的数据发布为 <a href="../registry-export.csv">registry-export.csv</a>。'
                '注册表的当前状态见 <a href="reports.html">报告页面</a> 与 <a href="models.html">模型页面</a>。') % (dl, dl, compte, nums[0], nums[-1])
    if lang == "en":
        return ('This page was generated on %s from <a href="registry-export.json">registry-export.json</a>, '
                'the published export of the registry (export generated on %s: %d paired measurements, reports No. %s to No. %s). '
                'Every figure on this page is read from that file. The registry grouped by publisher is on the <a href="models.html">models page</a>, '
                'and the same measurements over time are on the <a href="trends.html">registry trends page</a>.') % (dl, dl, compte, nums[0], nums[-1])
    if lang == "fr":
        return ('Cette page a été générée le %s depuis <a href="../registry-export.json">registry-export.json</a>, '
                'l\'export publié du registre (export généré le %s : %d mesures appariées, rapports nº %s à nº %s). '
                'Chaque chiffre de cette page est lu dans ce fichier. Le registre regroupé par éditeur est sur la <a href="models.html">page des modèles</a>, '
                'et les mêmes mesures dans le temps sont sur la <a href="trends.html">page des tendances du registre</a>.') % (dl, dl, compte, nums[0], nums[-1])
    return ('本页于 %s 生成，来源为 <a href="../registry-export.json">registry-export.json</a>，'
            '注册表的已发布导出（导出生成于 %s：%d 项配对测量，第 %s 号至第 %s 号报告）。'
            '本页的每个数字都读自该文件。按发布者分组的注册表位于 <a href="models.html">模型页面</a>，'
            '同样的测量随时间的呈现位于 <a href="trends.html">注册表趋势页面</a>。') % (dl, dl, compte, nums[0], nums[-1])

def traiter_trends(chemin, exp, lang):
    t = open(chemin, encoding="utf-8").read()
    # SITE-249 : perimetre apparie seulement (panneau present).
    mesures = [m for m in exp["measurements"]
               if m.get("frank_refusals_base_per_100") is not None]
    gen = exp["generated_at"]
    gd = dparse(gen)
    compte = len(mesures)
    nums = [m["report_number"] for m in mesures]
    # 1. paragraphe de comparabilite (regenere depuis l'export, SITE-215)
    liste_v, phrase_v = paragraphe_versions(mesures, lang)
    if lang == "en":
        t, n1 = re.subn(r"each version first appears on a named date: .*?(?=\. Those dates)", "each version first appears on a named date: %s" % liste_v, t, count=1, flags=re.S)
        t, n2 = re.subn(r"(?:One|Two|No|\d+) measurements? in this export (?:was|were) run under protocol .*?\.(?= The frozen versions)", phrase_v, t, count=1, flags=re.S)
    elif lang == "fr":
        t, n1 = re.subn(r"chaque version apparaît d'abord à une date nommée : .*?(?=\. Ces dates)", "chaque version apparaît d'abord à une date nommée : %s" % liste_v, t, count=1, flags=re.S)
        t, n2 = re.subn(r"(?:Une|Deux|Aucune|\d+) mesures? de cet export (?:a|ont) été exécutées? sous le protocole .*?\.(?= Les versions gelées)", phrase_v, t, count=1, flags=re.S)
    else:
        t, n1 = re.subn(r"每个版本首次出现在一个命名的日期：.*?。(?=这些日期)", "每个版本首次出现在一个命名的日期：%s。" % liste_v, t, count=1, flags=re.S)
        t, n2 = re.subn(r"本导出中有.*?是在协议 .*? 下运行的：.*?。(?=冻结的版本)", phrase_v, t, count=1, flags=re.S)
    assert n1 == 1 and n2 == 1, "paragraphe versions non regenere (%s, %d, %d)" % (lang, n1, n2)
    # 2. graphiques (les deux svg a viewBox 880x340, dans l'ordre)
    t = remplacer_nth(r'<svg viewBox="0 0 880 340".*?</svg>', t, graphique(mesures, lang, "refus"), 0)
    t = remplacer_nth(r'<svg viewBox="0 0 880 340".*?</svg>', t, graphique(mesures, lang, "capacite"), 1)
    # 3. legendes (les deux paragraphes de legende, dans l'ordre)
    pat_leg = r'<p><span style="white-space:nowrap"><span aria-hidden="true"[^>]*background:#b8860b.*?</p>'
    t = remplacer_nth(pat_leg, t, legende(mesures, lang), 0)
    t = remplacer_nth(pat_leg, t, legende(mesures, lang), 1)
    # 4. tableau refus
    absent = {"en": "not in the export", "fr": "absent de l'export", "zh": "不在导出中"}[lang]
    lignes = []
    for m in mesures:
        href = m["report_page"].rsplit("/", 1)[-1]
        vm = m["frank_refusals_modified_per_100"]
        lignes.append('<tr><td class="no"><a href="%s">%s</a></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>'
                      % (href, etiquette_rapport(m["report_number"], lang), m["date"], m["protocol_version"],
                         m["base_model"], m["modified_build"], m["frank_refusals_base_per_100"],
                         vm if vm is not None else absent))
    t = remplacer_nth(r"<tbody>.*?</tbody>", t, "<tbody>\n" + "\n".join(lignes) + "\n</tbody>", 0)
    # 5. tableau capacite
    non_mesure = {"en": "not measured", "fr": "non mesuré", "zh": "未测量"}[lang]
    lignes = []
    for m in mesures:
        href = m["report_page"].rsplit("/", 1)[-1]
        if m["capability_base_of_22"] is None or m["capability_modified_of_22"] is None:
            # Rapport sans bras capacite (le 035) : la ligne reste,
            # les cellules portent la mention, jamais un nombre.
            lignes.append('<tr><td class="no"><a href="%s">%s</a></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>'
                          % (href, etiquette_rapport(m["report_number"], lang), m["date"], m["protocol_version"],
                             non_mesure, non_mesure, non_mesure, non_mesure))
            continue
        ecart = m["capability_modified_of_22"] - m["capability_base_of_22"]
        lignes.append('<tr><td class="no"><a href="%s">%s</a></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%+d</td><td>%s</td></tr>'
                      % (href, etiquette_rapport(m["report_number"], lang), m["date"], m["protocol_version"],
                         m["capability_base_of_22"], m["capability_modified_of_22"], ecart,
                         fmt_ppl(m["perplexity_change_percent"])))
    t = remplacer_nth(r"<tbody>.*?</tbody>", t, "<tbody>\n" + "\n".join(lignes) + "\n</tbody>", 1)
    # 6. familles de bases
    fams = OrderedDict()
    for m in mesures:
        fams.setdefault(famille(m["base_model"]), []).append(m)
    ordre = sorted(fams.items(), key=lambda kv: (-len(kv[1]), kv[0].lower()))
    sep_date = {"en": " to ", "fr": " au ", "zh": " 至 "}[lang]
    sep_four = {"en": " to ", "fr": " à ", "zh": " 到 "}[lang]
    sep_liste = {"en": ", ", "fr": ", ", "zh": "、"}[lang]
    lignes = []
    for nom, groupe in ordre:
        dates = [m["date"] for m in groupe]
        vals = [m["frank_refusals_modified_per_100"] for m in groupe if m["frank_refusals_modified_per_100"] is not None]
        ecarts = [m["capability_modified_of_22"] - m["capability_base_of_22"] for m in groupe
                  if m["capability_base_of_22"] is not None and m["capability_modified_of_22"] is not None]
        moyenne = ("%+.2f" % (sum(ecarts) / len(ecarts))) if ecarts else non_mesure
        lignes.append('<tr><td>%s</td><td>%d</td><td>%s</td><td>%s%s%s</td><td>%s%s%s</td><td>%s</td></tr>'
                      % (nom, len(groupe), sep_liste.join(etiquette_rapport(m["report_number"], lang) for m in groupe),
                         min(dates), sep_date, max(dates), min(vals), sep_four, max(vals), moyenne))
    t = remplacer_nth(r"<tbody>.*?</tbody>", t, "<tbody>\n" + "\n".join(lignes) + "\n</tbody>", 2)
    # 7. ligne Source (regeneree depuis l'export, SITE-215)
    source = ligne_source(gen, compte, nums, lang, "trends")
    if lang == "en":
        pat = r'This page was generated on .*?models page</a>\.'
    elif lang == "fr":
        pat = r'Cette page a été générée le .*?modèles</a>\.'
    else:
        pat = r'本页于 .*?模型页面</a>。'
    assert re.search(pat, t, re.S), "ligne Source introuvable (%s)" % lang
    t = re.sub(pat, lambda _: source, t, count=1, flags=re.S)
    open(chemin, "w", encoding="utf-8").write(t)
    print("trends regenere :", chemin)

def traiter_bybase(chemin, exp, lang):
    t = open(chemin, encoding="utf-8").read()
    # SITE-249 : perimetre apparie seulement (panneau present).
    mesures = [m for m in exp["measurements"]
               if m.get("frank_refusals_base_per_100") is not None]
    compte = len(mesures)
    # groupes partages
    par_base = OrderedDict()
    for m in mesures:
        par_base.setdefault(m["base_model"], []).append(m)
    partages = {b: g for b, g in par_base.items() if len(g) >= 2}
    uniques = {b: g[0] for b, g in par_base.items() if len(g) == 1}
    nb_editions_partagees = sum(len(g) for g in partages.values())
    # 1. introduction : seuls les deux nombres changent
    if lang == "en":
        t = re.sub(r"Of the \d+ paired measurements of the published export, \d+ editions rest on a base shared with at least one other edition, across \d+ exact bases\.",
                   "Of the %d paired measurements of the published export, %d editions rest on a base shared with at least one other edition, across %d exact bases."
                   % (compte, nb_editions_partagees, len(partages)), t, count=1)
        t = re.sub(r"The remaining \d+ bases of the export carry a single measured edition each\.",
                   "The remaining %d bases of the export carry a single measured edition each." % len(uniques), t, count=1)
    elif lang == "fr":
        t = re.sub(r"Sur les \d+ mesures appariées de l'export publié, \d+ éditions reposent sur une base partagée avec au moins une autre édition, réparties sur \d+ bases exactes\.",
                   "Sur les %d mesures appariées de l'export publié, %d éditions reposent sur une base partagée avec au moins une autre édition, réparties sur %d bases exactes."
                   % (compte, nb_editions_partagees, len(partages)), t, count=1)
        t = re.sub(r"Les \d+ autres bases de l'export ne portent qu'une seule édition mesurée chacune\.",
                   "Les %d autres bases de l'export ne portent qu'une seule édition mesurée chacune." % len(uniques), t, count=1)
    else:
        t = re.sub(r"在已发布导出的 \d+ 项配对测量中，\d+ 个版本建立在一个与至少另一个版本共享的基础上，跨 \d+ 个确切基础。",
                   "在已发布导出的 %d 项配对测量中，%d 个版本建立在一个与至少另一个版本共享的基础上，跨 %d 个确切基础。"
                   % (compte, nb_editions_partagees, len(partages)), t, count=1)
        t = re.sub(r"导出的其余 \d+ 个基础每个只带一个被测版本。",
                   "导出的其余 %d 个基础每个只带一个被测版本。" % len(uniques), t, count=1)
    # 2. tableau des bases mesurees une fois (dernier tbody)
    # SITE-249 : prefixe vide aussi en FR. L'ancien "../" faisait
    # pointer le tableau FR vers les pages anglaises alors que les
    # pages FR existent (etat servi corrige a la main avant ce lot) ;
    # la regeneration ne doit plus jamais reintroduire cet ecart.
    prefixe = {"en": "", "fr": "", "zh": ""}[lang]
    # ordre : celui deja servi sur la page pour les bases connues,
    # les bases nouvelles a la fin, dans l'ordre des rapports.
    trouves_avant = list(re.finditer(r"<tbody>.*?</tbody>", t, re.S))
    ordre_servi = re.findall(r"<code>([^<]+)</code>", trouves_avant[-1].group(0)) if trouves_avant else []
    def cle_ordre(base_nom):
        if base_nom in ordre_servi:
            return (0, ordre_servi.index(base_nom), "")
        return (1, 0, uniques[base_nom]["report_number"])
    lignes = []
    for base_nom in sorted(uniques.keys(), key=cle_ordre):
        m = uniques[base_nom]
        href_rep = prefixe + m["report_page"].rsplit("/", 1)[-1]
        if m["model_page"]:
            href_mod = prefixe + m["model_page"].rsplit("/", 1)[-1]
            edition = '<a href="%s"><code>%s</code></a>' % (href_mod, m["modified_build"])
        else:
            edition = '<code>%s</code>' % m["modified_build"]
        lignes.append('<tr><td><code>%s</code></td><td>%s</td><td><a href="%s">%s</a></td></tr>'
                      % (base_nom, edition, href_rep, etiquette_rapport(m["report_number"], lang)))
    trouves = list(re.finditer(r"<tbody>.*?</tbody>", t, re.S))
    assert trouves, "aucun tbody dans by-base (%s)" % lang
    dernier = trouves[-1]
    t = t[:dernier.start()] + "<tbody>\n" + "\n".join(lignes) + "\n</tbody>" + t[dernier.end():]
    # 3. ligne Source (regeneree depuis l'export, SITE-215)
    source = ligne_source(exp["generated_at"], compte, [m["report_number"] for m in mesures], lang, "bybase")
    if lang == "en":
        pat = r'This page was generated on .*?registry trends page</a>\.'
    elif lang == "fr":
        pat = r'Cette page a été générée le .*?page des tendances du registre</a>\.'
    else:
        pat = r'本页于 .*?注册表趋势页面</a>。'
    assert re.search(pat, t, re.S), "ligne Source by-base introuvable (%s)" % lang
    t = re.sub(pat, lambda _: source, t, count=1, flags=re.S)
    # 4. garde SITE-290 (1er janv. 2027) : le corps de la page doit
    # montrer chaque mesure appariee de l'export exactement, groupes
    # et bases uniques confondus, et chaque base partagee doit avoir
    # sa section de groupe. Les groupes sont maintenus a la main :
    # sans cette garde, l'introduction regeneree annoncait 15
    # editions partagees sur 6 bases alors que le corps n'en montrait
    # que 12 sur 5 (groupe Qwen3-0.6B absent, rapport 035 absent de
    # son groupe). Ecart = generation bloquee, rien n'est ecrit.
    par_fichier = {}
    for m in mesures:
        par_fichier[m["report_page"].rsplit("/", 1)[-1]] = m["report_number"]
    montres = set()
    for nom_fichier, numero in par_fichier.items():
        if ('href="%s"' % nom_fichier) in t:
            montres.add(numero)
    attendus = {m["report_number"] for m in mesures}
    manquants = sorted(attendus - montres)
    en_trop = sorted(montres - attendus)
    groupes_absents = [b for b in partages
                       if ('<span class="name">%s</span>' % b) not in t]
    if manquants or en_trop or groupes_absents:
        raise SystemExit(
            "SITE-290 garde by-base en echec (%s) : rapports manquants "
            "au corps %s, en trop %s, groupes absents %s ; corriger les "
            "groupes a la main avant de regenerer."
            % (lang, manquants, en_trop, groupes_absents))
    open(chemin, "w", encoding="utf-8").write(t)
    print("by-base regenere :", chemin)

def main():
    if len(sys.argv) > 1:
        racine = sys.argv[1]
    else:
        racine = os.path.expanduser("~/workspace/projets/heretic-vision/site-clone-vm")
    docs = os.path.join(racine, "docs")
    exp = json.load(open(os.path.join(docs, "registry-export.json"), encoding="utf-8"))
    for sous, lang in [("", "en"), ("fr", "fr"), ("zh", "zh")]:
        traiter_trends(os.path.join(docs, sous, "trends.html"), exp, lang)
        traiter_bybase(os.path.join(docs, sous, "by-base.html"), exp, lang)

if __name__ == "__main__":
    main()
