#!/bin/bash
set -euo pipefail
source "$(dirname "$0")/environment.sh"
if [ "$(uname -s)" != "Darwin" ]; then
    echo 'Stillframe cần macOS 15 trở lên để build. Kiểm tra phần dùng chung: bash scripts/check.sh' >&2
    exit 1
fi
if ! command -v python3 >/dev/null; then
    echo 'Cần Python 3.9 trở lên. Xem docs/SETUP.md.' >&2
    exit 1
fi
exec python3 -B scripts/build_mac.py "$@"
