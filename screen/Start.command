#!/bin/zsh
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if curl -fsS --max-time 2 http://127.0.0.1:18765/ 2>/dev/null | grep -q 'Beam · Home cinema'; then
    open http://127.0.0.1:18765
    exit
fi
(sleep 2; open http://127.0.0.1:18765) &
exec ../../work/cast/bin/python -u server.py
