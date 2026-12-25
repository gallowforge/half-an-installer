"""Reads one paper: paper.toml, paper.md, references.bib, derived/ and figures/. Everything that can be wrong
with the source is recorded here as a finding; rendering starts only when no error is left."""
from __future__ import annotations

import json
import re
import subprocess
import tomllib
from pathlib import Path

from . import ROOT
from .figures import Figure, FigureError, theme as T
from .results import ResultError, fmt, holds, sha
from .tables import Table

READER = "markdown+raw_attribute-implicit_figures-yaml_metadata_block"
VALUE = re.compile(r"\{\{\s*([A-Za-z0-9_.\-]+?)(?::([a-z]+))?\s*\}\}")
DIGIT = re.compile(r"\d")
RAWREF = re.compile(r"@((?:sec|fig|tab):[\w-]+)")
HOLE = re.compile(r"\b(TODO|TBD|TBC|FIXME|XXX+|TK|LOREM|IPSUM)\b|\?\?\?|\bXX?%|\bN%|\[(?:citation needed|ref|cite)\]|\bplaceholder\b", re.I)


def tool(name: str) -> str:
    p = ROOT / ".tools/bin" / name
    if not p.exists():
        raise SystemExit(f"{name} is not installed in this project. Run: ./paper setup")
    return str(p)


class Failed(SystemExit):
    """A tool stopped with an error; `stderr` is all that it said."""

    stderr = ""


def run(cmd, text=None, **kw) -> str:
    r = subprocess.run(cmd, input=text, capture_output=True, text=True, **kw)
    if r.returncode:
        e = Failed(f"{Path(cmd[0]).name} failed:\n{r.stderr.strip()[:4000]}")
        e.stderr = r.stderr
        raise e
    if r.stderr.strip():
        print(r.stderr.strip()[:2000])
    return r.stdout


def plain(x) -> str:
    """The words of a pandoc element, as one string."""
    if isinstance(x, list):
        return "".join(plain(i) for i in x)
    if not isinstance(x, dict):
        return ""
    t, c = x.get("t"), x.get("c")
    if t == "Str":
        return c
    if t in ("Space", "SoftBreak", "LineBreak"):
        return " "
    if t in ("Code", "Math"):
        return c[1]
    if t == "Quoted":
        q = "‘’" if c[0]["t"] == "SingleQuote" else "“”"
        return q[0] + plain(c[1]) + q[1]
    if t in ("Span", "Link", "Div", "Cite"):
        return plain(c[1])
    if t == "Header":
        return plain(c[2]) + " "
    if t in ("Para", "Plain"):
        return plain(c) + " "
    if t == "RawBlock" and c[0] == "table":
        return c[2] + " "
    if t in ("Image", "RawInline", "RawBlock", "CodeBlock"):
        return ""
    return plain(c) if isinstance(c, list) else ""


NUM = re.compile(r"(?:^|[(\[“])[\d.,]*\d$")
UNIT = re.compile(r"(?:ms|s|min|h|[KMGT]B)(?![\w’'-])")
SMALL = re.compile(r"^[(\[“]?\d\d?$")  # "9 calls", "16 calls": a short word stays with its small number
PLAIN = set("of and or to in at on with for by from it we is are was were as that but if so than".split())
SHORT = re.compile(r"[a-z]{2,6}[).,;:]*$")
NOUN = re.compile(r"^[(\[“]?(?:[Ss]tep|[Vv]ersion|[Hh]ypothesis|[Rr]eader|[Rr]ow)s?$")


def tied(a, b, before="", after="") -> bool:
    """Whether the space between two words must not end a line."""
    if NUM.search(a):
        return bool(UNIT.match(b) or b == "of" and after[:1].isdigit() or SMALL.match(a) and SHORT.match(b) and b.rstrip(".,;:)") not in PLAIN)
    if a == "of":
        return bool(NUM.search(before) and b[:1].isdigit())
    return bool(re.match(r"\d+\.\d+\.\d", b) and re.search(r"[A-Za-z#]$", a) and a[:1].isupper() or re.match(r"v\d\b", b) and a[:1].isupper() or NOUN.match(a) and re.match(r"\d{1,2}(?!\d)", b))


def tie(s: str) -> str:
    """bind() for a note, which is a string."""
    w = s.split(" ")
    return w[0] + "".join(("\u00a0" if tied(w[k - 1], w[k], w[k - 2] if k > 1 else "", w[k + 1] if k + 1 < len(w) else "") else " ") + w[k] for k in range(1, len(w)))


def bind(x):
    """The same text, in which "0.1 s" and "12 of 12" are never cut over two lines."""
    if isinstance(x, dict):
        return {k: bind(v) if isinstance(v, (list, dict)) else v for k, v in x.items()}
    if not isinstance(x, list):
        return x
    x = [bind(i) for i in x]
    gaps = [k for k, i in enumerate(x) if isinstance(i, dict) and i.get("t") == "Space"]
    if not gaps:
        return x
    ends = [-1, *gaps, len(x)]
    word = [plain(x[a + 1:b]) for a, b in zip(ends, ends[1:])]  # what stands between two spaces
    for n, k in enumerate(gaps):
        cited = x[k + 1:k + 2] and isinstance(x[k + 1], dict) and x[k + 1].get("t") == "Cite"  # "[33]." does not open a line
        if cited or tied(word[n], word[n + 1], word[n - 1] if n else "", word[n + 2] if n + 2 < len(word) else ""):
            x[k] = {"t": "Str", "c": "\u00a0"}
    return x


def attr(cls=(), id="", **kv):
    return [id, list(cls), [[k.replace("_", "-"), v] for k, v in kv.items()]]


class Paper:
    def __init__(self, folder):
        self.dir = Path(folder).resolve()
        self.name = self.dir.name
        self.findings: list[tuple[str, str, str]] = []  # level, check, message
        self.meta = tomllib.loads((self.dir / "paper.toml").read_text())
        self.values: dict = {}
        self.used: dict[str, int] = {}
        self.figures: list[Figure] = []
        self.tables: list[Table] = []
        self.words: dict[str, dict] = {}
        self.cited: list[str] = []
        self.bib: dict[str, dict] = {}
        self.limits = {"abstract": [], "conclusion": []}
        self.claims = 0
        self.blocks: list = []
        self.abstract: list = []

    def error(self, check, msg):
        self.findings.append(("error", check, msg))

    def warn(self, check, msg):
        self.findings.append(("warning", check, msg))

    @property
    def errors(self):
        return [f for f in self.findings if f[0] == "error"]

    # ------------------------------------------------------------------ values
    def load_values(self):
        d = self.dir / "derived"
        man = d / "manifest.json"
        if not man.exists():
            return self.error("stale", f"no derived/manifest.json; run: ./paper analyse {self.name}")
        m = json.loads(man.read_text())
        want = set(self.meta["analysis"]["inputs"]) | {self.meta["analysis"]["script"]}
        for p in sorted(want - set(m["inputs"])):
            self.error("stale", f"{p} was not an input when the results were made; run: ./paper analyse {self.name}")
        for p, h in m["inputs"].items():
            f = self.dir / p
            if not f.exists():
                self.error("stale", f"{p} is missing, but the results were made from it")
            elif sha(f) != h:
                self.error("stale", f"{p} has changed since the results were made; run: ./paper analyse {self.name}")
        for p, h in m["outputs"].items():
            f = self.dir / p
            if not f.exists():
                self.error("stale", f"{p} is missing; run: ./paper analyse {self.name}")
            elif sha(f) != h:
                self.error("stale", f"{p} is not what the analysis wrote; results are never edited by hand")
        self.made = set(m["outputs"])
        r = d / "results.json"
        if r.exists():
            self.values = json.loads(r.read_text())["values"]

    def value(self, key, form, where):
        e = self.values.get(key)
        if e is None:
            self.error("value", f"{where}: no value called {key!r} in derived/results.json")
            return "⟦missing⟧"
        try:
            s = fmt(e, form or "")
        except ResultError as x:
            self.error("value", f"{where}: {key} {x}")
            return "⟦missing⟧"
        self.used[key] = self.used.get(key, 0) + 1
        return s

    def fill(self, s: str, where: str) -> str:
        return VALUE.sub(lambda m: self.value(m[1], m[2], where), s)

    def refer(self, s: str, where: str) -> str:
        """A note is a string: @sec:method becomes the words "Section 4", as in the text."""
        def name(m):
            if hit := self.refs.get(m[1]) or self.refs.get(m[1].removeprefix("sec:")):
                return hit[0].replace(" ", "\u00a0")
            self.error("reference", f"{where}: @{m[1]} points at nothing")
            return "⟦missing⟧"
        return RAWREF.sub(name, s)

    def test(self, expr, where):
        try:
            if not holds(expr, self.values):
                self.error("claim", f"{where}: the data no longer support the words: {expr}")
            else:
                self.claims += 1
        except (ResultError, SyntaxError, TypeError) as x:
            self.error("claim", f"{where}: {x}")

    # ------------------------------------------------------------------ the text
    def read(self):
        self.load_values()
        self.load_bib()
        self.lede = self.fill(self.meta["lede"], "paper.toml, lede")
        if self.meta.get("lede_holds"):
            self.test(self.meta["lede_holds"], "paper.toml, lede")
        src = (self.dir / "paper.md").read_text()
        doc = json.loads(run([tool("pandoc"), "-f", READER, "-t", "json"], src))
        self.api = doc["pandoc-api-version"]
        body = []
        for b in doc["blocks"]:
            if b["t"] == "Div" and "abstract" in b["c"][0][1]:
                self.abstract = b["c"][1]
            else:
                body.append(b)
        self.blocks = body
        self.number_things()
        self.section, self.in_results, self.sec_title = "abstract", True, "Abstract"
        self.abstract = self.walk(self.abstract)
        out = []
        for b in self.blocks:
            if b["t"] == "Header" and b["c"][0] == 1:
                self.sec_title = plain(b["c"][2]).strip()
                classes = b["c"][1][1]
                self.section = "conclusion" if "conclusion" in classes else "results" if "results" in classes else "text"
                self.in_results = self.section != "text"
            out.append(self.block(b))
        self.blocks, self.abstract = bind(out), bind(self.abstract)
        for kin in Table.align(self.tables):
            self.findings.append(("note", "table", f"Tables {kin[0].number} to {kin[-1].number} have the same heads and look alike; one table with a line for each part is found faster"))
        lead = self.meta.get("opening", {})
        if lead.get("number") and "{{" + lead["number"] + "}}" not in self.meta["lede"]:
            self.error("claim", f"paper.toml, opening: number names {lead['number']!r}, which the lede does not use")
        for k in ("case", "figure"):
            if lead and (k in lead or k == "figure") and lead.get(k) not in self.words:
                self.error("figure", f"paper.toml, opening: {k} must name a figure of the text, not {lead.get(k)!r}")
        if lead and not self.meta.get("lede_holds"):
            self.error("claim", "paper.toml: the lede is the finding of the page; 'lede_holds' must test it against the results")
        return self

    def number_things(self):
        self.refs, nf, nt, h1, h2 = {}, 0, 0, 0, 0
        self.appendix = ""  # the name of the heading that opens the appendix: the sections under it are A.1, A.2
        for b in self.blocks:
            if b["t"] == "Header":
                (id_, cls, _) = b["c"][1]
                if "unnumbered" in cls:
                    if b["c"][0] == 1:
                        self.appendix, h2 = id_ if plain(b["c"][2]).startswith("Appendix") else "", 0
                    continue
                if b["c"][0] == 1:
                    self.appendix = ""
                if b["c"][0] == 1:
                    h1, h2 = h1 + 1, 0
                    self.refs[id_] = (f"Section {h1}", id_)
                elif b["c"][0] == 2:
                    h2 += 1
                    self.refs[id_] = (f"Section {'A' if self.appendix else h1}.{h2}", id_)
            if b["t"] == "Table":
                nt += 1
                if (id_ := b["c"][0][0]) and not id_.startswith("tab:"):
                    self.error("table", f"Table {nt}: its name is {id_!r}; the name of a table starts with tab:")
                self.refs[id_ or f"tab:{nt}"] = (f"Table {nt}", (id_ or f"tab:{nt}").replace(":", "-"))
            im = self.sole_image(b)
            if im and im["c"][2][0].endswith(".toml"):
                nf += 1
                name = Path(im["c"][2][0]).stem
                self.refs[f"fig:{name}"] = (f"Figure {nf}", f"fig-{name}")

    @staticmethod
    def sole_image(b):
        if b["t"] in ("Para", "Plain") and len(b["c"]) == 1 and b["c"][0]["t"] == "Image":
            return b["c"][0]

    def block(self, b):
        im = self.sole_image(b)
        if im:
            return self.figure(im)
        if b["t"] == "Table":
            return self.table(b)
        return self.walk(b)

    def table(self, b):
        n = len(self.tables) + 1
        where = f"Table {n}, section “{self.sec_title}”"
        kv = b["c"][0][2]
        for q in kv:
            if q[0] == "note":
                q[1] = tie(self.refer(self.fill(q[1], where), where))
        for w in {q[0] for q in kv} - {"note"} | set(b["c"][0][1]) - {"page", "column"}:
            self.error("table", f"{where}: {w!r} is not known; a caption may carry .page, .column and note")
        rest = self.walk(b["c"][1:])
        try:
            t = Table({"t": "Table", "c": [b["c"][0], *rest]}, n)
        except ValueError as x:
            self.error("table", f"{where}: {x}")
            return {"t": "Para", "c": []}
        if not t.title:
            self.warn("table", f"{where}: no title; a table ends with a line “: what it shows”")
        if t.merged:
            self.error("table", f"{where}: merged cells are not supported; a row with only its first cell filled is a heading")
        self.tables.append(t)
        return {"t": "RawBlock", "c": ["table", str(n), t.words()]}

    def walk(self, x):
        if isinstance(x, list):
            out = []
            for i in x:
                r = self.walk(i)
                out.extend(r) if isinstance(r, tuple) else out.append(r)
            return out
        if not isinstance(x, dict) or "t" not in x:
            return x
        t, c = x["t"], x.get("c")
        where = f"section “{self.sec_title}”"
        if t == "Str":
            return self.string(c, where)
        if t == "Cite":
            return self.cite(x, where)
        if t == "Span":
            (id_, cls, kv), inner = c
            kv = dict(kv)
            if "typed" in cls:  # a number that is part of the design, with the reason it may be typed
                if len(kv.get("reason", "")) < 8:
                    self.error("typed", f"{where}: “{plain(inner)}” is marked as typed without a reason")
                return tuple(inner)
            if "claim" in cls:
                if "holds" not in kv:
                    self.error("claim", f"{where}: “{plain(inner)}” is marked as a claim without a test")
                else:
                    self.test(kv["holds"], f"{where}, “{plain(inner)[:60]}”")
                keep, self.in_results = self.in_results, "claim" if self.in_results else False
                out = self.walk(inner)
                self.in_results = keep
                return tuple(out)
            if "limit" in cls:
                if self.section in self.limits:
                    self.limits[self.section].append(plain(inner))
                return tuple(self.walk(inner))
        if t in ("Code", "CodeBlock", "Math", "RawInline", "RawBlock"):
            if t in ("RawInline", "RawBlock"):
                self.error("source", f"{where}: raw {c[0]} in the source would reach only one of the outputs")
            return x
        if t == "Link":
            self.links.append(c[2][0]) if not c[2][0].startswith("#") else None
            return {"t": t, "c": [c[0], self.walk(c[1]), c[2]]}
        if t == "Table":
            self.error("table", f"{where}: a table inside a list or a block; tables stand alone")
        if t == "Image":
            self.error("figure", f"{where}: an image inside a line; figures stand alone, one TOML file each")
            return x
        if isinstance(c, list):
            return {"t": t, "c": self.keep_head(t, c) if t in ("Header", "Div", "Span", "Quoted", "OrderedList") else self.walk(c)}
        return x

    def keep_head(self, t, c):
        if t == "Header":
            return [c[0], c[1], self.walk(c[2])]
        return [c[0], self.walk(c[1])]

    links: list

    def string(self, s, where):
        parts, last = [], 0
        for m in VALUE.finditer(s):
            if m.start() > last:
                parts.append({"t": "Str", "c": s[last:m.start()]})
            e = self.values.get(m[1], {})
            parts.append({"t": "Span", "c": [attr(["v"], data_k=m[1], title=f"{m[1]}: {e.get('says', '')}"),
                                             self.spaced(self.value(m[1], m[2], where))]})
            last = m.end()
        if last < len(s):
            rest = s[last:]
            parts.append({"t": "Str", "c": rest})
        for p in parts:
            if p["t"] == "Str":
                if "{{" in p["c"] or "}}" in p["c"]:
                    self.error("placeholder", f"{where}: a broken value mark: {s!r}")
                if HOLE.search(p["c"]):
                    self.error("placeholder", f"{where}: a placeholder is left: {s!r}")
                elif self.in_results and DIGIT.search(p["c"]):
                    self.warn("typed", f"{where}: the number {p['c']!r} is typed, not generated")
        return tuple(parts) if parts else {"t": "Str", "c": s}

    @staticmethod
    def spaced(s):
        out = []
        for i, w in enumerate(s.split(" ")):
            if i:
                out.append({"t": "Space"})
            out.append({"t": "Str", "c": w})
        return out

    def cite(self, x, where):
        cs, shown = x["c"]
        ids = [c["citationId"] for c in cs]
        if all(i.startswith(("fig:", "sec:", "tab:")) for i in ids):
            out = []
            for i in ids:
                hit = self.refs.get(i) or self.refs.get(i.removeprefix("sec:"))
                if not hit:
                    self.error("reference", f"{where}: @{i} points at nothing")
                    hit = ("⟦missing⟧", "")
                a, _, b = hit[0].partition(" ")
                if out:
                    out.append({"t": "Str", "c": ", "})
                out.append({"t": "Link", "c": [attr(["xref"]), [{"t": "Str", "c": f"{a}\u00a0{b}" if b else a}], [f"#{hit[1]}", ""]]})
            return tuple(out)
        for i in ids:
            if i not in self.bib:
                self.error("citation", f"{where}: [@{i}] is not in references.bib")
            if i not in self.cited:
                self.cited.append(i)
        return x

    # ------------------------------------------------------------------ figures
    def figure(self, im):
        path = self.dir / im["c"][2][0]
        where = path.name
        if path.suffix != ".toml":
            self.error("figure", f"{where}: figures are drawn from a TOML file and a data file, never pasted as an image")
            return {"t": "Para", "c": []}
        try:
            f = Figure(path, self.dir)
        except (FigureError, FileNotFoundError, tomllib.TOMLDecodeError) as x:
            self.error("figure", str(x))
            return {"t": "Para", "c": []}
        f.number, f.labels = len(self.figures) + 1, []
        self.figures.append(f)
        s = f.spec
        self.words[f.name] = w = {k: self.refer(self.fill(s.get(k, ""), f"{where}, {k}"), f"{where}, {k}") for k in ("title", "subtitle", "alt", "note")}
        w["note"] = tie(w["note"])
        typed = s.get("typed", {})
        for k in ("title", "subtitle", "alt", "note"):
            left = VALUE.sub(" ", s.get(k, ""))
            for t, why in typed.items():
                if len(why) < 8:
                    self.error("typed", f"{where}: {t!r} is allowed without a reason")
                left = left.replace(t, " ")
            left = re.sub(r"\bSection \d+(\.\d+)?", " ", left)
            for n in re.findall(r"\S*\d\S*", left):
                self.warn("typed", f"{where}, {k}: the number {n!r} is typed, not generated")
            if HOLE.search(s.get(k, "")):
                self.error("placeholder", f"{where}, {k}: a placeholder is left")
        if len(w["alt"]) < 80:
            self.error("figure", f"{where}: the alt text is missing or too short to stand in for the figure ({len(w['alt'])} characters)")
        if not w["subtitle"]:
            self.error("figure", f"{where}: no subtitle saying what is measured")
        if w["title"].count(". ") or w["title"].endswith(".") or len(w["title"]) > 110:
            self.error("figure", f"{where}: the title is one plain sentence of at most 110 characters, without a full stop")
        if not s.get("holds"):
            self.error("claim", f"{where}: the title makes a claim; 'holds' must test it against the results")
        else:
            self.test(s["holds"], f"{where}, title “{w['title'][:50]}…”")
        if f.data is None:
            self.error("figure", f"{where}: no data file ({s.get('data', 'none named')})")
        else:
            if s["data"] not in getattr(self, "made", ()):
                self.error("figure", f"{where}: {s['data']} was not written by the analysis")
            if f.data.get("squares") and f.data.get("mode") == "states" and not f.data.get("n_label"):
                self.warn("figure", f"{where}: its numbers do not say what they count; name it in the data: \"n_label\": \"calls\"")
            for width in (T.WIDE, T.NARROW):
                try:
                    c = f.canvas(width, "web")
                    f.labels = [t for _, t in c.texts]
                    for p in c.problems():
                        self.error("layout", f"{where}: {p}")
                except FigureError as x:
                    self.error("figure", str(x))
                    f.data = None
                    break
        return {"t": "RawBlock", "c": ["figure", f.name]}

    # ------------------------------------------------------------------ references
    def load_bib(self):
        self.links = []
        p = self.dir / "references.bib"
        if not p.exists():
            return
        for m in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,(.*?)\n\}", p.read_text(), re.S):
            fields = {}
            for f in re.finditer(r"(\w+)\s*=\s*\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}", m[3]):
                fields[f[1].lower()] = re.sub(r"\s+", " ", f[2]).strip()
            self.bib[m[2]] = fields

    @staticmethod
    def link_of(e: dict) -> str:
        return e.get("url") or (f"https://doi.org/{e['doi']}" if e.get("doi") else "")

    def pandoc(self, blocks, to, *extra) -> str:
        doc = {"pandoc-api-version": self.api, "meta": {}, "blocks": blocks}
        return run([tool("pandoc"), "-f", "json", "-t", to, "--citeproc", "--csl", str(ROOT / "styles/ieee.csl"),
                    "--bibliography", str(self.dir / "references.bib"), "-M", "link-citations=true", "-M", "link-bibliography=true",
                    "--wrap=none", *extra], json.dumps(doc))
