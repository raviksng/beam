#!/bin/zsh
cd "${0:A:h}"
script="$PWD/index.py"
cd ../../work/us || exit 1
umask 077
for i in 0 1 2; do
 nice -n 10 "$HOME/Projects/jharokha/.venv/bin/python" -Bu "$script" "$i" > "scan$i.log" 2>&1 &
done
wait
sqlite3 -readonly matches.db 'select count(*) as scanned, sum(score>=0.4) as matches, sum(n<0) as unavailable from photos'
