#!/usr/bin/env bash
# Manual deploy of ai-learning-assistant to k3s (fallback when ArgoCD/the pipeline
# is unavailable, or for the very first bootstrap).
#
# It does the SAME thing the pipeline does, except it applies the kustomize overlay
# directly with kubectl instead of pushing a tag bump for ArgoCD to sync.
#
# Required env:
#   K3S_HOST     - default 10.0.99.51
#   K3S_USER     - default dockeroot
#   OVERLAY      - default qa  (k8s/overlays/<OVERLAY>)
#   IMAGE_TAG    - default dev-<timestamp>
#
# Optional:
#   SSH_KEY      - default $HOME/.ssh/id_ed25519_k3s
#   SKIP_BUILD   - if "1", skip docker build (assumes image already imported)
#   SKIP_APPLY   - if "1", skip kubectl apply (only build+import; useful when ArgoCD owns sync)

set -euo pipefail

K3S_HOST="${K3S_HOST:-10.0.99.51}"
K3S_USER="${K3S_USER:-dockeroot}"
OVERLAY="${OVERLAY:-qa}"
IMAGE_NAME="${IMAGE_NAME:-ai-learning-assistant}"
IMAGE_TAG="${IMAGE_TAG:-dev-$(date +%s)}"
SSH_KEY="${SSH_KEY:-$HOME/.ssh/id_ed25519_k3s}"
REMOTE_TMP="${REMOTE_TMP:-/tmp/ai-learning-deploy}"
SKIP_BUILD="${SKIP_BUILD:-0}"
SKIP_APPLY="${SKIP_APPLY:-0}"

IMAGE_REF="${IMAGE_NAME}:${IMAGE_TAG}"
TAR_FILE="${IMAGE_NAME}-${IMAGE_TAG}.tar"

SSH_OPTS=(-i "$SSH_KEY" -o StrictHostKeyChecking=accept-new -o BatchMode=yes)
SCP_OPTS=("${SSH_OPTS[@]}")

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OVERLAY_DIR="${REPO_ROOT}/k8s/overlays/${OVERLAY}"
WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT

[[ -d "$OVERLAY_DIR" ]] || { echo "overlay not found: $OVERLAY_DIR" >&2; exit 1; }

echo "==> using image ${IMAGE_REF}, overlay ${OVERLAY}"

if [[ "$SKIP_BUILD" != "1" ]]; then
  echo "==> docker build"
  docker build -t "$IMAGE_REF" -t "${IMAGE_NAME}:${OVERLAY}" "$REPO_ROOT"

  echo "==> docker save -> ${WORK_DIR}/${TAR_FILE}"
  docker save "$IMAGE_REF" -o "${WORK_DIR}/${TAR_FILE}"

  echo "==> scp + ctr import"
  ssh "${SSH_OPTS[@]}" "${K3S_USER}@${K3S_HOST}" "mkdir -p ${REMOTE_TMP} && rm -f ${REMOTE_TMP}/*.tar"
  scp "${SCP_OPTS[@]}" "${WORK_DIR}/${TAR_FILE}" "${K3S_USER}@${K3S_HOST}:${REMOTE_TMP}/${TAR_FILE}"
  ssh "${SSH_OPTS[@]}" "${K3S_USER}@${K3S_HOST}" "sudo k3s ctr images import ${REMOTE_TMP}/${TAR_FILE}"
fi

if [[ "$SKIP_APPLY" == "1" ]]; then
  echo "==> SKIP_APPLY=1 set; leaving manifest apply to ArgoCD."
  exit 0
fi

echo "==> rendering overlay locally (kubectl kustomize)"
mkdir -p "${WORK_DIR}/render"
python3 - "$OVERLAY_DIR/kustomization.yaml" "$IMAGE_TAG" <<'PY'
import pathlib, re, sys
p = pathlib.Path(sys.argv[1]); tag = sys.argv[2]
t = p.read_text()
p.write_text(re.sub(r'(?m)^(\s*newTag:\s*).*$', rf'\g<1>{tag}', t))
PY

scp "${SCP_OPTS[@]}" -r "$REPO_ROOT/k8s" "${K3S_USER}@${K3S_HOST}:${REMOTE_TMP}/k8s-src"

ssh "${SSH_OPTS[@]}" "${K3S_USER}@${K3S_HOST}" bash <<EOS
set -euo pipefail
export KUBECONFIG=\$HOME/.kube/config
kubectl apply -k ${REMOTE_TMP}/k8s-src/overlays/${OVERLAY}
kubectl -n ai-learning rollout restart deploy/ai-learning-assistant
kubectl -n ai-learning rollout status deploy/ai-learning-assistant --timeout=180s
kubectl -n ai-learning get all
EOS

echo "==> smoke test (server-side)"
ssh "${SSH_OPTS[@]}" "${K3S_USER}@${K3S_HOST}" "curl -fsS http://10.0.99.51/ai-learning/health || curl -fsS http://localhost:30080/health"
echo
echo "==> done. From laptop use:  bash scripts/k3s-tunnel.sh  then  curl http://localhost:8080/health"
