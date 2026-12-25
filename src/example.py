"""Inside the sandbox: the nine-line example, cut at every byte, as it is and in braces, in dash and bash, with the real tar, mkdir, rm and mv on a
made-up home folder. The sandbox has no network: curl reads the one archive from a file, any other address fails. Prints JSON."""
import json, os, pathlib, shutil, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
assert os.environ.get("CUT_SANDBOX") == "yes" and not os.listdir("/home")
CHANGE = ["curl", "tar", "mkdir", "rm", "mv"]
B = pathlib.Path(tempfile.mkdtemp()); (B / "bin").mkdir(); (B / "tool").write_text("new\n"); subprocess.run(["tar", "-czf", B / "t.tgz", "-C", B, "tool"], check=True)
for n in CHANGE:  # notes the call and how it ended, and does it
    url = f'for a; do shift; [ "$a" = example.org/t.tgz ] && a=file://{B}/t.tgz; set -- "$@" "$a"; done\n' if n == "curl" else ""
    (B / "bin" / n).write_text(f'#!/bin/dash\nl="{n} $*"\n{url}PATH=/usr/bin /usr/bin/{n} "$@"; r=$?; echo "$r $l" >> "$LOG"; exit $r\n'.replace("#!/bin/dash", "#!/x/sh/dash_0.5.12-12/usr/bin/dash"))
    (B / "bin" / n).chmod(0o755)
(B / "bin/mktemp").symlink_to("/usr/bin/mktemp")
text = open("/x/src/example.sh.txt").read(); whole = None
def one(a):
    t, k, sh = a
    w = pathlib.Path(tempfile.mkdtemp()); h = w / "you"; (h / ".tool/old").mkdir(parents=True); (h / ".tool/old/tool").write_text("old\n"); (h / "letters").mkdir(); (h / "letters/one").write_text("dear\n"); (h / "notes").write_text("mine\n")
    (w / "log").touch(); (w / "t").mkdir()
    p = subprocess.run([sh], input=t[:k].encode(), capture_output=True, cwd=w, env={"PATH": str(B / "bin"), "LOG": str(w / "log"), "HOME": str(h), "TMPDIR": str(w / "t")})
    tidy = lambda s: s.replace(sh + ": ", "").replace(str(h), "/home/you")
    new = [str(x) for x in (w / "t").iterdir()]
    for x in new: tidy = (lambda f, x: lambda s: f(s.replace(x, "/tmp/new")))(tidy, x)
    calls = [tidy(l).split(" ", 1) for l in (w / "log").read_text().splitlines()]
    home = sorted("~/" + str(x.relative_to(h)) for x in h.rglob("*") if x.is_file()) if h.exists() else None
    out = {"ran": [[int(r), c.strip()] for r, c in calls], "status": p.returncode, "says": tidy(p.stderr.decode()).strip(), "home": home}
    shutil.rmtree(w)
    return out
S = {"dash": "/x/sh/dash_0.5.12-12/usr/bin/dash", "bash": "/x/sh/bash_5.2.37-2+b11/usr/bin/bash"}; out = {}
with ThreadPoolExecutor(6) as pool:
    for how, t in (("plain", text), ("braces", open("/x/src/example-braces.sh.txt").read())):
        got = {n: list(pool.map(one, [(t, k, p) for k in range(1, len(t) + 1)])) for n, p in S.items()}
        whole = [c for r, c in got["dash"][-1]["ran"]]
        assert len(whole) == 5 and got["dash"][-1]["status"] == got["bash"][-1]["status"] == 0
        for g in got.values():
            for c in g:
                ok = [w for r, w in c["ran"] if r == 0 and not (w[:4] == "curl" and " -o" not in w)]  # printing changes nothing
                c["class"] = "w" if ok == whole else ("e" if c["status"] else "h") if ok else ("n" if c["status"] else "q")
        out[how] = {"text": t, "cuts": [{n: got[n][i] for n in S} for i in range(len(t))]}
print(json.dumps(out))
