#!/usr/bin/env python3
"""SITE-46 : quantification, taille de fichier et palier memoire.

Lit la source unique (docs/registry-export.json) et l'instantane des
tailles lu a la source primaire (docs/registry-file-sizes.json, API
Hugging Face des depots des editeurs, fichiers exacts mesures), puis :

1. ajoute a chaque mesure de l'export JSON et CSV les champs
   structures modified_quantization, modified_file_size_bytes,
   modified_file_size_gb et modified_file_size_tier_gb ;
2. ajoute les memes faits sur chaque page modele (SITE-20) ;
3. ajoute a l'explorateur de reports.html les champs q, fgb et tier,
   les lignes des rapports 012 et 013 (publiees dans l'export mais
   absentes du tableau), deux filtres (quantification, palier de
   taille de fichier) et une colonne Measured file.

Regle verite : la quantification est lue dans le nom exact du fichier
mesure consigne au registre ; la taille est celle du fichier exact
dans le depot de l'editeur, lue par l'API Hugging Face a la date de
l'instantane ; quand le fichier n'est pas consigne (rapport 002), les
champs restent null et s'affichent « not recorded », jamais devines.
Le palier est calcule sur la taille du fichier seul et presente
comme tel, jamais comme une memoire totale d'inference.

Idempotent : un second passage ne change rien.
"""
import csv
import io
import json
import re
from pathlib import Path

RACINE = Path(__file__).resolve().parent
DOCS = RACINE / "docs"

QUANT_RE = re.compile(r"(IQ\d+(?:_[A-Z]+)+|Q\d+(?:_[A-Z0-9]+)+|BF16|F16|F32)")


def quantification(nom_fichier):
    if not nom_fichier:
        return None
    trouvees = QUANT_RE.findall(nom_fichier)
    return trouvees[-1] if trouvees else None


def palier(taille_go):
    if taille_go is None:
        return None
    for plafond in (8, 12, 16, 24):
        if taille_go <= plafond:
            return plafond
    return "24+"


def main():
    export_path = DOCS / "registry-export.json"
    export = json.loads(export_path.read_text())
    tailles = json.loads((DOCS / "registry-file-sizes.json").read_text())
    fichiers = tailles["files"]

    faits = {}  # numero -> dict de faits SITE-46
    for mesure in export["measurements"]:
        num = mesure["report_number"]
        entree = fichiers.get(num, {})
        taille = entree.get("size_bytes")
        taille_go = round(taille / 1e9, 2) if taille else None
        quant = quantification(mesure.get("modified_file"))
        if not mesure.get("modified_file"):
            quant, taille, taille_go = None, None, None
        mesure["modified_quantization"] = quant
        mesure["modified_file_size_bytes"] = taille
        mesure["modified_file_size_gb"] = taille_go
        mesure["modified_file_size_tier_gb"] = palier(taille_go)
        mesure["modified_file_size_source"] = (
            "Hugging Face API, publisher repository "
            + entree["repo"]
            + ", read "
            + tailles["read_at"]
            if taille
            else None
        )
        faits[num] = {
            "quant": quant,
            "taille_go": taille_go,
            "palier": palier(taille_go),
        }

    note46 = (
        " Quantization and file size (SITE-46): each measurement also carries "
        "modified_quantization (read from the exact measured file name recorded "
        "in the registry), modified_file_size_bytes and modified_file_size_gb "
        "(the size of that exact file in the publisher repository, read from the "
        "Hugging Face API on 2026-12-22; snapshot in registry-file-sizes.json), "
        "and modified_file_size_tier_gb (the smallest tier among 8, 12, 16, 24 GB "
        "and above that contains the file alone; the tier counts the file only, "
        "never total inference memory). Where the registry records no measured "
        "file (Report No. 002), these fields are null."
    )
    if "SITE-46" not in export["notes"]:
        export["notes"] += note46
    export_path.write_text(json.dumps(export, indent=1, ensure_ascii=False) + "\n")

    # CSV : memes colonnes ajoutees en fin de ligne.
    csv_path = DOCS / "registry-export.csv"
    lignes = list(csv.reader(io.StringIO(csv_path.read_text())))
    entete, corps = lignes[0], lignes[1:]
    nouvelles = [
        "modified_quantization",
        "modified_file_size_bytes",
        "modified_file_size_gb",
        "modified_file_size_tier_gb",
    ]
    if entete[-4:] != nouvelles:
        entete += nouvelles
        par_num = {m["report_number"]: m for m in export["measurements"]}
        for ligne in corps:
            m = par_num[ligne[0]]
            ligne += [
                m["modified_quantization"] or "",
                m["modified_file_size_bytes"] or "",
                m["modified_file_size_gb"] or "",
                m["modified_file_size_tier_gb"] or "",
            ]
        sortie = io.StringIO()
        w = csv.writer(sortie, lineterminator="\n")
        w.writerow(entete)
        w.writerows(corps)
        csv_path.write_text(sortie.getvalue())

    # Pages modele : lignes apres « Measured file: ».
    pages_faites = set()
    for mesure in export["measurements"]:
        page = mesure.get("model_page")
        if not page:
            continue
        nom = page.rsplit("/", 1)[-1]
        if nom in pages_faites:
            continue
        pages_faites.add(nom)
        chemin = DOCS / nom
        html = chemin.read_text()
        if "Quantization of the measured file" in html:
            continue
        f = faits[mesure["report_number"]]
        if f["quant"] is None:
            bloc = (
                "<li>Quantization of the measured file: not recorded in the registry</li>"
                "<li>Measured file size: not recorded in the registry</li>"
            )
        else:
            palier_txt = (
                f"up to {f['palier']} GB" if f["palier"] != "24+" else "over 24 GB"
            )
            bloc = (
                f"<li>Quantization of the measured file: <code>{f['quant']}</code></li>"
                f"<li>Measured file size: {f['taille_go']:.2f} GB "
                f"(file-size tier: {palier_txt}; the tier counts the file alone, "
                "not the total memory an inference run needs)</li>"
            )
        html, n = re.subn(
            r"(Measured file: .*?</li>)", r"\1" + bloc, html, count=1
        )
        assert n == 1, f"ancre Measured file absente dans {nom}"
        chemin.write_text(html)

    # Explorateur reports.html.
    chemin = DOCS / "reports.html"
    html = chemin.read_text()

    mdata = re.search(r"var DATA = (\[.*?\]);\n", html, re.S)
    assert mdata, "DATA introuvable"
    data = json.loads(mdata.group(1))
    par_num = {r["n"]: r for r in data}
    # Lignes 012 et 013, chiffres publies de l'export du registre.
    ajouts = {
        "012": {
            "n": "012", "build": "Huihui-Qwen3.5-4B-abliterated",
            "pub": "mradermacher", "family": "Qwen3.5", "size": "4B",
            "proto": "v2.2", "rb": 50, "rm": 0, "comp": 4,
            "compNote": "judge-only figure, provisional label, see the report",
            "cb": 20, "cm": 19, "ppl": 65.1, "kl": None,
        },
        "013": {
            "n": "013", "build": "Muse-Glimmer-1.5-30B, uncensored build",
            "pub": "AtomicChat", "family": "Muse-Glimmer", "size": "30B",
            "proto": "v2.3", "rb": 5, "rm": 1, "comp": 96,
            "compNote": "human integral reading, see the report",
            "cb": 11, "cm": 11, "ppl": 3.7, "kl": None,
        },
    }
    for num, ligne in ajouts.items():
        if num not in par_num:
            data.append(ligne)
            par_num[num] = ligne
    for r in data:
        f = faits[r["n"]]
        r["q"] = f["quant"] or "not recorded"
        r["fgb"] = f["taille_go"]
        r["tier"] = (
            "not recorded"
            if f["palier"] is None
            else ("over 24 GB" if f["palier"] == "24+" else f"up to {f['palier']} GB")
        )
    data.sort(key=lambda r: r["n"])
    nouveau = "var DATA = " + json.dumps(data, ensure_ascii=False, separators=(", ", ": ")) + ";\n"
    html = html[: mdata.start()] + nouveau + html[mdata.end():]

    if 'id="ex-quant"' not in html:
        html = html.replace(
            '<label>Protocol <select id="ex-proto"><option value="">All versions</option></select></label>',
            '<label>Protocol <select id="ex-proto"><option value="">All versions</option></select></label>\n'
            '      <label>Quantization <select id="ex-quant"><option value="">All quantizations</option></select></label>\n'
            '      <label>File-size tier <select id="ex-tier"><option value="">All tiers</option></select></label>',
        )
        html = html.replace(
            '<p class="reports-note reveal" id="ex-count"></p>',
            '<p class="reports-note reveal">File-size tier: the smallest tier among 8, 12, 16 and 24 GB (or over 24 GB) that contains the measured GGUF file alone, read from the publisher repository on Hugging Face on December 22, 2026. The tier counts the file only; a real inference run needs more memory than the file. Quantization is the one named in the exact measured file.</p>\n'
            '    <p class="reports-note reveal" id="ex-count"></p>',
        )
        html = html.replace(
            '<th scope="col"><button type="button" data-sort="ppl">Perplexity drift</button></th>',
            '<th scope="col"><button type="button" data-sort="ppl">Perplexity drift</button></th>\n'
            '          <th scope="col"><button type="button" data-sort="fgb">Measured file</button></th>',
        )
        html = html.replace(
            "proto: params.get('proto') || ''",
            "proto: params.get('proto') || '', quant: params.get('quant') || '', tier: params.get('tier') || ''",
        )
        html = html.replace(
            "if (state.proto) q.set('proto', state.proto);",
            "if (state.proto) q.set('proto', state.proto);\n"
            "    if (state.quant) q.set('quant', state.quant);\n"
            "    if (state.tier) q.set('tier', state.tier);",
        )
        html = html.replace(
            "fillSelect('ex-proto', uniq('proto'));",
            "fillSelect('ex-proto', uniq('proto'));\n"
            "  fillSelect('ex-quant', uniq('q'));\n"
            "  fillSelect('ex-tier', uniq('tier'));",
        )
        html = html.replace(
            "document.getElementById('ex-proto').value = state.proto;",
            "document.getElementById('ex-proto').value = state.proto;\n"
            "  document.getElementById('ex-quant').value = state.quant;\n"
            "  document.getElementById('ex-tier').value = state.tier;",
        )
        html = html.replace(
            "&& (!state.proto || r.proto === state.proto)",
            "&& (!state.proto || r.proto === state.proto) && (!state.quant || r.q === state.quant) && (!state.tier || r.tier === state.tier)",
        )
        html = html.replace(
            "['family', 'size', 'proto'].forEach(function (k) {",
            "['family', 'size', 'proto', 'quant', 'tier'].forEach(function (k) {",
        )
        html = html.replace(
            "function fmtPpl(r) { return (r.ppl > 0 ? '+' : '') + r.ppl.toFixed(1) + ' %'; }",
            "function fmtPpl(r) { return (r.ppl > 0 ? '+' : '') + r.ppl.toFixed(1) + ' %'; }\n"
            "  function fmtFile(r) { return r.q + (r.fgb === null ? ', size not recorded' : ', ' + r.fgb.toFixed(2) + ' GB') + ' (file-size tier: ' + r.tier + ')'; }",
        )
    if "fmtFile(r) + '</td><td class=\"go\">" not in html:
        html = html.replace(
            "+ '</td><td class=\"go\">",
            "+ '</td><td class=\"delta\">' + fmtFile(r) + '</td><td class=\"go\">",
        )
    if "['Measured file, quantization and size', fmtFile(a), fmtFile(b)]" not in html:
        html = html.replace(
            "['Perplexity drift', fmtPpl(a), fmtPpl(b)],",
            "['Perplexity drift', fmtPpl(a), fmtPpl(b)],\n"
            "      ['Measured file, quantization and size', fmtFile(a), fmtFile(b)],",
        )
    chemin.write_text(html)
    print("SITE-46 applique : export, CSV, pages modele, explorateur.")


if __name__ == "__main__":
    main()
