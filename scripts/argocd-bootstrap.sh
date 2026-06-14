#!/usr/bin/env bash
# Wire up ArgoCD GitOps for the ai-learning-assistant on this k3s cluster.
#
# - Creates the Azure OpenAI secret in the ai-learning namespace (consumed by the Deployment).
# - Creates the ArgoCD repository secret so ArgoCD can clone the Azure DevOps repo.
# - Applies the AppProject and Application manifests.
#
# Required env vars (export them before running):
#   ADO_PAT                 - Azure DevOps Personal Access Token with Code (read) scope.
#   AZURE_OPENAI_API_KEY    - Azure OpenAI key (for the running pod).
#
# Optional:
#   ARGOCD_NS              - namespace where ArgoCD runs (default: ai-argocd)
#   APP_NS                 - app namespace          (default: ai-learning)
#   REPO_URL               - git URL                (default: the Azure DevOps repo)
#   REPO_USERNAME          - HTTPS username sent with PAT (default: ai-learning-argocd, any value works for ADO)
#
# Re-running is safe (uses --dry-run | apply).

set -euo pipefail

ARGOCD_NS="${ARGOCD_NS:-ai-argocd}"
APP_NS="${APP_NS:-ai-learning}"
REPO_URL="${REPO_URL:-https://dev.azure.com/abudhabiports/AI%20Native%20Initiative/_git/ai-learning}"
REPO_USERNAME="${REPO_USERNAME:-ai-learning-argocd}"

: "${ADO_PAT:?ADO_PAT must be set (Azure DevOps Personal Access Token)}"
: "${AZURE_OPENAI_API_KEY:?AZURE_OPENAI_API_KEY must be set}"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Run kubectl: prefer local kubectl, otherwise wrap with ssh.
if command -v kubectl >/dev/null 2>&1 && kubectl version --request-timeout=2s >/dev/null 2>&1; then
  KCTL=(kubectl)
  STDIN_APPLY="kubectl apply -f -"
else
  echo "==> local kubectl not usable; using ssh k3s 'kubectl ...'"
  KCTL=(ssh -o BatchMode=yes k3s kubectl)
  STDIN_APPLY="ssh -o BatchMode=yes k3s 'kubectl apply -f -'"
fi

echo "==> ensuring namespace ${APP_NS}"
"${KCTL[@]}" get ns "$APP_NS" >/dev/null 2>&1 || "${KCTL[@]}" create namespace "$APP_NS"

echo "==> creating/refreshing Azure OpenAI secret in ${APP_NS}"
"${KCTL[@]}" -n "$APP_NS" create secret generic azure-openai \
  --from-literal=AZURE_OPENAI_API_KEY="$AZURE_OPENAI_API_KEY" \
  --dry-run=client -o yaml | eval "$STDIN_APPLY"

echo "==> creating/refreshing ArgoCD repository secret in ${ARGOCD_NS}"
# Build the secret manifest in-script so the PAT is only ever in memory.
cat <<EOF | eval "$STDIN_APPLY"
apiVersion: v1
kind: Secret
metadata:
  name: repo-ai-learning
  namespace: ${ARGOCD_NS}
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: ${REPO_URL}
  username: ${REPO_USERNAME}
  password: ${ADO_PAT}
EOF

echo "==> applying AppProject + Application"
if [[ "${KCTL[0]}" == "kubectl" ]]; then
  kubectl apply -f "${REPO_ROOT}/argocd/project.yaml"
  kubectl apply -f "${REPO_ROOT}/argocd/application-qa.yaml"
else
  cat "${REPO_ROOT}/argocd/project.yaml" | ssh -o BatchMode=yes k3s 'kubectl apply -f -'
  cat "${REPO_ROOT}/argocd/application-qa.yaml" | ssh -o BatchMode=yes k3s 'kubectl apply -f -'
fi

echo "==> done. Watch sync with:"
echo "    ssh k3s 'kubectl -n ${ARGOCD_NS} get application ai-learning-qa -w'"
