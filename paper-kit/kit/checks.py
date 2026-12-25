"""The checks that need the whole paper or the finished files. Each one exists because of a rule in STANDARD.md."""
from __future__ import annotations

import datetime as dt
import json
import os
import re
from html.parser import HTMLParser
from pathlib import Path

from . import ROOT, layout, ruler
from .source import DIGIT, HOLE, RAWREF, Paper, plain

HYPE = re.compile(r"\b(novel|groundbreaking|ground-breaking|revolutionary|unprecedented|remarkabl[ey]|striking(?:ly)?|dramatic(?:ally)?|"
                  r"cutting-edge|state-of-the-art|game-chang\w+|paradigm|seamless\w*|robustly|clearly|obviously|undeniabl[ey]|prove[sn]?|"
                  r"first ever|very|extremely|huge|massive|surprising(?:ly)?|crucial(?:ly)?|leverag\w+|delve\w*)\b", re.I)
CAUSE = re.compile(r"\b(causes?|caused|causing|leads? to|led to|results? in|resulted in|drives?|driven by|due to|because of|thanks to|the effect of|the impact of)\b", re.I)
LOOSE = re.compile(r"\b(half|twice|double[sd]?|triple[sd]?|\w+fold|majority|several times|a third|a quarter|two thirds|three quarters)\b", re.I)
SIGNIF = re.compile(r"\bsignifican(t|tly|ce)\b", re.I)
PLACE = re.compile(r"\b(universit(?:y|ies)|college|faculty of|department of|institute of technology)\b", re.I)
TIME = re.compile(r"\b(?:took|spent|spending|worked|working|wrote|built|finished|completed)\b[^.]{0,40}\b(?:hour|day|week|month|weekend|evening)s?\b(?! per)", re.I)


def _words(name):
    p = ROOT / "kit/words" / name
    return [w.strip() for w in p.read_text().splitlines() if w.strip() and not w.startswith("#")] if p.exists() else None


def check_source(p: Paper):
    abstract = plain(p.abstract).strip()
    n, lim = len(abstract.split()), p.meta.get("abstract", {})
    lo, hi = lim.get("min_words", 120), lim.get("max_words", 250)
    if not n:
        p.error("abstract", "there is no abstract")
    elif not lo <= n <= hi:
        p.error("abstract", f"the abstract has {n} words; the limits are {lo} to {hi}")
    p.abstract_words = n
    for part, found in p.limits.items():
        if sum(len(s.split()) for s in found) < 8:
            p.error("limits", f"the {part} states no limit: mark the sentence with [ … ]{{.limit}}")
    if p.meta.get("labels_by_model") and "model" not in " ".join(p.limits["abstract"]):
        p.error("limits", "labels were made by a model (paper.toml), and the limits in the abstract do not say so")
    if not any(b["t"] == "Header" and "limits" in b["c"][1][1] for b in p.blocks):
        p.error("limits", "there is no section marked {.limits}")
    if not any(b["t"] == "Header" and "deviations" in b["c"][1][1] for b in p.blocks):
        p.error("limits", "there is no section marked {.deviations}: every departure from the plan is listed, or “none” is said")

    # citations
    links = json.loads((p.dir / "links.json").read_text()) if (p.dir / "links.json").exists() else {}
    day = dt.date.fromisoformat(str(p.meta["date"]))
    for key in p.cited:
        e = p.bib.get(key)
        if not e:
            continue
        opened = e.get("urldate", "")
        try:
            if dt.date.fromisoformat(opened) > day:
                p.error("citation", f"{key}: opened on {opened}, after the date of the paper")
        except ValueError:
            p.error("citation", f"{key}: no opened-on date (urldate = {{YYYY-MM-DD}})")
        if len(e.get("supports", "")) < 20:
            p.error("citation", f"{key}: 'supports' must say what the source says that it is cited for")
        url = p.link_of(e)
        if not url:
            p.error("citation", f"{key}: no url and no doi")
        else:
            p.links.append(url)
    for key in sorted(set(p.bib) - set(p.cited)):
        p.warn("citation", f"{key} is in references.bib and never cited")
    for url in dict.fromkeys(p.links):
        s = links.get(url)
        if not s:
            p.error("link", f"{url} was never checked; run: ./paper links {p.name}")
        elif s["state"] == "broken":
            p.error("link", f"{url} did not open on {s['checked']}: {s['why']}")
        elif s["state"] == "blocked":
            p.warn("link", f"{url} refuses automatic visits ({s['why']}); open it by hand")
        if s and (day - dt.date.fromisoformat(s["checked"])).days > 30:
            p.error("link", f"{url} was last checked on {s['checked']}, more than 30 days before the date of the paper")

    # words
    head = {k: str(p.meta.get(k, "")) for k in ("title", "short", "series", "status", "author")} | {"lede": p.lede}
    for k, t in head.items():
        if HOLE.search(t):
            p.error("placeholder", f"paper.toml, {k}: a placeholder is left: {t!r}")
        elif k == "title" and DIGIT.search(t):
            p.warn("typed", f"paper.toml, title: a typed number: {t!r}")
    texts = [("abstract", abstract)] + _sections(p) + [(f"paper.toml, {k}", t) for k, t in head.items()]
    for cls, what in (("limits", "limits"), ("deviations", "changes from the plan")):
        for i, b in enumerate(p.blocks):
            if b["t"] == "Header" and cls in b["c"][1][1] and (i + 1 == len(p.blocks) or p.blocks[i + 1]["t"] == "Header"):
                p.error("limits", f"the section on {what} is empty")
    figs = [(f"{n}.toml", " ".join(w.values())) for n, w in p.words.items()]
    for f in p.figures:
        drawn = ". ".join(f.labels)
        figs.append((f"labels in {f.name}", drawn))
        if HOLE.search(drawn):
            p.error("placeholder", f"labels in {f.name}: a placeholder is left")
    countries, private = _words("countries.txt") or [], _words("private.txt")
    if private is None:
        p.findings.append(("note", "names", "kit/words/private.txt is not on this machine; only the public word lists were used"))
    ban = re.compile(r"\b(" + "|".join(map(re.escape, countries + (private or []))) + r")\b", re.I) if countries or private else None
    for where, t in texts + figs:
        for m in PLACE.finditer(t):
            p.error("names", f"{where}: names a university or a department: “{_around(t, m)}”")
        for m in ban.finditer(t) if ban else ():
            p.error("names", f"{where}: names a place: “{_around(t, m)}”")
        for m in TIME.finditer(t):
            p.error("names", f"{where}: says how long work took: “{_around(t, m)}”")
        for m in HYPE.finditer(t):
            p.warn("wording", f"{where}: “{m[0]}” praises or insists; say what was measured: “{_around(t, m)}”")
        if not p.meta.get("causal_design"):
            for m in CAUSE.finditer(t):
                p.warn("wording", f"{where}: “{m[0]}” claims a cause, and this design does not support one: “{_around(t, m)}”")
        for m in SIGNIF.finditer(t):
            p.warn("wording", f"{where}: “{m[0]}”: give the interval instead: “{_around(t, m)}”")
        if where.startswith(("abstract", "Results", "Conclusion")):
            for m in LOOSE.finditer(t):
                p.warn("typed", f"{where}: “{m[0]}” is a number in words that no data can correct: “{_around(t, m)}”")
    if not p.figures:
        p.warn("figure", "the paper has no figure")


def _sections(p):
    out, name, buf = [], None, []
    for b in p.blocks:
        if b["t"] == "Header" and b["c"][0] == 1:
            if name:
                out.append((name, " ".join(buf)))
            name, buf = plain(b["c"][2]).strip(), []
        else:
            buf.append(plain(b))
    return out + ([(name, " ".join(buf))] if name else [])


def _around(t, m):
    a, b = max(0, m.start() - 24), min(len(t), m.end() + 24)
    return ("…" if a else "") + t[a:b].strip() + ("…" if b < len(t) else "")


# ---------------------------------------------------------------------- the finished web page
class _Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.targets, self.external, self.bad, self.levels = [], [], [], [], []
        self.lang = self.title = False
        self.css = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "html":
            self.lang = bool(a.get("lang"))
        if tag == "title":
            self.title = True
        if tag == "style":
            self.css = True
        if tag == "a" and a.get("href", "").startswith("#"):
            self.targets.append(a["href"][1:])
        if tag in ("img", "script", "iframe", "source", "video", "audio", "embed", "object") and (a.get("src") or a.get("data")):
            u = a.get("src") or a.get("data")
            if not u.startswith("data:"):
                self.external.append(f"<{tag}> {u}")
        if tag == "link" and a.get("rel") not in ("canonical", "author", "alternate") and not a.get("href", "").startswith("data:"):
            self.external.append(f"<link rel={a.get('rel')}> {a.get('href')}")
        if tag == "img" and not a.get("alt"):
            self.bad.append("an <img> without alt text")
        if a.get("role") == "img" and not a.get("aria-label"):
            self.bad.append("a figure without a label for screen readers")
        if re.fullmatch(r"h[1-6]", tag):
            self.levels.append(int(tag[1]))

    def handle_endtag(self, tag):
        if tag == "style":
            self.css = False

    def handle_data(self, d):
        if self.css:
            for u in re.findall(r"url\(\s*['\"]?([^'\")]{1,80})", d) + re.findall(r"@import\s+(\S+)", d):
                if not u.startswith(("data:", "#")):
                    self.external.append(f"css {u}")


def check_web(p: Paper, html: str):
    h = _Page()
    h.feed(html)
    for u in h.external:
        p.error("web", f"the page would fetch something: {u}")
    for i in {i for i in h.ids if h.ids.count(i) > 1}:
        p.error("web", f"the id {i!r} is used twice")
    for t in sorted(set(h.targets) - set(h.ids)):
        p.error("web", f"a link points at #{t}, which does not exist")
    for b in sorted(set(h.bad)):
        p.error("web", b)
    if not (h.lang and h.title):
        p.error("web", "the page has no language or no title")
    if h.levels.count(1) != 1 or any(b - a > 1 for a, b in zip(h.levels, h.levels[1:])):
        p.error("web", f"the headings skip a level: {h.levels}")
    if "⟦" in html or "{{" in html or "}}" in re.sub(r"(?s)<style.*?</style>|<script.*?</script>", "", html):
        p.error("placeholder", "an unfilled mark reached the web page")
    if m := RAWREF.search(re.sub(r"(?s)<style.*?</style>|<script.*?</script>", "", html)):
        p.error("reference", f"{m[0]} reached the web page as it is typed")


# ---------------------------------------------------------------------- the finished PDF
def check_pdf(p: Paper, path: Path):
    from pypdf import PdfReader

    r = PdfReader(str(path))
    p.pages = len(r.pages)
    pages = []
    for pg in r.pages:
        pages.append(pg.extract_text())
    for fault in ruler.faults(ruler.read(path), p.meta.get("print", {}).get("appendix") in ("wide", "wide-later")):  # nothing leaves its column or the page, and nothing lies on anything else
        p.error("pdf", fault)
    if p.meta.get("print", {}).get("figure_on_page_one"):
        first = next(f.number for f in p.figures if f.name == p.meta["opening"]["figure"])
        if (1, first) not in layout.numbers(ruler.read(path))["fig"]:
            p.error("pdf", f"Figure {first} should stand on page 1 and does not")
    text = "\n".join(pages)
    flat = re.sub(r"\s+", " ", text)
    if "⟦" in text or "{{" in text:
        p.error("placeholder", "an unfilled mark reached the PDF")
    if m := RAWREF.search(text):
        p.error("reference", f"{m[0]} reached the PDF as it is typed")
    fonts = {}
    for pg in r.pages:
        _fonts(pg.get("/Resources"), fonts, set())
    for name, (kind, embedded) in sorted(fonts.items()):
        if not embedded:
            p.error("pdf", f"the typeface {name} is not embedded (arXiv refuses this)")
        if kind == "/Type3":
            p.error("pdf", f"{name} is a bitmap (Type 3) typeface (arXiv refuses this)")
    if "/JavaScript" in str(r.trailer["/Root"].get("/Names", "")) or "/OpenAction" in r.trailer["/Root"]:
        p.error("pdf", "the PDF contains a script or an open action")
    if not r.trailer["/Root"].get("/MarkInfo", {}).get("/Marked"):
        p.error("pdf", "the PDF is not tagged, so a screen reader cannot follow it")
    if not (r.metadata and r.metadata.title):
        p.error("pdf", "the PDF has no title")
    for w in ("first", "different", "file"):  # ligatures must come out as letters
        if w in plain(p.blocks) and w not in flat:
            p.error("pdf", f"the word “{w}” cannot be read back from the PDF; a ligature is broken")
    status = p.meta.get("status")
    if status:
        for i, pg in enumerate(r.pages):
            if status.lower() not in re.sub(r"\s+", " ", pg.extract_text()).lower():
                p.error("pdf", f"page {i + 1} does not carry the status “{status}”")
    if p.meta.get("max_pages") and p.pages > p.meta["max_pages"]:
        p.error("pdf", f"{p.pages} pages; the limit is {p.meta['max_pages']}")
    return fonts


def _fonts(res, out, seen):
    if res is None:
        return
    res = res.get_object()
    if id(res) in seen:
        return
    seen.add(id(res))
    for f in (res.get("/Font") or {}).values():
        f = f.get_object()
        d = f["/DescendantFonts"][0].get_object() if "/DescendantFonts" in f else f
        fd = d.get("/FontDescriptor")
        fd = fd.get_object() if fd else {}
        out[str(f.get("/BaseFont", "?"))] = (f.get("/Subtype"), any(k in fd for k in ("/FontFile", "/FontFile2", "/FontFile3")))
    for x in (res.get("/XObject") or {}).values():
        x = x.get_object()
        if "/Resources" in x:
            _fonts(x["/Resources"], out, seen)


def summary(p: Paper) -> dict:
    """What the page may say about itself. Only what was really checked."""
    return {"values": sum(p.used.values()), "claims": p.claims, "citations": len(p.cited),
            "figures": len(p.figures), "warnings": sum(f[0] == "warning" for f in p.findings)}
