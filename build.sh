#!/usr/bin/env bash
set -e; cd "$(dirname "$0")"; mkdir -p out; gcc -O2 -static -o out/mark src/mark.c; cd src/cut; ../../run go vet . ; CGO_ENABLED=0 ../../run go build -trimpath -p 2 -o ../../out/cut .
