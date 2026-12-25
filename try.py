#!/usr/bin/env python3
"""try.py SCRIPT [sh|bash]: reads a script, runs nothing of it, and shows the places where a download that stops leaves it unfinished without an error.
Needs out/cut (./build.sh). The same program and the same rules as in the paper: it says what may happen, not what will.
"By the narrow rule" counts only the places where something lasting (a file in its place, a package, a service) is there and something lasting is missing."""
import json, pathlib, subprocess, sys
if len(sys.argv) not in (2, 3) or (len(sys.argv) == 3 and sys.argv[2] not in ("sh", "bash")): sys.exit(__doc__)
here = pathlib.Path(__file__).resolve().parent; f = pathlib.Path(sys.argv[1]).resolve(); text = f.read_bytes()
shell = sys.argv[2] if len(sys.argv) == 3 else "bash" if b"bash" in text.split(b"\n", 1)[0] else "sh"
if not (here / "out/cut").exists(): sys.exit("first run ./build.sh")
def cuts(how):
    r = subprocess.run([here / "out/cut", "cuts", here / "data/known.txt", how, "", f"{shell}:{f}"], capture_output=True, text=True)
    if r.returncode or not r.stdout.strip(): sys.exit(f"it could not be read: {r.stderr.strip()[:300]}")
    d = json.loads(r.stdout)
    if d.get("refused"): sys.exit(f"the parser refuses it: {d['refused']}")
    return d
d = cuts("as-is"); quiet = [(x["a"], x["b"]) for x in d["begun"] if x["c"] == "h"]; loud = sum(x["b"] - x["a"] + 1 for x in d["begun"] if x["c"] == "e")
n = sum(b - a + 1 for a, b in quiet); lasting = [(x["a"], x["b"]) for x in d.get("narrow", []) if x["c"] == "h"]
print(f"{f.name}, read as {shell}: {len(text)} bytes, {len(text) - 1} places to cut")
print(f"unfinished, and the shell reports no error: {n}\n  of these by the narrow rule:              {sum(b - a + 1 for a, b in lasting)}\nunfinished, with an error:                  {loud}")
lines = {}
for a, b in quiet:
    for k in range(a, b + 1):  # of each line the longest part that is not the whole line, or the whole line if there is none
        l = text.count(b"\n", 0, k - 1) + 1; whole = text[k - 1:k] == b"\n" or text[k:k + 1] == b"\n"
        if not whole or l not in lines: lines[l] = k
starred = {text.count(b"\n", 0, k - 1) + 1 for a, b in lasting for k in range(a, b + 1)}
for l, k in list(lines.items())[:12]:
    mark = "*" if l in starred else " "
    print(f" {mark}line {l}: the shell gets as far as  {text[:k].split(b'\n')[-1 if not text[:k].endswith(b'\n') else -2].decode(errors='replace').strip()[-70:]}")
if len(lines) > 12: print(f"  and {len(lines) - 12} more lines")
if lasting: print(" * somewhere in this line also by the narrow rule")
if n or loud:
    w = cuts("braces"); left = sum(x["b"] - x["a"] + 1 for x in w["begun"] if x["c"] in "eh")
    print(f"with {{ on a line before it (but after a first line with #!) and }} on a line after it: {left}")
sys.exit(1 if n else 0)
