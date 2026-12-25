"""Measures a finished PDF of this kit: where every run of text and every long rule stands. The checks ask it whether
text leaves its column, lies on other text or is crossed by a rule, and the layout asks it where paper is left empty."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

LEFT, RIGHT, FOOT, HEAD = 54.0, 558.0, 72.0, 720.0           # the text block of templates/paper.typ, in points from the lower left corner
COLUMNS = ((54.0, 294.12), (317.88, 558.0))
OURS = (.6, .5, .4, .3)  # the widths of the rules that the template itself draws
HEADS = (11.4, 9.8)  # the sizes of its headings
STRING = rb"\((?:[^()\\]|\\.)*\)"
for _ in range(12):  # brackets in pairs may stand in a string as they are, one pair within the other
    STRING = rb"\((?:[^()\\]|\\.|" + STRING + rb")*\)"
TOKEN = re.compile(STRING + rb"|<<|>>|<[0-9A-Fa-f\s]*>|\[|\]|/[^\s/\[\]()<>]*|[-+]?\d*\.?\d+|[A-Za-z'\"*]+", re.S)
ESC = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}


@dataclass
class Run:
    x0: float
    x1: float
    y: float       # the baseline
    size: float
    text: str

    @property
    def box(self):  # the body of the letters, without what hangs below or stands out above
        return self.x0, self.y, self.x1, self.y + self.size * .5


@dataclass
class Page:
    runs: list = field(default_factory=list)
    rules: list = field(default_factory=list)    # x0, x1, y, width, darkness


def mul(a, b):
    return (a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3], a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3],
            a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5])


def unescape(s):
    return re.sub(rb"\\([0-7]{1,3}|.|\n)", lambda m: bytes([int(m[1], 8) & 255]) if m[1][:1].isdigit() else ESC.get(m[1], m[1]), s, flags=re.S)


class Font:
    def __init__(self, f):
        d = f["/DescendantFonts"][0].get_object()
        self.w, self.dw = {}, float(d.get("/DW", 1000))
        a = [x.get_object() for x in d.get("/W", [])]
        while a:
            if isinstance(a[1], list):
                self.w.update({int(a[0]) + i: float(w) for i, w in enumerate(a[1])})
                a = a[2:]
            else:
                self.w.update(dict.fromkeys(range(int(a[0]), int(a[1]) + 1), float(a[2])))
                a = a[3:]
        self.chars = {}
        cmap = f["/ToUnicode"].get_object().get_data() if "/ToUnicode" in f else b""
        hexes = lambda s: bytes.fromhex(s.decode()).decode("utf-16-be", "replace")
        for part in re.findall(rb"beginbfchar(.*?)endbfchar", cmap, re.S):
            for a_, b_ in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", part):
                self.chars[int(a_, 16)] = hexes(b_)
        for part in re.findall(rb"beginbfrange(.*?)endbfrange", cmap, re.S):
            for a_, b_, c_ in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", part):
                for i in range(int(a_, 16), int(b_, 16) + 1):
                    self.chars[i] = chr(int(c_, 16) + i - int(a_, 16))


def idle(page):
    """Whether a page holds no more than its foot and the line of the build, the two smallest texts of the template."""
    return all(r.size < 7.7 for r in page.runs)


def read(path: Path) -> list[Page]:
    from pypdf import PdfReader

    fonts, pages = {}, []

    def font(ref):
        k = getattr(ref, "idnum", id(ref))
        if k not in fonts:
            fonts[k] = Font(ref.get_object())
        return fonts[k]

    def draw(res, data, page):
        named = (res.get("/Font") or {})
        named = named.get_object() if hasattr(named, "get_object") else named
        stack, args, state, line = [], [], [(1, 0, 0, 1, 0, 0), None, 0.0, 1.0, 1.0], []   # matrix, font, size, line width, lightness of the stroke
        tm = lm = (1, 0, 0, 1, 0, 0)
        for m in TOKEN.finditer(data):
            t = m[0]
            c = t[:1]
            if c in b"([]<>/+-.0123456789":
                args.append(t)
                continue
            nums = lambda n: [float(x) for x in args[-n:]]
            if t == b"q":
                stack.append(list(state))
            elif t == b"Q":
                state = stack.pop() if stack else state
            elif t == b"cm":
                state[0] = mul(nums(6), state[0])
            elif t == b"w":
                state[3] = nums(1)[0]
            elif t in (b"SCN", b"RG", b"G"):
                v = [float(x) for x in args if re.match(rb"[-+.\d]", x)]
                state[4] = sum(v) / len(v) if v else 1.0
            elif t == b"BT":
                tm = lm = (1, 0, 0, 1, 0, 0)
            elif t == b"Tf":
                state[1], state[2] = font(named.raw_get(args[-2].decode())), float(args[-1])
            elif t == b"Tm":
                tm = lm = tuple(nums(6))
            elif t in (b"Td", b"TD"):
                tm = lm = mul((1, 0, 0, 1, *nums(2)), lm)
            elif t in (b"Tj", b"TJ") and state[1]:
                x, s, end = 0.0, "", 0.0
                for a in args:
                    if a[:1] == b"(":
                        b = unescape(a[1:-1])
                        for i in range(0, len(b) - 1, 2):
                            g = b[i] << 8 | b[i + 1]
                            x += state[1].w.get(g, state[1].dw)
                            s += (q := state[1].chars.get(g, ""))
                            end = x if q.strip() else end  # a space at the end of a line takes no room
                    elif re.match(rb"[-+.\d]", a):
                        x -= float(a)
                full = mul(tm, state[0])
                size = state[2] * abs(full[3] or full[0])
                a, b = full[4], full[4] + end / 1000 * state[2] * full[0]
                if s.strip():
                    page.runs.append(Run(min(a, b), max(a, b), full[5], size, s))
                tm = mul((1, 0, 0, 1, x / 1000 * state[2], 0), tm)
            elif t in (b"m", b"l"):
                x, y = nums(2)
                line.append((x * state[0][0] + y * state[0][2] + state[0][4], x * state[0][1] + y * state[0][3] + state[0][5]))
            elif t in (b"S", b"s", b"f", b"n", b"B", b"b"):
                if t in (b"S", b"s") and len(line) == 2 and abs(line[0][1] - line[1][1]) < .01 and abs(line[0][0] - line[1][0]) > 100:
                    page.rules.append((min(line[0][0], line[1][0]), max(line[0][0], line[1][0]), line[0][1], state[3] * abs(state[0][3] or 1), state[4]))
                line = []
            args = []

    r = PdfReader(str(path))
    for pg in r.pages:
        p = Page()
        draw(pg["/Resources"].get_object(), pg.get_contents().get_data(), p)
        pages.append(p)
    return pages


def text(pages: list[Page]) -> dict[float, list[str]]:
    """The running text in the order of reading, for each size of letters: a footnote stands at the foot of its page, so its place
    among the rest depends on the layout, its words do not. Without figures and tables, the head and foot of the pages (7.6
    points) and the line of the build (7.2)."""
    out = {}
    for p in pages:
        boxes = floats(p)
        for r in p.runs:
            if abs(r.size - 7.6) > .02 and abs(r.size - 7.2) > .02 and not any(inside(r, b, 3) for b in boxes):
                out.setdefault(round(r.size, 1), []).append(r.text.strip())
    return out


def lost(whole: dict, pages: list[Page]) -> str:
    """The words where the text of the pages first departs from the whole, or nothing. `whole` is text() of the same paper on one endless page."""
    letters = lambda s: "".join(c for c in s if c.isalnum())  # not the hyphens, which depend on the lines
    got = text(pages)
    for size, runs in whole.items():
        a, b = letters("".join(runs)), letters("".join(got.get(size, [])))
        if a != b:
            i, n = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b))), 0
            for k, r in enumerate(runs):
                n += len(letters(r))
                if n > i:
                    return " ".join(runs[k:k + 3])[:90]
            return "something stands there twice"
    return ""


def floats(p: Page) -> list[tuple]:
    """The boxes of figures and tables: each begins with a dark rule of 0.6 points and ends with a light one of 0.4."""
    out = []
    for x0, x1, y, w, light in p.rules:
        if abs(w - .6) < .02 and light < .2:
            ends = [r[2] for r in p.rules if abs(r[3] - .4) < .02 and r[2] < y and abs(r[0] - x0) < 1 and abs(r[1] - x1) < 1]
            out.append((x0, max(ends) if ends else FOOT, x1, y))
    return out


def inside(r: Run, b, pad=1.0) -> bool:
    return b[0] - pad <= r.x0 and r.x1 <= b[2] + pad and b[1] - pad <= r.y <= b[3] + pad


def appendix(pages: list[Page]) -> int:
    """The page with the heading “Appendix”, or 0."""
    return next((n for n, p in enumerate(pages, 1) if any(r.text.strip() == "Appendix" and abs(r.size - HEADS[0]) < .02 for r in p.runs)), 0)


def faults(pages: list[Page], wide=False) -> list[str]:
    """What must never happen on a page, as sentences. `wide`: from the heading “Appendix” on, tables stand in the text, right under their headings."""
    bad = []
    opens = appendix(pages) if wide else 0
    for n, p in enumerate(pages, 1):
        boxes = floats(p)
        body = [r for r in p.runs if FOOT - 26 < r.y < HEAD + 26]  # without the lines of the page's head and foot
        for c0, c1 in COLUMNS:
            end = min((r for r in body if c0 - 6 < r.x0 < c1 and r.y > FOOT - 3 and not any(inside(r, b, 3) for b in boxes)), key=lambda r: r.y, default=None)
            if end and any(abs(end.size - s) < .02 for s in HEADS) and not (opens and n >= opens and any(0 < end.y - b[3] < 30 and b[2] - b[0] > 400 for b in boxes)):
                bad.append(f"page {n}: the heading “{end.text.strip()[:40]}” stands alone at the end of its column")
        late = lambda r: n == len(pages) and abs(r.size - 7.2) < .02 and 18 < r.y < 44  # the line of the build, which may stand under the foot
        low = [r for r in p.runs if r.y < FOOT - 1 and abs(r.y - 46.5) > 1.2 and not late(r)]
        for r in low[:1]:
            bad.append(f"page {n}: “{r.text[:40]}” runs off the page; a figure or a table is too tall for its column (print = \"page\" or {{.page}} gives it the full width)")
        top = min((r[2] for r in p.rules if r[0] < LEFT + 1 and r[1] > RIGHT - 1 and abs(r[3] - .6) < .02 and r[4] > .5), default=None) if n == 1 else None
        told = set()
        for r in body:
            if top is not None and r.y > top - 1:
                continue
            home = [b for b in boxes if inside(r, b, 3)]
            slack = .8 if home else 6  # points and hyphens of running text may hang a little over the edge
            if home:
                x0, x1 = max(b[0] for b in home), min(b[2] for b in home)
            else:
                x0, x1 = COLUMNS[0] if r.x0 < COLUMNS[0][1] + 2 else COLUMNS[1]
            if (r.x1 > x1 + slack or r.x0 < x0 - slack) and "wide" not in told:
                told.add("wide")
                bad.append(f"page {n}: “{r.text.strip()[:40]}” leaves its column by {max(r.x1 - x1, x0 - r.x0):.0f} points")
        runs = sorted(p.runs, key=lambda r: r.y)
        for i, a in enumerate(runs):
            A = a.box
            for b in runs[i + 1:]:
                B = b.box
                if B[1] >= A[3] - 1:
                    break
                if A[0] < B[2] - 1 and B[0] < A[2] - 1 and A[1] < B[3] - 1 and B[1] < A[3] - 1 and "on" not in told:
                    told.add("on")
                    bad.append(f"page {n}: “{a.text.strip()[:30]}” and “{b.text.strip()[:30]}” lie on each other")
        for x0, x1, y, w, _ in p.rules:
            if min(abs(w - k) for k in OURS) > .02:  # a line of a drawing; the drawing has looked after it
                continue
            for r in p.runs:
                if r.x0 < x1 - 1 and r.x1 > x0 + 1 and r.y - .15 * r.size < y < r.y + .6 * r.size and "rule" not in told:
                    told.add("rule")
                    bad.append(f"page {n}: a rule runs through “{r.text.strip()[:40]}”")
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                if a[0] < b[2] - 1 and b[0] < a[2] - 1 and a[1] < b[3] - 1 and b[1] < a[3] - 1 and "box" not in told:
                    told.add("box")
                    bad.append(f"page {n}: two figures or tables lie on each other")
    return bad


def cut(pages: list[Page], within=False) -> list[tuple]:
    """The floats of one column at the head of a page into which a sentence runs on: page, kind, number. `within`: also those at the
    head of the second column, when a sentence runs on into it from the first."""
    out = []
    for n, p in enumerate(pages if within else (), 1):
        boxes = floats(p)
        runs = [r for r in p.runs if FOOT - 3 < r.y < HEAD and not any(inside(r, f, 3) for f in boxes)]
        left, right = [r for r in runs if r.x0 < COLUMNS[0][1]], [r for r in runs if r.x0 >= COLUMNS[1][0] - 2]
        if not left or not right:  # nothing goes on under the float: the sentence goes on over the page
            continue
        last = max((r for r in left if r.y < min(r.y for r in left) + 2), key=lambda r: r.x1)
        for f in floats(p) if last.text.rstrip()[-1:] not in ".?!:" else ():
            if f[0] >= COLUMNS[1][0] - 2 and f[3] > max(r.y for r in right):
                out += [(n, "fig" if m[1] == "Figure" else "tab", int(m[2])) for r in p.runs
                        if inside(r, f, 3) and abs(r.size - 9) < .1 and (m := re.match(r"(Figure|Table) (\d+)\s*$", r.text.replace("\u00a0", " ")))]
    for n, (a, b) in enumerate(zip(pages, pages[1:]), 2):
        boxes = floats(a)
        said = [r for r in a.runs if r.x0 >= COLUMNS[1][0] - 2 and FOOT - 3 < r.y < HEAD and not any(inside(r, f, 3) for f in boxes)]
        if not said:
            continue
        last = max((r for r in said if r.y < min(r.y for r in said) + 2), key=lambda r: r.x1)
        for f in floats(b) if last.text.rstrip()[-1:] not in ".?!:" else ():
            if f[3] > HEAD - 12 and f[2] < COLUMNS[0][1] + 2:
                out += [(n, "fig" if m[1] == "Figure" else "tab", int(m[2])) for r in b.runs
                        if inside(r, f, 3) and abs(r.size - 9) < .1 and (m := re.match(r"(Figure|Table) (\d+)\s*$", r.text.replace("\u00a0", " ")))]
    return out


def strips(pages: list[Page], least=5) -> list[tuple]:
    """Places where a few lines of text are squeezed between two floats, or between a float and the edge of the page:
    page, column, lines. The last page is left out."""
    out = []
    for n, p in enumerate(pages[:-1], 1):
        for c, (x0, x1) in enumerate(COLUMNS):
            here = sorted([(b[1], b[3]) for b in floats(p) if b[0] < x1 - 1 and b[2] > x0 + 1], reverse=True)
            for (above, _), (_, below) in zip([(HEAD, 0), *here], [*here, (0, FOOT - 4)]) if here else ():
                if n == 1 and above == HEAD:
                    continue
                rows = {round(r.y) for r in p.runs if r.x0 < x1 - 1 and r.x1 > x0 + 1 and below < r.y < above}
                if 0 < len(rows) < least:
                    out.append((n, c + 1, len(rows)))
    return out


def holes(pages: list[Page], least=40.0) -> list[tuple]:
    """The empty places of more than `least` points in every column: page, column, height. The last page is left out."""
    out = []
    for n, p in enumerate(pages[:-1], 1):
        lead = min((r[2] for r in p.rules if r[1] - r[0] > 500 and r[4] > .5), default=HEAD) - 22 if n == 1 else HEAD  # under the abstract
        for c, (x0, x1) in enumerate(COLUMNS):
            here = [(b[1], b[3]) for b in floats(p) if b[0] < x1 - 1 and b[2] > x0 + 1]
            here += [(r.y - .2 * r.size, r.y + .72 * r.size) for r in p.runs if r.x0 < x1 - 1 and r.x1 > x0 + 1 and FOOT - 3 < r.y < HEAD]
            y = lead
            for lo, hi in sorted(here, key=lambda s: -s[1]):
                if y - hi > least:
                    out.append((n, c + 1, round(y - hi)))
                y = min(y, lo)
            if y - FOOT > least:
                out.append((n, c + 1, round(y - FOOT)))
    return out
