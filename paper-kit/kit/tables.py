"""Tables. The source is a plain pandoc table with a caption; what it looks like is decided here, once for all papers.

The number and the title stand above, a note below, as on a figure. The widths of the columns are computed from the
words, so that a table can never be wider than the room it has, no word is broken, and the rows are as short as they
can be. A table that would be crowded in one column of the page (a cell of five lines, or two of four) takes both.

    : The four outcomes {#tab:outcomes note="Grace is {{rule.grace}} s."}      @tab:outcomes in the text gives "Table 1"
    {.page} or {.column} on the caption overrules the choice of the width.
    A row in which only the first cell is filled is a heading for the rows under it.
    Neighbouring heads "Clients of 2025: message | Clients of 2025: closing" get "Clients of 2025" as one head above them.
    A name that is the same in the first cell of the next row is printed once.
    [ended]{.stop}  [went on]{.on}  [not each time]{.some} as a whole cell: a small drawing, the words, and a tint.
    [not tested]{.blank}: a dotted square; its words stand once under the table. Something that cannot be is a dash, and the note says so.
"""
from __future__ import annotations

import re
from functools import lru_cache

from .figures.canvas import _font, text_width

SIZE, PAGE, COLUMN = 8.0, 504.0, 240.12  # points: the type, and the two widths of templates/paper.typ
GUTTER = {True: (18.0, 15.0, 12.0), False: (12.0,)}  # a narrower gap is taken only where it saves a line
TIGHT = 1.012  # Typst sets a line a trifle wider than the sum of its letters says
CODE = 0.94
NUMBER = re.compile(r"^[<>≤≥~±+−–-]?[\d,.\u202f]+(\s?%)?(\s?(of|/|to|–)\s?[<>≤≥+−-]?[\d,.\u202f]+(\s?%)?)?$|^[–—-]$")
SIGNS = {"stop": "ended", "on": "went on", "some": "both were seen", "blank": "nobody tested it"}  # what a cell can say with a drawing beside its words
SIGN = 22.4  # points for the drawing and the air around it
CLOSE = 6.0  # the gap between two columns of drawings
INTERVAL = re.compile(r"\([−–+-]?[\d.,]+%? to [−–+-]?[\d.,]+%?\)|[\d.,]+% of [\d.,]*\d")
ESTIMATE = re.compile(r"^[−–+-]?[\d.,]+%?\s\([−–+-]?[\d.,]+%?\sto\s[−–+-]?[\d.,]+%?\)$")
TAIL = re.compile(r"^[^()]{1,24}\s\([−–+-]?[\d.,]+%?\sto\s[−–+-]?[\d.,]+%?\)$")  # the same with a few words or another number before it
PAIR = re.compile(r"^(.*?(?:of|/) ?)(\d[\d,]*)$")


class Table:
    """One table of the text: its cells as pandoc elements, and what the three outputs need to know about them."""

    def __init__(self, block, number: int):
        (self.key, classes, kv), (_, cap), cols, head, bodies, foot = block["c"]
        self.number, self.note = number, dict(kv).get("note", "")
        self.id = (self.key or f"tab:{number}").replace(":", "-")
        self.title = [i for b in cap for i in b["c"]]
        k = next((k for k, i in enumerate(self.title) if i["t"] == "Cite" and all(j["t"] in ("Cite", "Space") for j in self.title[k:])), len(self.title))
        self.title, self.source = self.title[:k], self.title[k:]  # the works cited at the end of a title stand beside it, not in it
        self.asked = "page" if "page" in classes else "column" if "column" in classes else ""
        rows = lambda rs: [[c[4] for c in r[1]] for r in rs]
        self.merged = any(c[2] != 1 or c[3] != 1 for r in [*head[1], *(r for b in bodies for r in b[3])] for c in r[1])
        self.head = [self.cell(c) for c in (rows(head[1]) or [[]])[0]]
        self.rows = [[self.cell(c) for c in r] for b in bodies for r in [*rows(b[2]), *rows(b[3])]] + [[self.cell(c) for c in r] for r in rows(foot[1])]
        self.n = len(cols)
        self.sign = lambda c: next((k for k in c[0]["c"][0][1] if k in SIGNS), "") if len(c) == 1 and c[0]["t"] == "Span" else ""
        self.over, self.below = self.heads()
        self.blank = next((words(c) for r in self.rows for c in r if self.sign(c) == "blank"), "")
        self.group = [len(r) > 1 and bool(words(r[0])) and not any(words(c) for c in r[1:]) for r in self.rows]
        self.plan(self.body)

    @property
    def body(self):
        return [r for r, g in zip(self.rows, self.group) if not g]

    def heads(self):
        """The heads that neighbours share, as (first column, how many, words), and what is left for the second line."""
        cut = [next((k for k, i in enumerate(c) if i["t"] == "Str" and i["c"].endswith(":") and k + 1 < len(c)), None) for c in self.head]
        first = lambda j: words(self.head[j][:cut[j] + 1]) if cut[j] is not None else ""
        over, below, j = [], list(self.head), 0
        while j < len(self.head):
            n = 1
            while first(j) and j + n < len(self.head) and first(j + n) == first(j):
                n += 1
            if n > 1:
                k = cut[j]
                over.append((j, n, [*self.head[j][:k], *([{"t": "Str", "c": self.head[j][k]["c"][:-1]}] if self.head[j][k]["c"] != ":" else [])]))
                for q in range(j, j + n):
                    below[q] = [i for i in self.head[q][cut[q] + 1:]]
                    below[q] = below[q][1:] if below[q][0].get("t") == "Space" or below[q][0].get("c") == "\u00a0" else below[q]
            j += n
        return over, below

    def again(self, i):
        """The row has the same name as the one above it."""
        return self.label and i > 0 and not self.group[i] and not self.group[i - 1] and self.n > 2 and words(self.rows[i][0]) == words(self.rows[i - 1][0])

    @staticmethod
    def align(tables):
        """Tables that follow each other under the same heads are one table in parts: they get the same width and the same columns.
        Returns these families."""
        kin, out = [], []
        for t in [*tables, None]:
            if t and kin and [words(c) for c in t.head] == [words(c) for c in kin[0].head] and (kin[0].asked == t.asked):
                kin.append(t)
                continue
            for k in kin if len(kin) > 1 else ():
                k.plan([r for q in kin for r in q.body])
            if len(kin) > 1:
                out.append(kin)
            kin = [t]
        return out

    # ------------------------------------------------------------------ widths
    def plan(self, body):
        text = lambda j: [t for r in body if (t := words(r[j]))]
        self.right = [bool(text(j)) and all(NUMBER.match(t) for t in text(j)) for j in range(self.n)]
        # the last number of "3 of 96" and "13 / 11" is filled up with an unseen digit, so that the marks stand in one line
        self.pad = [max((m[2] for t in text(j) if (m := PAIR.match(t))), key=len, default="") if self.right[j] else "" for j in range(self.n)]
        self.label = all(natural(r[0], 500) < 150 for r in body) if body else False  # the first column names the row
        self.signed = [any(self.sign(r[j]) for r in body) for j in range(self.n)]
        wide = self.best(True, body)
        slim = self.best(False, body)
        if self.asked:
            self.wide = self.asked == "page"
        else:
            self.wide = slim is None or slim[1][0] > 4 or slim[1][1] > 1
        got = wide if self.wide else slim
        if got is None:
            raise ValueError("its words do not fit: a word is wider than its column can be" + ("" if self.wide else "; {.page} gives it both columns"))
        self.widths, self.lines, _, self.gutters = got

    def best(self, wide, body):
        """The widths at the widest gap that needs the fewest lines."""
        tries = [(*s, self.gaps(g)) for g in GUTTER[wide] if (s := self.solve(wide, body, self.gaps(g)))]
        return min(tries, key=lambda t: t[2]) if tries else None

    def gaps(self, plain):
        return [(10.0 if any(o[0] == j + 1 for o in self.over) else CLOSE) if b else 10.0 if any(self.signed) else plain for j, b in enumerate(self.signed[1:])]

    @staticmethod
    def cell(blocks):
        out = []
        for b in blocks:
            if b["t"] not in ("Plain", "Para"):
                raise ValueError(f"a cell holds a {b['t']}; words, numbers and links are what a cell can hold")
            out += ([{"t": "Space"}] if out else []) + b["c"]
        if NUMBER.match(words(out)):  # "3 of 96" is one number
            return [{"t": "Str", "c": "\u00a0"} if i["t"] == "Space" else i for i in out]
        return glue(out)

    def words(self) -> str:
        """Every word of the table, for the checks of the text."""
        return ". ".join(filter(None, [words(self.title), self.blank, *(words(c) for r in [self.head, *self.rows] for c in r), self.note]))

    def fill(self, r, j):
        m = PAIR.match(words(r[j])) if self.pad[j] else None
        return "".join(c * (len(re.findall(k, self.pad[j])) - len(re.findall(k, m[2]))) for c, k in (("0", r"\d"), (",", ","))) if m else ""

    def weight(self, j, head=False, group=False):
        return 600 if head or group else 500 if j == 0 and self.label else 400

    @staticmethod
    def signpost(c, sign):
        """The pieces of a cell with a drawing: the drawing is never cut off from the first word."""
        if sign == "blank":
            return ((SIGN, False),)
        if sign in ("on", "stop"):  # "went on" is one word to the eye
            return ((line_width(c) + SIGN, False),)
        return ((c[0][0] + SIGN, c[0][1]), *c[1:]) if sign else c

    def measured(self, r, j):
        """The pieces of a cell with all that takes room in it: its drawing, and the unseen digits after "3 of 96"."""
        sign = self.sign(r[j])
        c = self.signpost(pieces(r[j], 600 if sign in ("on", "some") else self.weight(j)), sign)
        unseen = self.fill(r, j)
        return (*c[:-1], (c[-1][0] + _w(unseen, self.weight(j), False), c[-1][1])) if unseen and c else c

    def solve(self, wide, body, gaps):
        """The widths with the fewest lines, or None when a word would have to be broken."""
        room = (PAGE if wide else COLUMN) - sum(gaps)
        grid = [[self.measured(r, j) for r in body] + [pieces(self.below[j], 600) if self.head else []] for j in range(self.n)]
        least = [max((w for c in col for w, _ in c), default=0) + 0.5 for col in grid]
        most = [max(max((line_width(c) for c in col), default=0) + 0.5, least[j]) for j, col in enumerate(grid)]
        if sum(least) > room:
            return None
        if sum(most) <= room:  # everything on one line: the rest goes to the widest column of words
            w = list(most)
            text = [j for j in range(self.n) if not self.right[j]] or [0]
            spare = room - sum(w)
            give = min(spare / self.n, 26)
            w = [x + (give if j < self.n - 1 else 0) for j, x in enumerate(w)]
            w[max(text, key=lambda j: most[j])] += room - sum(w)
            return w, (1, 0), len(grid[0])

        def cost(w):
            tall = [[len(break_(c, x)) for c in col] for col, x in zip(grid, w)]
            return sum(max(t) for t in zip(*tall)), sum(map(sum, tall))

        def grown():
            """From the narrowest columns up: each time the widening that saves the most lines for its points."""
            steps = [sorted({x for c in col for k in (1, 2, 3, 4) if (x := narrowest(c, k)) > least[j]}) for j, col in enumerate(grid)]
            w = list(least)
            while True:
                now, left, best = cost(w), room - sum(w), None
                for j in range(self.n):
                    for x in steps[j]:
                        if w[j] < x <= w[j] + left:
                            c = cost([*w[:j], x, *w[j + 1:]])
                            gain = (now[0] - c[0] + .1 * (now[1] - c[1])) / (x - w[j])
                            if gain > 0 and (best is None or gain > best[0]):
                                best = gain, j, x
                if best is None:
                    return [x + left / self.n for x in w]
                w[best[1]] = best[2]

        best = None
        for start in (0.0, 0.5, 1.0, None):
            if start is None:
                w = grown()
            else:
                share = [min(m, room) ** (1 - start / 2) for m in most]
                w = [a + (room - sum(least)) * s / sum(share) for a, s in zip(least, share)]
            now, step = cost(w), 32.0
            while step >= 1:
                better = None
                for i in range(self.n):
                    for j in range(self.n):
                        if i != j and w[i] - step >= least[i]:
                            t = [x - step if k == i else x + step if k == j else x for k, x in enumerate(w)]
                            c = cost(t)
                            if c < now:
                                better, now = t, c
                if better:
                    w = better
                else:
                    step /= 2
            if best is None or now < best[0]:
                best = now, w
        w = best[1]
        # what a column does not use goes to the one that is still the most crowded, and to the gaps
        used = [max(max((line_width(ln) for ln in break_(c, x)), default=0) for c in col) + 0.5 for col, x in zip(grid, w)]
        used = [max(a, b) for a, b in zip(used, least)]
        # a column of numbers takes no more than it needs beside its neighbours: two heads of the same kind then break alike
        rows = [max(len(break_(c, x)) for c, x in zip(r, used)) for r in zip(*grid)]
        used = [min(u, max(least[j], *(narrowest(c, n) + 0.5 for c, n in zip(grid[j], rows) if c))) if self.right[j] else u for j, u in enumerate(used)]
        two = [max(u, *(narrowest(c, 2) + 0.5 for c in grid[j] if c)) if self.right[j] else u for j, u in enumerate(used)]
        used = two if sum(two) <= room else used  # a head over a number has two lines, not three, when there is room
        even = [max((u for i, u in enumerate(used) if self.right[i] and 0 <= u - x <= 14), default=x) if self.right[j] else x for j, x in enumerate(used)]
        used = even if sum(even) <= room else used  # columns of numbers that are nearly as wide as each other are as wide
        kin = [j for j, r in enumerate(self.right) if r and self.head]  # heads with as many words break after the same word, if a few points can do it
        shapes = lambda w: {(len(c := grid[j][-1]), tuple(map(len, break_(c, w[j] + near)))) for j in kin for near in (0, 2)}
        apart = lambda w: len(shapes(w)) - len({n for n, _ in shapes(w)})
        ways = [w for k in range(9) if sum(w := [x + k * (j in kin) for j, x in enumerate(used)]) <= room]
        used = min(ways, key=apart, default=used)
        # columns of estimates with their intervals look alike: when one has to put the interval under its number, and no row grows by it, all do
        kin = [j for j in range(self.n) if all(not (t := words(r[j])) or ESTIMATE.match(t) for r in body)]
        tall = lambda w: [max(len(break_(c, x)) for c, x in zip(r, w)) for r in zip(*grid)]
        two = [max(least[j], *(narrowest(c, 2 if k < len(body) else len(break_(c, u))) + .5 for k, c in enumerate(grid[j]) if c)) if j in kin else u for j, u in enumerate(used)]
        lines = lambda j, w: {len(break_(c, w[j])) for c in grid[j][:len(body)] if c}
        alike = len(kin) > 1 and len({frozenset(lines(j, used)) for j in kin}) > 1 and tall(two) == tall(used)
        if alike:
            used = [max(two[i] for i in kin) if j in kin else u for j, u in enumerate(two)] if sum(two) + sum(max(two[i] for i in kin) - two[j] for j in kin) <= room else two
        spare = room - sum(used)
        crowd = max(range(self.n), key=lambda j: (not self.right[j], sum(len(break_(c, used[j])) for c in grid[j])))
        gaps = min(spare / max(1, self.n - 1), 14)
        if alike:
            step = min(spare / (self.n - 1), min(narrowest(c, 1) for j in kin for c in grid[j][:len(body)] if c) - 3 - max(used[j] for j in kin))
            if step > 0:  # the rest of the room goes between the columns, as long as no interval gets back beside its number
                w = [x + step * (j < self.n - 1) for j, x in enumerate(used)]
                w[0 if 0 not in kin else crowd] += room - sum(w)
                lens = [len(break_(c, x)) for col, x in zip(grid, w) for c in col]
                return w, (max(lens), sum(n > 3 for n in lens)), cost(w)[0]
        same = lambda j: all(break_(c, used[j]) == break_(c, used[j] + gaps + 2) for c in grid[j])  # a head keeps its lines: two of the same kind look alike. The widths here are up to 1% more than in print, so nothing may be that near to fitting
        w = [x + (gaps if j < self.n - 1 and (not self.right[j] or same(j)) else 0) for j, x in enumerate(used)]
        w[crowd] += room - sum(w)
        tall = [len(break_(c, x)) for col, x in zip(grid, w) for c in col]
        return w, (max(tall), sum(n > 3 for n in tall)), cost(w)[0]  # the longest cell, how many are long, and all lines

    # ------------------------------------------------------------------ the three outputs
    def parts(self) -> str:
        """The rows at which a part of a long table begins: kit/layout.py breaks it there, never within a part."""
        at = [i for i, g in enumerate(self.group) if g]
        return f"parts: ({', '.join(map(str, at))},), " if len(at) > 1 else ""

    def typst(self, here=False, long=False):
        raw = lambda s: {"t": "RawInline", "c": ["typst", s]}
        out = [raw(f'#tab({self.number}, "{self.id}", {str(self.wide).lower()}, ({", ".join(f"{w:.2f}pt" for w in self.widths)},), '
                   f'({", ".join("right" if r else "left" for r in self.right)},), ({", ".join(f"{g:.0f}pt" for g in self.gutters)},), {str(self.label).lower()}, here: {str(here and not self.wide).lower()}, {self.parts() if long else ""}{"long: true, " if long else ""}title: ['), *self.title, *([raw("#text(weight: 400, fill: muted)["), *self.source, raw("]")] if self.source else []), raw("], over: (")]
        for j, n, c in self.over:
            out += [raw(f"({j}, {n}, ["), *soft(c, "typst"), raw("]), ")]
        out.append(raw("), head: ("))
        for c in self.below:
            out += [raw("["), *soft(c, "typst"), raw("], ")]
        out.append(raw("), rows: ("))
        for i, (r, g) in enumerate(zip(self.rows, self.group)):
            out.append(raw(f"({str(g).lower()}, "))
            for j, c in enumerate(r[:1] if g else r):
                k = "" if g else self.fill(r, j)
                if j == 0 and self.again(i):
                    out.append(raw("none, "))
                    continue
                if s := self.sign(c):
                    out += [raw(f'signed("{s}")['), *soft(c, "typst"), raw("], ")]
                    continue
                out += [raw("["), *soft(c, "typst"), raw((f"#hide[{k}]" if k else "") + "], ")]
            out.append(raw("), "))
        note = self.note.replace("\\", "\\\\").replace('"', '\\"')
        return {"t": "Plain", "c": [*out, raw(f'), blank: "{self.blank}", note: "{note}")')]}

    def html(self):
        from html import escape
        raw = lambda s: {"t": "RawInline", "c": ["html", s]}
        kin = [j for j in range(1, self.n) if all(not (t := words(r[j])) or TAIL.match(t) for r in self.body)]
        kind = ["num" if r else "brief" if j and all(natural(r_[j], 400) < (110 if j in kin else 90) for r_ in self.body) else "" for j, r in enumerate(self.right)]  # brief: on a phone the word stands beside its label
        short = [j for j, k in enumerate(kind) if k == "brief" and all(natural(r[j], 400) < 70 for r in self.body)]
        if len(short) == 1:  # the one column of short words is not broken
            kind[short[0]] += " one"
        if any(self.signed):  # what stands before the first sign tells the row
            kind = ["what" if 0 < j < self.signed.index(True) else k for j, k in enumerate(kind)]
        cls = lambda j: f' class="{kind[j]}"' if kind[j] else ""
        names = [words(c) for c in self.head]
        px = [max(natural(r[j], 400) for r in self.body) * 14.5 / 8 for j in range(self.n)]  # up to 2% more than in a browser; the names of the rows may break
        broad = sum(px[1:]) + (px[0] if self.label else min(px[0], 300)) + 22 * (self.n - 1) > 775  # with every interval beside its number
        stack = " stack" if len(kin) > 1 and broad else ""
        many = " many" if self.n > 6 and not any(self.signed) else ""
        at = lambda j: ' class="names"' if any(self.signed) and j < self.signed.index(True) else ""  # heads of the columns that name a row
        out = [raw(f'<figure class="tab{" wide" if self.wide else ""}{" label" if self.label else ""}{" signs" if any(self.signed) else ""}{many}{stack}" id="{self.id}"{f' style="--k:{sum(self.signed)}"' if any(self.signed) else ""}><figcaption><p class="fig-t"><span>Table {self.number}.</span> '),
               *self.title, *([raw('<span class="src">'), *self.source, raw("</span>")] if self.source else []), raw(f'</p></figcaption><div class="tbl" tabindex="0" role="region" aria-label="Table {self.number}"><table role="table">')]
        if any(names):
            out.append(raw('<thead role="rowgroup">'))
            if self.over:
                out.append(raw('<tr role="row" class="over">'))
                j = 0
                while j < self.n:
                    if o := next((o for o in self.over if o[0] == j), None):
                        out += [raw(f'<th scope="colgroup" role="columnheader" colspan="{o[1]}" style="--n:{o[1]}"><span>'), *soft(o[2], "html"), raw("</span></th>")]
                    else:
                        out.append(raw(f'<td role="cell"{at(j)}></td>'))
                    j += o[1] if o else 1
                out.append(raw("</tr>"))
            out.append(raw('<tr role="row">'))
            for j, c in enumerate(self.below):
                out += [raw(f'<th scope="col" role="columnheader"{at(j) or cls(j)}>'), *soft(c, "html"), raw("</th>")] if names[j] else [raw(f'<td role="cell"{cls(j)}></td>')]
            out.append(raw("</tr></thead>"))
        out.append(raw('<tbody role="rowgroup">'))
        for i, (r, g) in enumerate(zip(self.rows, self.group)):
            if g:
                out += [raw(f'<tr role="row" class="group"><th scope="rowgroup" role="rowheader" colspan="{self.n}">'), *soft(r[0], "html"), raw("</th></tr>")]
                continue
            out.append(raw('<tr role="row" class="again">' if self.again(i) else '<tr role="row">'))
            for j, c in enumerate(r):
                k = self.fill(r, j)
                if s := self.sign(c):
                    out += [raw(f'<td role="cell" class="brief sg {s}"{f" data-l=\"{escape(names[j])}\"" if names[j] else ""}><span>{DRAWN[s]}'), *([raw('<span class="unseen">'), *c, raw("</span>")] if s == "blank" else soft(c, "html")), raw("</span></td>")]
                    continue
                if self.signed[j] and words(c) in ("–", "—", "-"):
                    out.append(raw(f'<td role="cell" class="brief never" data-l="{escape(names[j])}">–</td>'))
                    continue
                hidden = f'<i aria-hidden="true">{k}</i>' if k else ""
                a, b = ("th scope=\"row\" role=\"rowheader\"", "th") if j == 0 and self.label else (f'td role="cell"{cls(j)}', "td")
                if j == 0 and self.again(i):
                    c = [raw("<span>"), *c, raw("</span>")]
                inner = soft(c, "html")
                k = next((k for k, i in enumerate(inner) if i["t"] == "Str" and i["c"].startswith("(")), 0) if j in kin else 0
                if k > 1:  # on a phone the interval stands under its number, in every row
                    inner = [*inner[:k], raw('<span class="ci">'), *inner[k:], raw("</span>")]
                if kind[j].split(" ")[0] in ("num", "brief") and len(inner) > 1 and any(i["t"] not in ("Str", "Space", "SoftBreak") for i in inner):
                    inner = [raw("<span>"), *inner, raw("</span>")]  # one thing beside its label, or its parts would drift apart on a phone
                out += [raw(f'<{a}{f" data-l=\"{escape(names[j])}\"" if j and names and names[j] else ""}>'), *inner, raw(f"{hidden}</{b}>")]
            out.append(raw("</tr>"))
        blank = f'<span class="nb">{DRAWN["blank"]}{escape(self.blank)}.</span> ' if self.blank else ""
        note = f'<p class="fig-n">{blank}{escape(self.note, quote=False)}</p>' if self.note or blank else ""
        return {"t": "Plain", "c": [*out, raw(f"</tbody></table></div>{note}</figure>")]}

    def latex(self, escape):
        raw = lambda s: {"t": "RawInline", "c": ["latex", s]}
        total = PAGE if self.wide else COLUMN
        spec = "".join(f">{{\\ragged{'left' if r else 'right'}\\arraybackslash}}p{{{w / total:.4f}\\linewidth}}" + (f"@{{\\hspace{{{g / total:.4f}\\linewidth}}}}" if g else "")
                       for w, r, g in zip(self.widths, self.right, [*self.gutters, 0]))
        env = "table*" if self.wide else "table"
        out = [raw(f"\\begin{{{env}}}[!tbp]\\centering\\setlength{{\\abovecaptionskip}}{{0pt}}\\setlength{{\\belowcaptionskip}}{{5pt}}\\caption[{escape(words(self.title))}]{{\\textbf{{"), *(self.title[:-1] if self.source else self.title), raw("}."), *([raw(" "), *self.source] if self.source else []), raw(f"}}\\label{{{self.id}}}\\footnotesize\\begin{{tabular}}{{@{{}}{spec}@{{}}}}\\toprule ")]
        if self.over:
            j = 0
            while j < self.n:
                o = next((o for o in self.over if o[0] == j), None)
                out += [raw("& " if j else ""), *([raw(f"\\multicolumn{{{o[1]}}}{{@{{}}l@{{}}}}{{\\textbf{{"), *soft(o[2], "latex"), raw("}}")] if o else [])]
                j += o[1] if o else 1
            out.append(raw("\\\\" + "".join(f"\\cmidrule(r){{{j + 1}-{j + n}}}" for j, n, _ in self.over) + " "))
        for j, c in enumerate(self.below):
            out += [raw("& " if j else ""), raw("\\textbf{"), *soft(c, "latex"), raw("}")]
        out.append(raw("\\\\\\midrule "))
        for i, (r, g) in enumerate(zip(self.rows, self.group)):
            if g:
                out += [raw(f"\\addlinespace\\multicolumn{{{self.n}}}{{@{{}}l@{{}}}}{{\\textbf{{"), *soft(r[0], "latex"), raw("}}\\\\ ")]
                continue
            for j, c in enumerate(r):
                k = self.fill(r, j)
                c = [] if j == 0 and self.again(i) else c
                if s := self.sign(c):
                    out += [raw("& " if j else ""), raw(TEXSIGN[s]), *([] if s == "blank" else soft(c, "latex"))]
                    continue
                out += [raw("& " if j else ""), *soft(c, "latex"), raw(f"\\phantom{{{k}}}" if k else "")]
            out.append(raw("\\\\ "))
        blank = f"$\\circ$~{escape(self.blank)}. " if self.blank else ""
        note = f"\\par\\smallskip {{\\scriptsize {blank}{escape(self.note)}\\par}}" if self.note or blank else ""
        return {"t": "Plain", "c": [*out, raw(f"\\bottomrule\\end{{tabular}}{note}\\end{{{env}}}")]}


# The drawings of Figure "states with one square": a line that meets the bar, and ends there or goes on
_svg = lambda more: ('<svg class="sign" viewBox="0 0 22 12" width="22" height="12" aria-hidden="true">'
                     f'<path d="M0 6H8" stroke="currentColor" stroke-width="1.7"/>{more}<rect x="7.4" width="2.2" height="12" rx=".6" fill="currentColor"/></svg>')
DRAWN = {"stop": _svg(""), "on": _svg('<path class="go" d="M9 4.8H16V2.2L21.6 6 16 9.8V7.2H9Z"/>'), "blank": '<svg class="sign" viewBox="0 0 12 12" width="12" height="12" aria-hidden="true"><path class="un" d="M1 1h10v10H1Z"/></svg>', "some": _svg('<path class="go" d="M11.4 5H13.4V7H11.4ZM14.6 5H16.4V2.2L21.6 6 16.4 9.8V7H14.6Z"/>')}
TEXSIGN = {"stop": "$\\dashv$~", "on": "$\\mapsto$~", "some": "$\\leadsto$~", "blank": "$\\circ$"}


# ---------------------------------------------------------------------- words and their widths
def words(x) -> str:
    from .source import plain
    return re.sub(r"\s+", " ", plain(x)).strip()


def glue(x):
    """A sign that stands alone, as in "3 / 1" or "Lines + / –", is never cut off from what is beside it."""
    lone = lambda i: 0 <= i < len(x) and x[i]["t"] == "Str" and not re.search(r"\w|^[(\[“‘]|[)\]”’]$", x[i]["c"])
    from .source import bind

    x = bind(x)
    whole(x)
    return [{"t": "Str", "c": "\u00a0"} if i["t"] == "Space" and (lone(k - 1) or lone(k + 1)) else i for k, i in enumerate(x)]


def whole(x):
    """An interval in brackets, "(8.0 to 15.8)", and a share with what it is a share of, "95% of 125", stay on one line. Their numbers
    may stand in spans of their own, so the words are looked at in the order of reading, wherever they stand."""
    leaves = []

    def go(x):
        for i in x if isinstance(x, list) else ():
            if isinstance(i, dict) and i.get("t") in ("Str", "Space"):
                leaves.append(i)
            elif isinstance(i, dict) and isinstance(i.get("c"), list):
                go(i["c"][-1] if i["t"] in ("Span", "Quoted", "Link") else i["c"])

    go(x)
    said, at = "", []
    for i in leaves:
        at.append(len(said))
        said += i.get("c", " ").replace("\u00a0", " ")
    for m in INTERVAL.finditer(said):
        for k, i in zip(at, leaves):
            if i["t"] == "Space" and m.start() < k < m.end():
                i.update(t="Str", c="\u00a0")


BREAK = {"typst": "#h(0pt)", "html": "<wbr>", "latex": "\\allowbreak{}"}
LONG = re.compile(r"(?<=[/_=])(?=\w)")  # a path or a name is cut after a slash, an underline or an equals sign, never elsewhere


def parts(s: str) -> list[str]:
    return LONG.split(s) if len(s) > 12 else [s]


def soft(x, to):
    """The same words, with a place to break inside long paths and names."""
    out = []
    for i in x:
        t, c = i.get("t"), i.get("c")
        if t == "Str" and len(p := parts(c)) > 1:
            for k, s in enumerate(p):
                out += ([{"t": "RawInline", "c": [to, BREAK[to]]}] if k else []) + [{"t": "Str", "c": s}]
        elif t in ("Emph", "Strong", "Underline", "SmallCaps", "Strikeout", "Superscript", "Subscript"):
            out.append({"t": t, "c": soft(c, to)})
        elif t in ("Span", "Quoted", "Cite") and len(c) == 2:
            out.append({"t": t, "c": [c[0], soft(c[1], to)]})
        else:
            out.append(i)
    return out


@lru_cache(None)
def _w(s, weight, mono):
    total = 0.0
    _, wide, em = _font(weight, mono)
    for c in s:
        if c.isdigit() and not mono:  # in a table every digit is as wide as the others
            total += wide["zero.tf"][0] * SIZE / em
            continue
        try:
            total += text_width(c, SIZE * (1.1 if mono else 1), weight, mono)
        except (ValueError, KeyError):
            total += SIZE * .62
    return total * TIGHT


def pieces(x, weight, mono=False) -> tuple:
    """The parts of a cell that cannot be cut, as (width, a space follows)."""
    flat = []

    def go(x, weight, mono):
        for i in x:
            t, c = i.get("t"), i.get("c")
            if t in ("Space", "SoftBreak", "LineBreak"):
                flat.append((" ", weight, mono))
            elif t == "Str":
                flat.append((c, weight, mono))
            elif t in ("Code", "Math"):
                flat.append((c[1], weight, True))
            elif t == "Strong":
                go(c, 600, mono)
            elif t == "Emph":
                go(c, max(weight, 500), mono)
            elif t == "Quoted":
                q = "‘’" if c[0]["t"] == "SingleQuote" else "“”"
                flat.append((q[0], weight, mono))
                go(c[1], weight, mono)
                flat.append((q[1], weight, mono))
            elif t in ("Span", "Link", "Cite"):
                go(c[1], weight, mono)
            elif t in ("Superscript", "Subscript", "Underline", "SmallCaps", "Strikeout"):
                go(c, weight, mono)
    go(x, weight, mono)
    out, w = [], 0.0
    for s, k, m in flat:
        if s == " ":
            if w:
                out.append((w, True))
            w = 0.0
            continue
        p = parts(s)
        for n, q in enumerate(p):
            w += _w(q, k, m)
            if n < len(p) - 1:
                out.append((w, False))
                w = 0.0
    if w:
        out.append((w, False))
    return tuple(out)


SPACE = _w(" ", 400, False)


def line_width(c) -> float:
    return sum(w + (SPACE if sp and k < len(c) - 1 else 0) for k, (w, sp) in enumerate(c))


@lru_cache(200_000)
def break_(c, width) -> list:
    lines, cur, x = [], [], 0.0
    for w, sp in c:
        if cur and x + w > width:
            lines.append(tuple(cur))
            cur, x = [], 0.0
        cur.append((w, sp))
        x += w + (SPACE if sp else 0)
    if cur:
        lines.append(tuple(cur))
    return lines or [()]


@lru_cache(200_000)
def narrowest(c, k) -> float:
    """The smallest width at which a cell needs no more than k lines."""
    ends = sorted({line_width(c[i:j]) for i in range(len(c)) for j in range(i + 1, len(c) + 1)}) if len(c) <= 40 else [line_width(c) * q / 40 for q in range(1, 41)]
    lo, hi = 0, len(ends) - 1
    while lo < hi:
        m = (lo + hi) // 2
        if len(break_(c, ends[m] + .01)) <= k:
            hi = m
        else:
            lo = m + 1
    return ends[lo] + .5 if ends else 0.0


def natural(x, weight) -> float:
    return line_width(pieces(x, weight))
