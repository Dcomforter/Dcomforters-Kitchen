#!/usr/bin/env bash
set -euo pipefail

archive=$1
: "${PA_TOKEN:?Missing PythonAnywhere token}"
size=$(stat -c %s "$archive")
if (( size == 0 || size > 24 * 1024 * 1024 )); then
  echo "Refusing empty archive or archive over 24 MiB."
  exit 1
fi
expected=$(sha256sum "$archive" | cut -d' ' -f1)
echo "Release package: $size bytes, SHA-256 $expected"

# Never target a live path or reuse a filename, even on a rerun.
name="release-$(cat /proc/sys/kernel/random/uuid).tar.gz"
path="/home/Dcomforter/.kitchen-rehearsal/$name"
url="https://www.pythonanywhere.com/api/v0/user/Dcomforter/files/path$path"
echo "Temporary file: $path"

request() {
  curl -q --silent --show-error --connect-timeout 10 --max-time 120 \
    --header "Authorization: Token $PA_TOKEN" --output "$RUNNER_TEMP/response" \
    --write-out '%{http_code}' "$@" "$url"
}

cleanup() {
  local status
  status=$(request --request DELETE)
  case "$status" in
    204|404) ;;
    *) echo "Cleanup failed (HTTP $status). Check $path"; exit 1 ;;
  esac
  if [[ $(request) != 404 ]]; then
    echo "Could not verify removal of $path"
    exit 1
  fi
  echo "Confirmed temporary file is absent."
}

status=$(request)
if [[ $status != 404 ]]; then
  echo "Expected unused path, got HTTP $status. No upload attempted."
  exit 1
fi
trap cleanup EXIT
status=$(request --form "content=@$archive")
echo "Upload HTTP $status"
[[ $status == 201 ]]
status=$(request)
echo "Download HTTP $status"
[[ $status == 200 ]]
echo "$expected  $RUNNER_TEMP/response" | sha256sum --check
echo "Downloaded release matches the local SHA-256."
