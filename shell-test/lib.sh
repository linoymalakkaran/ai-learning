#!/usr/bin/env bash
# Shared helpers for the API shell-test suite.
#
# Sourced by run_api_tests.sh. Defines:
#   - colour codes
#   - pass/fail counters and the `record_pass` / `record_fail` helpers
#   - `http_get` / `http_post` / `http_request` wrappers around curl that
#     capture status, body, and response headers
#   - `assert_*` helpers for status, headers, JSON keys/values/regex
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
LAST_HEADERS=""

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

# Lower-level dispatcher. Splits the response into:
#   LAST_STATUS  - 3-digit HTTP code (or empty on transport error)
#   LAST_BODY    - response body as a single string
#   LAST_HEADERS - raw response headers (status line + each `Key: value`)
#
# Usage: http_request <method> <path> [body] [extra curl args...]
http_request() {
  local method="$1"
  local path="$2"
  local body="${3:-}"
  shift 3 2>/dev/null || true
  local url="${BASE_URL%/}${path}"
  local headers_file raw

  headers_file="$(mktemp 2>/dev/null || echo "/tmp/h.$$.$RANDOM")"

  if [[ -n "$body" ]]; then
    raw="$(curl --silent --show-error --max-time "$TIMEOUT" \
                -D "$headers_file" \
                -H 'Content-Type: application/json' \
                "$@" \
                -X "$method" \
                --data "$body" \
                -w $'\n__STATUS__%{http_code}' \
                "$url" 2>&1)" || true
  else
    raw="$(curl --silent --show-error --max-time "$TIMEOUT" \
                -D "$headers_file" \
                "$@" \
                -X "$method" \
                -w $'\n__STATUS__%{http_code}' \
                "$url" 2>&1)" || true
  fi

  LAST_STATUS="${raw##*__STATUS__}"
  LAST_BODY="${raw%$'\n'__STATUS__*}"
  LAST_HEADERS="$(cat "$headers_file" 2>/dev/null || true)"
  rm -f "$headers_file" 2>/dev/null || true
}

http_get()    { http_request "GET"    "$1"; }
http_post()   { http_request "POST"   "$1" "$2"; }
http_delete() { http_request "DELETE" "$1"; }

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

# Assert that a string field's value matches the given regex.
assert_json_value_matches() {
  local name="$1" key="$2" regex="$3"
  local pattern="\"${key}\"[[:space:]]*:[[:space:]]*\"(${regex})\""
  if [[ "${LAST_BODY}" =~ ${pattern} ]]; then
    record_pass "${name}: ${key} matches /${regex}/"
  else
    record_fail "${name}: ${key} does not match /${regex}/"
  fi
}

# Assert a JSON boolean `"key": true|false`.
assert_json_bool() {
  local name="$1" key="$2" expected="$3"
  local pattern="\"${key}\"[[:space:]]*:[[:space:]]*${expected}([[:space:]]|,|})"
  if [[ "${LAST_BODY}" =~ ${pattern} ]]; then
    record_pass "${name}: ${key} = ${expected}"
  else
    record_fail "${name}: expected \"${key}\":${expected}"
  fi
}

# Body contains a `[S<digit>]` style citation tag.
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

# Check a response header value matches a regex. Header name match is
# case-insensitive. Pass `.+` to only require presence.
assert_header_matches() {
  local name="$1" header_name="$2" regex="$3"
  local lc_header lc_haystack matched_line value
  lc_header="$(echo "$header_name" | tr '[:upper:]' '[:lower:]')"
  lc_haystack="$(echo "$LAST_HEADERS" | tr '[:upper:]' '[:lower:]')"
  matched_line="$(echo "$lc_haystack" | grep -E "^${lc_header}:" | tail -n 1 || true)"
  if [[ -z "$matched_line" ]]; then
    record_fail "${name}: header '${header_name}' not found"
    return
  fi
  value="${matched_line#*:}"
  value="${value#"${value%%[![:space:]]*}"}"
  value="${value%$'\r'}"
  if [[ "$value" =~ ^${regex}$ ]]; then
    record_pass "${name}: ${header_name} matches /${regex}/"
  else
    record_fail "${name}: ${header_name}='${value}' does not match /${regex}/"
  fi
}

# Extract a string value for `key` from LAST_BODY (first occurrence).
json_string() {
  local key="$1"
  local pattern="\"${key}\"[[:space:]]*:[[:space:]]*\"([^\"]+)\""
  if [[ "${LAST_BODY}" =~ ${pattern} ]]; then
    echo "${BASH_REMATCH[1]}"
  fi
}

# Extract a response header value (case-insensitive).
header_value() {
  local name="$1"
  local lc_name lc_haystack matched
  lc_name="$(echo "$name" | tr '[:upper:]' '[:lower:]')"
  lc_haystack="$(echo "$LAST_HEADERS" | tr '[:upper:]' '[:lower:]')"
  matched="$(echo "$lc_haystack" | grep -E "^${lc_name}:" | tail -n 1 || true)"
  [[ -z "$matched" ]] && return
  matched="${matched#*:}"
  matched="${matched#"${matched%%[![:space:]]*}"}"
  matched="${matched%"${matched##*[![:space:]]}"}"
  printf '%s' "${matched%$'\r'}"
}

# Assert two strings are equal. Useful for cross-request correlation.
assert_equal() {
  local name="$1" actual="$2" expected="$3"
  if [[ "$actual" == "$expected" ]]; then
    record_pass "${name}: '${actual}' == '${expected}'"
  else
    record_fail "${name}: '${actual}' != '${expected}'"
  fi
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
