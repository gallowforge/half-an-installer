"""Two figures about a thing and its copy.

`reads`: one recorded case, two or more lanes. A lane goes to what was read: the machine's own copy, or the damaged thing itself,
which is one bar beside all lanes. So the picture shows why one of them says that all is well. Our words stand beside the lane,
the program's own words in a box that says who printed them.

`pairs`: the same units under two conditions, as two bars of one length that lie together: a part of a whole, never a rank."""
from __future__ import annotations

from .canvas import Canvas, text_width, wrap, wrap_code
from .parts import need, num
from . import theme as T

L, S, N = T.SIZE["label"], T.SIZE["small"], T.SIZE["name"]


def sign(c: Canvas, x, y, ok: bool, r=4.6, width=2.4):
    if ok:
        c.path(f"M{x - r:.1f} {y + .2:.1f}l{r * .72:.1f} {r * .72:.1f}l{r * 1.28:.1f} {-r * 1.4:.1f}", stroke="ink", width=width)
    else:
        c.path(f"M{x - r:.1f} {y - r:.1f}l{2 * r:.1f} {2 * r:.1f}M{x + r:.1f} {y - r:.1f}l{-2 * r:.1f} {2 * r:.1f}", stroke="alert", width=width)


def whole_words(s: str, w) -> list[str]:
    """A command that was typed: after a dollar sign, cut between its words only."""
    n, out = int(w / text_width("0", S, 400, True)), ["$"]
    for q in s.split(" "):
        if len(out[-1]) + 1 + len(q) > n:
            out.append(" ")
        out[-1] += " " + q
    return out


def check_reads(d: dict):
    need("stamp" in d and len(d.get("unit", "")) > 8, "the figure does not say what it shows and whether the case is from a pilot")
    seen = [i for a in d["answers"] for i in a["lanes"]]
    need(seen == list(range(len(d["lanes"]))), "every lane has its recorded answer once, in the order of the lanes")
    for e in d["lanes"]:
        need(e["reads"] in ("copy", "thing") and e.get("place", "") in ("", "copy", "empty"), f"{e['name']}: a lane reads the copy or the thing")
        need(e["reads"] == "thing" or e.get("place") == "copy", f"{e['name']}: there is no copy it could have read")


def reads(c: Canvas, d: dict):
    from .signature import foot
    check_reads(d)
    slim = c.narrow
    bw = 40 if slim else 58                                   # the damaged thing: one bar beside all lanes
    xb = c.w - bw
    x0 = 3 if slim else 276                                   # where a lane begins
    right = xb - 12                                           # the end of the words and boxes
    cw = 88 if slim else 116
    xc = right - cw - (20 if slim else 46)                    # the place of the copy
    at_copy, at_thing = d["copy_label"], d["thing_label"]
    c.text(xc + cw / 2, 10, at_copy, "small", 500, "body", "middle")
    c.text(c.w, 10, at_thing, "small", 500, "body", "end")
    y, top, high = 20, 18, 26
    for a in d["answers"]:
        for i in a["lanes"]:
            e = d["lanes"][i]
            ok = e["ok"]
            if slim:
                c.text(0, y + 13, e["name"], "name", 600)
                sign(c, 6, y + 26.5, ok, 4.2, 2.2)
                for q, s in enumerate(wrap(e["verdict"], right - 18, L, 500)):
                    c.text(17, y + 30.5 + 15 * q, s, weight=500)
                ym = y + 43 + 15 * q + high / 2
            else:
                t = y + 13
                for s in wrap(e["name"], x0 - 24, N, 600):
                    c.text(0, t, s, "name", 600)
                    t += 16.5
                sign(c, 6, t - 2.6, ok, 4.4, 2.3)
                for s in wrap(e["verdict"], x0 - 42, L, 500):
                    c.text(18, t + 1.5, s, weight=500)
                    t += 15
                ym = y + high / 2 + 2
            if e["reads"] == "copy":
                c.line(x0, ym, xc - 8, ym, "ink", 2.6)
                c.path(f"M{xc - 10:.1f} {ym - 6:.1f}L{xc - 1:.1f} {ym:.1f}L{xc - 10:.1f} {ym + 6:.1f}Z", fill="ink")
            else:
                c.line(x0, ym, xb - 15, ym, "alert", 3.4)
                sign(c, xb - 8.5, ym, False, 5.4, 2.8)
            c.raw(f'<circle cx="{x0 + .6:.1f}" cy="{ym:.1f}" r="3.8" {c.paint(fill="ink")}/>')
            if e.get("place"):
                full = e["place"] == "copy"
                box = (xc, ym - high / 2, cw, high)
                if full:
                    c.rect(*box, "ink", rx=4)
                else:
                    c.rect(xc + .6, ym - high / 2 + .6, cw - 1.2, high - 1.2, "surface", rx=4)
                    c.path(f"M{xc + 4.6:.1f} {ym - high / 2 + .6:.1f}h{cw - 9.2:.1f}q4 0 4 4v{high - 9.2:.1f}q0 4 -4 4h{-(cw - 9.2):.1f}q-4 0 -4 -4v{-(high - 9.2):.1f}q0 -4 4 -4Z", stroke="trace", width=1.2, dash="3.4 2.8")
                c.text(xc + cw / 2, ym + 4, d["copy_says"] if full else d["empty_says"], "label", 600 if full else 500, "surface" if full else "body", "middle")
            y = ym + high / 2 + (12 if slim else 14)
            if not slim:
                y = max(y, t + 2)
        lines = [(s, "code") for q in a["code"] for s in whole_words(q, right - x0 - 15)] + [(s, "said") for q in a["says"] for s in wrap_code(q, right - x0 - 15, S)]
        bad = not all(d["lanes"][i]["ok"] for i in a["lanes"])
        xt, y = (0 if slim else x0 - 3), y - (3 if slim else 5)
        bh = 15 * len(lines) + 28
        c.rect(xt, y, right - xt, bh, "awash" if bad else "wash", rx=4)
        c.text(xt + 8, y + 14.5, a["who"], "small", color="body")
        for q, (s, k) in enumerate(lines):
            c.text(xt + 8, y + 32 + 15 * q, s, "small", color="ink" if k == "said" else "body", mono=True)
        y += bh + (14 if slim else 22)
    y -= 14 if slim else 22
    # the damaged thing itself: the same one for every lane
    c.rect(xb, top, bw, y - top, "after", rx=4)
    c.rect(xb, top, 3.4, y - top, "alert", rx=1)
    c.text_up(xb + bw / 2 + (5.6 if slim else 6), top + (y - top + text_width(d["thing_says"], S, 600)) / 2, d["thing_says"], "small", 600)
    c.h = foot(c, d, y + 14)


# ---------------------------------------------------------------- the same units under two conditions
def pairs(c: Canvas, d: dict):
    """`parts` names the two parts of every bar, the first one drawn from the left; a row may have a `mark`, "full" or "open", in front of its
    condition. `rest` holds groups in which the count is nought everywhere: said in words, since an empty bar shows nothing."""
    slim, items = c.narrow, [e for g in d["groups"] for e in g["items"]]
    need(len(d["parts"]) == 2 and all(style in T.PRINT for _, style in d["parts"]), "a bar has two parts, each with the name of a colour")
    for e in items:
        for r in e["rows"]:
            need(0 <= r["k"] <= r["n"] and r["n"] > 0, f"{e['name']}, {r['tag']}: not a part of its whole")
    pct = lambda r: num(100 * r["k"] / r["n"], d.get("dp", 1) if 0 < r["k"] < r["n"] else 0, "%")
    count = lambda r: f'{r["k"]:,} of {r["n"]:,}'
    every = [r for e in items for r in e["rows"]]
    beside = lambda e: text_width(e["sub"][0] + " ", S) + text_width(e["sub"][1], S, 400, True) if e.get("sub") else 0  # words, and an option of the command
    def sub(e, x, y):
        w = c.text(x, y, e["sub"][0], "small", color="muted") + text_width(" ", S)
        c.text(x + w, y, e["sub"][1], "small", color="muted", mono=True)
    tag = lambda r: text_width(r["tag"], S, 500) + (17 if r.get("mark") else 0)
    vw = max(text_width(count(r), L, 600) for r in every) + 8 + max(text_width(pct(r), S) for r in every)
    name = 0 if slim else max(max(text_width(e["name"], L if e.get("mono") else N, 500 if e.get("mono") else 600, bool(e.get("mono"))), beside(e)) for e in items) + 22
    x0 = name + max(map(tag, every)) + 12
    x1 = c.w - vw - 12
    # the key: what the two parts of a bar are
    x = 0
    for (says, style), n in zip(d["parts"], (0, 1)):
        w = text_width(says, S) + 16
        if x + w > c.w:
            need(False, "the names of the parts do not fit into one line")
        c.rect(x, 2.4, 10, 9, style, rx=1.6)
        c.text(x + 15, 10.5, says, "small", color="body")
        x += w + 16
    y, step, bh = 22, 19 if slim else 21, 11 if slim else 12
    for g in d["groups"]:
        if g.get("head"):
            for s in wrap(g["head"], c.w, L, 600):
                y += 17
                c.text(0, y, s, "label", 600)
            y += 12
        for e in g["items"]:
            if slim:
                w = c.text(0, y + 12, e["name"], "label" if e.get("mono") else "name", 500 if e.get("mono") else 600, mono=bool(e.get("mono")))
                if e.get("sub"):
                    need(w + 12 + beside(e) <= c.w, f"{e['name']}: the words beside the name do not fit")
                    sub(e, w + 12, y + 12)
                y += 18
            else:
                c.text(0, y + 12, e["name"], "label" if e.get("mono") else "name", 500 if e.get("mono") else 600, mono=bool(e.get("mono")))
                if e.get("sub"):
                    sub(e, 0, y + 12 + 17)
            for r in e["rows"]:
                ym, xt = y + 8, name
                if r.get("mark"):
                    c.rect(xt + .8, ym - 4.6, 9.2, 9.2, "ink" if r["mark"] == "full" else "none", rx=1.4, stroke="ink", width=1.6)
                    xt += 17
                c.text(xt, ym + 3.8, r["tag"], "small", 600 if r.get("mark") == "full" else 500, "ink" if r.get("mark") == "full" else "body")
                w = x1 - x0
                part = 0 if r["k"] == 0 else max(w * r["k"] / r["n"], 1.6)
                part = w if r["k"] == r["n"] else min(part, w - 1.6)  # one of many can still be seen, at either end
                a, b = (s for _, s in d["parts"])
                c.tip = f'{e["name"]}, {r["tag"]}: {count(r)} ({pct(r)})'
                if part < w:
                    c.rect(x0 + (part - 2 if part > 4 else 0), ym - bh / 2, w - (part - 2 if part > 4 else 0), bh, b, rx=1.6)
                if part:
                    c.rect(x0, ym - bh / 2, part, bh, a, rx=1.6 if part > 4 else 0)
                    if part < w and b not in ("wash", "line"):
                        c.rect(x0 + part, ym - bh / 2, 1.2 if w - part > 4 else .6, bh, "surface")
                c.tip = ""
                pw = max(text_width(pct(q), S) for q in every)
                c.text(c.w, ym + 3.8, pct(r), "small", color="muted", anchor="end")
                c.text(c.w - pw - 8, ym + 4, count(r), weight=600, anchor="end")
                y += step
            y += 9 if slim else 11
    for g in d.get("rest", []):
        y += 5
        c.line(0, y, c.w, y, "line", 1)
        y += 5
        cells = [(q["name"], f'0 of {q["n"]:,}') for q in g["items"]]
        for s in wrap(g["head"], c.w, L, 600):
            y += 15
            w = c.text(0, y, s, "label", 600)
        if len(cells) == 1 and w + 14 + text_width(cells[0][0], S) + 7 + text_width(cells[0][1], S, 600) <= c.w:
            c.text(c.w, y, cells[0][1], "small", 600, anchor="end")
            c.text(c.w - text_width(cells[0][1], S, 600) - 7, y, cells[0][0], "small", color="body", anchor="end")
            y += 5
            continue
        need(all(q["k"] == 0 for q in g["items"]), "only a count of nought may be said in words alone")
        cols = min(2 if slim else 4, len(cells))
        cw = c.w / cols
        y += 3
        for i, (a, b) in enumerate(cells):
            if i % cols == 0:
                y += 17
            nw = c.text(i % cols * cw, y, a, "small", color="body")
            c.text(i % cols * cw + nw + 7, y, b, "small", 600)
        y += 8
    c.h = y + 2
