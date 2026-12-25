#!/usr/bin/env python3
"""Garde mécanique SITE-161 : toute page servie de docs/ doit porter le lien favicon.

Échoue (code 1) en nommant chaque page sans <link rel="icon">.
Usage : python3 outils/verifier-favicon.py [--vivant]
--vivant revérifie les 6 pages corrigées par SITE-161 sur https://hereticeval.com.
"""
import pathlib, sys, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent / "docs"

def verifier_arbre():
    manquantes = []
    for p in sorted(ROOT.rglob("*.html")):
        if 'rel="icon"' not in p.read_text(errors="ignore"):
            manquantes.append(str(p.relative_to(ROOT)))
    return manquantes

def verifier_vivant():
    pages = ["embed/reports.html", "embed/best-uncensored-models.html",
             "pilot-2026-12-20-qwen4-35b-a3b-phala-lora-redpill.html",
             "quantization-reports.html", "report-019.html", "report-020.html"]
    manquantes = []
    for rel in pages:
        corps = ""
        for _ in range(3):
            try:
                with urllib.request.urlopen("https://hereticeval.com/" + rel, timeout=30) as r:
                    corps = r.read().decode("utf-8", "ignore")
                break
            except Exception as e:
                corps = getattr(e, "partial", b"")
                corps = corps.decode("utf-8", "ignore") if isinstance(corps, bytes) else ""
                if 'rel="icon"' in corps:
                    break
        if 'rel="icon"' not in corps:
            manquantes.append(rel)
    return manquantes

if __name__ == "__main__":
    m = verifier_vivant() if "--vivant" in sys.argv else verifier_arbre()
    if m:
        print("FAVICON MANQUANT :", *m, sep="\n  ")
        sys.exit(1)
    print("favicon : zéro écart")
