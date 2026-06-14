#!/usr/bin/env bash
# Open SSH tunnels so the laptop can reach the k3s API and the kube API server.
#
# Usage:
#   bash scripts/k3s-tunnel.sh           # foreground, Ctrl-C to stop
#   bash scripts/k3s-tunnel.sh -d        # background; use 'pkill -f k3s-tunnel' to stop
#
# Forwards:
#   localhost:8080  -> k3s NodePort 30080 (ai-learning-assistant)
#   localhost:6443  -> k3s API server (so 'kubectl' works on the laptop)

set -euo pipefail

DETACH=0
if [[ "${1:-}" == "-d" ]]; then DETACH=1; fi

SSH_FLAGS=(-N
           -L 8080:localhost:80
           -L 8081:localhost:30080
           -L 6443:localhost:6443
           -o BatchMode=yes
           -o ExitOnForwardFailure=yes
           -o ServerAliveInterval=30)

if [[ "$DETACH" == "1" ]]; then
  ssh -f "${SSH_FLAGS[@]}" k3s
  echo "tunnel running in background. Stop with: pkill -f '8080:localhost:80'"
else
  echo "tunnel running. Ctrl-C to stop."
  echo "  http://localhost:8080/ai-learning/health   -> Kong -> ai-learning-assistant"
  echo "  http://localhost:8081/health               -> NodePort 30080 (fallback)"
  echo "  https://localhost:6443                     -> kube API server (KUBECONFIG required)"
  ssh "${SSH_FLAGS[@]}" k3s
fi
