#!/bin/bash
set -euo pipefail
source "$(dirname "$0")/environment.sh"
bash scripts/setup.command --if-needed
# Direct invocation passes through the terminal's opt-in model/data paths.
# The build also supports double-clicking Stillframe.app in Finder.
exec "$PWD/build/Stillframe.app/Contents/MacOS/Stillframe"
