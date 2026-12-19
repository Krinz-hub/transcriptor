#!/bin/sh
# Publish only the browser app to the specified project's default Hosting site.
set -eu
cd "$(dirname "$0")/.."

if [ "$#" -ne 1 ] || ! printf '%s\n' "$1" | grep -Eq '^[a-z][a-z0-9-]{4,28}[a-z0-9]$'; then
  echo "Usage: sh scripts/deploy_firebase.sh YOUR_PROJECT_ID" >&2
  exit 1
fi

# The Firebase CLI needs Node 22. Leave the system's Node installation alone.
capbox_firebase() {
  npx --yes --package=node@22 --package=firebase-tools@16.0.1 firebase "$@"
}

python3 scripts/build_static.py
capbox_firebase login
capbox_firebase deploy --only hosting --project "$1"
