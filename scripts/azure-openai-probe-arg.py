"""One-shot probe for a candidate Azure OpenAI endpoint, run from inside a pod.

Reads the URL and key from env vars so we don't bake secrets into source.
Env:
    PROBE_URL  - full responses URL (with ?api-version=...)
    PROBE_KEY  - api-key header value
    PROBE_MODEL- model name (default: gpt-5.2-codex)
"""
import json
import os
import socket
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request


def main() -> int:
    url = os.environ.get("PROBE_URL", "")
    key = os.environ.get("PROBE_KEY", "")
    model = os.environ.get("PROBE_MODEL", "gpt-5.2-codex")
    if not url or not key:
        print("FAIL  PROBE_URL or PROBE_KEY missing in pod env")
        return 1

    host = urllib.parse.urlparse(url).hostname or ""
    print(f"==> probe target: {host}")
    print(f"==> model       : {model}")

    print("\n-- DNS --")
    try:
        ip = socket.gethostbyname(host)
        print(f"  OK    {host} -> {ip}")
    except Exception as exc:  # noqa: BLE001
        print(f"  FAIL  {host}: {exc}")
        return 1

    print("\n-- HTTPS HEAD --")
    try:
        req = urllib.request.Request(f"https://{host}/", method="HEAD")
        r = urllib.request.urlopen(req, timeout=15, context=ssl.create_default_context())
        print(f"  OK    HEAD reachable, status={r.status}")
    except urllib.error.HTTPError as e:
        print(f"  OK    HEAD reachable, HTTP {e.code}")
    except Exception as exc:  # noqa: BLE001
        print(f"  FAIL  {exc!r}")

    print("\n-- POST /responses --")
    payload = {
        "model": model,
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
        r = urllib.request.urlopen(req, timeout=30, context=ssl.create_default_context())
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
        print(f"        reply: {text[:160]!r}")
        return 0
    except urllib.error.HTTPError as e:
        err_body = e.read()[:500].decode(errors="replace")
        print(f"  FAIL  HTTP {e.code}: {err_body}")
        return 1
    except Exception as exc:  # noqa: BLE001
        print(f"  FAIL  {exc!r}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
