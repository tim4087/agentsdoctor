#!/usr/bin/env bash
# agentsdoctor bootstrap installer.
#
#   curl -fsSL https://raw.githubusercontent.com/tim4087/agentsdoctor/main/install.sh | bash
#
# Or, from a checkout:  bash install.sh
set -euo pipefail

SOURCE_URL="https://raw.githubusercontent.com/tim4087/agentsdoctor/main/agentsdoctor"

if [[ ${EUID} -eq 0 ]]; then
  DEST="/usr/local/bin"
else
  DEST="${HOME}/.local/bin"
fi

tmp=""
cleanup() { [[ -n $tmp ]] && rm -f "$tmp"; }
trap cleanup EXIT

if [[ -f ./agentsdoctor && -d ./tests ]]; then
  src="./agentsdoctor"
else
  tmp="$(mktemp /tmp/agentsdoctor.XXXXXX)"
  curl -fsSL "$SOURCE_URL" -o "$tmp"
  src="$tmp"
fi

mkdir -p "$DEST"
install -m 0755 "$src" "$DEST/agentsdoctor"

if ! "$DEST/agentsdoctor" version >/dev/null 2>&1; then
  echo "warning: installed, but 'agentsdoctor version' failed — check python3" >&2
  exit 1
fi

echo "installed: $DEST/agentsdoctor ($("$DEST/agentsdoctor" version))"
case ":$PATH:" in
  *":$DEST:"*) ;;
  *) echo "note: $DEST is not in your PATH" ;;
esac
