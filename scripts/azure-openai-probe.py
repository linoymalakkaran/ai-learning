"""Reachability probe for the Azure OpenAI endpoint, run from inside a pod."""
import json
import os
import socket
import ssl
import sys
import urllib.error
import urllib.request


HOSTS = [
    "az-ai-codex-usain-openai.openai.azure.com",
    "openai.azure.com",
    "microsoft.com",
    "kubernetes.default.svc",
]


def dns():
    print("==> 1. DNS resolution")
    for h in HOSTS:
        try:
            ip = socket.gethostbyname(h)
            print(f"  OK    {h:55s} -> {ip}")
        except Exception as exc:  # noqa: BLE001
            print(f"  FAIL  {h:55s} : {exc}")


def https_head():
    print("\n==> 2. HTTPS HEAD on the Azure host")
    url = "https://az-ai-codex-usain-openai.openai.azure.com/"
    try:
        req = urllib.request.Request(url, method="HEAD")
        r = urllib.request.urlopen(req, timeout=15, context=ssl.create_default_context())
        print(f"  OK    HEAD reachable, status={r.status}")
    except urllib.error.HTTPError as e:
        print(f"  OK    HEAD reachable, HTTP {e.code} (server replied)")
    except Exception as exc:  # noqa: BLE001
        print(f"  FAIL  {exc!r}")


def post_responses():
    print("\n==> 3. Authenticated POST /responses (gpt-5.2-codex)")
    url = (
        "https://az-ai-codex-usain-openai.openai.azure.com/openai/responses"
        "?api-version=2025-04-01"
    )
    key = os.environ.get("AZURE_OPENAI_API_KEY", "")
    if not key:
        print("  FAIL  AZURE_OPENAI_API_KEY env var not set in pod")
        return
    payload = {
        "model": "gpt-5.2-codex",
        "input": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": "Reply with the single word OK and nothing else.",
                    }
                ],
            }
        ],
        "max_output_tokens": 16,
    }
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("api-key", key)
    try:
        r = urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context())
        body = json.loads(r.read())
        text = body.get("output_text") or ""
        if not text and body.get("output"):
            try:
                text = body["output"][0]["content"][0]["text"]
            except (KeyError, IndexError, TypeError):
                text = ""
        print(
            f"  OK    http={r.status} status={body.get('status')} "
            f"model={body.get('model')}"
        )
        print(f"        reply: {text[:120]!r}")
    except urllib.error.HTTPError as e:
        err_body = e.read()[:400].decode(errors="replace")
        print(f"  FAIL  HTTP {e.code}: {err_body}")
    except Exception as exc:  # noqa: BLE001
        print(f"  FAIL  {exc!r}")


if __name__ == "__main__":
    dns()
    https_head()
    post_responses()
    sys.exit(0)
