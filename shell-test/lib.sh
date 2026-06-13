#!/usr/bin/env bash
# Shared helpers for the API shell-test suite.
#
# Sourced by run_api_tests.sh. Defines:
#   - colour codes
#   - pass/fail counters and the `record_pass` / `record_fail` helpers
#   - `http_get` / `http_post` wrappers around curl that capture status + body
#   - `assert_*` helpers for common assertions
#   - `summary` to print the final tally and exit non-zero on any failure

set -u

if [[ -t 1 ]]; then
  C_RESET="$(printf '\033[0m')"
  C_RED="$(printf '\033[31m')"
  C_GREEN="$(printf '\033[32m')"
  C_YELLOW="$(printf '\033[33m')"
  C_CYAN="$(printf '\033[36m')"
  C_BOLD="$(printf '\033[1m')"
else
  C_RESET=""
  C_RED=""
  C_GREEN=""
  C_YELLOW=""
  C_CYAN=""
  C_BOLD=""
fi

: "${BASE_URL:=http://localhost:8000}"
: "${TIMEOUT:=60}"

PASS_COUNT=0
FAIL_COUNT=0
FAIL_NAMES=()

# Last response is written to these globals after every http_* call.
LAST_STATUS=""
LAST_BODY=""

log_section() {
  echo
  echo "${C_BOLD}${C_CYAN}== $* ==${C_RESET}"
}

log_info() {
  echo "${C_CYAN}-- $*${C_RESET}"
}

record_pass() {
  PASS_COUNT=$((PASS_COUNT + 1))
  echo "  ${C_GREEN}PASS${C_RESET}  $*"
}

record_fail() {
  FAIL_COUNT=$((FAIL_COUNT + 1))
  FAIL_NAMES+=("$1")
  echo "  ${C_RED}FAIL${C_RESET}  $*"
  if [[ -n "${LAST_BODY}" ]]; then
    echo "        status=${LAST_STATUS}"
    echo "        body=${LAST_BODY:0:500}"
  fi
}

require_cmd() {
  for cmd in "$@"; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
      echo "${C_RED}error:${C_RESET} required command '$cmd' not found in PATH" >&2
      exit 2
    fi
  done
}

# Run a curl call and split the response into LAST_STATUS / LAST_BODY.
# Usage: http <method> <path> [body_json]
_http() {
  local method="$1"
  local path="$2"
  local body="${3:-}"
  local url="${BASE_URL%/}${path}"
  local raw

  if [[ -n "$body" ]]; then
    raw="$(curl --silent --show-error --max-time "$TIMEOUT" \
                -H 'Content-Type: application/json' \
                -X "$method" \
                --data "$body" \
                -w $'\n__STATUS__%{http_code}' \
                "$url" 2>&1)" || true
  else
    raw="$(curl --silent --show-error --max-time "$TIMEOUT" \
                -X "$method" \
                -w $'\n__STATUS__%{http_code}' \
                "$url" 2>&1)" || true
  fi

  LAST_STATUS="${raw##*__STATUS__}"
  LAST_BODY="${raw%$'\n'__STATUS__*}"
}

http_get()    { _http "GET"    "$1"; }
http_post()   { _http "POST"   "$1" "$2"; }
http_delete() { _http "DELETE" "$1"; }

# ---------------------------------------------------------------------------
# Assertion helpers. Each takes a descriptive name as $1.
# ---------------------------------------------------------------------------

assert_status() {
  local name="$1" expected="$2"
  if [[ "${LAST_STATUS}" == "${expected}" ]]; then
    record_pass "${name}: status=${expected}"
  else
    record_fail "${name}: expected status ${expected}, got ${LAST_STATUS}"
  fi
}

# Look for a `"key": value` (string or scalar) JSON fragment with light
# whitespace tolerance, so we don't need jq as a hard dependency.
assert_json_contains() {
  local name="$1" key="$2" value="$3"
  local pattern="\"${key}\"[[:space:]]*:[[:space:]]*\"?${value}\"?"
  if [[ "${LAST_BODY}" =~ ${pattern} ]]; then
    record_pass "${name}: ${key} = ${value}"
  else
    record_fail "${name}: expected \"${key}\":${value} in body"
  fi
}

assert_json_has_key() {
  local name="$1" key="$2"
  if [[ "${LAST_BODY}" =~ \"${key}\"[[:space:]]*: ]]; then
    record_pass "${name}: contains key \"${key}\""
  else
    record_fail "${name}: missing key \"${key}\""
  fi
}

# True if the body contains a `[S<digit>]` style citation tag.
assert_citation_tag() {
  local name="$1"
  if [[ "${LAST_BODY}" =~ \[S[0-9]+\] ]]; then
    record_pass "${name}: response contains [Sn] citation tag"
  else
    record_fail "${name}: response does not contain [Sn] citation tag"
  fi
}

assert_safety_status() {
  local name="$1" expected="$2"
  assert_json_contains "${name}" "safety_status" "${expected}"
}

summary() {
  local total=$((PASS_COUNT + FAIL_COUNT))
  echo
  echo "${C_BOLD}== summary ==${C_RESET}"
  echo "  total : ${total}"
  echo "  ${C_GREEN}pass  : ${PASS_COUNT}${C_RESET}"
  if (( FAIL_COUNT > 0 )); then
    echo "  ${C_RED}fail  : ${FAIL_COUNT}${C_RESET}"
    for name in "${FAIL_NAMES[@]}"; do
      echo "        - ${name}"
    done
    exit 1
  fi
  echo "  ${C_GREEN}fail  : 0${C_RESET}"
}
