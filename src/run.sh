#!/usr/bin/env bash
# The counted run: every script of data/scripts cut at every byte by the model, as it is and with both remedies; then the two checks of the model.
[ -n "${CUT_INSIDE:-}" ] || exec "$(dirname "$0")/../run" bash "$0"  # the whole run inside one limit
set -eu; cd "$(dirname "$0")/.."; mkdir -p data/cuts out/v out/s; export GOMEMLIMIT=700MiB
echo "begun $(date -u +%FT%TZ), program $(sha256sum out/cut | cut -c1-16), plan $(sha256sum PLAN.md | cut -c1-16)" | tee -a data/run.log
mapfile -t A < <(python3 -I -c 'import json; [print(f"{s["told"]}:data/scripts/{s["id"]}.sh") for s in json.load(open("data/raw/selection.json"))["scripts"]]')
K=data/known.txt
cuts() {
./run ./out/cut cuts $K as-is ""      "${A[@]}" > data/cuts/as-is.jsonl &
./run ./out/cut cuts $K as-is bash    "${A[@]}" > data/cuts/as-bash.jsonl & wait
./run ./out/cut cuts $K braces ""     "${A[@]}" > data/cuts/braces.jsonl &
./run ./out/cut cuts $K function ""   "${A[@]}" > data/cuts/function.jsonl & wait
}
markers() {
bash src/validate.sh out/v 20261225 14 "${A[@]}"
python3 -I src/compare_final.py out/v > data/validation.json
D=/x/sh/dash_0.5.12-12/usr/bin/dash
for how in braces function string; do mkdir -p out/v-$how
  ./run ./out/cut rejob $how 60 < out/v/jobs.json > out/v-$how/jobs.json
  ./run ./out/cut foretell < out/v-$how/jobs.json > out/v-$how/model.json
  ./box /x/cut shells 6 "sh=$D" "bash=/x/sh/bash_5.2.37-2+b11/usr/bin/bash" < out/v-$how/jobs.json > out/v-$how/shells.json
  python3 -I src/compare_final.py out/v-$how > data/validation-$how.json
done
}
unfinished() { # marker scripts in which every branch is taken: "unfinished" itself against the shells
bash src/straight.sh out/s 20261226 14 "${A[@]}"
python3 -I src/unfinished.py out/s > data/unfinished.json
}
parse_only() {
B=(); for a in "${A[@]}"; do B+=("${a%%:*}:/x/texts/${a##*/}"); done
TEXTS=$PWD/data/scripts ./box /x/cut noexec /x/known.txt 7 60 /x/sh/dash_0.5.12-12/usr/bin/dash /x/sh/bash_5.2.37-2+b11/usr/bin/bash "${B[@]}" > data/noexec.jsonl
TEXTS=$PWD/data/scripts ./box /usr/bin/python3 -I /x/src/parse.py "${B[@]}" > data/parse.json
}
cuts & a=$!; { markers; unfinished; } & b=$!; parse_only & c=$!; wait $a; wait $b; wait $c  # three independent parts, side by side
for f in data/cuts/{as-is,as-bash,braces,function}.jsonl data/noexec.jsonl; do [ "$(wc -l < $f)" = ${#A[@]} ] || { echo "incomplete: $f" | tee -a data/run.log; exit 1; }; done
echo "ended $(date -u +%FT%TZ)" | tee -a data/run.log
