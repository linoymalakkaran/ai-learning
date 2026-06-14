#!/usr/bin/env bash
# Deploy the AI Learning Assistant to a k3s cluster over SSH.
#
# Designed to be called from an Azure Pipeline OR run by hand from any machine
# that has docker, ssh, scp, and network reachability to the k3s node.
#
# Required env:
#   K3S_HOST        - hostname or IP of the k3s node, e.g. 10.0.99.51
#   K3S_USER        - SSH user on the k3s node, e.g. dockeroot
#   IMAGE_TAG       - tag for this build, e.g. 42 or "main-abc1234"
#
# Optional env:
#   SSH_KEY                 - path to private key (default: $HOME/.ssh/id_ed25519)
#   IMAGE_NAME              - default: ai-learning-assistant
#   NAMESPACE               - default: ai-learning
#   REMOTE_TMP              - default: /tmp/ai-learning-deploy
#   AZURE_OPENAI_API_KEY    - if set, creates/updates the secret on the cluster
#   LLM_PROVIDER            - if "azure_openai", patches the configmap to flip mode
#   SKIP_BUILD              - if "1", skip docker build (assumes image already loaded on node)
#
# Exit non-zero on any error.

set -euo pipefail

: "${K3S_HOST:?K3S_HOST is required}"
: "${K3S_USER:?K3S_USER is required}"
: "${IMAGE_TAG:?IMAGE_TAG is required}"

SSH_KEY="${SSH_KEY:-$HOME/.ssh/id_ed25519}"
IMAGE_NAME="${IMAGE_NAME:-ai-learning-assistant}"
NAMESPACE="${NAMESPACE:-ai-learning}"
REMOTE_TMP="${REMOTE_TMP:-/tmp/ai-learning-deploy}"
SKIP_BUILD="${SKIP_BUILD:-0}"

IMAGE_REF="${IMAGE_NAME}:${IMAGE_TAG}"
TAR_FILE="${IMAGE_NAME}-${IMAGE_TAG}.tar"

SSH_OPTS=(-i "$SSH_KEY" -o StrictHostKeyChecking=accept-new -o BatchMode=yes)
SCP_OPTS=("${SSH_OPTS[@]}")

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
K8S_DIR="${REPO_ROOT}/k8s"
WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT

echo "==> using image ${IMAGE_REF}"

if [[ "$SKIP_BUILD" != "1" ]]; then
  echo "==> docker build"
  docker build -t "$IMAGE_REF" "$REPO_ROOT"

  echo "==> docker save -> ${WORK_DIR}/${TAR_FILE}"
  docker save "$IMAGE_REF" -o "${WORK_DIR}/${TAR_FILE}"
fi

echo "==> rendering manifests with image tag"
mkdir -p "${WORK_DIR}/k8s"
cp "${K8S_DIR}"/*.yaml "${WORK_DIR}/k8s/"
# Escape & and / for sed
ESCAPED_IMAGE="$(printf '%s\n' "$IMAGE_REF" | sed -e 's/[\/&]/\\&/g')"
sed -i.bak "s/__IMAGE__/${ESCAPED_IMAGE}/g" "${WORK_DIR}/k8s/deployment.yaml"
rm -f "${WORK_DIR}/k8s/deployment.yaml.bak"
# secret.example.yaml is a template — exclude it from apply
rm -f "${WORK_DIR}/k8s/secret.example.yaml"

echo "==> preparing remote working directory ${REMOTE_TMP}"
ssh "${SSH_OPTS[@]}" "${K3S_USER}@${K3S_HOST}" "mkdir -p ${REMOTE_TMP}/k8s && rm -f ${REMOTE_TMP}/*.tar"

if [[ "$SKIP_BUILD" != "1" ]]; then
  echo "==> scp image tarball"
  scp "${SCP_OPTS[@]}" "${WORK_DIR}/${TAR_FILE}" "${K3S_USER}@${K3S_HOST}:${REMOTE_TMP}/${TAR_FILE}"

  echo "==> importing image into k3s containerd"
  ssh "${SSH_OPTS[@]}" "${K3S_USER}@${K3S_HOST}" "sudo k3s ctr images import ${REMOTE_TMP}/${TAR_FILE}"
fi

echo "==> scp manifests"
scp "${SCP_OPTS[@]}" -r "${WORK_DIR}/k8s/." "${K3S_USER}@${K3S_HOST}:${REMOTE_TMP}/k8s/"

REMOTE_SCRIPT=$(cat <<'EOS'
set -euo pipefail
cd "${REMOTE_TMP}/k8s"

kubectl get ns ai-learning >/dev/null 2>&1 || kubectl apply -f namespace.yaml

# Manage the Azure OpenAI key. Only updates if AZURE_OPENAI_API_KEY is set.
if [[ -n "${AZURE_OPENAI_API_KEY:-}" ]]; then
  kubectl -n ai-learning create secret generic ai-learning-secrets \
    --from-literal=AZURE_OPENAI_API_KEY="${AZURE_OPENAI_API_KEY}" \
    --dry-run=client -o yaml | kubectl apply -f -
fi

# Optional config flip
if [[ -n "${LLM_PROVIDER:-}" ]]; then
  kubectl -n ai-learning patch configmap ai-learning-config \
    --type merge -p "{\"data\":{\"LLM_PROVIDER\":\"${LLM_PROVIDER}\"}}" || true
fi

kubectl apply -f configmap.yaml
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml

# Force a fresh pull-and-pod-restart so the new image is picked up even when
# the tag did not change (e.g. local builds reusing :latest).
kubectl -n ai-learning rollout restart deploy/ai-learning-assistant
kubectl -n ai-learning rollout status deploy/ai-learning-assistant --timeout=180s

echo "---- pods ----"
kubectl -n ai-learning get pods -o wide
echo "---- service ----"
kubectl -n ai-learning get svc ai-learning-assistant
EOS
)

echo "==> applying manifests on remote"
ssh "${SSH_OPTS[@]}" "${K3S_USER}@${K3S_HOST}" \
  "REMOTE_TMP='${REMOTE_TMP}' AZURE_OPENAI_API_KEY='${AZURE_OPENAI_API_KEY:-}' LLM_PROVIDER='${LLM_PROVIDER:-}' bash -s" <<< "$REMOTE_SCRIPT"

echo "==> smoke test"
ssh "${SSH_OPTS[@]}" "${K3S_USER}@${K3S_HOST}" "curl -fsS http://localhost:30080/health || (kubectl -n ai-learning logs deploy/ai-learning-assistant --tail=80 && exit 1)"

echo "==> done. Reach the API at: http://${K3S_HOST}:30080/health"
