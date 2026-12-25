"""Development aid: every figure of a paper at both widths and in both themes on one page."""
import sys
from pathlib import Path

from . import ROOT
from .figures import Figure, theme as T

base = Path(sys.argv[1])
only = sys.argv[3:]
out = ["<meta charset=utf-8><style>@font-face{font-family:Geist;font-weight:100 900;src:url(file://%s/fonts/web/geist.woff2)}@font-face{font-family:'JetBrains Mono';src:url(file://%s/fonts/web/jetbrains-mono.woff2)}body{margin:0;font-family:Geist}"
       ".l{%s;background:var(--k-surface)}.d{%s;background:var(--k-surface)}div{display:flex;gap:28px;padding:14px;align-items:flex-start}svg{flex:none}</style>"
       % (ROOT, ROOT, T.css_tokens(T.WEB_LIGHT).rstrip(";"), T.css_tokens(T.DARK).rstrip(";"))]
for p in sorted([*(base / "figures").glob("*.toml"), *base.glob("*.toml")]):
    if only and p.stem not in only:
        continue
    if p.name == "paper.toml":
        continue
    f = Figure(p, base)
    a, b = f.canvas(T.WIDE, "web"), f.canvas(T.NARROW, "web")
    for c in (a, b):
        for q in c.problems():
            print(p.stem, q)
    for m in "ld":
        out.append(f'<div class="{m}">{a.svg()}{b.svg()}</div>')
Path(sys.argv[2]).write_text("".join(out))
