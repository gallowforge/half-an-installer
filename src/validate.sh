#!/usr/bin/env bash
# validate.sh OUTFOLDER SEED UNITS SHELL:FILE...  marker scripts, cut at every byte, in real shells and in the model
set -eu; out=$1 seed=$2 units=$3; shift 3; here=$(cd "$(dirname "$0")/.." && pwd); mkdir -p "$out"
"$here/run" "$here/out/cut" gen "$here/data/known.txt" "$seed" "$units" "$@" > "$out/jobs.json"
"$here/run" "$here/out/cut" foretell < "$out/jobs.json" > "$out/model.json"
D=/x/sh/dash_0.5.12-12/usr/bin/dash
"$here/box" /x/cut shells 6 "sh=$D" "bash=/x/sh/bash_5.2.37-2+b11/usr/bin/bash" < "$out/jobs.json" > "$out/shells.json"
