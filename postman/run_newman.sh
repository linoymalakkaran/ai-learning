#!/usr/bin/env bash
# Run the Postman collection headlessly with Newman.
#
# Requires Node.js + npm. Installs newman on first run if missing.
#
# Usage:
#   BASE_URL=http://localhost:8000 ./postman/run_newman.sh
#
# Exit codes: 0 on full pass, non-zero on any assertion failure.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COLLECTION="${SCRIPT_DIR}/ai-learning-assistant.postman_collection.json"
ENVIRONMENT="${SCRIPT_DIR}/local.postman_environment.json"
REPORT_DIR="${SCRIPT_DIR}/reports"

: "${BASE_URL:=http://localhost:8000}"

if ! command -v npx >/dev/null 2>&1; then
  echo "error: npx (Node.js) is required to run Newman" >&2
  exit 2
fi

mkdir -p "${REPORT_DIR}"

# `npx --yes newman` will auto-install Newman on first run, then cache it.
npx --yes newman run "${COLLECTION}" \
  --environment "${ENVIRONMENT}" \
  --env-var "base_url=${BASE_URL}" \
  --reporters cli,json \
  --reporter-json-export "${REPORT_DIR}/newman-report.json" \
  --color on
