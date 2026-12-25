"""Inside the sandbox. What the reader's command and the braces depend on. First part: dash and bash only parse the real texts (-n), nothing of them runs.
parse.py SHELL:FILE...  Second part: small scripts of our own that really run. Prints JSON."""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
assert os.environ.get("CUT_SANDBOX") == "yes"
SH = {"sh": ["/x/sh/dash_0.5.12-12/usr/bin/dash"], "bash": ["/x/sh/bash_5.2.37-2+b11/usr/bin/bash", "--norc", "--noprofile"]}
def reads(shell, text): return subprocess.run([*SH[shell], "-n"], input=text, capture_output=True, env={"PATH": "/nowhere"}).returncode == 0
def one(a):
    told, path = a.split(":", 1); t = open(path, "rb").read()
    first, _, rest = t.partition(b"\n") if t.startswith(b"#!") else (b"", b"", t)
    w = (first + b"\n" if first else b"") + b"{\n" + rest.rstrip(b"\n") + b"\n}\n"
    inner = re.search(rb"(?m)^\s*(shopt\s+-s\b[^\n]*\b(extglob|expand_aliases)|alias\s+[\w-]+=)", t)
    return {"told": told, "hash_bang": t.startswith(b"#!"), "crlf": b"\r\n" in t, "whole": reads(told, t), "dash": reads("sh", t), "braced": reads(told, w), "extglob_or_alias": bool(inner)}
with ThreadPoolExecutor(6) as p: R = list(p.map(one, sys.argv[1:]))
bash = [r for r in R if r["told"] == "bash" and r["whole"]]
def run(shell, text): return (lambda r: [r.stdout.decode().split(), r.returncode])(subprocess.run(SH[shell], input=text.encode(), capture_output=True, env={"PATH": "/usr/bin"}))
brace = lambda t: "{\n" + t + "}\n"
E, A, B = "shopt -s extglob\ncase aaa in +(a)) echo M1;; esac\n", "shopt -s expand_aliases\nalias say=echo\nsay M1\n", "echo M1\na=(x y)\necho M2\n"
print(json.dumps({"scripts": len(R), "hash_bang": sum(r["hash_bang"] for r in R), "crlf": sum(r["crlf"] for r in R), "told_bash": sum(r["told"] == "bash" for r in R), "dash_refuses": sum(not r["dash"] for r in bash),
    "braced_refused": sum(r["whole"] and not r["braced"] for r in R), "extglob_or_alias": sum(r["extglob_or_alias"] for r in R),
    "own": {"extglob": run("bash", E), "extglob_in_braces": run("bash", brace(E)), "alias": run("bash", A), "alias_in_braces": run("bash", brace(A)), "bash_text_in_dash": run("sh", B)}}, indent=1))
