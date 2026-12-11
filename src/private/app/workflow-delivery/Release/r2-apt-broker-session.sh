#!/usr/bin/env bash
# Sourced by the protected publisher after signing preflight. Keep secrets in
# that shell and outside workflow commands, artifacts, and diagnostics.

broker_oidc_session() {
  local audience='urn%3Athree%3Ar2-oidc-broker'
  local ttl_seconds=4200 started_at elapsed
  local access_key secret_key session_token
  local oidc_json oidc_token exchange_json status response_file

  [[ "$R2_BROKER_ORIGIN" =~ ^https://[a-z0-9-]+(\.[a-z0-9-]+)+$ ]] || return 1
  [[ "$ACTIONS_ID_TOKEN_REQUEST_TOKEN" =~ ^[A-Za-z0-9._-]+$ ]] || return 1
  oidc_json=$(printf 'header = "Authorization: bearer %s"\n' "$ACTIONS_ID_TOKEN_REQUEST_TOKEN" |
    curl --disable --config - --globoff --proto '=https' --fail --silent --show-error \
      --max-time 15 --max-filesize 32768 --url "${ACTIONS_ID_TOKEN_REQUEST_URL}&audience=$audience") || return 1
  oidc_token=$(jq -er '.value | strings | select(test("^[A-Za-z0-9._-]+$"))' <<<"$oidc_json" 2>/dev/null) ||
    return 1

  exchange_json=$(jq -n --arg bucket "$R2_APT_BUCKET" --argjson ttl "$ttl_seconds" \
    '{bucket: $bucket, permission: "apt-publish", ttlSeconds: $ttl}') || return 1
  response_file="$GNUPGHOME/broker-response.json"
  started_at=$SECONDS
  status=$(printf 'header = "Authorization: Bearer %s"\n' "$oidc_token" |
    curl --disable --config - --globoff --http1.1 --proto '=https' --fail --silent --show-error \
      --max-time 20 --max-filesize 32768 --header 'Content-Type: application/json' \
      --data-binary "$exchange_json" --output "$response_file" \
      --write-out '%{response_code}' --url "$R2_BROKER_ORIGIN/v1/credentials") || return 1
  [[ "$status" == 200 ]] || return 1

  access_key=$(jq -er '.accessKeyId | strings | select(test("^[A-Za-z0-9]+$"))' "$response_file" 2>/dev/null) ||
    return 1
  secret_key=$(jq -er '.secretAccessKey | strings | select(test("^[A-Za-z0-9+=/_-]+$"))' "$response_file" 2>/dev/null) ||
    return 1
  session_token=$(jq -er '.sessionToken | strings | select(test("^[A-Za-z0-9+=/_-]+$"))' "$response_file" 2>/dev/null) ||
    return 1
  rm -- "$response_file" || return 1
  elapsed=$((SECONDS - started_at))
  # Include a second for the granularity of the shell clock.
  ((elapsed >= 0 && elapsed + 1 < ttl_seconds)) || return 1
  printf '::add-mask::%s\n' "$access_key" "$secret_key" "$session_token"
  export AWS_ACCESS_KEY_ID="$access_key" AWS_SECRET_ACCESS_KEY="$secret_key" AWS_SESSION_TOKEN="$session_token"
}

if ! broker_oidc_session; then
  echo 'The protected job could not obtain the R2 publishing session.' >&2
  exit 1
fi
unset -f broker_oidc_session
