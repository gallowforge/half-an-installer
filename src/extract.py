"""Every command in a README that hands curl or wget to a shell. -> data/found.json
Three forms: pipe (curl … | sh), string (sh -c "$(curl …)"), subst (bash <(curl …)). The address is taken out by program."""
import json, glob, re, collections, sys, html
SH = r"(?:/?(?:usr/)?(?:local/)?bin/)?(sh|bash|zsh|ksh|dash|ash|fish)"
SUDO = r"(?:(?:sudo|doas)(?:\s+-[A-Za-z]+(?:\s+root)?)*\s+)?(?:(?:/usr/bin/)?env\s+)?(?:[A-Z_a-z][A-Z_a-z0-9]*=\S*\s+)*"
GET = r"\b(?:curl|wget)\b"
PIPE = re.compile(rf"({GET}[^|\n]*?)\|\s*(?:tee\s+\S+\s*\|\s*)?{SUDO}{SH}(?![\w./-])([^\n|;&`]*)")
STRING = re.compile(rf"{SUDO}{SH}\s+(?:-[a-z]+\s+)*-[a-z]*c\s+[\"']?(?:\$\(|`)\s*({GET}[^)`\n]*)[)`]")
SUBST = re.compile(rf"(?:{SUDO}{SH}|\bsource|(?<!\S)\.)\s+(?:-\w+\s+)*(?:<\s+)?<\(\s*({GET}[^)\n]*)\)")
URL = re.compile(r"https?://[^\s\"'<>|)`\\]+")
BARE = re.compile(r"(?<![\w./@-])(?:[a-z0-9-]+\.)+(?:sh|io|com|dev|org|net|app|ai|cloud|rs|run|me|xyz|co|land|tools|so|link)(?:/[^\s\"'<>|)`\\]*)?(?![\w@])", re.I)
FLAGS = re.compile(r"(?<=\s)(?:-[A-Za-z]*[oOHAeubdxmr]|--(?:output|header|user-agent|proto|connect-timeout|max-time|retry|referer|data|user|tlsv1\.\d|retry-delay|output-document|timeout|tries))(?:=|\s+)(?:\"[^\"]*\"|'[^']*'|\S+)")
def address(get):
    m = URL.search(get)
    if m: return m[0]
    m = BARE.search(FLAGS.sub(" ", get))
    return m[0] if m else None
def reason(u):
    if u is None: return "no address in the command"
    if re.search(r"\$|\{|\}|%7B|<|\*|\[|\bVERSION\b|YOUR|your-|example\.|/(?:user|username|owner|org)/", u): return "a variable or a placeholder in the address"
    if re.match(r"https?://(?:localhost|127\.|0\.0\.0\.0|192\.168|10\.)", u): return "an address on the reader's own computer"
rows, readmes, repos = [], 0, 0
for f in sorted(glob.glob("data/raw/readmes/*.json")):
    for r in json.load(open(f)):
        repos += 1
        t = r["text"]
        if not t: continue
        readmes += 1
        t = html.unescape(re.sub(r"\\\r?\n\s*", " ", t))
        t = "\n".join(l for l in t.split("\n") if len(l) < 20000 and re.search(GET, l))  # no other line can match; the patterns are slow on long lines
        for form, rx in (("pipe", PIPE), ("string", STRING), ("subst", SUBST)):
            for m in rx.finditer(t):
                get, shell, rest = (m[1], m[2], m[3]) if form == "pipe" else (m[2], m[1], "")
                u = address(get)
                u = u.rstrip(".,;:") if u else u
                tool = "wget" if re.match(r"\s*wget", get) else "curl"
                rows.append({"repo": r["repo"], "stars": r["stars"], "form": form, "tool": tool, "shell": shell or "source", "url": u, "args": bool(re.search(r"\s-s\s|--\s|\s-\s", rest)) , "left_out": reason(u), "cmd": m[0][:300]})
json.dump({"repositories": repos, "with_readme": readmes, "commands": rows}, open("data/raw/found.json", "w"), indent=0)
c = collections.Counter
print(repos, "repositories", readmes, "READMEs;", len(rows), "commands in", len({r["repo"] for r in rows}), "repositories")
print(c(r["left_out"] for r in rows)); print(c(r["form"] for r in rows)); print(c(r["shell"] for r in rows)); print(c(r["tool"] for r in rows))
print(len({r["url"] for r in rows if not r["left_out"]}), "addresses")
