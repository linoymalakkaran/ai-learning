#!/usr/bin/env bash
# One-time bootstrap on the k3s node (run as 'dockeroot' on 10.0.99.51).
#
# - Gives the SSH user a readable kubeconfig at ~/.kube/config so 'kubectl' works
#   without sudo, and so deploy scripts don't need to juggle KUBECONFIG.
# - Creates the 'ai-learning' namespace.
# - Creates a placeholder secret (deterministic mode does not need a real key).
#
# Re-running is safe; everything is idempotent.

set -euo pipefail

NAMESPACE="${NAMESPACE:-ai-learning}"
K3S_KUBECONFIG="/etc/rancher/k3s/k3s.yaml"

if [[ ! -r "$K3S_KUBECONFIG" ]]; then
  echo "==> kubeconfig is root-only; copying to ~/.kube/config"
  mkdir -p "$HOME/.kube"
  sudo cp "$K3S_KUBECONFIG" "$HOME/.kube/config"
  sudo chown "$(id -u):$(id -g)" "$HOME/.kube/config"
  chmod 600 "$HOME/.kube/config"
else
  mkdir -p "$HOME/.kube"
  cp "$K3S_KUBECONFIG" "$HOME/.kube/config"
  chmod 600 "$HOME/.kube/config"
fi

export KUBECONFIG="$HOME/.kube/config"

echo "==> cluster info"
kubectl cluster-info
kubectl get nodes -o wide

echo "==> creating namespace ${NAMESPACE} (if missing)"
kubectl get ns "$NAMESPACE" >/dev/null 2>&1 || kubectl create namespace "$NAMESPACE"

echo "==> creating empty secret ai-learning-secrets (if missing)"
if ! kubectl -n "$NAMESPACE" get secret ai-learning-secrets >/dev/null 2>&1; then
  kubectl -n "$NAMESPACE" create secret generic ai-learning-secrets \
    --from-literal=AZURE_OPENAI_API_KEY=""
fi

echo "==> bootstrap complete. Namespace ${NAMESPACE} ready."
