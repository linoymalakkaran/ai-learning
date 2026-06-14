#!/usr/bin/env bash
# Probe whether the Azure OpenAI endpoint in .env is reachable from
# (1) this machine and (2) inside Docker.  No code change required to flip
# between deterministic and azure_openai modes; this just tells you which
# one you can actually use right now.
set -uo pipefail

cd "$(dirname "$0")/.."

[[ -f .env ]] || { echo "no .env"; exit 1; }
ENDPOINT=$(grep -m1 '^AZURE_OPENAI_ENDPOINT=' .env | cut -d= -f2-)
KEY=$(grep -m1 '^AZURE_OPENAI_API_KEY=' .env | cut -d= -f2-)
[[ -z "$ENDPOINT" || -z "$KEY" ]] && { echo "AZURE_OPENAI_ENDPOINT / API_KEY missing in .env"; exit 1; }
HOST=$(echo "$ENDPOINT" | sed -E 's#https?://([^/]+).*#\1#')

echo "Endpoint host: $HOST"
echo

echo "[1] From this machine (DNS + curl)..."
if getent hosts "$HOST" >/dev/null 2>&1 || nslookup "$HOST" >/dev/null 2>&1; then
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 \
    -X POST "$ENDPOINT" \
    -H "Content-Type: application/json" -H "api-key: $KEY" \
    -d '{"model":"gpt-5.2-codex","input":"ping","max_output_tokens":5}')
  if [[ "$code" =~ ^(200|400|401|404)$ ]]; then
    echo "  REACHABLE (http=$code)"
    host_ok=1
  else
    echo "  UNREACHABLE (http=$code)"
    host_ok=0
  fi
else
  echo "  DNS does not resolve $HOST"
  host_ok=0
fi
echo

echo "[2] From a Docker container..."
docker_ok=$(docker run --rm python:3.11-slim python -c "
import socket
try:
    socket.getaddrinfo('$HOST', 443)
    print(1)
except Exception:
    print(0)
" 2>/dev/null)
[[ "$docker_ok" == "1" ]] && echo "  DNS works inside container" || echo "  DNS FAILS inside container"
echo

echo "==> Recommendation"
if [[ "$host_ok" == "1" && "$docker_ok" == "1" ]]; then
  echo "   Mode B (Azure):     docker compose up -d api"
else
  echo "   Mode A (offline):   docker compose -f docker-compose.yml -f shell-test/docker-compose.deterministic.yml up -d api"
fi
