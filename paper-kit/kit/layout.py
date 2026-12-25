"""Puts figures and tables where the pages come out full. Typst sets a page at a time and cannot look ahead, so a float may
run off a page or leave a hole. Here the finished pages are measured (kit/ruler.py), and a float is anchored a few
paragraphs earlier or later when that is better. Same source, same result: nothing here depends on time or chance."""
from __future__ import annotations

import re
from concurrent.futures import ProcessPoolExecutor
from functools import cached_property
from itertools import combinations
from pathlib import Path

from . import ruler
from .source import Failed, run

MARK = "// ¶"
FLOAT = re.compile(r'#(fig|tab)\((\d+), "([^"]+)"')
HERE = "here: true, title:"  # a table that its paragraph leads to with a colon; it floats only when it leaves a hole there
LONG = "long: true, title:"  # a table of a wide appendix: it stands where it is written
REACH = (-1, 1, -2, 2, 3, 5)
FAR = (1, 2, 5, 8, 12)  # for two floats that move together
ROUNDS = 7
UNSET = "PDF/UA-1 error: invalid list (L) structure"  # Typst 0.15 says this of some lists that break across two pages; another position is free of it
BARE = "\n#set page(height: 90000pt)\n#let fig(n, key, ..rest) = [#metadata(none)#label(key)]\n#let tab = fig\n#let halves(body) = columns(2, body)\n\n"
FINE = 60  # so much is what a few short columns cost; below it nothing is moved


def misplaced(stderr: str) -> bool:
    """Whether the known error of a list at a page break is all that Typst found; any other error is a fault of the paper."""
    said = re.findall(r"(?m)^error: (.*?)\s*$", stderr)
    return bool(said) and set(said) == {UNSET}


class Pages:
    """One way to set the paper, and what the ruler says about it."""

    def __init__(self, command, src, pdf, whole=None, front=None, wide=False, sentences=False):
        self.error = ""
        try:
            run([*command, str(src), str(pdf)])
        except Failed as e:
            if not misplaced(e.stderr):
                raise
            self.error, self.pdf, self.n, self.cost, self.bad = str(e), None, 0, float("inf"), []  # a position that cannot be taken
            return
        pages = ruler.read(pdf)
        if whole and (gone := ruler.lost(whole, pages)):
            self.error, self.pdf, self.n, self.cost, self.bad = f"typst lost a part of the text; it is on no page: “{gone} …”", None, 0, float("inf"), []
            return
        self.pdf, self.n, self.last = pdf, len(pages), pages[-1]
        opens = ruler.appendix(pages) if wide else 0
        self.tail = pages[opens - 2] if opens > 1 else self.last  # the page on which the references end
        foot = min((r.y for r in self.last.runs if ruler.FOOT - 2 < r.y < ruler.HEAD), default=ruler.HEAD) - ruler.FOOT  # the room left on the last page
        self.faults, self.holes, self.numbers = ruler.faults(pages, wide), ruler.holes(pages), numbers(pages)
        self.strips = ruler.strips(pages)
        self.air = sum(h * h / 60 for _, _, h in self.holes) + 2 * max(0, foot) ** 2 / 60
        self.empty = sum(h * h / 60 for _, _, h in self.holes)  # one large hole is worse than two small ones
        self.turned = {p for v in self.numbers.values() for (_, a), (p, b) in zip(v, v[1:]) if b < a}  # pages where Table 3 stands before Table 2
        self.cut = ruler.cut(pages, sentences)
        self.thin = self.n > 2 and ruler.HEAD - min((r.y for r in self.last.runs if ruler.FOOT - 2 < r.y < ruler.HEAD), default=ruler.HEAD) < 160
        self.late = bool(front) and (1, front[1]) not in self.numbers[front[0]]  # the paper wants this one on its first page
        self.cost = self.upto(self.n) + self.n * 700

    def upto(self, page) -> float:
        """What is wrong on the pages up to this one."""
        if self.error:
            return self.cost
        on = lambda f: int(re.match(r"page (\d+)", f)[1])
        return 5000 * sum(on(f) <= page for f in self.faults) + 3000 * sum(p <= page for p in self.turned) + sum(h * h / 60 for n, _, h in self.holes if n <= page) \
            + 90 * sum(n <= page for n, _, _ in self.strips) + 2500 * self.late

    @cached_property
    def bad(self) -> list[int]:
        """The pages that could be better, from the front."""
        out = {int(m[1]) for f in self.faults if (m := re.match(r"page (\d+)", f))} | self.turned
        out |= {n for n, _, _ in self.holes} if self.empty >= FINE else set()
        out |= {n for n, _, _ in self.strips} | ({1} if self.late else set())
        return sorted(out | ({self.n - 1} if self.thin else set()))


class Layout:
    """The text in blocks, and for every float how many blocks it stands away from its place in the source."""

    def __init__(self, source: str, command, work: Path, front=None, sentences=False):
        head, *parts = re.split(rf"(?m)^{MARK}\n", source)
        self.head, self.parts, self.command, self.work, self.front = head, parts, command, work, front
        self.floats = {i: m for i, p in enumerate(parts) if (m := FLOAT.match(p.strip())) and LONG not in p}
        self.seen = {}
        self.feet = set()  # floats that stand at the foot of their column
        self.broken = {}  # tables of a wide appendix that go on over the page: None for anywhere, or the rows at which its parts begin
        self.whole_sentences = sentences

    def text(self, moves: dict, cut="", feet=None) -> str:
        """`cut` is the reference that opens the second column of the last page."""
        feet = self.feet if feet is None else feet
        order = [i for i in range(len(self.parts)) if not moves.get(i)]
        for i in sorted(m for m in moves if moves[m]):
            rest = [k for k in order if k not in self.floats and k < i]
            at = order.index(rest[-1]) + 1 if rest else 0
            words = [n for n, k in enumerate(order) if k not in self.floats]     # it moves over text, not over other floats
            here = sum(1 for n in words if n < at) + moves[i]
            at = 0 if here <= 0 else words[min(here, len(words)) - 1] + 1
            while at < len(order) and order[at] in self.floats and order[at] < i:
                at += 1
            order.insert(at, i)
        part = lambda i: re.sub(r"#(fig|tab)\(", r"#\1(foot: true, ", self.parts[i], count=1) if i in feet else self.parts[i]
        whole = part
        part = lambda i: whole(i).replace(LONG, ("broken: true, " if self.broken[i] is None else f"cuts: ({', '.join(map(str, self.broken[i]))},), ") + LONG, 1) if i in self.broken else whole(i)
        s = self.head + "\n".join(part(i).replace(HERE, HERE.replace("true", "false"), 1) if i in moves else part(i) for i in order)
        if not cut:
            return s
        at = s.index(f'#entry("{cut}",')
        if at == s.index("#entry("):  # the first one takes the heading of the list along
            at = s.rindex("#heading(", 0, at)
        return s[:at] + "#colbreak()\n" + s[at:]

    def free(self, i, d) -> bool:
        """A float may leave its paragraph, not its section, and it does not come to stand right under a heading."""
        step, k = (1 if d > 0 else -1), i
        for _ in range(abs(d)):
            k += step
            while k in self.floats:
                k += step
            if 0 <= k < len(self.parts) and "#show: wide-" in self.parts[k]:  # beyond it the pages have one wide column
                return False
            if not 0 <= k < len(self.parts) or self.parts[k].lstrip().startswith(("= ", "#heading(level: 1")) and not (d < 0 and self.fronts(i)):
                return False
        return not (d < 0 and self.parts[k - 1].lstrip().startswith("=")) if k else False

    def fronts(self, i) -> bool:
        """The opening figure of a paper that wants it on its first page: it alone may stand before its section."""
        return bool(self.front) and (self.floats[i][1], int(self.floats[i][2])) == (self.front[0], self.front[1])

    @cached_property
    def whole(self):
        """The running text on one endless page without floats, where nothing can be lost."""
        if "#show: paper.with(" not in self.head:
            return None
        src, pdf = self.work / "whole.typ", self.work / "whole.pdf"
        src.write_text(self.head + BARE + "\n".join(self.parts))
        c = list(self.command)
        run([*(c[:(k := c.index("--pdf-standard"))] + c[k + 2:] if "--pdf-standard" in c else c), str(src), str(pdf)])
        return ruler.text(ruler.read(pdf))

    def make(self, sources: list[str]) -> list[Pages]:
        new = [t for t in dict.fromkeys(sources) if t not in self.seen]
        jobs = []
        for t in new:
            n = self.count = getattr(self, "count", 0) + 1
            (self.work / f"try-{n}.typ").write_text(t)
            jobs.append((self.command, self.work / f"try-{n}.typ", self.work / f"try-{n}.pdf", self.whole, self.front, any(LONG in p for p in self.parts), self.whole_sentences))
        if len(jobs) == 1:
            self.seen[new[0]] = Pages(*jobs[0])
        elif jobs:
            with ProcessPoolExecutor(4) as pool:
                self.seen |= dict(zip(new, pool.map(Pages, *zip(*jobs))))
        return [self.seen[t] for t in sources]

    def chosen(self, source: str) -> Path:
        """The PDF of the way that was chosen. Here every error counts."""
        got = self.make([source])[0]
        if got.error:
            raise SystemExit(got.error)
        return got.pdf

    def best(self) -> dict:
        led = {i for i in self.floats if HERE in self.parts[i]}
        far = lambda m: sum(6 * abs(d) + 40 * (i in led) for i, d in m.items())
        moves, page = {}, 0
        now = self.make([self.text({})])[0]
        if now.error or now.late:  # the opening figure first of all: the places before it, from its own back to the start
            i = next((i for i in self.floats if self.fronts(i)), None)
            ways = [{i: -d} for d in range(1, sum(k < i and k not in self.floats for k in range(i)) + 1) if self.free(i, -d)] if i is not None else []
            good = [(g.cost, k) for k, g in enumerate(self.make([self.text(t) for t in ways])) if not g.error and not g.late]
            if good:
                moves = ways[min(good)[1]]
                now = self.make([self.text(moves)])[0]
        found = [(now.cost, 0, moves)]
        for turn in range(ROUNDS):  # from the front: a page that is settled stays as it is, for what follows depends on it
            page = next((n for n in now.bad if n > page), None)
            if now.error:  # nothing is known about its pages, so every float is tried
                page, here = 0, {(m[1], int(m[2])) for m in self.floats.values()}
            elif page is None:
                break
            else:
                here = {(k, i) for k, v in now.numbers.items() for n, i in v if page - 1 <= n <= page + 1}
            tries = [moves] + [t for i, m in self.floats.items() if (m[1], int(m[2])) in here
                               for d in ((0,) if i in led else ()) + REACH if self.free(i, d) and (t := {**moves, i: d}) != moves]
            tries += [{k: v for k, v in moves.items() if k != i} for i in moves]
            got = self.make([self.text(t) for t in tries])
            if all(g.error for g in got):
                raise SystemExit(now.error)
            later = lambda g: 0 if g.error else .3 * (g.empty + 700 * g.n) + 60 * (len(g.faults) + len(g.turned))  # it will be set again
            rank = lambda k: (got[k].upto(page + 1) + later(got[k]) + far(tries[k]), k)
            k = min(range(len(tries)), key=rank)
            if got[k].faults or got[k].turned:  # no single float cures it: two of them together
                near = [i for i, m in self.floats.items() if (m[1], int(m[2])) in here]
                more = [{**moves, i: a, j: b} for n, i in enumerate(near) for j in near[n + 1:] for a in FAR for b in FAR if self.free(i, a) and self.free(j, b)]
                tries, got = tries + more, got + self.make([self.text(t) for t in more])
                k = min(range(len(tries)), key=rank)
            moves, now = tries[k], got[k]
            found.append((now.cost + far(moves), turn + 1, moves))
        moves, self.feet = self.sink(min(found, key=lambda f: f[:2])[2])
        self.split(moves)
        return moves

    def split(self, moves):
        """The tables of a wide appendix stay whole. One of them, or all, may go on over the page when that saves a page or a lot of paper.
        A table in parts goes on only where a part begins, so that the name of a part never stands without its rows."""
        long = [i for i, p in enumerate(self.parts) if LONG in p]
        at = {i: [(int(r),) for r in m[1].split(",") if r.strip()][1:] if (m := re.search(r"parts: \(([\d, ]+)\), long", self.parts[i])) else [None] for i in long}
        more = {i: [sum(c, ()) for n in range(2, len(a) + 1) for c in combinations(a, n)] if len(a) <= 4 else [sum(a, ())] for i, a in at.items() if a != [None]}  # a very long one breaks more than once
        ways = [{}, *({i: r} for i in long for r in at[i] + more.get(i, [])), *({i: a, j: b} for n, i in enumerate(long) for j in long[n + 1:] for a in at[i] for b in at[j])] if long else []
        if all(r == [None] for r in at.values()) and len(long) > 2:
            ways = [{}, *({i: None} for i in long), dict.fromkeys(long)]
        texts = []
        for w in ways:
            self.broken = w
            texts.append(self.text(moves))
        got = self.make(texts) if ways else []
        rank = lambda k: (got[k].cost - self.empty(got[k]) + got[k].air + 200 * bool(ways[k]) + 100 * len(ways[k]), k)
        self.broken = ways[min(range(len(ways)), key=rank)] if ways else {}

    @staticmethod
    def empty(g):
        return 0 if g.error else g.empty

    def sink(self, moves) -> tuple:
        """A sentence that runs on over the page should not meet a small float at the head of the next one. Such a float goes
        to the foot of its column when nothing gets worse by it."""
        feet = set()
        now = self.make([self.text(moves, feet=feet)])[0]
        for page, kind, n in now.cut:
            i = next(i for i, m in self.floats.items() if (m[1], int(m[2])) == (kind, n))
            ways = [{**moves, i: d} for d in dict.fromkeys((moves.get(i, 0), 0, *REACH)) if not d or self.free(i, d)]
            got = self.make([self.text(m, feet=feet | {i}) for m in ways])
            good = [k for k, g in enumerate(got) if not g.error and g.n == now.n and g.cost <= now.cost + FINE / 2 and len(g.cut) < len(now.cut)]
            if good:
                k = min(good, key=lambda k: (got[k].cost, k))
                moves, now, feet = ways[k], got[k], feet | {i}
        return moves, feet

    def balance(self, moves):
        """The reference at which the last page is cut into two columns of about the same height, or nothing."""
        now = self.make([self.text(moves)])[0]
        if "#show: wide-later" in self.head + "".join(self.parts):  # the appendix begins under the references
            return ""
        x0, x1 = ruler.COLUMNS[0]
        last = now.tail
        left = [r for r in last.runs if r.x0 < x1 and ruler.FOOT - 2 < r.y < ruler.HEAD]
        right = [r for r in last.runs if r.x0 >= x1 and ruler.FOOT - 2 < r.y < ruler.HEAD]
        if now.n < 2 or not left:
            return ""
        top = min((b[1] for b in ruler.floats(last) if b[2] - b[0] > 400), default=ruler.HEAD)
        tall = lambda rs: max(0, top - min((r.y for r in rs), default=top))
        if tall(left) - tall(right) < 40:
            return ""
        half = top - (tall(left) + tall(right)) / 2
        starts = [r for r in left if r.text.strip().isdigit() and r.x0 < x0 + 2 and r.x1 < x0 + 16 and f'#entry("{r.text.strip()}",' in "".join(self.parts)]
        for r in sorted(starts, key=lambda r: abs(r.y + r.size - half))[:3]:
            cut = r.text.strip()
            got = self.make([self.text(moves, cut)])[0]
            if got.n == now.n and not got.faults:
                return cut
        return ""


def numbers(pages) -> dict:
    """The page and the number of every float, in the order of reading: over the page, then column by column."""
    out = {"fig": [], "tab": []}
    for n, p in enumerate(pages, 1):
        found = []
        for r in p.runs:
            if m := re.match(r"(Figure|Table) (\d+)\s*$", r.text.replace("\u00a0", " ")):
                if abs(r.size - 9) < .1:
                    found.append((r.x0 > 300, -r.y, m[1], int(m[2])))
        for _, _, k, i in sorted(found):
            out["fig" if k == "Figure" else "tab"].append((n, i))
    return out
