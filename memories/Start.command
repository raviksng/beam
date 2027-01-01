#!/bin/zsh
cd "${0:A:h}"
script="$PWD/search.py"
cd ../../work/us || exit 1
if ! curl -fsS http://127.0.0.1:18769/stats >/dev/null; then
 "$HOME/Projects/jharokha/.venv/bin/python" -Bu "$script" &
 service=$!
 sleep 1
fi
open -a "Google Chrome" http://127.0.0.1:18769/
if [[ -n $service ]]; then wait "$service"; fi
