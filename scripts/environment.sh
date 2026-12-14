# Sourced by the three entry points. Apple ships bash 3.2.
for prefix in /usr/local /opt/homebrew; do
    if [ -d "$prefix/bin" ]; then PATH="$PATH:$prefix/bin"; fi
    if [ -d "$prefix/opt/node@22/bin" ]; then PATH="$PATH:$prefix/opt/node@22/bin"; fi
    # The smaller Homebrew ffmpeg build may omit the libass subtitle filter.
    if [ -d "$prefix/opt/ffmpeg-full/bin" ]; then PATH="$prefix/opt/ffmpeg-full/bin:$PATH"; fi
done
PATH="$PATH:$HOME/.local/bin:$HOME/.nsh/bin"
export PATH
export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")/.."
