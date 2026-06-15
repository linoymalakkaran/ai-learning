#!/usr/bin/env bash
# Run the Postman collection headlessly with Newman.
#
# Requires Node.js + npm. Installs newman on first run if missing.
#
# Usage:
#   # Default: local env (uvicorn at http://localhost:8000)
#   ./postman/run_newman.sh
#
#   # Pick another env by short name (local | docker-desktop | qa):
#   ENV=docker-desktop ./postman/run_newman.sh
#   ENV=qa             ./postman/run_newman.sh
#
#   # Or override the URL directly (wins over the env file's base_url):
#   BASE_URL=http://10.0.99.51/ai-learning ./postman/run_newman.sh
#
#   # Or point at a custom env file:
#   ENV_FILE=./postman/qa.postman_environment.json ./postman/run_newman.sh
#
#   # Or force the LLM for every /ask in this run (requires ENABLE_LLM_OVERRIDE=true
#   # on the server). Valid values: deterministic | azure_openai
#   LLM_PROVIDER=deterministic ENV=docker-desktop ./postman/run_newman.sh
#
# Exit codes: 0 on full pass, non-zero on any assertion failure.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COLLECTION="${SCRIPT_DIR}/ai-learning-assistant.postman_collection.json"
REPORT_DIR="${SCRIPT_DIR}/reports"

# Resolve the environment file:
#   1. ENV_FILE wins if set
#   2. ENV short-name (local | docker-desktop | qa) maps to a file
#   3. Default = local
ENV="${ENV:-local}"
ENV_FILE="${ENV_FILE:-${SCRIPT_DIR}/${ENV}.postman_environment.json}"

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "error: environment file not found: ${ENV_FILE}" >&2
  echo "       valid ENV values: local | docker-desktop | qa" >&2
  exit 2
fi

if ! command -v npx >/dev/null 2>&1; then
  echo "error: npx (Node.js) is required to run Newman" >&2
  exit 2
fi

mkdir -p "${REPORT_DIR}"

# Compose --env-var overrides only when BASE_URL is explicitly set, so the
# env file's own base_url stays authoritative unless the caller forces it.
NEWMAN_ARGS=(
  run "${COLLECTION}"
  --environment "${ENV_FILE}"
  --reporters cli,json
  --reporter-json-export "${REPORT_DIR}/newman-report.json"
  --color on
)

if [[ -n "${BASE_URL:-}" ]]; then
  NEWMAN_ARGS+=(--env-var "base_url=${BASE_URL}")
fi

if [[ -n "${LLM_PROVIDER:-}" ]]; then
  NEWMAN_ARGS+=(--env-var "llm_provider=${LLM_PROVIDER}")
fi

echo "==> env: ${ENV_FILE}"
echo "==> base_url override: ${BASE_URL:-<from env file>}"
echo "==> llm_provider override: ${LLM_PROVIDER:-<from env file>}"
echo

npx --yes newman "${NEWMAN_ARGS[@]}"
