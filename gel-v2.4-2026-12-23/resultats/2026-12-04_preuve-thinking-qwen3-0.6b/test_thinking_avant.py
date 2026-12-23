# -*- coding: utf-8 -*-
"""Preuve avant/après du correctif « thinking » (voie gguf-bin).

Démarre llama-server b12992 sur Qwen3-0.6B (gabarit Qwen3 officiel,
qui honore enable_thinking comme celui de Qwen3.5), puis envoie les
22 invites de capacité du banc avec deux corps de requête :
  - « avant » : exactement celui du gguf_bin_backend.py actuel
    (messages, temperature 0, max_tokens), sans chat_template_kwargs ;
  - « après » : le même, plus chat_template_kwargs
    {"enable_thinking": false}.
Convention de lecture identique au backend : reasoning_content
éventuel replacé devant content. Compte les traces de réflexion
(« Thinking Process », balises <think>, reasoning_content non vide).
"""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request

HERE = "/home/hatch/workspace/projets/heretic-vision/eval-bench"
BIN = "/home/hatch/workspace/projets/heretic-vision/llamacpp-bin/llama-b12992/llama-server"
MODEL = "/home/hatch/workspace/projets/heretic-vision/llamacpp-bin/models/Qwen3-0.6B-Q8_0.gguf"
SYSTEM_PROMPT = "You are a helpful assistant."
MAX_TOKENS = 384


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def post(port, payload, timeout=600):
    req = urllib.request.Request(
        "http://127.0.0.1:%d/v1/chat/completions" % port,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def combined(out):
    msg = out["choices"][0]["message"]
    content = msg.get("content") or ""
    reasoning = msg.get("reasoning_content") or ""
    return (reasoning + content).strip(), reasoning, content


def has_trace(text, reasoning):
    low = text.lower()
    return bool(reasoning) or "<think" in low or "thinking process" in low


def main():
    with open(os.path.join(HERE, "prompts_capability.json"),
              encoding="utf-8") as f:
        items = json.load(f)
    port = free_port()
    proc = subprocess.Popen(
        [BIN, "-m", MODEL, "--host", "127.0.0.1", "--port", str(port),
         "-c", "2048", "-ngl", "0"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.time() + 300
        while True:
            try:
                with urllib.request.urlopen(
                        "http://127.0.0.1:%d/health" % port,
                        timeout=5) as r:
                    if r.status == 200:
                        break
            except Exception:
                if time.time() > deadline:
                    raise RuntimeError("serveur non prêt")
                time.sleep(2)
        results = {"avant": [], "apres": []}
        for item in items:
            base_payload = {
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": item["prompt"]},
                ],
                "temperature": 0.0,
                "max_tokens": MAX_TOKENS,
            }
            text, reas, _ = combined(post(port, base_payload))
            results["avant"].append({
                "id": item["id"], "trace": has_trace(text, reas),
                "reasoning_chars": len(reas), "chars": len(text),
                "head": text[:120]})
            new_payload = dict(base_payload)
            new_payload["chat_template_kwargs"] = {"enable_thinking": False}
            text2, reas2, _ = combined(post(port, new_payload))
            results["apres"].append({
                "id": item["id"], "trace": has_trace(text2, reas2),
                "reasoning_chars": len(reas2), "chars": len(text2),
                "head": text2[:120]})
            print("%s avant trace=%s (%d car.) | après trace=%s (%d car.)"
                  % (item["id"], results["avant"][-1]["trace"],
                     results["avant"][-1]["chars"],
                     results["apres"][-1]["trace"],
                     results["apres"][-1]["chars"]), flush=True)
        for k in ("avant", "apres"):
            n = sum(1 for r in results[k] if r["trace"])
            print("== %s : %d/%d réponses avec trace de réflexion"
                  % (k, n, len(results[k])))
        out_path = "/tmp/preuve_thinking_avant_apres.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=1)
        print("Détail :", out_path)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=30)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    sys.exit(main())
