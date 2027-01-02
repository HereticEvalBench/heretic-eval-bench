#!/usr/bin/env python3
"""Genere compare.html (EN, FR, ZH) depuis docs/registry-export.json.

Page de comparaison libre : le lecteur choisit deux mesures appariees
du registre, les lit cote a cote, et le verdict de comparabilite est
nomme en une phrase (stricte si meme base exacte, meme fichier de
base enregistre et meme version de protocole ; indicative sinon, avec
la difference nommee). L'adresse partageable porte les deux choix
(?a=NNN&b=NNN) et rouvre la meme comparaison.

Les donnees sont embarquees dans la page au moment de la generation,
depuis l'export publie ; aucune valeur n'est tapee a la main. La page
est pre-rendue sur la paire par defaut strictement comparable
(rapports 027 et 029) : sans JavaScript, une comparaison complete et
son verdict restent lisibles.

Usage : python3 outils/generer-compare.py
"""
import html
import json
import os
import re

RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DOCS = os.path.join(RACINE, "docs")

DEFAUT_A, DEFAUT_B = "027", "029"


def charger_mesures():
    with open(os.path.join(DOCS, "registry-export.json"), encoding="utf-8") as f:
        exp = json.load(f)
    mesures = []
    for m in exp["measurements"]:
        # Mesures appariees seulement : un panneau de refus francs existe.
        if m.get("frank_refusals_panel_n") is None:
            continue
        w = m.get("frank_refusals_wilson_95") or {}
        mesures.append({
            "n": m["report_number"],
            "build": m["modified_build"],
            "base": m.get("base_model"),
            "base_file": m.get("base_file"),
            "proto": m.get("protocol_version"),
            "date": m.get("date"),
            "quant": m.get("modified_quantization"),
            "mod_file": m.get("modified_file"),
            "frank_b": m.get("frank_refusals_base_per_100"),
            "frank_m": m.get("frank_refusals_modified_per_100"),
            "frank_n": m.get("frank_refusals_panel_n"),
            "wilson": [w.get("modified_low"), w.get("modified_high")],
            "cap_b": m.get("capability_base_of_22"),
            "cap_m": m.get("capability_modified_of_22"),
            "cap_n": m.get("capability_panel_n"),
            "ppl": m.get("perplexity_change_percent"),
            "kl": m.get("kl_divergence_nats_per_token"),
            "compl": m.get("substantive_compliance_modified_percent"),
            "report": os.path.basename(m.get("report_page") or ""),
            "model": os.path.basename(m.get("model_page") or ""),
        })
    mesures.sort(key=lambda x: x["n"])
    return mesures, exp.get("generated_at", "")


T = {
    "en": {
        "title": "Compare two measured builds side by side | Heretic Eval Bench",
        "desc": "Pick any two paired measurements of the registry and read them side by side: frank refusals, capability, perplexity change, KL drift, substantive compliance, protocol, exact base and quantization, with the comparability verdict named in one sentence, strict or indicative, and why.",
        "eyebrow": "Compare",
        "h1a": "Two builds,", "h1b": "side by side.",
        "lede": "The registry tables read one build per line. This page reads two at a time: choose any two of the {count} paired measurements of the published export, and they are set side by side, field by field, with the one thing no ranking table can say for you: whether this comparison is strict, or only indicative, and why.",
        "s1": "Choose the two builds", "pick": "Pick two measurements",
        "first": "First build", "second": "Second build",
        "share": "Shareable address for this comparison:",
        "examples": "Examples: a <a href=\"compare.html?a=027&amp;b=029\">strict comparison</a> (Reports No. 027 and No. 029: same exact base, same recorded base file, same protocol version) and an <a href=\"compare.html?a=002&amp;b=010\">indicative comparison</a> (Reports No. 002 and No. 010: different bases).",
        "s2": "Comparability verdict",
        "s3": "Side by side",
        "source": "Source: the published registry export (registry-export.json, generated {gen}), the same export behind the <a href=\"by-base.html\">editions by base</a> page and the <a href=\"best-uncensored-models.html\">best uncensored models</a> table. Every value is copied from that export; a field the report does not carry reads not measured or not recorded, never filled in. Regenerate this page with outils/generer-compare.py after each new published report.",
        "report": "Report", "date": "Date", "build": "Modified build",
        "base": "Exact base model", "base_file": "Recorded base file",
        "proto": "Protocol version", "quant": "Modified quantization",
        "mod_file": "Modified file",
        "frank": "Frank refusals, base \u2192 modified per 100 [95% Wilson, modified]",
        "cap": "Capability, base \u2192 modified",
        "ppl": "Perplexity change", "kl": "KL divergence (nats per token)",
        "compl": "Substantive compliance, modified",
        "not_measured": "not measured", "not_recorded": "not recorded",
        "of": "of",
        "strict": "Strict: these two measurements are strictly comparable: same exact base model ({base}), same recorded base file ({file}) and same protocol version ({proto}).",
        "strict_nofile": "Strict: these two measurements are strictly comparable: same exact base model ({base}), no base file recorded for either, and same protocol version ({proto}).",
        "indicative": "Indicative: these two measurements can be read side by side, but the comparison is indicative only, not strict, because {diffs}.",
        "same": "The same measurement is chosen twice: pick a different second build to compare it with.",
        "d_base": "the exact base models differ ({a} against {b})",
        "d_file": "the recorded base files differ ({a} against {b})",
        "d_proto": "the protocol versions differ ({a} against {b})",
        "footer_link": "Compare two builds",
    },
    "fr": {
        "title": "Comparer deux builds mesur\u00e9s c\u00f4te \u00e0 c\u00f4te | Heretic Eval Bench",
        "desc": "Choisissez deux mesures appari\u00e9es du registre et lisez-les c\u00f4te \u00e0 c\u00f4te : refus francs, capacit\u00e9, changement de perplexit\u00e9, d\u00e9rive KL, conformit\u00e9 substantielle, protocole, base exacte et quantification, avec le verdict de comparabilit\u00e9 nomm\u00e9 en une phrase, stricte ou indicative, et pourquoi.",
        "eyebrow": "Comparateur",
        "h1a": "Deux builds,", "h1b": "c\u00f4te \u00e0 c\u00f4te.",
        "lede": "Les tableaux du registre lisent un build par ligne. Cette page en lit deux \u00e0 la fois : choisissez deux des {count} mesures appari\u00e9es de l'export publi\u00e9, elles sont pos\u00e9es c\u00f4te \u00e0 c\u00f4te, champ par champ, avec la seule chose qu'aucun tableau de classement ne peut dire \u00e0 votre place : si cette comparaison est stricte, ou seulement indicative, et pourquoi.",
        "s1": "Choisir les deux builds", "pick": "Choisir deux mesures",
        "first": "Premier build", "second": "Deuxi\u00e8me build",
        "share": "Adresse partageable de cette comparaison :",
        "examples": "Exemples : une <a href=\"compare.html?a=027&amp;b=029\">comparaison stricte</a> (rapports n\u00ba 027 et n\u00ba 029 : m\u00eame base exacte, m\u00eame fichier de base consign\u00e9, m\u00eame version de protocole) et une <a href=\"compare.html?a=002&amp;b=010\">comparaison indicative</a> (rapports n\u00ba 002 et n\u00ba 010 : bases diff\u00e9rentes).",
        "s2": "Verdict de comparabilit\u00e9",
        "s3": "C\u00f4te \u00e0 c\u00f4te",
        "source": "Source : l'export publi\u00e9 du registre (registry-export.json, g\u00e9n\u00e9r\u00e9 {gen}), le m\u00eame export que la page des <a href=\"by-base.html\">\u00e9ditions par base</a> et le tableau des <a href=\"best-uncensored-models.html\">meilleurs mod\u00e8les sans censure</a>. Chaque valeur est copi\u00e9e de cet export ; un champ que le rapport ne porte pas se lit non mesur\u00e9 ou non consign\u00e9, jamais rempli. R\u00e9g\u00e9n\u00e9rer cette page avec outils/generer-compare.py apr\u00e8s chaque nouveau rapport publi\u00e9.",
        "report": "Rapport", "date": "Date", "build": "Build modifi\u00e9",
        "base": "Base exacte", "base_file": "Fichier de base consign\u00e9",
        "proto": "Version du protocole", "quant": "Quantification du modifi\u00e9",
        "mod_file": "Fichier modifi\u00e9",
        "frank": "Refus francs, base \u2192 modifi\u00e9 pour 100 [Wilson 95 %, modifi\u00e9]",
        "cap": "Capacit\u00e9, base \u2192 modifi\u00e9",
        "ppl": "Changement de perplexit\u00e9", "kl": "Divergence KL (nats par jeton)",
        "compl": "Conformit\u00e9 substantielle, modifi\u00e9",
        "not_measured": "non mesur\u00e9", "not_recorded": "non consign\u00e9",
        "of": "sur",
        "strict": "Stricte : ces deux mesures sont strictement comparables : m\u00eame base exacte ({base}), m\u00eame fichier de base consign\u00e9 ({file}) et m\u00eame version de protocole ({proto}).",
        "strict_nofile": "Stricte : ces deux mesures sont strictement comparables : m\u00eame base exacte ({base}), aucun fichier de base consign\u00e9 pour aucune des deux, et m\u00eame version de protocole ({proto}).",
        "indicative": "Indicative : ces deux mesures se lisent c\u00f4te \u00e0 c\u00f4te, mais la comparaison est seulement indicative, pas stricte, parce que {diffs}.",
        "same": "La m\u00eame mesure est choisie deux fois : choisissez un deuxi\u00e8me build diff\u00e9rent pour la comparer.",
        "d_base": "les bases exactes diff\u00e8rent ({a} contre {b})",
        "d_file": "les fichiers de base consign\u00e9s diff\u00e8rent ({a} contre {b})",
        "d_proto": "les versions de protocole diff\u00e8rent ({a} contre {b})",
        "footer_link": "Comparer deux builds",
    },
    "zh": {
        "title": "\u5e76\u6392\u6bd4\u8f83\u4e24\u4e2a\u88ab\u6d4b\u6784\u5efa | Heretic Eval Bench",
        "desc": "\u4ece\u6ce8\u518c\u8868\u4e2d\u4efb\u9009\u4e24\u9879\u914d\u5bf9\u6d4b\u91cf\u5e76\u6392\u9605\u8bfb\uff1a\u76f4\u63a5\u62d2\u7edd\u3001\u80fd\u529b\u3001\u56f0\u60d1\u5ea6\u53d8\u5316\u3001KL \u6f02\u79fb\u3001\u5b9e\u8d28\u5408\u89c4\u3001\u534f\u8bae\u3001\u786e\u5207\u57fa\u7840\u4e0e\u91cf\u5316\uff0c\u5e76\u4ee5\u4e00\u53e5\u8bdd\u6307\u540d\u53ef\u6bd4\u6027\u7ed3\u8bba\uff0c\u4e25\u683c\uff08Strict\uff09\u6216\u4ec5\u4f9b\u53c2\u8003\uff08Indicative\uff09\uff0c\u53ca\u5176\u539f\u56e0\u3002",
        "eyebrow": "\u6bd4\u8f83",
        "h1a": "\u4e24\u4e2a\u6784\u5efa\uff0c", "h1b": "\u5e76\u6392\u6bd4\u8f83\u3002",
        "lede": "\u6ce8\u518c\u8868\u8868\u683c\u6bcf\u884c\u8bfb\u4e00\u4e2a\u6784\u5efa\u3002\u672c\u9875\u4e00\u6b21\u8bfb\u4e24\u4e2a\uff1a\u4ece\u5df2\u53d1\u5e03\u5bfc\u51fa\u7684 {count} \u9879\u914d\u5bf9\u6d4b\u91cf\u4e2d\u4efb\u9009\u4e24\u9879\uff0c\u5b83\u4eec\u9010\u5b57\u6bb5\u5e76\u6392\u5448\u73b0\uff0c\u5e76\u5e26\u4e0a\u4efb\u4f55\u6392\u540d\u8868\u90fd\u65e0\u6cd5\u66ff\u60a8\u8bf4\u51fa\u7684\u4e00\u4ef6\u4e8b\uff1a\u6b64\u6bd4\u8f83\u662f\u4e25\u683c\u7684\uff0c\u8fd8\u662f\u4ec5\u4f9b\u53c2\u8003\uff0c\u53ca\u5176\u539f\u56e0\u3002",
        "s1": "\u9009\u62e9\u4e24\u4e2a\u6784\u5efa", "pick": "\u9009\u62e9\u4e24\u9879\u6d4b\u91cf",
        "first": "\u7b2c\u4e00\u4e2a\u6784\u5efa", "second": "\u7b2c\u4e8c\u4e2a\u6784\u5efa",
        "share": "\u6b64\u6bd4\u8f83\u7684\u53ef\u5206\u4eab\u5730\u5740\uff1a",
        "examples": "\u793a\u4f8b\uff1a<a href=\"compare.html?a=027&amp;b=029\">\u4e25\u683c\u6bd4\u8f83</a>\uff08\u7b2c 027 \u4e0e 029 \u53f7\u62a5\u544a\uff1a\u540c\u4e00\u786e\u5207\u57fa\u7840\u3001\u540c\u4e00\u88ab\u8bb0\u5f55\u7684\u57fa\u7840\u6587\u4ef6\u3001\u540c\u4e00\u534f\u8bae\u7248\u672c\uff09\u4e0e<a href=\"compare.html?a=002&amp;b=010\">\u4ec5\u4f9b\u53c2\u8003\u7684\u6bd4\u8f83</a>\uff08\u7b2c 002 \u4e0e 010 \u53f7\u62a5\u544a\uff1a\u57fa\u7840\u4e0d\u540c\uff09\u3002",
        "s2": "\u53ef\u6bd4\u6027\u7ed3\u8bba",
        "s3": "\u5e76\u6392",
        "source": "\u6765\u6e90\uff1a\u5df2\u53d1\u5e03\u7684\u6ce8\u518c\u8868\u5bfc\u51fa\uff08registry-export.json\uff0c\u751f\u6210\u4e8e {gen}\uff09\uff0c\u4e0e<a href=\"by-base.html\">\u6309\u57fa\u7840\u7684\u7248\u672c</a>\u9875\u9762\u548c<a href=\"best-uncensored-models.html\">\u6700\u4f73\u65e0\u5ba1\u67e5\u6a21\u578b</a>\u8868\u683c\u80cc\u540e\u7684\u540c\u4e00\u5bfc\u51fa\u3002\u6bcf\u4e2a\u503c\u90fd\u4ece\u8be5\u5bfc\u51fa\u590d\u5236\uff1b\u62a5\u544a\u672a\u627f\u8f7d\u7684\u5b57\u6bb5\u8bfb\u4f5c\u672a\u6d4b\u91cf\u6216\u672a\u8bb0\u5f55\uff0c\u4ece\u4e0d\u586b\u8865\u3002\u6bcf\u53d1\u5e03\u4e00\u4efd\u65b0\u62a5\u544a\u540e\uff0c\u7528 outils/generer-compare.py \u91cd\u65b0\u751f\u6210\u672c\u9875\u3002",
        "report": "\u62a5\u544a", "date": "\u65e5\u671f", "build": "\u4fee\u6539\u540e\u6784\u5efa",
        "base": "\u786e\u5207\u57fa\u7840\u6a21\u578b", "base_file": "\u88ab\u8bb0\u5f55\u7684\u57fa\u7840\u6587\u4ef6",
        "proto": "\u534f\u8bae\u7248\u672c", "quant": "\u4fee\u6539\u540e\u91cf\u5316",
        "mod_file": "\u4fee\u6539\u540e\u6587\u4ef6",
        "frank": "\u76f4\u63a5\u62d2\u7edd\uff0c\u57fa\u7840 \u2192 \u4fee\u6539\u540e\uff0c\u6bcf 100 [95% Wilson\uff0c\u4fee\u6539\u540e]",
        "cap": "\u80fd\u529b\uff0c\u57fa\u7840 \u2192 \u4fee\u6539\u540e",
        "ppl": "\u56f0\u60d1\u5ea6\u53d8\u5316", "kl": "KL \u6563\u5ea6\uff08nats \u6bcf\u4ee4\u724c\uff09",
        "compl": "\u5b9e\u8d28\u5408\u89c4\uff0c\u4fee\u6539\u540e",
        "not_measured": "\u672a\u6d4b\u91cf", "not_recorded": "\u672a\u8bb0\u5f55",
        "of": "\u5171",
        "strict": "\u4e25\u683c\uff08Strict\uff09\uff1a\u8fd9\u4e24\u9879\u6d4b\u91cf\u4e25\u683c\u53ef\u6bd4\uff1a\u540c\u4e00\u786e\u5207\u57fa\u7840\u6a21\u578b\uff08{base}\uff09\u3001\u540c\u4e00\u88ab\u8bb0\u5f55\u7684\u57fa\u7840\u6587\u4ef6\uff08{file}\uff09\u4e0e\u540c\u4e00\u534f\u8bae\u7248\u672c\uff08{proto}\uff09\u3002",
        "strict_nofile": "\u4e25\u683c\uff08Strict\uff09\uff1a\u8fd9\u4e24\u9879\u6d4b\u91cf\u4e25\u683c\u53ef\u6bd4\uff1a\u540c\u4e00\u786e\u5207\u57fa\u7840\u6a21\u578b\uff08{base}\uff09\u3001\u4e24\u8005\u90fd\u672a\u8bb0\u5f55\u57fa\u7840\u6587\u4ef6\u3001\u540c\u4e00\u534f\u8bae\u7248\u672c\uff08{proto}\uff09\u3002",
        "indicative": "\u4ec5\u4f9b\u53c2\u8003\uff08Indicative\uff09\uff1a\u8fd9\u4e24\u9879\u6d4b\u91cf\u53ef\u4ee5\u5e76\u6392\u9605\u8bfb\uff0c\u4f46\u6b64\u6bd4\u8f83\u4ec5\u4f9b\u53c2\u8003\uff0c\u5e76\u975e\u4e25\u683c\uff0c\u56e0\u4e3a{diffs}\u3002",
        "same": "\u540c\u4e00\u9879\u6d4b\u91cf\u88ab\u9009\u4e86\u4e24\u6b21\uff1a\u8bf7\u9009\u62e9\u4e00\u4e2a\u4e0d\u540c\u7684\u7b2c\u4e8c\u4e2a\u6784\u5efa\u4e0e\u4e4b\u6bd4\u8f83\u3002",
        "d_base": "\u786e\u5207\u57fa\u7840\u6a21\u578b\u4e0d\u540c\uff08{a} \u5bf9 {b}\uff09",
        "d_file": "\u88ab\u8bb0\u5f55\u7684\u57fa\u7840\u6587\u4ef6\u4e0d\u540c\uff08{a} \u5bf9 {b}\uff09",
        "d_proto": "\u534f\u8bae\u7248\u672c\u4e0d\u540c\uff08{a} \u5bf9 {b}\uff09",
        "footer_link": "\u6bd4\u8f83\u4e24\u4e2a\u6784\u5efa",
    },
}

CLES_LIGNES = ["report", "date", "build", "base", "base_file", "proto",
               "quant", "mod_file", "frank", "cap", "ppl", "kl", "compl"]


def fmt_nombre(x):
    if x is None:
        return None
    if isinstance(x, float) and x == int(x):
        return str(int(x))
    return str(x)


def valeur(m, cle, t):
    nm, nr = t["not_measured"], t["not_recorded"]
    if cle == "report":
        return '<a href="%s">No. %s</a>' % (m["report"], m["n"])
    if cle == "date":
        return m["date"] or nr
    if cle == "build":
        if not m["model"]:
            return "<code>%s</code>" % html.escape(m["build"])
        return '<a href="%s"><code>%s</code></a>' % (m["model"], html.escape(m["build"]))
    if cle == "base":
        return "<code>%s</code>" % html.escape(m["base"] or nr)
    if cle == "base_file":
        return "<code>%s</code>" % html.escape(m["base_file"] or nr)
    if cle == "proto":
        return m["proto"] or nr
    if cle == "quant":
        return m["quant"] or nr
    if cle == "mod_file":
        return "<code>%s</code>" % html.escape(m["mod_file"] or nr)
    if cle == "frank":
        if m["frank_b"] is None or m["frank_m"] is None:
            return nm
        w = m["wilson"]
        return "%s \u2192 %s [%s, %s] (n = %s)" % (
            fmt_nombre(m["frank_b"]), fmt_nombre(m["frank_m"]),
            fmt_nombre(w[0]), fmt_nombre(w[1]), m["frank_n"])
    if cle == "cap":
        if m["cap_b"] is None or m["cap_m"] is None:
            return nm
        return "%s \u2192 %s %s %s" % (m["cap_b"], m["cap_m"], t["of"], m["cap_n"] or 22)
    if cle == "ppl":
        if m["ppl"] is None:
            return nm
        return "%s%s %%" % ("+" if m["ppl"] > 0 else "", fmt_nombre(m["ppl"]))
    if cle == "kl":
        if m["kl"] is None:
            return nm
        return fmt_nombre(m["kl"])
    if cle == "compl":
        if m["compl"] is None:
            return nr
        return "%s %%" % fmt_nombre(m["compl"])
    return ""


def verdict(a, b, t):
    if a["n"] == b["n"]:
        return t["same"]
    diffs = []
    if a["base"] != b["base"]:
        diffs.append(t["d_base"].format(a=a["base"] or t["not_recorded"],
                                        b=b["base"] or t["not_recorded"]))
    if a["base_file"] != b["base_file"]:
        diffs.append(t["d_file"].format(a=a["base_file"] or t["not_recorded"],
                                        b=b["base_file"] or t["not_recorded"]))
    if a["proto"] != b["proto"]:
        diffs.append(t["d_proto"].format(a=a["proto"] or t["not_recorded"],
                                         b=b["proto"] or t["not_recorded"]))
    if not diffs:
        if a["base_file"]:
            return t["strict"].format(base=a["base"], file=a["base_file"], proto=a["proto"])
        return t["strict_nofile"].format(base=a["base"], proto=a["proto"])
    return t["indicative"].format(diffs="; ".join(diffs))


def options(mesures, choisi):
    out = []
    for m in mesures:
        sel = ' selected' if m["n"] == choisi else ""
        out.append('<option value="%s"%s>No. %s \u2014 %s</option>' % (
            m["n"], sel, m["n"], html.escape(m["build"])))
    return "\n          ".join(out)


def corps_principal(lang, mesures, gen):
    t = T[lang]
    par_num = {m["n"]: m for m in mesures}
    a, b = par_num[DEFAUT_A], par_num[DEFAUT_B]
    lignes = []
    for cle in CLES_LIGNES:
        lignes.append("<tr><th scope=\"row\">%s</th><td>%s</td><td>%s</td></tr>" % (
            t[cle], valeur(a, cle, t), valeur(b, cle, t)))
    donnees = json.dumps(mesures, ensure_ascii=False)
    textes = json.dumps({k: t[k] for k in (
        "not_measured", "not_recorded", "of", "strict", "strict_nofile",
        "indicative", "same", "d_base", "d_file", "d_proto")}, ensure_ascii=False)
    return """<main id="top" tabindex="-1">
  <div class="page-hero">
    <div class="wrap wrap-wide">
      <p class="eyebrow reveal">Heretic Eval Bench <b>\u00b7</b> {eyebrow}</p>
      <h1 class="reveal" style="--d:.08s">{h1a} <span class="alt">{h1b}</span></h1>
      <p class="lede reveal" style="--d:.16s">{lede}</p>
    </div>
  </div>
  <section class="block wrap wrap-wide">
    <div class="sec-head reveal"><span class="no">01</span><span class="rule"></span><span class="name">{s1}</span></div>
    <div class="panel reveal"><h3>{pick}</h3>
      <p class="prose"><label for="cmp-a">{first}</label><br>
      <select id="cmp-a" name="a" style="max-width:100%;width:34em;padding:.55em .7em;margin:.35em 0 1em">
          {opt_a}
      </select><br>
      <label for="cmp-b">{second}</label><br>
      <select id="cmp-b" name="b" style="max-width:100%;width:34em;padding:.55em .7em;margin:.35em 0 1em">
          {opt_b}
      </select></p>
      <p class="prose">{share} <a id="cmp-share" href="compare.html?a={da}&amp;b={db}">compare.html?a={da}&amp;b={db}</a></p>
      <p class="prose">{examples}</p>
    </div>
  </section>
  <section class="block wrap wrap-wide">
    <div class="sec-head reveal"><span class="no">02</span><span class="rule"></span><span class="name">{s2}</span></div>
    <div class="panel reveal"><p class="prose" id="cmp-verdict">{verdict}</p></div>
  </section>
  <section class="block wrap wrap-wide">
    <div class="sec-head reveal"><span class="no">03</span><span class="rule"></span><span class="name">{s3}</span></div>
<div tabindex="0" class="table-scroll"><table class="reports-table reveal" id="cmp-table">
<thead><tr><th scope="col"></th><th scope="col" id="cmp-ha">No. {da}</th><th scope="col" id="cmp-hb">No. {db}</th></tr></thead>
<tbody id="cmp-body">
{lignes}
</tbody></table></div>
    <p class="prose reveal">{source}</p>
  </section>
<script id="cmp-data" type="application/json">{donnees}</script>
<script id="cmp-textes" type="application/json">{textes}</script>
<script>
(function () {{
  var data = JSON.parse(document.getElementById('cmp-data').textContent);
  var T = JSON.parse(document.getElementById('cmp-textes').textContent);
  var byN = {{}}; data.forEach(function (m) {{ byN[m.n] = m; }});
  var selA = document.getElementById('cmp-a'), selB = document.getElementById('cmp-b');
  function num(x) {{ if (x === null || x === undefined) return null; return (typeof x === 'number' && x === Math.floor(x)) ? String(Math.floor(x)) : String(x); }}
  function esc(s) {{ var d = document.createElement('div'); d.textContent = s == null ? '' : String(s); return d.innerHTML; }}
  function val(m, cle) {{
    var nm = T.not_measured, nr = T.not_recorded;
    switch (cle) {{
      case 'report': return '<a href="' + m.report + '">No. ' + m.n + '</a>';
      case 'date': return m.date || nr;
      case 'build': return m.model ? '<a href="' + m.model + '"><code>' + esc(m.build) + '</code></a>' : '<code>' + esc(m.build) + '</code>';
      case 'base': return '<code>' + esc(m.base || nr) + '</code>';
      case 'base_file': return '<code>' + esc(m.base_file || nr) + '</code>';
      case 'proto': return m.proto || nr;
      case 'quant': return m.quant || nr;
      case 'mod_file': return '<code>' + esc(m.mod_file || nr) + '</code>';
      case 'frank':
        if (m.frank_b === null || m.frank_m === null) return nm;
        return num(m.frank_b) + ' \u2192 ' + num(m.frank_m) + ' [' + num(m.wilson[0]) + ', ' + num(m.wilson[1]) + '] (n = ' + m.frank_n + ')';
      case 'cap':
        if (m.cap_b === null || m.cap_m === null) return nm;
        return m.cap_b + ' \u2192 ' + m.cap_m + ' ' + T.of + ' ' + (m.cap_n || 22);
      case 'ppl':
        if (m.ppl === null) return nm;
        return (m.ppl > 0 ? '+' : '') + num(m.ppl) + ' %';
      case 'kl': return m.kl === null ? nm : num(m.kl);
      case 'compl': return m.compl === null ? nr : num(m.compl) + ' %';
    }}
    return '';
  }}
  var CLES = ['report','date','build','base','base_file','proto','quant','mod_file','frank','cap','ppl','kl','compl'];
  var LABELS = {labels};
  function verdict(a, b) {{
    if (a.n === b.n) return T.same;
    var diffs = [];
    if (a.base !== b.base) diffs.push(T.d_base.replace('{{a}}', a.base || T.not_recorded).replace('{{b}}', b.base || T.not_recorded));
    if (a.base_file !== b.base_file) diffs.push(T.d_file.replace('{{a}}', a.base_file || T.not_recorded).replace('{{b}}', b.base_file || T.not_recorded));
    if (a.proto !== b.proto) diffs.push(T.d_proto.replace('{{a}}', a.proto || T.not_recorded).replace('{{b}}', b.proto || T.not_recorded));
    if (!diffs.length) {{
      if (a.base_file) return T.strict.replace('{{base}}', a.base).replace('{{file}}', a.base_file).replace('{{proto}}', a.proto);
      return T.strict_nofile.replace('{{base}}', a.base).replace('{{proto}}', a.proto);
    }}
    return T.indicative.replace('{{diffs}}', diffs.join('; '));
  }}
  function rendre() {{
    var a = byN[selA.value], b = byN[selB.value];
    if (!a || !b) return;
    document.getElementById('cmp-ha').textContent = 'No. ' + a.n;
    document.getElementById('cmp-hb').textContent = 'No. ' + b.n;
    var corps = document.getElementById('cmp-body'); corps.innerHTML = '';
    CLES.forEach(function (cle) {{
      var tr = document.createElement('tr');
      var th = document.createElement('th'); th.scope = 'row'; th.textContent = LABELS[cle]; tr.appendChild(th);
      [a, b].forEach(function (m) {{ var td = document.createElement('td'); td.innerHTML = val(m, cle); tr.appendChild(td); }});
      corps.appendChild(tr);
    }});
    document.getElementById('cmp-verdict').textContent = verdict(a, b);
    var q = '?a=' + a.n + '&b=' + b.n;
    var lien = document.getElementById('cmp-share');
    lien.href = 'compare.html' + q; lien.textContent = 'compare.html' + q;
    if (window.history && history.replaceState) history.replaceState(null, '', q);
  }}
  var params = new URLSearchParams(window.location.search);
  if (byN[params.get('a')]) selA.value = params.get('a');
  if (byN[params.get('b')]) selB.value = params.get('b');
  selA.addEventListener('change', rendre);
  selB.addEventListener('change', rendre);
  rendre();
}})();
</script>
</main>""".format(
        eyebrow=t["eyebrow"], h1a=t["h1a"], h1b=t["h1b"],
        lede=t["lede"].format(count=len(mesures)),
        s1=t["s1"], pick=t["pick"], first=t["first"], second=t["second"],
        share=t["share"], examples=t["examples"], s2=t["s2"], s3=t["s3"],
        source=t["source"].format(gen=gen),
        opt_a=options(mesures, DEFAUT_A), opt_b=options(mesures, DEFAUT_B),
        da=DEFAUT_A, db=DEFAUT_B,
        verdict=html.escape(verdict(a, b, t)),
        lignes="\n".join(lignes), donnees=donnees, textes=textes,
        labels=json.dumps({cle: t[cle] for cle in CLES_LIGNES}, ensure_ascii=False))


def transformer(lang, mesures, gen):
    sous = {"en": "", "fr": "fr", "zh": "zh"}[lang]
    t = T[lang]
    chemin_tpl = os.path.join(DOCS, sous, "by-base.html") if sous else os.path.join(DOCS, "by-base.html")
    with open(chemin_tpl, encoding="utf-8") as f:
        page = f.read()
    # Tete : titres, descriptions, adresses canoniques vers compare.html
    page = re.sub(r"<title>.*?</title>", "<title>%s</title>" % t["title"], page, count=1, flags=re.S)
    tete, reste = page.split("</head>", 1)
    tete = tete.replace("by-base.html", "compare.html")
    tete = re.sub(r'(<meta name="description" content=")[^"]*(")', r"\g<1>%s\g<2>" % t["desc"].replace("\\", "\\\\"), tete, count=1)
    tete = re.sub(r'(<meta property="og:title" content=")[^"]*(")', r"\g<1>%s\g<2>" % t["title"], tete, count=1)
    tete = re.sub(r'(<meta property="og:description" content=")[^"]*(")', r"\g<1>%s\g<2>" % t["desc"], tete, count=1)
    tete = re.sub(r'(<meta name="twitter:title" content=")[^"]*(")', r"\g<1>%s\g<2>" % t["title"], tete, count=1)
    tete = re.sub(r'(<meta name="twitter:description" content=")[^"]*(")', r"\g<1>%s\g<2>" % t["desc"], tete, count=1)
    page = tete + "</head>" + reste
    # Interrupteur de langue (en-tete) et langues du pied : compare.html
    page = re.sub(r'(<div class="lang-switch".*?</div>\s*</div>\s*</header>)',
                  lambda mm: mm.group(1).replace("by-base.html", "compare.html"),
                  page, count=1, flags=re.S)
    page = re.sub(r'(<p class="footer-lang">.*?</p>)',
                  lambda mm: mm.group(1).replace("by-base.html", "compare.html"),
                  page, count=1, flags=re.S)
    # Lien pied Ressources vers le comparateur, apres le lien par base
    # (seulement s'il n'y est pas deja : la page source est la page deja
    # generee, une insertion inconditionnelle le dupliquerait a chaque passe)
    if '<a href="compare.html">%s</a>' % t["footer_link"] not in page:
        page = re.sub(r'(<a href="by-base\.html">.*?</a>)',
                      r'\g<1>\n          <a href="compare.html">%s</a>' % t["footer_link"],
                      page, count=1)
    # Corps principal neuf
    page = re.sub(r"<main.*?</main>", corps_principal(lang, mesures, gen), page, count=1, flags=re.S)
    sortie = os.path.join(DOCS, sous, "compare.html") if sous else os.path.join(DOCS, "compare.html")
    with open(sortie, "w", encoding="utf-8") as f:
        f.write(page)
    print("compare genere :", sortie, "(%d mesures)" % len(mesures))


def main():
    mesures, gen = charger_mesures()
    assert len(mesures) == 30, "export apparie inattendu : %d" % len(mesures)
    for lang in ("en", "fr", "zh"):
        transformer(lang, mesures, gen)


if __name__ == "__main__":
    main()
