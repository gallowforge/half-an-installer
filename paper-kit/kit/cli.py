"""./paper COMMAND [PAPER]: see README.md."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import ROOT, checks, render, social
from .results import sha
from .source import Paper, run, tool

RED, YEL, GRN, DIM, OFF = ("\033[31m", "\033[33m", "\033[32m", "\033[2m", "\033[0m") if sys.stdout.isatty() else ("",) * 5


def folder(name: str) -> Path:
    for p in (Path(name), ROOT / "papers" / name):
        if (p / "paper.toml").exists():
            return p.resolve()
    raise SystemExit(f"no paper called {name!r}: there is no papers/{name}/paper.toml")


def say(p: Paper, strict=False) -> bool:
    for level, check, msg in p.findings:
        c = {"error": RED, "warning": YEL, "note": DIM}[level]
        print(f"{c}{level:>7}{OFF}  {check:<11}  {msg}")
    e = len(p.errors)
    w = sum(f[0] == "warning" for f in p.findings)
    ok = not e and not (strict and w)
    print(f"{GRN if ok else RED}{p.name}: {e} errors, {w} warnings{OFF}" + ("" if ok or e else " (strict: warnings stop the build)"))
    return ok


def analyse(name):
    d = folder(name)
    p = Paper(d)
    a = p.meta["analysis"]
    shutil.rmtree(d / "derived") if (d / "derived").exists() and (d / "derived/manifest.json").exists() else None
    r = subprocess.run([sys.executable, str(d / a["script"])], env={**os.environ, "PYTHONPATH": str(ROOT), "PYTHONHASHSEED": "0", "TZ": "UTC"}, cwd=d)
    if r.returncode:
        raise SystemExit(f"{a['script']} failed")
    files = sorted(f for f in (d / "derived").glob("*.json"))
    (d / "derived/manifest.json").write_text(json.dumps({
        "inputs": {i: sha(d / i) for i in sorted([*a["inputs"], a["script"]])},
        "outputs": {f"derived/{f.name}": sha(f) for f in files}}, indent=1) + "\n")
    print(f"{p.name}: {len(files)} result files made from {len(a['inputs'])} inputs")


def load(name, anonymous=False) -> Paper:
    p = Paper(folder(name))
    p.anonymous = anonymous
    p.read()
    checks.check_source(p)
    return p


def build(name, strict=False, anonymous=False, quiet=False):
    p = load(name, anonymous)
    if p.errors or (strict and any(f[0] == "warning" for f in p.findings)):
        say(p, strict)
        print("Nothing was built.")
        raise SystemExit(1)
    out = ROOT / "out" / (p.name + ("-anonymous" if anonymous else ""))
    shutil.rmtree(out) if out.exists() and out.parent == ROOT / "out" else None
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "out") as w:
        f = render.pdf(p, out, Path(w))
        checks.check_pdf(p, f)
        if not anonymous:
            checks.check_web(p, render.web(p, out))
            render.standalone(p, out)
            if p.meta.get("opening"):
                social.png(p, out, Path(w))
    (out / "checks.json").write_text(json.dumps({"source": render.fingerprint(p), **checks.summary(p), "abstract_words": p.abstract_words, "pages": p.pages,
                                                 "findings": [list(x) for x in p.findings if x[0] != "note"]}, indent=1, ensure_ascii=False) + "\n")
    if not quiet:
        ok = say(p, strict)
        s = checks.summary(p)
        print(f"  {s['values']} numbers from the data, {s['claims']} statements tested, {s['citations']} sources, {s['figures']} figures, "
              f"{p.abstract_words} words in the abstract, {p.pages} pages")
        print(f"  {out / (p.name + '.pdf')}" + ("" if anonymous else f"\n  {out / 'index.html'}"))
    if p.errors:
        raise SystemExit(1)
    return out


def digest(out: Path) -> dict:
    return {str(f.relative_to(out)): sha(f) for f in sorted(out.rglob("*")) if f.is_file()}


def links(name):
    """Opens every link once and writes what happened to links.json. The only command that uses the network."""
    p = Paper(folder(name))
    p.anonymous = False
    p.read()
    urls = [p.link_of(p.bib[k]) for k in p.cited if k in p.bib and p.link_of(p.bib[k])] + p.links
    old, today, bad = {}, dt.date.today().isoformat(), 0
    for u in dict.fromkeys(urls):
        state, why = visit(u)
        bad += state == "broken"
        old[u] = {"state": state, "checked": today, "why": why}
        print(f"{state:>8}  {u}  {DIM}{why}{OFF}")
        time.sleep(.5)
    (p.dir / "links.json").write_text(json.dumps(old, indent=1) + "\n")
    raise SystemExit(1 if bad else 0)


def visit(u):
    if u.startswith("https://doi.org/"):  # ask the DOI system itself; publishers turn robots away
        u = "https://doi.org/api/handles/" + u.removeprefix("https://doi.org/")
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (link check)"}), timeout=25) as r:
            if "/api/handles/" in u:
                return ("ok", "the DOI resolves") if json.load(r).get("responseCode") == 1 else ("broken", "unknown DOI")
            return "ok", f"HTTP {r.status}"
    except urllib.error.HTTPError as e:
        return ("blocked" if e.code in (401, 403, 405, 429, 503) else "broken"), f"HTTP {e.code}"
    except Exception as e:  # noqa: BLE001  any other failure is a link that did not open
        return "broken", type(e).__name__


def verify(name):
    """A clean copy of what is committed, built twice from the raw data; both must give the committed bytes."""
    d = folder(name)
    dirty = run(["git", "-C", str(ROOT), "status", "--porcelain"])
    if dirty.strip():
        raise SystemExit("commit first: verify works on what is committed\n" + dirty)
    with tempfile.TemporaryDirectory(prefix="verify-", dir=ROOT / "out") as t:
        got = []
        for i in (1, 2):
            c = Path(t) / f"copy{i}" / "paper-kit"
            run(["git", "clone", "-q", "--no-hardlinks", str(ROOT), str(c)])
            got.append(subprocess.Popen(["./paper", "all", d.name], cwd=c, env={**os.environ, "PAPER_KIT_DOWNLOADS": str(ROOT / ".tools/dl"), "TZ": ["UTC", "Pacific/Auckland"][i - 1]},
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True))
        logs = [g.communicate()[0] for g in got]
        for g, l in zip(got, logs):
            if g.returncode:
                raise SystemExit("a clean copy does not build:\n" + l[-3000:])
        outs = [digest(Path(t) / f"copy{i}/paper-kit/out" / d.name) for i in (1, 2)]
        derived = [digest(Path(t) / f"copy{i}/paper-kit/papers" / d.name / "derived") for i in (1, 2)]
    exp = d / "EXPECTED.sha256"
    want = dict(reversed(l.split("  ", 1)) for l in exp.read_text().splitlines()) if exp.exists() else {}
    bad = [f for f in sorted(set(outs[0]) | set(outs[1])) if outs[0].get(f) != outs[1].get(f)]
    bad += [f"derived/{f}" for f, h in digest(d / "derived").items() if any(x.get(f) != h for x in derived)]
    drift = [f for f in sorted(set(want) | set(outs[0])) if want.get(f) != outs[0].get(f)]
    for f in bad:
        print(f"{RED}differs{OFF}  {f}")
    if bad:
        raise SystemExit("two clean builds do not agree")
    print(f"{GRN}{d.name}: two clean copies gave the same {len(outs[0])} files, byte for byte{OFF}")
    if drift:
        exp.write_text("".join(f"{h}  {f}\n" for f, h in outs[0].items()))
        print(f"EXPECTED.sha256 {'updated' if want else 'written'} ({len(drift)} files); commit it")
    else:
        print("and they are the bytes recorded in EXPECTED.sha256")


def latex(name, anonymous=False, compile_=True):
    p = load(name, anonymous)
    if p.errors:
        say(p)
        raise SystemExit(1)
    out = ROOT / "out" / f"{p.name}-latex"
    shutil.rmtree(out) if out.exists() else None
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "out") as w:
        render.latex(p, out, Path(w))
    print(out / "main.tex")
    if compile_:
        t = tool("tectonic")
        r = subprocess.run([t, "-X", "compile", "main.tex", "--outdir", "."], cwd=out, capture_output=True, text=True,
                           env={**os.environ, "XDG_CACHE_HOME": str(ROOT / ".tools/cache"), "SOURCE_DATE_EPOCH": str(render.epoch(p))})
        print("\n".join(l for l in r.stderr.splitlines() if "error" in l.lower() or "Overfull" in l)[:1500])
        if r.returncode:
            raise SystemExit("LaTeX failed")
        print(out / "main.pdf")


def new(name):
    d = ROOT / "papers" / name
    if d.exists():
        raise SystemExit(f"{d} exists")
    shutil.copytree(ROOT / "templates/new", d)
    print(f"{d}: write paper.toml and paper.md; `./paper check {name}` lists what is missing")


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    o = {x for x in sys.argv[1:] if x.startswith("--")}
    cmd, name = (a + ["", ""])[:2]
    name = name or "example"
    strict, anon = "--strict" in o, "--anonymous" in o
    if cmd == "analyse":
        analyse(name)
    elif cmd == "check":
        p = load(name)
        raise SystemExit(0 if say(p, strict) else 1)
    elif cmd == "build":
        build(name, strict, anon)
    elif cmd == "all":
        analyse(name)
        build(name, strict, anon)
    elif cmd == "links":
        links(name)
    elif cmd == "verify":
        verify(name)
    elif cmd == "latex":
        latex(name, anon)
    elif cmd == "cases":
        sys.path.insert(0, str(ROOT / "tests"))
        import cases
        cases.show()
    elif cmd == "new":
        new(name)
    else:
        raise SystemExit("commands: setup, all, analyse, check, build, links, verify, latex, new, cases, test   (see README.md)")


if __name__ == "__main__":
    main()
