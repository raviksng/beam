#!/bin/zsh
cd "${0:A:h}"
export PATH=/usr/sbin:/usr/bin:/bin
exec /usr/bin/python3 -u bridge.py "$@"
