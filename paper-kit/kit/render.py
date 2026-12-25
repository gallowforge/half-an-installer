"""From a clean source to the finished files: PDF, web page, standalone figures, LaTeX."""
from __future__ import annotations

import base64
import copy
import datetime as dt
import hashlib
import json
import os
import re
import shutil
from html import escape
from pathlib import Path
from urllib.parse import quote

from . import ROOT, checks, layout, ruler
from .figures import theme as T
from .figures.parts import num, span
from .figures.shares import rows_of
from .figures.signature import EXPLORE
from .results import fmt
from .source import VALUE, Paper, attr, plain, run, tool

FAVICON = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><style>path{fill:#0b0e13}@media(prefers-color-scheme:dark){path{fill:#f3f5f8}}</style>"
           "<path d='M6.6 14.2H59.8V25.8H27.6Z'/><path d='M30.2 33.2H49.8L59 49.8H21Z'/></svg>")


def refs_block(p):
    if not p.cited:
        return []
    return [{"t": "Header", "c": [1, attr(["unnumbered"], "references"), [{"t": "Str", "c": "References"}]]},
            {"t": "Div", "c": [attr([], "refs"), []]}]


def long_date(p: Paper) -> str:
    d = dt.date.fromisoformat(str(p.meta["date"]))
    return f"{d.day} {d:%B %Y}"


def epoch(p: Paper) -> int:
    d = dt.date.fromisoformat(str(p.meta["date"]))
    return int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.UTC).timestamp())


def lede(p: Paper) -> str:
    return p.lede


def fingerprint(p: Paper) -> str:
    """Names the exact source and kit a file was built from, without a clock or a commit in it."""
    h = hashlib.sha256()
    files = [f for f in p.dir.rglob("*") if f.is_file() and f.name not in ("EXPECTED.sha256",) and "__pycache__" not in f.parts]
    files += [f for d in ("kit", "templates", "styles", "fonts") for f in (ROOT / d).rglob("*")
              if f.is_file() and "__pycache__" not in f.parts and f.name != "private.txt"]
    # by the names below the paper and below the kit: where the two folders lie does not matter
    for n, f in sorted((str(f.relative_to(p.dir.parent if p.dir in f.parents else ROOT)), f) for f in files):
        h.update(n.encode() + b"\0" + hashlib.sha256(f.read_bytes()).digest())
    return h.hexdigest()[:12]


def build_line(p: Paper) -> str:
    s = checks.summary(p)
    return (f"Built from source {fingerprint(p)}. {s['values']} numbers in the text and figure captions were written by the build from the results file; "
            f"{s['claims']} statements were tested against it. Rebuilding gives the same bytes.")


# ------------------------------------------------------------------------------------------- web
def table_of(kind: str, d: dict) -> tuple[list[str], list[list[str]]]:
    """The numbers of a figure as a table, for readers who cannot or do not want to read the picture."""
    f = lambda v, dp=1: num(v, dp)
    iv = lambda e, *a: f'none: {e["exact"]}' if e.get("exact") else span(e["lo"], e["hi"], *a)  # as interval_of draws it
    level = d.get("interval", "95% interval")
    if kind == "story":
        return ["", "What was recorded", "End"], [[e["name"] + (f' ({e["code"]})' if e.get("code") else ""), " / ".join(e["says"]), " ".join(s for s, _ in e["verdict"])] for e in d["lanes"]]
    if kind == "reads":
        return ["", "What it read", "What was recorded", "End"], [[d["lanes"][i]["name"], d["copy_label"] if d["lanes"][i]["reads"] == "copy" else d["thing_label"], " / ".join([*a["code"], *a["says"]]), d["lanes"][i]["verdict"]] for a in d["answers"] for i in a["lanes"]]
    if kind == "pairs":
        first = d["parts"][0][0].capitalize()
        return ["Group", "Row", "Condition", first, "Share"], [[g.get("head", ""), e["name"], r["tag"], f'{r["k"]:,} of {r["n"]:,}', num(100 * r["k"] / r["n"], d.get("dp", 1), "%")] for g in d["groups"] for e in g["items"] for r in e["rows"]] + [
            [g["head"], q["name"], "", f'{q["k"]:,} of {q["n"]:,}', num(0, d.get("dp", 1), "%")] for g in d.get("rest", []) for q in g["items"]]
    if kind == "gates":
        return ["", "Address", "Way in", "End"], [[p["name"], t["family"], d["ways"][t["way"]]["name"], "open" if t["end"] == "false" else "closed"] for p in d["panels"] for t in p["threads"]]
    if kind in EXPLORE:
        line = lambda e, k: " / ".join([*e[k], *([e[k + "_end"]] if e.get(k + "_end") else [])])
        two = d.get("then")
        return [d["facet"], "Case", d["said_label"], d["got_label"], "Counted as", *([d["look_label"], "Then"] if two else [])], [
            [e["facet"], e["head"] + (f'; {e["sub"]}' if e.get("sub") else ""), line(e, "said"), line(e, "got"), d["states"][e["state"]]["label"],
             *([line(e, "look"), two["states"][e["then"]]["label"]] if two else [])] for e in d["cases"]]
    if kind == "forest":
        dp = d["value"].get("dp", 1)
        rows, g = [], ""
        for r in d["rows"]:
            if "group" in r:
                g = r["group"]
            else:
                rows.append([g, r["label"], f(r["v"], dp), iv(r, dp), f'{r["n"]:,}'])
        return ["Group", "Row", "Estimate", level, d["n_label"].capitalize()], rows
    if kind == "matrix" and d["mode"] == "value":
        dp, u = d.get("dp", 1), d.get("unit", "")
        return ["Row", "Column", "Value", level, "Count"], [
            [r, c, num(e["v"], dp, u), iv(e, dp, u), f'{e["k"]:,} of {e["n"]:,}' if "k" in e else f'{e["n"]:,}']
            for i, r in enumerate(d["rows"]) for j, c in enumerate(d["cols"]) if (e := d["cells"][i][j])]
    if kind == "matrix":
        rows = []
        never = next((s["label"] for s in d["states"].values() if s["style"] == "none"), "")
        for g in d["groups"]:
            for r in g["rows"]:
                for c, e in zip(d["cols"], r["cells"]):
                    whole = {None: d.get("untested", "not tested"), "impossible": never}.get(e if not isinstance(e, dict) else 0)  # a cell of which nothing was counted
                    rows.append([g["name"], r["label"], c] + ([whole] * len(d["squares"]) + ["–"] if whole else [" / ".join(d["states"][s]["label"] for s, _ in q) for q in e["strip"]] + [f'{e["n"]:,}']))
        return ["Group", "Row", "Column", *d["squares"], "n"], rows
    if kind == "survival":
        rows = []
        for s in d["series"]:
            for t, n in zip(d["x"]["ticks"], s["at_risk"]):
                e = [q for q in s["steps"] if q[0] <= t][-1]
                rows.append([s["name"], f"{t}", num(100 * e[1], 1, "%"), span(100 * e[2], 100 * e[3], 1, "%"), f"{n:,}"])
        return ["Series", d["x"]["label"].capitalize(), "Share", level, "Still followed"], rows
    if kind == "trend":
        lab = {q["id"]: " ".join(x for x in q["label"] if x) for q in d["periods"]}
        return ["Panel", "Period", "Share", level, "Count"], [
            [p["name"], e["x"], num(e["v"], 0, "%"), iv(e, 0, "%"), f'{e["k"]:,} of {e["n"]:,}'] for p in d["panels"] for e in p["points"] if lab]
    if kind in ("frontier", "trade"):
        dp = 0 if kind == "frontier" else d["x"].get("dp", 1)
        return ["Panel", "Rule", d["x"]["label"].capitalize(), d["y"]["label"].capitalize(), level], [
            [p["name"], e["label"], num(e["x"], dp), num(e["v"], 0, "%"), span(e["lo"], e["hi"], 0, "%") if e.get("lo") is not None else "by construction"]
            for p in d["panels"] for e in p["points"]]
    if kind == "flow":
        rows = []
        for s in d["steps"]:
            rows.append([s["label"][0].upper() + s["label"][1:], f'{s["n"]:,}'])
            rows += [["– left out: " + o["label"], f'{o["n"]:,}'] for o in s.get("out", [])]
        return ["Step", "Count"], rows + [["– " + x["label"].lower(), f'{x["n"]:,}'] for x in d["split"]["parts"]]
    if kind == "hundred":
        dp = d.get("dp", 1)
        return ["Kind", d["became"], "Share", level, "Squares", d["n_label"].capitalize(), "Followed to the end"], [
            [r["label"], d["states"][k]["label"], num(e["v"], e.get("dp", dp), "%"), iv(e, e.get("dp", dp), "%"), f"{q}", f'{r["n"]:,}', f'{r["followed"]:,}'] for r, n in rows_of(d) for k, q in n.items() for e in [r["shares"][k]]]
    if kind == "columns":
        return [d["by"].capitalize(), d["done"].capitalize(), level, "Count"], [
            [f'{e["x"]} {e.get("sub", "")}'.strip(), num(e["v"], d.get("dp", 0), "%"), iv(e, d.get("dp", 0), "%"), f'{e["k"]:,} of {e["n"]:,}'] for e in d["points"]]
    dp = d["value"].get("dp", 1)
    return ["Analysis", "Panel", "Estimate", level, d["n_label"].capitalize()], [
        [(f"{g}: " if g else "") + r["label"], p["name"], num(e["v"], dp), iv(e, dp), f'{r["n"]:,}'] for g, r in grouped(d["rows"]) for p, e in zip(d["panels"], r["est"]) if e]


def grouped(rows):
    """Each row with the head of its group."""
    g = ""
    for r in rows:
        if "group" in r:
            g = r["group"]
        else:
            yield g, r | {"label": r.get("show", r["label"])}


def explorer(f) -> str:
    """The reading glass of a signature figure: one case at a time, by finger, mouse or keyboard. Hidden without scripts;
    the same cases stand in the table under the figure."""
    d, n = f.data, len(f.data["cases"])
    keep = ("head", "sub", "said", "said_end", "got", "got_end", "state", "facet", "then", "look", "look_end")
    load = {"cases": [{k: e[k] for k in keep if e.get(k)} for e in d["cases"]], "count": d["count"], "tally": d["tally"],
            "states": {k: v["label"] for k, v in d["states"].items()}, "first": d.get("first", next((i for i, e in enumerate(d["cases"]) if e["state"] == d["count"]), 0))}
    if d.get("then"):
        load["missed"] = d["then"]["count"]
    t = lambda s: escape(s, quote=False)
    strong = lambda k: " strong" if d.get("strong", "said") == k else ""  # the half that is orange here is the one that is orange in the drawing
    look = f'<div class="half look"><p>{t(d["look_label"])}</p><pre></pre><b></b></div>' if d.get("look_label") else ""
    facets = sorted({e["facet"] for e in d["cases"]})
    pick = "".join(f"<option>{t(x)}</option>" for x in facets)
    arrow = lambda q: f'<svg class="i" viewBox="0 0 16 16" aria-hidden="true"><path d="{q}"/></svg>'
    return (f'<div class="glass" id="glass-{f.name}">'
            f'<label class="pick"><span>{t(d["facet"])}</span><select><option value="">All</option>{pick}</select></label><p class="tally" role="status"></p>'
            f'<button type="button" class="shut" aria-label="Close the case">{arrow("M4 4l8 8M12 4l-8 8")}</button><div class="card"><p class="c-head"></p><p class="c-sub"></p>'
            f'<div class="half said{strong("said")}"><p>{t(d["said_label"])}</p><pre></pre><b></b></div>{look}<div class="half got{strong("got")}"><p>{t(d["got_label"])}</p><pre></pre><b></b></div></div>'
            f'<div class="step"><button type="button" aria-label="Previous case">{arrow("M10 3 5 8l5 5")}</button>'
            f'<input type="range" min="0" max="{n - 1}" value="0" aria-label="Case"><button type="button" aria-label="Next case">{arrow("M6 3l5 5-5 5")}</button></div>'
            f'<script type="application/json">{json.dumps(load, ensure_ascii=False, separators=(",", ":")).replace("<", chr(92) + "u003c")}</script></div>')


def web_figure(p: Paper, f, cls="") -> str:
    w = p.words[f.name]
    t = lambda k: escape(w[k], quote=False)
    a, b = f.canvas(T.WIDE, "web"), f.canvas(T.NARROW, "web")
    head, rows = table_of(f.spec["kind"], f.data)
    tr = lambda cells, tag: "<tr>" + "".join(f"<{tag}{' scope=col' if tag == 'th' else ''}>{escape(c, quote=False)}</{tag}>" for c in cells) + "</tr>"
    glass = explorer(f) if f.spec["kind"] in EXPLORE else ""
    sum_ = f"All {len(rows)} cases as a table" if glass else "The numbers in this figure"
    return (f'<figure class="fig{cls}{" explore" if glass else ""}" id="fig-{f.name}"><figcaption><p class="fig-t"><span>Figure {f.number}.</span> {t("title")}</p>'
            f'<p class="fig-s">{t("subtitle")}</p></figcaption>'
            f'<div class="plot" role="img" aria-label="{escape(w["alt"])}">{a.svg(" class=w aria-hidden=true")}{b.svg(" class=n aria-hidden=true")}</div>{glass}'
            f'<p class="fig-n">{t("note")}</p>'
            f'<details><summary>{sum_}</summary><div class="tbl" tabindex="0" role="region" aria-label="Numbers of Figure {f.number}">'
            f'<table><thead>{tr(head, "th")}</thead><tbody>{"".join(tr(r, "td") for r in rows)}</tbody></table></div></details></figure>')


def rich(p: Paper, s: str, key="") -> str:
    """Words from paper.toml, with the generated numbers marked as they are in the text."""
    out, last = "", 0
    for m in VALUE.finditer(s):
        e = p.values[m[1]]
        out += escape(s[last:m.start()], quote=False) + f'<span class="v{" key" if key and m[0].strip("{}") == key else ""}" data-k="{m[1]}" title="{escape(m[1] + ": " + e.get("says", ""))}">{escape(fmt(e, m[2] or ""), quote=False)}</span>'
        last = m.end()
    return out + escape(s[last:], quote=False)


def side_notes(x, seen: list):
    """A footnote of the source stands beside its line on a wide page, and opens under it on a small one."""
    if isinstance(x, list):
        out = []
        for i in x:
            if isinstance(i, dict) and i.get("t") == "Note":
                seen.append(i)
                n, words = len(seen), []
                for b in i["c"]:
                    words += [{"t": "Space"}] * bool(words) + b["c"]
                out += [{"t": "RawInline", "c": ["html", f'<sup class="nr"><a href="#note-{n}" id="noteref-{n}" aria-label="Note {n}">{n}</a></sup><span class="note" role="note" id="note-{n}"><b>{n}</b> ']},
                        *side_notes(words, seen), {"t": "RawInline", "c": ["html", "</span>"]}]
            else:
                out.append(side_notes(i, seen))
        return out
    return {k: side_notes(v, seen) for k, v in x.items()} if isinstance(x, dict) else x


def opens(p: Paper) -> list:
    """The figures at the top of the page: always Figure 1, and Figure 2 when [opening] names it. So none stands before a lower number."""
    lead = p.meta.get("opening", {})
    named = {lead.get("case"), lead.get("figure")}
    first = sorted(p.figures, key=lambda f: f.number)[:2] if lead else []
    return first[:1] + [f for f in first[1:] if f.name in named]


def web(p: Paper, out: Path) -> str:
    lead = p.meta.get("opening", {})
    top = [f.name for f in opens(p)]
    figs = {f.name: web_figure(p, f, "" if f.name not in top else " large" if f.spec["kind"] in EXPLORE else " beside") for f in p.figures}
    opening = ""
    if top:  # these stand at the top of the page; where the text has them, a line says so
        opening = (f'<section class="wrap opening" aria-label="The first figure, and the finding">{figs[top[0]]}<p class="finding">{rich(p, p.meta["lede"], lead.get("number", ""))}</p>{"".join(figs[n] for n in top[1:])}</section>')
        for f in p.figures:
            if f.name in top:
                figs[f.name] = f'<p class="moved"><a href="#fig-{f.name}">Figure {f.number}</a> stands at the top of this page: {escape(p.words[f.name]["title"], quote=False)}.</p>'
    notes = []
    blocks, toc = [], []
    for b in side_notes(commands(copy.deepcopy(p.blocks), "html"), notes) + refs_block(p):
        if b["t"] == "RawBlock" and b["c"][0] == "figure":
            b = {"t": "RawBlock", "c": ["html", figs[b["c"][1]]]}
        elif b["t"] == "RawBlock" and b["c"][0] == "table":
            b = p.tables[int(b["c"][1]) - 1].html()
        elif b["t"] == "Header":
            r = p.refs.get(b["c"][1][0])
            no = r[0].split(" ")[1] if r else ""
            if b["c"][0] == 1:
                toc.append(f'<a href="#{b["c"][1][0]}"><span>{no}</span>{escape(plain(b["c"][2]).strip())}</a>')
            if no:
                b["c"][2] = [{"t": "Span", "c": [attr(["no"]), [{"t": "Str", "c": no}]]}, *b["c"][2]]
            b["c"][1][2] = []
        blocks.append(b)
    body = p.pandoc(blocks, "html5", "--math-method=mathml", "--shift-heading-level-by=1")
    body = re.sub(r'<a href="(https?://[^"]+)">\1</a>', lambda u: f'<a href="{u[1]}">' + "/<wbr>".join(f"<span>{q}</span>" for q in escape(short_url(u[1].replace("&amp;", "&")), quote=False).split("/")) + "</a>", body)
    body = re.sub(r'(?s)(<div class="csl-right-inline">(?:(?!</div>).)*?)(Accessed: (?:(?!</div>).)*)</div>', lambda m: f'{m[1]}<span class="acc">{ONLINE.sub(" ", m[2])}</span></div>', body)
    body = re.sub(r'(?s)<div class="csl-right-inline">.*?</div>', lambda m: re.sub(r"(\w{12,}\.)(?=[A-Z]\w{12,})(?![^<]*>)", r"\1<wbr>", m[0]), body)  # a long name of a program breaks at its dot
    body, opening = (re.sub(r'(?s)(<h[23][ >].*?</h[23]>|<p class="fig-t">.*?</p>)', lambda h: whole(h[1]), x) for x in (body, opening))
    body = re.sub(r"(?s)<p>.*?</p>", lambda h: re.sub(r"\bCtrl-[A-Z]\b(?![^<]*>)", r'<span class="nb">\g<0></span>', h[0]), body)
    abstract = p.pandoc(p.abstract, "html5")
    face = lambda f: base64.b64encode((ROOT / "fonts/web" / f).read_bytes()).decode()
    fonts = "".join(f'@font-face{{font-family:"{n}";font-weight:{w};font-display:swap;src:url(data:font/woff2;base64,{face(f)}) format("woff2")}}'
                    for n, w, f in (("Geist", "100 900", "geist.woff2"), ("JetBrains Mono", "400 500", "jetbrains-mono.woff2")))
    light = ("color-scheme:light;--bg:#f6f7f9;--bg-1:#eef1f5;--bg-2:#e7ebf1;--ink:#0b0e13;--body:#36404d;--muted:#5a6370;--line:rgba(16,24,40,.11);"
             "--line-2:rgba(16,24,40,.2);--line-3:rgba(16,24,40,.34);--tint:rgba(16,24,40,.05);--ok:#0f783a;--warn:#b8480b;--glow:15,120,58;"
             "--bar:rgba(246,247,249,.88);--focus:#0b0e13;--on-ink:#fff;--ink-hover:#262d39;--mark:rgba(27,61,158,.13);" + T.css_tokens(T.WEB_LIGHT))
    css = (ROOT / "templates/paper.css").read_text().replace("/*DARK*/", T.css_tokens(T.DARK)).replace("/*LIGHTPAGE*/", light)
    s = checks.summary(p)
    tick = '<svg class="i" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8.5 6.4 12 13 4.5"/></svg>'
    passed = [f'{s["values"]} numbers written from the data', f'{s["claims"]} statements tested against the data',
              *([f'{s["citations"]} sources opened, links working'] if s["citations"] else []), f'{s["figures"]} figures with data and a description']
    status = p.meta.get("status", "")
    m = p.meta
    keep = {
        "TITLE": escape(m["title"]), "AUTHOR": escape(m["author"]), "LEDE": escape(lede(p)), "HOME": escape(m["home"]), "ROLE": escape(m["role"]),
        "ROBOTS": '<meta name="robots" content="noindex">\n' if status else "", "FAVICON": quote(FAVICON), "FONTS": fonts, "CSS": css,
        "STATUS": f'<div class="status"><p class="wrap" role="note"><i aria-hidden="true"></i><b>{escape(status)}</b></p></div>' if status else "",
        "HEADLEDE": "" if top else f'<p class="post-lede">{rich(p, m["lede"])}</p>', "OPENING": opening, "SOCIAL": social_tags(p),
        "SERIES": escape(m["series"]), "TOC": "".join(toc), "PDF": f"{p.name}.pdf", "PAGES": str(p.pages), "DATE": str(m["date"]), "DATELONG": long_date(p),
        "PASSED": '<ul class="passed">' + "".join(f"<li>{tick}{x}</li>" for x in passed) + "</ul>",
        "ABSTRACT": abstract, "BODY": body, "BUILD": escape(build_line(p)), "FOOT": escape(m.get("foot", m["author"])), "JS": (ROOT / "templates/paper.js").read_text()}
    html = re.sub(r"\$([A-Z]+)\$", lambda k: keep[k[1]], (ROOT / "templates/paper.html").read_text())
    missing = {c for c in re.sub(r"(?s)<style.*?</style>|<script.*?</script>|<[^>]+>", "", html) if ord(c) > 126} - _web_glyphs()
    if missing:
        p.warn("web", f"the web typeface has no glyph for {' '.join(sorted(missing))}; the browser will use another face for them")
    (out / "index.html").write_text(html)
    return html


def whole(h: str) -> str:
    """In a heading or a title a short word with a hyphen is not cut at the end of a line, "set-up" or "keep-alive", nor is "9 in 100"."""
    return "".join(s if s.startswith("<") else re.sub(r"\b(?:\d+ in \d+\b|(?=[\w-]{3,14}(?![\w-]))\w+(?:-\w+)+)", r'<span class="nb">\g<0></span>', s) for s in re.split(r"(<[^>]+>)", h))


def social_tags(p: Paper) -> str:
    """The preview image needs a full address, so it is named only when paper.toml says where the page will stand."""
    if not p.meta.get("url"):
        return ""
    u = p.meta["url"].rstrip("/")
    t = lambda k, v: f'<meta property="og:{k}" content="{escape(v)}">\n'
    return (t("type", "article") + t("title", p.meta["title"]) + t("description", lede(p)) + t("url", u + "/")
            + t("image", u + "/social.png") + t("image:width", "1200") + t("image:height", "630") + '<meta name="twitter:card" content="summary_large_image">\n')


def _web_glyphs():
    from fontTools.ttLib import TTFont

    return {chr(c) for c in TTFont(ROOT / "fonts/web/geist.woff2").getBestCmap()} | {"\u00a0", "\u2212", "\u202f"}


# ----------------------------------------------------------------------------------------- print
def tq(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


PRINTED = {True: 7 * 72, False: (7 - .33) / 2 * 72}  # the block and the column of templates/paper.typ


def print_figures(p: Paper, work: Path):
    """Writes the figures and returns the printed height of each, in points."""
    high = {}
    for f in p.figures:
        c = f.canvas(T.WIDE if f.wide else T.NARROW, "print")
        (work / f"{f.name}.svg").write_text(c.svg())
        high[f.name] = round(c.h * PRINTED[f.wide] / c.w, 2)
    return high


ADDRESS = 58  # letters of a shown address: about one line of a column


def short_url(u: str) -> str:
    """The address as it is shown in the list of references: without what every address has, and with the middle of a long
    path left out. The link behind it is always the full one."""
    s = re.sub(r"^https?://(www\.)?", "", u).rstrip("/")
    s = re.sub(r"\b([0-9a-f]{7})[0-9a-f]{33}\b", r"\1", s)
    if len(s) <= ADDRESS:
        return s
    p = s.split("/")
    end = p[-1] if len(p[-1]) <= 36 else p[-1][:35].rstrip("-_.") + "…"
    head = p[0]
    for q in p[1:-1]:
        if len(head) + len(q) + len(end) + 4 > ADDRESS:
            break
        head += "/" + q
    return f"{head}/{end}" if head.count("/") == len(p) - 2 else f"{head}/…/{end}"


ONLINE = re.compile(r"\s*\\?\[Online\\?\][.]\s+Available:\s*")  # an address is seen to be one; the day stands beside the title


def typst_entries(s: str) -> str:
    """Turns pandoc's reference list into the two-column entries of the template."""
    def one(m):
        n, body = re.match(r"\s*\\\[(\d+)\\\]\s*(.*)", m[1], re.S).groups()
        body = re.sub(r'#link\("(https?://[^"]+)"\)(?!\[)', lambda u: f'#address({tq(u[1])}, {tq(short_url(u[1]))})', body.strip())
        body = re.sub(r"(?s)\bAccessed: (.*?)#address", lambda t: f"#quiet[Accessed:~{re.sub(r'\s+', '~', ONLINE.sub('', t[1]).strip())}] #address", body)
        return f'#entry("{n}", "{m[2]}")[{body}]\n'
    head, _, tail = s.partition("#block[\n#block[")
    if not tail:
        return s
    items = re.sub(r"#block\[\n(.*?)\n\] <(ref-[^>]+)>\n?", one, "#block[" + tail, flags=re.S)
    return head + "#references[\n" + items.replace("\n] <refs>", "\n]")


SHORT_ITEM = 100  # letters: two lines of a column


def command(s: str) -> bool:
    """A whole command in the text. It stands on a line of its own and is cut between its words only, so that it can be read off and typed."""
    return len(s) > 40 and s.count(" ") > 3 and bool(re.search(r" --?\w", s))


def shell(b, to):
    """A block of commands, ```{.shell}, to be copied: it stays whole, its lines end where the author ended them, and a first line that
    is a comment is its name. In print the name stays a comment, so that a copy with it still runs; on the page it is no part of the copy."""
    first, _, rest = b["c"][1].partition("\n")
    name, code = (first, rest) if first.startswith("# ") and rest else ("", b["c"][1])
    if to == "typst":
        return {"t": "RawBlock", "c": ["typst", f"#shell({tq(name)}, {tq(code)})"]}
    if to == "latex":
        return b | {"c": [attr([]), b["c"][1]]}
    t = lambda s: escape(s, quote=False)
    return {"t": "RawBlock", "c": ["html", f'<div class="shell"><div class="bar"><span>{t(name[2:])}</span><button type="button" hidden>Copy</button></div>'
                                           f'<pre tabindex="0" aria-label="{escape(name[2:] or "commands")}"><code>{t(code)}</code></pre></div>']}


def uncut(x) -> bool:
    """A short command within a sentence that print does not cut: half a command, copied, is another command."""
    return x.get("t") == "Code" and " " in x["c"][1] and "$" in x["c"][1] and len(x["c"][1]) <= 45


def commands(x, to):
    """The same blocks, with every such command as a line of its own."""
    if isinstance(x, list):
        out = [commands(i, to) for i in x]
        for k in range(2, len(x)):  # after the point in bold a whole command begins a line of its own, or the bold words would be drawn out over theirs
            if to == "typst" and isinstance(x[k], dict) and uncut(x[k]) and [x[k - 2].get("t"), x[k - 1].get("t")] == ["Strong", "Space"]:
                out[k - 1] = {"t": "RawInline", "c": ["typst", "#linebreak()"]}
        return out
    if not isinstance(x, dict):
        return x
    if x.get("t") == "CodeBlock" and "shell" in x["c"][0][1]:
        return shell(x, to)
    if x.get("t") == "Code" and command(x["c"][1]) and to != "latex":
        w = x["c"][1].split(" ")
        return {"t": "RawInline", "c": ["typst", "#command(" + ", ".join(map(tq, w)) + ")"] if to == "typst" else
                ["html", '<code class="cmd">' + " ".join(f"<span>{escape(i, quote=False)}</span>" for i in w) + "</code>"]}
    if to == "typst" and uncut(x):
        return {"t": "RawInline", "c": ["typst", f"#box(raw({tq(x['c'][1])}))"]}
    return {k: commands(v, to) for k, v in x.items()}


def _tables(blocks):
    """The name of every section of the appendix, with the number of each of its tables."""
    name = ""
    for b in blocks:
        if b["t"] == "Header":
            name = b["c"][1][0]
        elif b["t"] == "RawBlock" and b["c"][0] == "table":
            yield name, int(b["c"][1])


def pdf(p: Paper, out: Path, work: Path, name=None):
    high = print_figures(p, work)
    blocks, last = [], None
    typ = lambda s: {"t": "RawBlock", "c": ["typst", s]}
    style = p.meta.get("print", {}).get("appendix")
    wide, inside, half = style in ("wide", "wide-later"), False, False
    apart = p.meta.get("print", {}).get("leads") == "apart"
    flow = commands(copy.deepcopy(p.blocks), "typst")
    k = next((k for k, b in enumerate(flow) if b["t"] == "Header" and b["c"][1][0] == p.appendix), None) if wide and p.appendix else None
    turn = p.appendix if style == "wide" else next(  # the section at which the wide pages begin: the first one with a table over the whole width
        (h for h, t in _tables(flow[k:]) if t and p.tables[t - 1].wide), "") if k is not None else ""
    for b in flow + refs_block(p) if k is None else flow[:k] + refs_block(p) + flow[k:]:  # the wide pages come last, so that nothing stands between a heading and its table
        last, before = b, last
        text = inside and b["t"] not in ("Header", "RawBlock")
        if half and not text:
            blocks.append(typ("]"))
        elif text and not half:
            blocks.append(typ("#halves["))
        half = text
        if b["t"] == "RawBlock" and b["c"][0] == "figure":
            f = next(f for f in p.figures if f.name == b["c"][1])
            w = p.words[f.name]
            b = {"t": "RawBlock", "c": ["typst", f'#fig({f.number}, "fig-{f.name}", "{f.name}.svg", {high[f.name]}pt, {tq(w["alt"])}, {"true" if f.wide else "false"}, '
                                                f'{tq(w["title"])}, {tq(w["subtitle"])}, {tq(w["note"])})']}
        elif b["t"] == "RawBlock" and b["c"][0] == "table":
            b = p.tables[int(b["c"][1]) - 1].typst(here=plain(before).strip().endswith(":"), long=inside)  # “… of them:” wants the table right there
        elif b["t"] == "Header" and "unnumbered" not in b["c"][1][1]:
            b["c"][1][1] = []
        elif b["t"] == "Para" and [i["t"] for i in b["c"]] == ["Strong"]:  # bold words that are a paragraph of their own are a small heading
            b = {"t": "Plain", "c": [{"t": "RawInline", "c": ["typst", "#minor["]}, *b["c"], {"t": "RawInline", "c": ["typst", "]"]}]}
        elif apart and b["t"] == "Para" and b["c"][0]["t"] == "Strong":  # a paragraph that begins with its point in bold
            b = {"t": "Plain", "c": [{"t": "RawInline", "c": ["typst", "#lead["]}, *b["c"], {"t": "RawInline", "c": ["typst", "]"]}]}
        elif b["t"] in ("BulletList", "OrderedList"):  # in a list a line may stand alone (paper.typ says why): a short item stays whole
            for item in b["c"] if b["t"] == "BulletList" else b["c"][1]:
                if len(item) == 1 and item[0]["t"] in ("Plain", "Para") and len(plain(item[0])) <= SHORT_ITEM:
                    item[0]["c"] = [{"t": "RawInline", "c": ["typst", "#block(breakable: false, width: 100%)["]}, *item[0]["c"], {"t": "RawInline", "c": ["typst", "]"]}]
        opens = b["t"] == "Header" and b["c"][1][0] == p.appendix != ""
        if wide and b["t"] == "Header" and turn and b["c"][1][0] == turn:  # the heading itself stands on the first wide page
            blocks += [typ("#show: wide-appendix"), typ(layout.MARK)] if opens else [typ(layout.MARK), typ("#show: wide-later")]  # it belongs to its heading, not to a table before it, which may move
            inside = True
        else:
            blocks.append(typ(layout.MARK))
        blocks.append(b)
        if opens and not inside:
            blocks.append(typ("#show: appendix"))
    body = typst_entries(p.pandoc(blocks, "typst-citations"))
    abstract = p.pandoc(p.abstract, "typst-citations")
    d = dt.date.fromisoformat(str(p.meta["date"]))
    m, anon = p.meta, p.anonymous
    src = (f'#import "paper.typ": *\n#show: paper.with(title: {tq(m["title"])}, short: {tq(m.get("short", m["title"]))}, '
           f'author: {tq("Author and links withheld for review" if anon else m["author"])}, home: {tq("" if anon else m["home"].removeprefix("https://").strip("/"))}, '
           f'date: {tq(long_date(p))}, dt: datetime(year: {d.year}, month: {d.month}, day: {d.day}, hour: 0, minute: 0, second: 0), status: {tq(m.get("status", ""))}, series: {tq(m["series"])}, '
           f'keywords: ({", ".join(tq(k) for k in m.get("keywords", []))},), description: {tq(lede(p))}, abstract: [{abstract}])\n\n{body}\n'
           + (f"#block(width: 240.12pt)[#build[{build_line(p)}]]\n" if k is not None else f"#build[{build_line(p)}]\n"))
    shutil.copy(ROOT / "templates/paper.typ", work / "paper.typ")
    target = out / f"{name or p.name}.pdf"
    pages = layout.Layout(src, [tool("typst"), "compile", "--jobs", "2", "--ignore-system-fonts", "--font-path", str(ROOT / "fonts/print"),
                                "--creation-timestamp", str(epoch(p)), "--pdf-standard", "ua-1"], work,
                          front=("fig", next(f.number for f in p.figures if f.name == m["opening"]["figure"])) if m.get("print", {}).get("figure_on_page_one") else None,
                          sentences=m.get("print", {}).get("sentences") == "whole")
    moves = pages.best()
    last = pages.text(moves, pages.balance(moves))
    done = pages.chosen(last)
    if ruler.idle(ruler.read(done)[-1]):  # a page for the line of the build alone
        done = pages.chosen(last.replace("#build[", "#build-foot["))
    if left_out := sum(bool(g.error) for g in pages.seen.values()):
        print(f"{left_out} of {len(pages.seen)} positions left out, where Typst drops a line of the text or cannot set a list")
    shutil.copy(done, target)
    p.moved = {pages.floats[i][3]: d for i, d in moves.items() if d}
    return target


def standalone(p: Paper, out: Path):
    d = out / "figures"
    d.mkdir(exist_ok=True)
    for f in p.figures:
        for dark in (False, True):
            (d / f"{f.name}{'-dark' if dark else ''}.svg").write_text(f.standalone(p.words[f.name], p.meta.get("status", ""), dark))


# ----------------------------------------------------------------------------------------- LaTeX
def tex_escape(s: str) -> str:
    s = re.sub(r"([&%$#_{}])", r"\\\1", s.replace("\\", r"\textbackslash "))
    for a, b in (("“", "``"), ("”", "''"), ("’", "'"), ("‘", "`"), ("−", "$-$"), ("×", r"$\times$"), ("·", r"\textperiodcentered ")):
        s = s.replace(a, b)
    return s


def latex(p: Paper, out: Path, work: Path) -> Path:
    print_figures(p, work)
    for f in p.figures:  # a PDF per figure, from the same drawing
        (work / "one.typ").write_text(f'#set page(width: auto, height: auto, margin: 0pt)\n#image("{f.name}.svg", width: {(T.WIDE if f.wide else T.NARROW) * T.PT_PER_UNIT}pt)')
        run([tool("typst"), "compile", "--ignore-system-fonts", "--font-path", str(ROOT / "fonts/print"), "--creation-timestamp", str(epoch(p)),
             str(work / "one.typ"), str(out / f"{f.name}.pdf")])
    blocks = []
    for b in commands(copy.deepcopy(p.blocks), "latex") + refs_block(p):
        if b["t"] == "RawBlock" and b["c"][0] == "figure":
            f = next(f for f in p.figures if f.name == b["c"][1])
            w = {k: tex_escape(v) for k, v in p.words[f.name].items()}
            env = "figure*" if f.wide else "figure"
            b = {"t": "RawBlock", "c": ["latex", f"\\begin{{{env}}}[!tbp]\\kitfigure{{{f.name}.pdf}}{{{w['title']}}}{{{w['subtitle'].rstrip('.')}}}{{{w['note']}}}{{fig-{f.name}}}\\end{{{env}}}"]}
        elif b["t"] == "RawBlock" and b["c"][0] == "table":
            b = p.tables[int(b["c"][1]) - 1].latex(tex_escape)
        blocks.append(b)
        if b["t"] == "Header" and b["c"][1][0] == p.appendix != "":
            blocks.append({"t": "RawBlock", "c": ["latex", "\\setcounter{subsection}{0}\\renewcommand{\\thesubsection}{A.\\arabic{subsection}}"]})
    m, status = p.meta, p.meta.get("status", "")
    keep = {"TITLE": tex_escape(m["title"]), "AUTHOR": tex_escape("Anonymous" if p.anonymous else m["author"]), "DATE": long_date(p),
            "STATUS": f"\\textbf{{{tex_escape(status)}.}} " if status else "", "ABSTRACT": p.pandoc(p.abstract, "latex"),
            "BODY": re.sub(r"\\url\{([^{}]+)\}", lambda u: f"\\href{{{u[1]}}}{{\\nolinkurl{{{short_url(u[1]).replace(chr(8230), '...')}}}}}",
                           p.pandoc(blocks, "latex").replace("\u00a0", "~"))}
    (out / "main.tex").write_text(re.sub(r"\$([A-Z]+)\$", lambda k: keep[k[1]], (ROOT / "templates/paper.tex").read_text()))
    return out / "main.tex"
