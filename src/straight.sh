#!/usr/bin/env bash
# straight.sh OUTFOLDER SEED UNITS SHELL:FILE...  marker scripts in which every branch is taken: "unfinished" in the model and in real shells
set -eu; out=$1 seed=$2 units=$3; shift 3; mkdir -p "$out"
./run ./out/cut straight data/known.txt "$seed" "$units" "$@" > "$out/jobs.json"
./run ./out/cut foretell < "$out/jobs.json" > "$out/model.json"
./box /x/cut shells 6 "sh=/x/sh/dash_0.5.12-12/usr/bin/dash" "bash=/x/sh/bash_5.2.37-2+b11/usr/bin/bash" < "$out/jobs.json" > "$out/shells.json"
