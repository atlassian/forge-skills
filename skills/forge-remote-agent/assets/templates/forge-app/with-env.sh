#!/usr/bin/env bash
set -euo pipefail
if [[ $# -lt 2 ]]; then
  echo "usage: ./with-env.sh <development|staging|production> <command...>" >&2
  exit 64
fi
env_name=$1
shift
cd "$(dirname "$0")"
file=".env.$env_name"
if [[ ! -f $file ]]; then
  echo "$file not found: create it with AGENT_BASE_URL=https://<agent host>" >&2
  exit 66
fi
set -a
. "./$file"
set +a
if [[ -z ${AGENT_BASE_URL:-} || $AGENT_BASE_URL != https://* ]]; then
  echo "AGENT_BASE_URL in $file must be an https:// URL" >&2
  exit 65
fi
exec "$@"
