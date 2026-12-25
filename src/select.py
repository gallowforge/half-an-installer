"""From addresses to distinct scripts, with a count of what fell out and why. -> data/scripts/NNN.sh (not released), data/selection.json"""
import collections, glob, hashlib, json, pathlib, re, subprocess
rows = json.load(open("data/raw/found.json")); R = pathlib.Path("data/raw/fetch"); S = pathlib.Path("data/scripts"); S.mkdir(exist_ok=True)
for f in S.glob("*"): f.unlink()
pilot_urls = {l.split()[1].rstrip("/") for l in open("pilot/urls.txt")}; pilot_sha = {l.split()[0] for l in open("pilot/sha256.txt")}
norm = lambda u: re.sub(r"^https?://", "", u).rstrip("/").replace("/master/", "/HEAD/").replace("/main/", "/HEAD/").replace("refs/heads/HEAD", "HEAD")
pilot_norm = {norm(u) for u in pilot_urls}
by = collections.defaultdict(list)
for r in rows["commands"]:
    if not r["left_out"]: by[r["url"]].append(r)
out = collections.Counter(); scripts = {}
def why(u, rs, d, b):
    if not [r for r in rs if r["shell"] in ("sh", "bash", "dash", "ash")]: return "another shell"
    if d["curl"] or not b: return "nothing came back"
    if (d["status"] or 0) >= 400: return "the server answered with an error"
    head = b.lstrip(b"\xef\xbb\xbf \t\r\n")[:300]
    if head[:1] == b"<" or b"<html" in head.lower(): return "a web page, no script"
    if head[:2] == b"#!" and not re.match(rb"#!\s*\S*?(?:env\s+(?:-\S+\s+)?)?(?:/\S*/)?(sh|bash|dash|ash|ksh|zsh)\b", head): return "a script in another language"
    if head[:2] != b"#!" and not re.search(rb"^\s*(?:if |for |while |case |set -|function |[A-Za-z_]\w*=|[A-Za-z_]\w*\s*\(\))", b, re.M): return "plain text, no script"
    if b"\0" in b: return "binary data"
for u in sorted(by):
    d = json.load(open(R / (hashlib.sha256(u.encode()).hexdigest()[:16] + ".json")))
    p = R / (hashlib.sha256(u.encode()).hexdigest()[:16] + ".body"); b = p.read_bytes() if p.exists() else b""
    w = why(u, by[u], d, b)
    if not w and (norm(u) in pilot_norm or norm(d["final"] or "") in pilot_norm or d["sha256"] in pilot_sha): w = "looked at in the pilot"
    out[w or "kept"] += 1
    if not w: scripts.setdefault(d["sha256"], []).append((u, d, by[u]))
sel = []
for i, (h, a) in enumerate(sorted(scripts.items(), key=lambda x: x[0])):  # the order says nothing about the project
    b = (R / (hashlib.sha256(a[0][0].encode()).hexdigest()[:16] + ".body")).read_bytes()
    told = collections.Counter("bash" if r["shell"] == "bash" else "sh" for _, _, rs in a for r in rs if r["shell"] in ("sh", "bash", "dash", "ash"))
    shell = "bash" if told["bash"] >= told["sh"] else "sh"
    head = (R / (hashlib.sha256(a[0][0].encode()).hexdigest()[:16] + ".head")).read_text(errors="replace").lower().split("\n\n")
    last = [x for x in re.split(r"\r?\n\r?\n", (R / (hashlib.sha256(a[0][0].encode()).hexdigest()[:16] + ".head")).read_text(errors="replace").lower()) if x.startswith("http/")][-1]
    sel.append({"id": f"s{i + 1:03d}", "sha256": h, "bytes": len(b), "told": shell, "both": len(told) == 2, "crlf": b.count(b"\r\n"), "http": a[0][1]["http"], "length": "content-length:" in last, "chunked": "transfer-encoding: chunked" in last,
                "readmes": len({r["repo"] for _, _, rs in a for r in rs}), "forms": dict(collections.Counter(r["form"] for _, _, rs in a for r in rs)), "urls": sorted({u for u, _, _ in a})})
    (S / f"s{i + 1:03d}.sh").write_bytes(b)
json.dump({"left_out_addresses": out, "scripts": sel}, open("data/raw/selection.json", "w"), indent=1)
print(dict(out)); print(len(sel), "distinct scripts;", collections.Counter(s["told"] for s in sel), "windows line ends:", sum(s["crlf"] > 0 for s in sel), "told both:", sum(s["both"] for s in sel))
