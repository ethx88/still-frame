#!/bin/bash
set -euo pipefail
source "$(dirname "$0")/environment.sh"
for script in scripts/*.command scripts/*.sh; do bash -n "$script"; done
exec python3 -B scripts/verify.py "$@"
