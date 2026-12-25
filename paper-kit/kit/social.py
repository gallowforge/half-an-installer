"""The preview image of a paper, 1200 by 630, made of the marks of its signature figure: every recorded case is there,
none is added, and the standing of the data stands on the picture. Type stays readable when it is shown 500 pixels wide."""
from __future__ import annotations

from pathlib import Path

from . import ROOT
from .figures.canvas import Canvas, text_width, wrap
from .figures.shares import rows_of
from .figures.reads import sign
from .figures.signature import square

W, H, M = 1200, 630, 56
LINE = 25


def squares(c, d, x, y, w, h):
    """Two blocks side by side if the figure has blocks, else one."""
    blocks = [(b["label"], [i for r in b["rows"] for i in r["cases"]]) for b in d.get("blocks", [])] or [(d["lead"], range(len(d["cases"])))]
    gap = 56
    bw = (w - gap * (len(blocks) - 1)) / len(blocks)
    most = max(len(ids) for _, ids in blocks)
    y0 = y + 148
    cols = next(n for n in range(4, 200) if (bw + 5) / n * -(-most // n) <= y + h - y0 + 5)  # squares of one size in every block
    p = (bw + 5) / cols
    for j, (label, ids) in enumerate(blocks):
        ox = x + j * (bw + gap)
        ids = sorted(ids, key=lambda i: d["cases"][i]["state"] != d["count"])
        c.text(ox, y + 24, label, LINE, 600)
        n = c.text(ox, y + 112, str(sum(d["cases"][i]["state"] == d["count"] for i in ids)), 84, 600)
        c.text(ox + n + 14, y + 112, f"of {len(ids)} {d['states'][d['count']]['label']}", LINE, 500, color="body")
        for q, i in enumerate(ids):
            square(c, ox + q % cols * p, y0 + q // cols * p, p * .87, d["states"][d["cases"][i]["state"]]["style"])


def point(c, x, y, r):
    c.path(f"M{x - r:.2f} {y:.2f}a{r:.2f} {r:.2f} 0 1 0 {2 * r:.2f} 0a{r:.2f} {r:.2f} 0 1 0 {-2 * r:.2f} 0Z", fill="muted")


def runon(c, d, x, y, w, h):
    cases = [d["cases"][i] for g in d["groups"] for r in g["rows"] for i in r["cases"]]
    k = sum(e["state"] == d["count"] for e in cases)
    c.text(x, y + 24, f"{len(cases)} cancelled calls, one line each", LINE, 600)
    c.line(x, y + 58, x + 40, y + 58, "alert", 6)
    went = f"{k} {d['states'][d['count']]['short']}"
    c.text(x + 52, y + 67, went, LINE, 500)
    rest = {e["state"] for e in cases} - {d["count"]}
    if len(rest) == 1 and (r := rest.pop()):  # the calls without a line are named too, and drawn as points beside the bar
        x2 = x + 52 + text_width(went, LINE, 500) + 56
        c.rect(x2, y + 45, 6, 26, "ink")
        point(c, x2 + 16, y + 58, 5)
        c.text(x2 + 34, y + 67, f"{len(cases) - k} {d['states'][r]['short' if 'short' in d['states'][r] else 'label']}", LINE, 500)
    y, h = y + 122, h - 122
    p, end = h / len(cases), max(e["last"] for e in cases)
    cut = x + 3
    c.text(x, y - 12, d["cut_label"], LINE, 600)
    for q, e in enumerate(cases):
        yl = y + (q + .5) * p
        if e["state"] == d["count"]:
            c.line(cut, yl, cut + e["last"] / end * (w - 3), yl, "alert", p * .8)
        else:
            point(c, cut + 12, yl, p * .4)
    c.rect(cut - 3, y - 2, 6, h + 4, "ink")


def gates(c, d, x, y, w, h):
    p = d["panels"][-1]
    for q, s in enumerate(wrap(d["social"], w, 23)):
        c.text(x, y + 22 + 31 * q, s, 23, color="body")
    y += 31 * (q + 1) + 40
    wall, end = x + w * .56, x + w - 130
    for q, t in enumerate(p["threads"]):
        yl = y + 40 + 120 * q
        false = t["end"] == "false"
        c.text(x, yl + 11, t["family"], 34, 600)
        c.line(x + 112, yl, wall if false else wall - 34, yl, "ink", 6)
        if false:
            c.line(wall, yl, end - 14, yl, "alert", 9)
            c.path(f"M{end - 18} {yl - 19}L{end + 8} {yl}L{end - 18} {yl + 19}Z", fill="alert")
            c.text(x + w, yl + 11, "open", 34, 600, anchor="end")
        else:
            c.path(f"M{wall - 34} {yl - 13}l26 26M{wall - 8} {yl - 13}l-26 26", stroke="ink", width=6)
            c.rect(wall, yl - 48, 16, 96, "ink", rx=3)
            c.text(wall + 40, yl + 11, "closed by the copied rules", 34, 600)


def crossing(c, d, x, y, w, h):
    cases = d["cases"]
    groups = {}
    for e in cases:
        if e["state"] == d["count"]:
            groups.setdefault(e["pair"], []).append(e)
    told = sum(map(len, groups.values()))
    well = len(cases) - told
    good = next(k for k in d["order"] if k != d["count"])
    c.text(x, y + 24, f"{len(cases)} {d['left_short']}", LINE, 600)
    c.text(x + w, y + h, f"{told} {d['states'][d['count']]['short']}", LINE, 600, anchor="end")
    y, h = y + 42, h - 42 - 38
    step, apart = 5.6, 5
    low = step * told + apart * (len(groups) - 1)
    p = (h - 22 - low) / well
    a, b = x + 24, x + w - 24
    c.rect(a - 1, y, b - a + 2, p * well, "quiet")
    yr, q = y + h - low, 0
    for g in groups.values():
        y0 = yr
        for _ in g:
            l, r = y + (well + q + .5) * p, yr + step / 2
            c.path(f"M{a} {l:.2f}C{a + 380} {l:.2f} {b - 380} {r:.2f} {b} {r:.2f}", stroke="alert", width=2.6)
            yr, q = yr + step, q + 1
        c.rect(x + w - 22, y0, 22, yr - y0, "alert", rx=3)
        yr += apart
    c.rect(x, y, 22, p * len(cases), "trace", rx=3)
    c.rect(x + w - 22, y, 22, p * well, "trace", rx=3)
    c.text(x + w / 2, y + p * well / 2 + 9, f"{well} {d['states'][good]['short']}", LINE, 600, anchor="middle")


def lifelines(c, d, x, y, w, h):
    cases = sorted(d["cases"], key=lambda e: (e["state"] != d["count"], -e["after"], -e["before"]))
    k = sum(e["state"] == d["count"] for e in cases)
    c.text(x, y + 24, d["social"], LINE, 600)
    before, after = max(e["before"] for e in cases), max(e["after"] for e in cases)
    f = (w - 8) / (before + after)
    cut = x + before * f
    c.text(cut - 16, y + 66, d["social_sides"][0], LINE, 500, color="body", anchor="end")
    c.text(cut + 16, y + 66, f"{d['social_sides'][1]}: {k} still are", LINE, 500)
    y, h = y + 82, h - 82
    p = h / len(cases)
    for q, e in enumerate(cases):
        yl = y + (q + .5) * p
        c.line(cut - e["before"] * f, yl, cut, yl, "trace", p * .4)
        c.line(cut, yl, cut + max(e["after"] * f, 2), yl, "alert", p * .7)
    c.rect(cut - 3, y - 4, 6, h + 8, "ink")


def hundred(c, d, x, y, w, h):
    """The thing itself, a file with one example line of each kind, and beside each how many of a hundred such lines are in the states of `keep`."""
    s, rows = d["social"], list(rows_of(d))
    c.text(x, y + 20, s["lead"], LINE, 600)
    y, h = y + 42, h - 42
    c.rect(x + 1, y + 1, w - 2, h - 2, "none", rx=12, stroke="line2", width=2)
    c.path(f"M{x + 2} {y + 46}v-32q0 -12 12 -12h{w - 28}q12 0 12 12v32Z", fill="wash")
    c.text(x + 28, y + 32, s["file"], 21, mono=True, color="body")
    c.text(x + w - 28, y + 32, s["scope"], 21, color="body", anchor="end")
    y, h = y + 46, (h - 52) / len(rows)
    for q, (r, n) in enumerate(rows):
        yl = y + h * (q + .5)
        c.text(x + 28, yl - 2, f'- {r["like"]}', 26, mono=True)
        k = sum(n[i] for i in d["keep"])
        c.text(x + w - 28, yl + 15, f"{k} of 100", 44, 600, "alert" if q == 0 else "ink", "end")
        bw = w - 330
        c.rect(x + 28, yl + 15, bw, 12, "wash", rx=3)
        c.rect(x + 28, yl + 15, bw * sum(r["shares"][i]["v"] for i in d["keep"]) / 100, 12, "alert", rx=3)


def reads(c, d, x, y, w, h):
    """The lanes of the figure in our own words, without what a program printed."""
    c.text(x, y + 24, d["social"]["lead"], LINE, 500, color="body")
    y, h = y + 62, h - 62
    bw, cw = 74, 176
    xb, x0 = x + w - bw, x + 500
    xc = xb - cw - 66
    p = (h - 24) / len(d["lanes"])
    c.text(xc + cw / 2, y + 12, d["copy_label"], 21, 500, "body", "middle")
    c.text(x + w, y + 12, d["thing_label"], 21, 500, "body", "end")
    y += 24
    for i, e in enumerate(d["lanes"]):
        ym = y + p * (i + .5) + 2
        c.text(x, ym - 6, e["name"], LINE, 600)
        sign(c, x + 10, ym + 21, e["ok"], 8, 4)
        c.text(x + 30, ym + 28, e["verdict"], 22, color="body")
        full = e["reads"] == "copy"
        if full:
            c.line(x0, ym, xc - 14, ym, "ink", 5)
            c.path(f"M{xc - 18:.1f} {ym - 11:.1f}L{xc - 2:.1f} {ym:.1f}L{xc - 18:.1f} {ym + 11:.1f}Z", fill="ink")
        else:
            c.line(x0, ym, xb - 30, ym, "alert", 7)
            sign(c, xb - 17, ym, False, 11, 5.5)
        c.raw(f'<circle cx="{x0}" cy="{ym:.1f}" r="7.5" {c.paint(fill="ink")}/>')
        if e.get("place"):
            c.rect(xc, ym - 24, cw, 48, "ink" if full else "surface", rx=8, stroke=None if full else "trace", width=2)
            c.text(xc + cw / 2, ym + 8, d["copy_says"] if full else d["empty_says"], 22, 600 if full else 500, "surface" if full else "body", "middle")
    c.rect(xb, y, bw, h - 24, "after", rx=6)
    c.rect(xb, y, 6, h - 24, "alert", rx=2)
    s, px = d["thing_says"], 21
    t = text_width(s, px, 600)
    c.raw(f'<text transform="translate({xb + bw / 2 + 10:.1f} {y + (h - 24 + t) / 2:.1f}) rotate(-90)" font-size="{px}" font-weight="600" {c.paint(fill="ink")}>{s}</text>')


KINDS = {"reads": reads, "hundred": hundred, "squares": squares, "runon": runon, "gates": gates, "crossing": crossing, "lifelines": lifelines}


def draw(title: str, home: str, fig, dark=False) -> Canvas:
    c = Canvas(W, "dark" if dark else "print")
    c.h = H
    c.rect(0, 0, W, H, "surface")
    size = 64
    while text_width(title, size, 600) > 2 * (W - 2 * M) * .92:
        size -= 2
    lines = [title] if text_width(title, size, 600) <= W - 2 * M else wrap(title, W - 2 * M, size, 600)
    y = M + size * .74
    for s in lines:
        c.text(M, y, s, size, 600)
        y += size * 1.08
    top = y - size * 1.08 + 42
    d = fig.data
    KINDS[fig.spec["kind"]](c, d, M, top, W - 2 * M, H - M - 52 - top)
    yb = H - 34
    x = M
    if isinstance(d.get("social"), dict) and d["social"].get("foot") and not d.get("stamp"):
        c.text(x, yb, d["social"]["foot"], 23, color="muted")
    if d.get("stamp"):
        c.path(f"M{x + 9} {yb - 17}l9 9l-9 9l-9 -9Z", fill="alert" if d.get("invented") else "ink")
        c.text(x + 28, yb, d["stamp"], 23, 600)
    if home:
        c.text(W - M, yb, home, 23, color="muted", anchor="end")
    return c


def png(p, out: Path, work: Path):
    from .source import run, tool

    fig = next(f for f in p.figures if f.name == p.meta["opening"]["figure"])
    if fig.spec["kind"] not in KINDS or fig.spec["kind"] == "hundred" and not (fig.data.get("social") and fig.data.get("keep") and all(r.get("like") for r in fig.data["rows"])):
        p.error("figure", f"{fig.path.name}: there is no preview image for this figure; open the page with one of {', '.join(KINDS)} (a hundred needs keep, social, and like in every row)")
        return
    c = draw(p.meta["title"], p.meta["home"].removeprefix("https://").strip("/"), fig)
    for q in c.problems():
        p.error("layout", f"social image: {q}")
    (work / "social.svg").write_text(c.svg())
    (work / "social.typ").write_text(f'#set page(width: {W}pt, height: {H}pt, margin: 0pt)\n#image("social.svg", width: {W}pt)')
    run([tool("typst"), "compile", "--ignore-system-fonts", "--font-path", str(ROOT / "fonts/print"), "--ppi", "72", str(work / "social.typ"), str(out / "social.png")])
