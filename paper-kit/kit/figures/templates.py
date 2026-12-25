"""The ten kinds of figure the papers use. Each takes its data and a canvas and draws only the plot;
the title, the subtitle and the note are set by the page around it, or by standalone()."""
from __future__ import annotations

import re

from .canvas import Canvas, hit, text_width, wrap
from .parts import (FigureError, Scale, interval_of, need, need_n, num, span, spread, tick_text, whisker, x_axis)
from . import reads, shares, signature, theme as T, trade

L, S, N = T.SIZE["label"], T.SIZE["small"], T.SIZE["name"]


# ---------------------------------------------------------------- forest plot
def forest(c: Canvas, d: dict):
    """One estimate per row with its interval, its value in figures and its n."""
    dp, unit, rows = d["value"].get("dp", 1), d["value"].get("unit", ""), d["rows"]
    data = [r for r in rows if "v" in r]
    for r in data:
        interval_of(r, r["label"])
        need_n(r, r["label"])
    if same := counted(rows):
        return forest_counts(c, d, *same)
    val = lambda r: num(r["v"], dp, unit)
    ci = lambda r: f'({span(r["lo"], r["hi"], dp, unit)})' if r.get("lo") is not None else ""  # a counted share has none, and nothing is said about it
    says = d.get("value_label", "estimate (95% interval)" if any(map(ci, data)) else "value")
    if c.narrow:
        x0, x1 = 7, c.w - 7
        head = 16
        told = any(r.get("n_label") for r in rows)  # then each group says what its rows count
        c.text(0, 9, d["n_label"], "small", color="muted") if not told else None
        c.text(c.w, 9, says, "small", color="muted", anchor="end")
        y, ys = head, []
        for r in rows:
            if "group" in r:
                y += 21 + (13 if r.get("n_label") else 0)
                ys.append((r, y))
                y += 3
            else:
                ys.append((r, y))
                y += 34
        bottom = y + 2
    else:
        told = any(r.get("n_label") for r in rows)
        lw = max(text_width(r.get("label", ""), L, 500) + (text_width(r["sub"], S) + 6 if r.get("sub") else 0) for r in rows if "v" in r) + 14
        vw = max(text_width(f"{val(r)}  {ci(r)}", L) for r in data) + 8
        nw = max(text_width(f'{r["n"]:,}', L) for r in data) + 22
        nw = max(nw, text_width(d["n_label"], S) + 22)
        x0, x1 = lw + nw + 14, c.w - vw - 22
        c.text(lw + nw - 8, 9, d["n_label"], "small", color="muted", anchor="end") if not told else None
        c.text(c.w, 9, says, "small", color="muted", anchor="end")
        y, ys = 18, []
        for r in rows:
            if "group" in r:
                y += 19 + (14 if r.get("n_label") else 0)
                ys.append((r, y))
                y += 5
            else:
                ys.append((r, y))
                y += 25
        bottom = y + 2
    sc = Scale(d["x"], x0, x1)
    strips = [(y + 18, y + 34) for r, y in ys if "v" in r] if c.narrow else None
    end = x_axis(c, d["x"], sc, 18, bottom, strips=strips)
    ref = d["x"].get("ref")
    if ref:
        c.line(sc(ref["v"]), 18, sc(ref["v"]), bottom, "muted", 1.2, "5 3.5")
    for r, y in ys:
        if "group" in r:
            if r.get("n_label"):
                c.text(0, y - 13.5, r["group"], "label", 600, halo=True)
                c.text(0, y, r["n_label"], "small", color="muted", halo=True)
            else:
                c.text(0, y, r["group"], "small", 600, "muted")
            continue
        s = r.get("s", 1)
        iv = interval_of(r, r["label"])
        c.tip = f'{r["label"]}: {val(r)} {ci(r)}, {r["n"]:,} {d["n_label"]}'.replace(" ,", ",")
        if c.narrow:
            ty, my = y + 15, y + 26
            w = text_width(r["label"], L, 500)
            c.text(0, ty, r["label"], weight=500)
            if r.get("sub"):
                w += 6 + c.text(w + 6, ty, r["sub"], "small", color="muted")
            c.text(w + 8, ty, f'{r["n"]:,}', "small", color="muted")
            cw = text_width(ci(r), S) + 5 if ci(r) else 0
            if cw:
                c.text(c.w, ty, ci(r), "small", color="muted", anchor="end")
            c.text(c.w - cw, ty, val(r), weight=600, anchor="end")
        else:
            my = y + 12
            ty = my + 4
            w = c.text(0, ty, r["label"], weight=500)
            if r.get("sub"):
                c.text(w + 6, ty, r["sub"], "small", color="muted")
            c.text(lw + nw - 8, ty, f'{r["n"]:,}', color="muted", anchor="end")
            cw = max(text_width(ci(q), L) + 7 if ci(q) else 0 for q in data)
            if ci(r):
                c.text(c.w - cw + 7, ty, ci(r), color="muted")
            c.text(c.w - cw, ty, val(r), weight=600, anchor="end")
        if iv:
            whisker(c, sc, my, *iv, s)
        c.marker(sc(sc.clip(r["v"])), my, s)
        c.tip = ""
    c.h = end


def counted(rows):
    """The same two or three rows under every heading, all of them counts without an interval: one line per heading holds them."""
    groups = []
    for r in rows:
        groups.append((r["group"], [])) if "group" in r else groups[-1][1].append(r) if groups else groups.append(("", [r]))
    names = [[(q["label"], q.get("s", 1)) for q in g] for _, g in groups]
    fits = len(groups) > 2 and 2 <= len(names[0]) <= 3 and all(n == names[0] for n in names) and len({s for _, s in names[0]}) == len(names[0])
    if fits and all(q.get("exact") and q["n"] == g[0]["n"] for _, g in groups for q in g):
        return groups, names[0]


def forest_counts(c: Canvas, d: dict, groups, names):
    dp, unit = d["value"].get("dp", 1), d["value"].get("unit", "")
    val = lambda r: num(r["v"], dp, unit)
    step = 38 if c.narrow else 23
    wide = [max(text_width(name, S, 500) + 13, *(text_width(val(g[k]), L, 600) for _, g in groups)) + 16 for k, (name, _) in enumerate(names)]
    right = c.w - sum(wide)  # the values: one column for each series, its mark beside its name
    e = right
    for (name, s), w in zip(names, wide):
        e += w
        c.marker(e - text_width(name, S, 500) - 9, 7, s, r=4)
        c.text(e, 10.5, name, "small", 500, anchor="end")
    if c.narrow:
        x0, x1 = 7, c.w - 7
        c.text(0, 10.5, d["n_label"], "small", color="muted")
    else:
        lx = max(text_width(g, L, 500) for g, _ in groups) + 20 + max([text_width(f'{g[0]["n"]:,}', L) for _, g in groups] + [text_width(d["n_label"], S)])
        x0, x1 = lx + 22, right - 14
        c.text(lx, 10.5, d["n_label"], "small", color="muted", anchor="end")
    top = 19
    mid = [top + i * step + (25 if c.narrow else step / 2) for i in range(len(groups))]
    bottom = top + len(groups) * step
    sc = Scale(d["x"], x0, x1)
    end = x_axis(c, d["x"], sc, top, bottom, strips=[(m - 8, m + 8) for m in mid] if c.narrow else None)
    for (g, rs), m in zip(groups, mid):
        base = m - 13 if c.narrow else m + 4
        w = c.text(0, base, g, weight=500)
        c.text(w + 8, base, f'{rs[0]["n"]:,}', "small", color="muted") if c.narrow else c.text(lx, base, f'{rs[0]["n"]:,}', color="muted", anchor="end")
        e = right
        for r, vx in zip(rs, wide):
            e += vx
            c.text(e, base, val(r), weight=600, anchor="end")
        at = [sc(sc.clip(r["v"])) for r in rs]
        for k, r in enumerate(rs):  # marks that would hide each other stand above each other: the place along the axis stays exact
            same = [q for q in range(len(rs)) if abs(at[q] - at[k]) < 9]
            c.tip = f'{g}, {r["label"]}: {val(r)}, n {r["n"]:,}'
            c.marker(at[k], m + (same.index(k) - (len(same) - 1) / 2) * 8.4, r.get("s", 1), r=3.7 if len(same) > 1 else 4.6)
            c.tip = ""
    c.h = end


# ---------------------------------------------------------------- matrix
SIGNS = ("quiet", "strong", "alert", "dead", "odd", "none")


def state_box(c: Canvas, x, y, w, style, h=None):
    """A state is a colour and a sign: nothing, bar, ring, cross, two dots. "none", a dash, is what cannot happen; a dotted
    outline is what nobody tested."""
    h = h or w
    if style == "none":
        c.line(x + w * .3, y + h / 2, x + w * .7, y + h / 2, "line2", 1)
        return
    if style == "untested":
        c.path(f"M{x + .5:.2f} {y + .5:.2f}h{w - 1:.2f}v{h - 1:.2f}h{1 - w:.2f}Z", stroke="line2", width=1, dash="1.6 1.6")
        return
    c.rect(x, y, w, h, style, rx=1.4)
    m, cx, cy = min(w, h), x + w / 2, y + h / 2
    if m < 5:
        return
    if style == "strong":
        c.line(cx - m * .26, cy, cx + m * .26, cy, "sign", max(1.2, m * .16))
    elif style == "alert":
        c.raw(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{m * .2:.2f}" {c.paint(fill="sign")}/>')
    elif style == "dead":
        q = m * .2
        c.path(f"M{cx - q:.2f} {cy - q:.2f}L{cx + q:.2f} {cy + q:.2f}M{cx + q:.2f} {cy - q:.2f}L{cx - q:.2f} {cy + q:.2f}",
               stroke="sign", width=max(1.1, m * .13))
    elif style == "odd":
        for k in (-1, 1):
            c.raw(f'<circle cx="{cx + k * m * .19:.2f}" cy="{cy:.2f}" r="{m * .1:.2f}" {c.paint(fill="sign")}/>')


def matrix(c: Canvas, d: dict):
    need(d["mode"] in ("value", "states"), "matrix mode is 'value' or 'states'")
    one = d["mode"] == "states" and len(d["squares"]) == 1
    (matrix_value if d["mode"] == "value" else matrix_tiles if one else matrix_states)(c, d)


def matrix_value(c: Canvas, d: dict):
    """Shade carries the size of a value; the printed value is the second channel. Few cases: no shade."""
    rows, cols, cells = d["rows"], d["cols"], d["cells"]
    dp, unit, top, few = d.get("dp", 1), d.get("unit", ""), d["scale"]["max"], d.get("few", 0)
    lw = max(text_width(r, L, 500) for r in rows) + 12
    if c.narrow:
        lw = min(lw, 104)
    gap, ch = 2, 34
    cw = (c.w - lw - gap * (len(cols) - 1)) / len(cols)
    flat = cw > 170  # room for value, interval and n on one line
    if flat:
        ch = 23
    y = 10
    for j, col in enumerate(cols):
        c.text(lw + j * (cw + gap) + 1, y, col, weight=600)
    y = 18
    for i, r in enumerate(rows):
        lab = wrap(r, lw - 6, L, 500)
        for k, s in enumerate(lab):
            c.text(0, y + ch / 2 + 4 + (k - (len(lab) - 1) / 2) * 12.5, s, weight=500)
        for j, col in enumerate(cols):
            e, x = cells[i][j], lw + j * (cw + gap)
            if e is None:
                c.rect(x, y, cw, ch, "none", rx=3, stroke="line")
                c.text(x + 8, y + ch / 2 + 4, "none stated", "small", color="muted")
                continue
            where = f"{r} / {col}"
            iv, n = interval_of(e, where), need_n(e, where)
            thin = n < few
            step = 0 if thin else min(5, int(6 * min(e["v"], top) / top + 1e-9))
            c.tip = f'{r}, {col}: {num(e["v"], dp, unit)} {f"({span(*iv, dp, unit)})" if iv else ""}, n {n:,}'.replace(" ,", ",")
            if thin:
                c.rect(x + .5, y + .5, cw - 1, ch - 1, "surface", rx=3, stroke="line2")
                ink, sub = "muted", "muted"
            else:
                c.rect(x, y, cw, ch, f"q{step}", rx=3)
                ink = sub = f"q{step}t"
            c.tip = ""
            base = y + (15.5 if flat else 14.5)
            c.text(x + (6 if c.narrow else 8), base, num(e["v"], dp, unit), weight=400 if thin else 600, color=ink)
            inset = 6 if c.narrow else 8
            c.text(x + cw - inset, base, f"{n:,}" if c.narrow else f"n {n:,}", "small", color=sub, anchor="end")
            if iv:
                c.text(*((x + 50, base) if flat else (x + inset, y + 27.5)), span(*iv, dp, unit), "small", color=sub)
        y += ch + gap
    y += 10
    lx, ly = 0 if c.narrow else lw, y
    if c.narrow:
        lx += c.text(0, y + 9, "right: n claims", "small", color="muted") + 16
    if few:
        c.rect(lx + .5, ly + .5, 11, 9, "surface", rx=2, stroke="line2")
        lx += 16 + c.text(lx + 16, ly + 9, f"fewer than {few} claims: no shade", "small", color="muted")
    c.h = ly + 14


def track(c: Canvas, x, y, w, style):
    """The small form of the time line: up to the upright bar all is the same; then the work is over, or it goes on."""
    xw = x + w * .3
    c.line(x, y, xw, y, "ink", 2.2)
    if style == "alert":
        c.line(xw, y, x + w - 7, y, "alert", 3.2)
        c.path(f"M{x + w - 8:.1f} {y - 5.6:.1f}L{x + w:.1f} {y:.1f}L{x + w - 8:.1f} {y + 5.6:.1f}Z", fill="alert")
    c.rect(xw - 1.6, y - 9, 3.6, 18, "ink", rx=.8)


def matrix_tiles(c: Canvas, d: dict):
    """One thing happened in each cell, so the cell says it: a sign, the words, and the count behind them. No legend is needed.
    With "track" the sign is a time line: the work ends at the bar, or an arrow carries it on. In a narrow figure the name of a
    row stands over its tiles, in a wide one beside them."""
    states, cols, small = d["states"], d["cols"], c.narrow
    for s in states.values():
        need(s["style"] in SIGNS, f"unknown state style {s['style']!r}")
    need(not d.get("track") or {s["style"] for s in states.values()} <= {"quiet", "alert"}, "a track knows two states, 'quiet' (it ended) and 'alert' (it went on)")
    big, gap, pad = (L, 7, 9) if small else (N, 10, 14)
    noun = f' {d["n_label"]}' if d.get("n_label") else ""
    lw = 0 if small else 250
    tw = (c.w - lw - gap * (len(cols) - 1)) / len(cols)
    say = max(text_width(s["label"], big, 600) for s in states.values())
    sign = min(tw - 2 * pad - 9 - say, 120) if d.get("track") else 13
    need(sign >= (34 if d.get("track") else 13), "the words of a state are too long for its tile")
    at = lambda j: lw + j * (tw + gap)
    keep = lambda t: re.sub(r" (?=v\d)|(?<=\d) (?=[a-z])", "\u2007", t)  # "Python v2" and "9 set-ups" stay on one line
    lines = lambda t, w, px, k=400: [q.replace("\u2007", " ") for q in wrap_kept(keep(t), w, px, k)]
    names = [wrap(x, tw, big, 600) for x in cols]
    deep = max(map(len, names))
    for j, col in enumerate(names):
        for q, s in enumerate(col):
            c.text(at(j), 11 + (deep - len(col) + q) * 14.5, s, big, 600)
    y = 11 + (deep - 1) * 14.5 + 10
    for i, g in enumerate(d["groups"]):
        for k, r in enumerate(g["rows"]):
            need(len(r["cells"]) == len(cols), f"{r['label']}: one entry per column is needed")
            head = g["name"] if k == 0 else ""
            th = 36 + 14.5 * (max(len(e["strip"][0]) if e else 1 for e in r["cells"]) - 1) + (0 if small else 8)
            if small:
                y += (11 if i else 3) if k == 0 else 8
                w = c.text(0, y + 8, head, big, 600) + 8 if head else 0
                rest = lines(r["label"], c.w - w, S)
                if len(rest) > 1 and head:  # it does not fit beside the name: under it
                    w, y, rest = 0, y + 14, lines(r["label"], c.w, S)
                for q, s in enumerate(rest):
                    c.text(w, y + 8 + 13 * q, s, "small", color="muted")
                y += 13 * len(rest) + 2
            else:
                y += 7 if i and k == 0 else 0
                lab = lines(r["label"], lw - 14, S)
                t = y + (th - 15 * bool(head) - 13 * len(lab)) / 2 + 10.5
                if head:
                    c.text(0, t, head, big, 600)
                    t += 15.5
                for q, s in enumerate(lab):
                    c.text(0, t + 13 * q, s, "small", color="muted")
            for j, col in enumerate(cols):
                e, x = r["cells"][j], at(j)
                if e is None:
                    c.rect(x + .5, y + .5, tw - 1, th - 1, "none", rx=4, stroke="line")
                    continue
                n, seg = need_n(e, f"{r['label']} / {col}"), e["strip"][0]
                need(abs(sum(sh for _, sh in seg) - 1) < 1e-6, f"{r['label']} / {col}: shares do not add up to one")
                bad = any(states[s]["style"] == "alert" for s, _ in seg)
                c.tip = f"{g['name']}. {r['label']}. {col}: " + ", ".join(f"{states[s]['label']} {round(sh * n):,} of {n:,}{noun}" for s, sh in seg)
                c.rect(x, y, tw, th, "after" if bad else "wash", rx=4)
                c.tip = ""
                t = y + th / 2 - 7.25 * len(seg) + 4
                for q, (s, sh) in enumerate(seg):
                    if d.get("track"):
                        track(c, x + pad, y + th / 2 + (q - (len(seg) - 1) / 2) * 20, sign, states[s]["style"])
                    else:
                        state_box(c, x + pad, t - 9.5 + 14.5 * q, 11.5, states[s]["style"])
                    c.text(x + pad + sign + 9, t + 14.5 * q, states[s]["label"], big, 600)
                each = " and ".join(f"{round(sh * n):,}" for _, sh in seg)
                c.text(x + pad + sign + 9, t + 14.5 * len(seg) - .5, (f"{each} of {n:,}" if len(seg) > 1 else f"{n:,}") + noun, "small", color="body")
            y += th + (0 if small else 6)
    c.h = y + 2 - (0 if small else 5)


def wrap_kept(t, w, px, k):
    """Like wrap, but a figure space does not end a word."""
    out, cur = [], ""
    for q in t.split(" "):
        s = f"{cur} {q}" if cur else q
        if cur and text_width(s.replace("\u2007", " "), px, k) > w:
            out, cur = [*out, cur], q
        else:
            cur = s
    return [*out, cur]


def matrix_states(c: Canvas, d: dict):
    """A strip of small squares per cell, one square per question; a square splits when units differ. Each question stands over
    its square. A cell that is null was not tested, one that is "impossible" cannot be; "n_label" says what the numbers count."""
    states, cols, k = d["states"], d["cols"], len(d["squares"])
    for s in states.values():
        need(s["style"] in SIGNS, f"unknown state style {s['style']!r}")
    need(len({s["style"] for s in states.values()}) == len(states), "two states share one sign")
    lw = min(max(text_width(r["label"], L) for g in d["groups"] for r in g["rows"]) + 12, 128 if c.narrow else 250)
    every = [e for g in d["groups"] for r in g["rows"] for e in r["cells"]]
    # the key says what a colour and a sign mean; what a square is about stands over the squares themselves
    never = next((k for k, s in states.items() if s["style"] == "none"), None)
    need("impossible" not in every or never, "a cell that is not possible needs a state with the style 'none', whose words say why")
    seen = {s for e in every if isinstance(e, dict) for seg in e["strip"] for s, _ in seg} | ({never} if "impossible" in every else set())
    key = [(s["label"], s["style"]) for k, s in states.items() if k in seen]
    if None in every:
        need(never is None or d.get("untested", "not tested") != states[never]["label"], "'not tested' and 'not possible' need two names")
        key.append((d.get("untested", "not tested"), "untested"))
    xk, y = 0, 1
    for t, style in key:
        w = text_width(t, S) + 18
        if xk + w > c.w:
            xk, y = 0, y + 17
        state_box(c, xk, y, 11, style)
        c.text(xk + 16, y + 9, t, "small", color="body")
        xk += w + 14
    if d.get("frame"):
        y += 17
        c.rect(.8, y - .2, 22, 12, "none", rx=2.5, stroke="ink", width=1.5)
        for q, s in enumerate(wrap(d["frame"], c.w - 30, S)):
            c.text(29, y + 9 + q * 13, s, "small", color="body")
            yy = y + q * 13
        y = yy
    y += 36
    count = d.get("n_label", "")
    nw = max(text_width(count, S), *(text_width(f'{e["n"]:,}', S) for e in every if isinstance(e, dict)))
    # as many columns beside each other as leave a square room for its upright name; the others follow below
    between = 18
    least, small = 13 * k + between + nw, 80 if c.narrow else min(lw, 170)
    per = next((q for q in range(len(cols), 1, -1) if c.w + between - q * least >= small), 1)
    per = -(-len(cols) // -(-len(cols) // per))  # rows of about the same length
    lw = min(lw, c.w + between - per * least)
    asks = [t[:1].upper() + t[1:] for t in d["squares"]]
    room = lambda width: (width - lw + between) / per - between - nw
    level = lambda width: max(text_width(v, S) for t in asks for v in t.split()) + 9 <= room(width) / k and all(len(wrap(t, room(width) / k - 9, S)) < 3 for t in asks)

    def block(groups, part, start, ox, width, y):
        flat = level(width)  # the words over the squares lie flat where there is room, and stand upright where there is none
        slot = min(room(width) / k - 6, 84) if flat else min(room(width) / k, 15)
        sq = min(slot - 1.3, 12)
        last = max(slot * k + 7 + nw, min(max(text_width(t, L, 600) for t in part) + 3, (width - lw) / per))
        cw = (width - lw - last) / (per - 1) if per > 1 else width - lw  # the last column ends with the figure
        said = [wrap(t, slot - 9, S) for t in asks] if flat else [[t] for t in asks]
        tall = 13 * max(map(len, said)) if flat else max(text_width(t, S) for t in asks) + 4
        names = [wrap(col, cw - 8, L, 600) for col in part]
        deep = max(map(len, names))
        for j, col in enumerate(names):
            x = ox + lw + j * cw + 2
            for q, s in enumerate(col):
                c.text(x, y + (deep - len(col) + q) * 14, s, "label", 600)
            foot = y + (deep - 1) * 14 + 8 + tall
            for i, t in enumerate(said):
                if flat:
                    for q, s in enumerate(t):
                        c.text(x + i * slot, foot - 13 * (len(t) - 1 - q), s, "small", color="body")
                else:
                    c.text_up(x + i * slot + sq / 2 + 3.6, foot, t[0], "small", color="body")
            c.text(x + slot * k + 5 + nw, foot, count, "small", color="muted", anchor="end")
        y += (deep - 1) * 14 + 8 + tall + 3
        for g in groups:
            y += 15
            w = c.text(ox, y, g["name"], "small", 600, "muted")
            c.line(ox + max(lw, w + 8), y - 3.5, ox + width, y - 3.5, "line")
            y += 6
            for r in g["rows"]:
                need(len(r["cells"]) == len(cols), f"{r['label']}: one entry per column is needed")
                lab = wrap(r["label"], lw - 6, L)
                rh = max(sq + 5.6, 12.5 * len(lab) + 4)
                for q, s in enumerate(lab):
                    c.text(ox, y + rh / 2 + 4 + (q - (len(lab) - 1) / 2) * 12.5, s, color="body")
                for j, _col in enumerate(part):
                    e, x = r["cells"][start + j], ox + lw + j * cw + 2
                    yy = y + (rh - sq) / 2
                    if e in (None, "impossible"):
                        for q in range(k):
                            state_box(c, x + q * slot, yy, sq, "none" if e else "untested")
                        continue
                    need_n(e, f"{r['label']} / {_col}")
                    c.tip = f"{r['label']}, {_col}, {e['n']:,} {count or 'n'}: " + "; ".join(
                        f"{name}: " + ", ".join(f"{states[s]['label']} {sh:.0%}" if len(p) > 1 else states[s]["label"] for s, sh in p)
                        for name, p in zip(d["squares"], e["strip"]))
                    for q, seg in enumerate(e["strip"]):
                        need(abs(sum(sh for _, sh in seg) - 1) < 1e-6, f"{r['label']} / {_col}: shares do not add up to one")
                        yq = yy
                        for s, sh in seg:
                            state_box(c, x + q * slot, yq, sq, states[s]["style"], sq * sh)
                            yq += sq * sh
                    c.text(x + slot * k + 5 + nw, y + rh / 2 + 3.6, f"{e['n']:,}", "small", color="muted", anchor="end")
                    if e.get("frame"):
                        c.rect(x - 2.4, yy - 2.4, slot * k + 3.4, sq + 4.8, "none", rx=2.6, stroke="ink", width=1.5)
                    if c.mode == "web":
                        c.raw(f'<rect x="{x:.2f}" y="{yy:.2f}" width="{slot * k:.2f}" height="{sq:.2f}" fill="transparent"{c._tip()}/>')
                    c.tip = ""
                y += rh
            y += 3
        return y

    half = (c.w - 34) / 2
    if not c.narrow and not level(c.w) and len(d["groups"]) == 2 and room(half) >= 10.5 * k:  # short strips: the two groups stand side by side
        c.h = max(block([g], cols, 0, i * (half + 34), half, y) for i, g in enumerate(d["groups"])) + 2
        return
    for start in range(0, len(cols), per):
        y = block(d["groups"], cols[start:start + per], start, 0, c.w, y) + 30
    c.h = y - 28


# ---------------------------------------------------------------- survival curves
def survival(c: Canvas, d: dict):
    """Step curves with interval bands, named at their ends, over a table of how many are still followed."""
    X, Y, series = d["x"], d["y"], d["series"]
    left = max(text_width(s["name"], S, 500) + text_width(f'{s["at_risk"][0]:,}', S) / 2 for s in series) + 8
    share = lambda s: f'{num(100 * s["steps"][-1][1])}%'
    says = d.get("end_says")  # "{} of the job": what the share at the end of a line is a share of; it then stands under the name
    end = lambda s: says.format(share(s))
    right = max(max(text_width(s["name"], L, 500), text_width(end(s), S)) if says else text_width(f'{s["name"]} {share(s)}', L, 600) for s in series) + 18
    ph = 172 if c.narrow else 220
    top, over = 18, c.w - left - right < 150  # names at the ends would leave no room for the curves: they stand over the plot
    if over:
        x, y = 0, 9
        for s in series:
            w = 25 + text_width(s["name"], L, 500) + 6 + text_width(share(s), L, 600)
            if x and x + w > c.w:
                x, y = 0, y + 17
            c.line(x, y - 4, x + 19, y - 4, f's{s["s"]}', 2.2, T.DASH[s["s"]])
            c.text(x + 25, y, s["name"], weight=500)
            c.text(x + w, y, share(s), weight=600, anchor="end")
            x += w + 16
        right = max(text_width(f'{s["events"]:,} of {s["n"]:,}', S) for s in series) + 26
        top = y + 32
    sx, sy = Scale(X, left, c.w - right), Scale(Y, top + ph, top)
    c.text(0, top - 9, Y["label"], "small", color="muted")
    for t in Y["ticks"]:
        c.line(left, sy(t), c.w - right, sy(t), "line")
        c.text(left - 7, sy(t) + 3.6, tick_text(Y, t), "small", color="muted", anchor="end")
    if Y["min"] > 0:  # a cut axis is drawn as cut
        yb = sy(Y["min"])
        c.path(f"M{left - 4:.1f} {yb - 6:.1f}l8 -4M{left - 4:.1f} {yb - 10:.1f}l8 -4", stroke="muted", width=1.2)
    for s in series:
        need(all(len(p) == 4 for p in s["steps"]), f'{s["name"]}: each step is [time, share, low, high]')
        pts = [(sx(sx.clip(p[0])), *(sy(max(100 * v, Y["min"])) for v in p[1:])) for p in s["steps"]]
        up = lo = ""
        for i, (x, _v, l, h) in enumerate(pts):
            nx = pts[i + 1][0] if i + 1 < len(pts) else x
            up += f"{'M' if i == 0 else 'V'}{x if i == 0 else ''}{' ' if i == 0 else ''}{h:.1f}H{nx:.1f}"
        for i in range(len(pts) - 1, -1, -1):
            x, _v, l, _h = pts[i]
            nx = pts[i + 1][0] if i + 1 < len(pts) else x
            lo += f"L{nx:.1f} {l:.1f}H{x:.1f}"
        c.path(up + lo + "Z", fill=f's{s["s"]}', opacity=.13)
    ends = []
    for s in series:
        need_n(s, s["name"])
        pts = [(sx(sx.clip(p[0])), sy(100 * p[1])) for p in s["steps"]]
        dd = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}" + "".join(f"H{x:.1f}V{y:.1f}" for x, y in pts[1:])
        c.path(dd, stroke=f's{s["s"]}', width=2.2, dash=T.DASH[s["s"]])
        ends.append(pts[-1])
    ly = spread([y for _, y in ends], 29 if says else 15, top + 5, top + ph - (18 if says else 4))
    for s, (x, y), t in zip(series, ends, ly) if not over else ():
        xl = c.w - right + 14
        c.line(x + 1, y, xl - 4, t, f's{s["s"]}', 1)
        c.text(xl, t + 4, s["name"], weight=500)
        if says:
            c.text(xl, t + 17, end(s), "small", color="body")
        else:
            c.text(c.w, t + 4, share(s), weight=600, anchor="end")
    yb = top + ph
    c.line(left, yb, c.w - right, yb, "line2")
    for t in X["ticks"]:
        c.line(sx(t), yb, sx(t), yb + 4, "line2")
        c.text(sx(t), yb + 15, tick_text(X, t), "small", color="muted", anchor="middle")
    if over:
        c.text(c.w - right, yb + 29, X["label"], "small", color="muted", anchor="end")
    xt = c.w - right + 14
    for q, s in enumerate(wrap(X["label"], right - 14, S)) if not over else ():
        c.text(xt, yb + 15 + 12 * q, s, "small", color="muted")
    y = yb + (49 if over else 34)
    c.text(0, y, d["risk_label"], "small", 600, "muted")
    c.text(c.w, y, d["event_label"], "small", 600, "muted", "end")
    for s in series:
        y += 15.5
        need(len(s["at_risk"]) == len(X["ticks"]), f'{s["name"]}: one count per tick is needed')
        c.text(0, y, s["name"], "small", 500)
        for t, n in zip(X["ticks"], s["at_risk"]):
            c.text(sx(t), y, f"{n:,}", "small", color="body", anchor="middle")
        c.text(c.w, y, f'{s["events"]:,} of {s["n"]:,}', "small", color="body", anchor="end")
    c.h = y + 5


# ---------------------------------------------------------------- quarterly trend
def trend(c: Canvas, d: dict):
    """One point per period with its interval; k of n under every point; an unfinished period is hollow."""
    Y, per, panels = d["y"], d["periods"], d["panels"]
    left, gap = 40, 26
    side = not c.narrow and len(panels) > 1
    pw = (c.w - left - 8 - gap * (len(panels) - 1)) / len(panels) if side else c.w - left - 8
    ph, y = 138 if c.narrow else 170, 0
    for i, p in enumerate(panels):
        x0 = left + i * (pw + gap) if side else left
        top = (18 if len(panels) > 1 else 0) + 18 + (0 if side else y)
        if len(panels) > 1:
            c.text(x0, top - 24, p["name"], weight=600)
        if i == 0 or not side:
            c.text(0 if len(panels) == 1 else x0, top - 9, Y["label"], "small", color="muted")
        sy = Scale(Y, top + ph, top)
        for t in Y["ticks"]:
            c.line(x0, sy(t), x0 + pw, sy(t), "line")
            if i == 0 or not side:
                c.text(left - 8, sy(t) + 3.6, tick_text(Y, t), "small", color="muted", anchor="end")
        s, step = p.get("s", 1), pw / len(per)
        pts = {q["x"]: q for q in p["points"]}
        xs = {q["id"]: x0 + step * (k + .5) for k, q in enumerate(per)}
        run = [(xs[q["id"]], sy(pts[q["id"]]["v"])) for q in per if q["id"] in pts]
        c.path("M" + "L".join(f"{a:.1f} {b:.1f}" for a, b in run), stroke=f"s{s}", width=1.4, dash=T.DASH[s])
        yb = top + ph
        c.line(x0, yb, x0 + pw, yb, "line2")
        for k, q in enumerate(per):
            x = xs[q["id"]]
            for z, t in enumerate(q["label"]):
                c.text(x, yb + 15 + 12.5 * z, t, "small", color="muted" if z else "body", anchor="middle")
            e = pts.get(q["id"])
            if not e:
                continue
            lo, hi = interval_of(e, f'{p["name"]} {q["id"]}')
            n = need_n(e, f'{p["name"]} {q["id"]}')
            c.tip = f'{" ".join(q["label"])}: {num(e["v"], 0, "%")} ({span(lo, hi, 0, "%")}), {e["k"]:,} of {n:,}'
            c.line(x, sy(lo), x, sy(hi), f"s{s}", 2, cap="round")
            c.marker(x, sy(e["v"]), s, hollow=bool(q.get("partial")))
            c.tip = ""
            rows = [f'{e["k"]:,} of {n:,}'] if step > 62 else [f'{e["k"]:,} of', f"{n:,}"]
            for z, t in enumerate(rows):
                c.text(x, yb + 47 + 12.5 * z, t, "small", color="body", anchor="middle")
            if e.get("label"):
                first = q is per[0]  # outside the line: left of the first point, right of any other
                c.text(x - 8 if first else x + 8, sy(e["v"]) + 4, num(e["v"], 0, "%"), weight=600, anchor="end" if first else "start", halo=True)
        below = yb + 47 + (0 if step > 62 else 12.5) + 5
        y = below + 22
    c.h = below


# ---------------------------------------------------------------- frontier
def frontier(c: Canvas, d: dict):
    """What a policy costs against what it misses. Down and left is better; the line joins the best trades."""
    X, Y, panels = d["x"], d["y"], d["panels"]
    left, gap = 38, 50
    side = not c.narrow and len(panels) > 1
    pw = (c.w - left - 10 - gap * (len(panels) - 1)) / len(panels) if side else c.w - left - 10
    ph, y0 = 176 if c.narrow else 172, 0
    for i, p in enumerate(panels):
        need(isinstance(p.get("n_text"), str) and any(ch.isdigit() for ch in p["n_text"]), f'{p["name"]}: the panel does not state its n')
        x0 = left + i * (pw + gap) if side else left
        top = y0 + 44
        c.text(x0, y0 + 9, p["name"], weight=600)
        c.text(x0 + text_width(p["name"], L, 600) + 8, y0 + 9, p["n_text"], "small", color="muted")
        c.text(x0 if side else 0, y0 + 31, Y["label"], "small", color="muted")
        sx, sy = Scale(X, x0 + 6, x0 + pw - 1), Scale(Y, top + ph, top)
        for t in Y["ticks"]:
            c.line(x0, sy(t), x0 + pw, sy(t), "line")
            c.text(x0 - 7, sy(t) + 3.6, tick_text(Y, t), "small", color="muted", anchor="end")
        c.line(x0, top + ph, x0 + pw, top + ph, "line2")
        for t in X["ticks"]:
            s = tick_text(X, t)
            c.text(sx(t), top + ph + 15, s, "small", color="muted", anchor="middle")
        c.text(x0, top + ph + 30, X["label"], "small", color="muted")
        pts = p["points"]
        best = [a for a in pts if not any((b["x"] <= a["x"] and b["v"] <= a["v"]) and (b["x"], b["v"]) != (a["x"], a["v"]) for b in pts)]
        best.sort(key=lambda a: a["x"])
        dd = f'M{sx(best[0]["x"]):.1f} {sy(best[0]["v"]):.1f}' + "".join(
            f'H{sx(b["x"]):.1f}V{sy(b["v"]):.1f}' for b in best[1:])
        c.path(dd, stroke="line2", width=1.4)
        boxes = []
        for e in pts:
            iv = interval_of(e, f'{p["name"]} / {e["label"]}')
            X0, Y0 = sx(e["x"]), sy(e["v"])
            boxes.append((X0 - 7, Y0 - 7, X0 + 7, Y0 + 7))
            if iv:
                boxes.append((X0 - 2.5, sy(iv[1]), X0 + 2.5, sy(iv[0])))
                c.line(X0, sy(iv[0]), X0, sy(iv[1]), f's{e.get("s", 1)}', 2, cap="round")
        for e in pts:
            on = e in best
            c.tip = f'{e["label"]}: {num(e["x"], 0)} checks per 100 uses, misses {num(e["v"], 0, "%")}' + (
                f' ({span(e["lo"], e["hi"], 0, "%")})' if e.get("lo") is not None else "")
            c.marker(sx(e["x"]), sy(e["v"]), e.get("s", 1), hollow=not on)
            c.tip = ""
        named = []
        for e in sorted(pts, key=lambda q: -q["x"]):
            X0, Y0, w = sx(e["x"]), sy(e["v"]), text_width(e["label"], S, 500)
            near = [(X0 + 10, Y0 + 3.8), (X0 - 10 - w, Y0 + 3.8), (X0 + 8, Y0 - 11), (X0 + 8, Y0 + 17), (X0 - w - 8, Y0 - 11),
                    (X0 - w - 8, Y0 + 17)]
            far = [(min(max(X0 + dx, x0 + 4), x0 + pw + 2 - w), Y0 - up) for up in range(20, 130, 8) for dx in (6, -w / 2, -w - 6)]
            spots = near + far
            for (tx, ty) in spots:
                b = (tx - 1, ty - 9, tx + w + 1, ty + 3)
                if b[0] < x0 + 2 or b[2] > x0 + pw + 3 or b[1] < top - 8 or b[3] > top + ph - 1:
                    continue
                lead = (min(X0, tx + w - 4) - 1, ty, X0 + 1, Y0 - 8) if (tx, ty) in far else None
                if not any(hit(b, o) for o in boxes) and not (lead and any(hit(lead, o) for o in named)):
                    break
            else:
                raise FigureError(f'{p["name"]}: no free place for the label {e["label"]!r}')
            boxes.append(b)
            named.append(b)
            if (tx, ty) in far:  # too far to be read as its own: a thin line says whose it is
                c.line(X0, Y0 - 7, min(max(X0, tx + 4), tx + w - 4), ty + 4, "line2", 1)
            c.text(tx, ty, e["label"], "small", 500, halo=True)
        if not side:
            y0 = top + ph + 58
    c.h = top + ph + 35


# ---------------------------------------------------------------- flow
def flow(c: Canvas, d: dict):
    """From what was looked at to what was counted. The sums are checked: nothing may vanish between boxes."""
    steps, split = d["steps"], d["split"]
    for a, b in zip(steps, steps[1:]):
        if a["unit"] == b["unit"]:
            gone = sum(o["n"] for o in a.get("out", []))
            need(a["n"] - gone == b["n"], f'"{a["label"]}" {a["n"]:,} minus {gone:,} left out is not {b["n"]:,}')
    need(sum(s["n"] for s in split["parts"]) == steps[-1]["n"], f'the parts of "{split["label"]}" do not add up to {steps[-1]["n"]:,}')
    total = steps[-1]["n"]

    def arrow(x1, y1, x2, y2):
        c.line(x1, y1, x2, y2, "line2", 1.3)
        if x1 == x2:
            c.path(f"M{x2 - 3.5:.1f} {y2 - 4.5:.1f}L{x2:.1f} {y2:.1f}L{x2 + 3.5:.1f} {y2 - 4.5:.1f}", stroke="line2", width=1.3)
        else:
            c.path(f"M{x2 - 4.5:.1f} {y2 - 3.5:.1f}L{x2:.1f} {y2:.1f}L{x2 - 4.5:.1f} {y2 + 3.5:.1f}", stroke="line2", width=1.3)

    def box(x, y, w, h, s):
        c.rect(x + .6, y + .6, w - 1.2, h - 1.2, "surface", rx=5, stroke="line2", width=1.2)
        c.text(x + 10, y + 18, f'{s["n"]:,}', weight=600)
        for q, t in enumerate(wrap(s["label"], w - 18, S)):
            c.text(x + 10, y + 32 + q * 13, t, "small", color="body")

    def parts(x, y, w):
        c.text(x, y + 9, split["label"], "small", 600, "muted")
        y += 17
        lw = max(text_width(p["label"], L, 500) for p in split["parts"]) + 10
        nw = max(text_width(f'{p["n"]:,}', L) for p in split["parts"]) + 8
        sw = text_width("00.0%", L) + 6
        bw = w - lw - nw - sw
        big = max(p["n"] for p in split["parts"])
        for p in split["parts"]:
            c.text(x, y + 11, p["label"], weight=500 if p.get("s") else 400)
            c.text(x + lw + nw - 8, y + 11, f'{p["n"]:,}', weight=600, anchor="end")
            c.text(x + lw + nw + sw - 6, y + 11, num(100 * p["n"] / total, 1, "%"), color="muted", anchor="end")
            c.rect(x + lw + nw + sw, y + 2.5, max(1.5, bw * p["n"] / big), 9, f's{p["s"]}' if p.get("s") else "line2", rx=1.5)
            y += 19
        return y

    if c.narrow:
        bw, x, y = 176, 0, 0
        for i, s in enumerate(steps):
            h = 26 + 13 * len(wrap(s["label"], bw - 18, S))
            box(x, y, bw, h, s)
            outs = s.get("out", [])
            lines = []
            for o in outs:
                t = wrap(o["label"], c.w - 58 - 6 - text_width(f'{o["n"]:,}', L, 600), S)
                lines.append((o, t))
            need_h = sum(13 * len(t) + 3 for _, t in lines)
            drop = max(18, need_h + 12 - 6) if outs else 18
            if outs:
                ym = y + h
                yy = ym + (drop - need_h) / 2 + 9.5
                arrow(x + 24, ym, x + 24, ym + drop)
                c.line(x + 24, ym + drop / 2, x + 24 + 26, ym + drop / 2, "line2", 1.3)
                c.path(f"M{x + 46:.1f} {ym + drop / 2 - 3.5:.1f}l4.5 3.5l-4.5 3.5", stroke="line2", width=1.3)
                for o, t in lines:
                    w = c.text(x + 58, yy, f'{o["n"]:,}', "small", 600, "muted")
                    for q, u in enumerate(t):
                        c.text(x + 58 + w + 5, yy + 13 * q, u, "small", color="muted")
                    yy += 13 * len(t) + 3
            else:
                arrow(x + 24, y + h, x + 24, y + h + drop)
            y += h + drop
        c.h = parts(0, y + 4, c.w) + 1
        return
    n = len(steps)
    gap = 26
    pw = 268
    bw = (c.w - pw - gap * n) / n
    h = 26 + 13 * max(len(wrap(s["label"], bw - 18, S)) for s in steps)
    deep = 0
    for i, s in enumerate(steps):
        x = i * (bw + gap)
        box(x, 0, bw, h, s)
        arrow(x + bw, h / 2, x + bw + gap - 3, h / 2)
        outs = s.get("out", [])
        if outs:
            xm = x + bw / 2
            y = h + 20
            arrow(xm, h, xm, y - 2)
            y += 11
            for o in outs:
                t = wrap(o["label"], bw + gap - 14 - text_width(f'{o["n"]:,}', S, 600), S)
                w = c.text(x + 6, y, f'{o["n"]:,}', "small", 600, "muted")
                for q, u in enumerate(t):
                    c.text(x + 6 + w + 5, y + 13 * q, u, "small", color="muted")
                y += 13 * len(t) + 4
            deep = max(deep, y - 6)
    e = parts(n * (bw + gap) + 4, 0, pw - 4)
    c.h = max(h, deep, e) + 2


# ---------------------------------------------------------------- one result under many choices
def choices(c: Canvas, d: dict):
    """The same result under every defensible choice, in groups that say what was chosen. The band is the main interval. A result whose
    interval includes the line, or lies beyond it, is another answer: it is hollow and orange, for it is the one that weakens the result."""
    panels, rows = d["panels"], d["rows"]
    rows = [r | {"label": r["show"]} if r.get("show") else r for r in rows]  # under the head of its group a row may have a shorter name
    data = [r for r in rows if "group" not in r]
    need(sum(1 for r in data if r.get("main")) == 1, "exactly one row is the main analysis")
    main = next(r for r in data if r.get("main"))
    dp, unit = d["value"].get("dp", 1), d["value"].get("unit", "")
    side = lambda e, ref: 1 if e["lo"] > ref else -1 if e["hi"] < ref else 0
    other = lambda r, j: side(r["est"][j], panels[j]["x"]["ref"]["v"]) != side(main["est"][j], panels[j]["x"]["ref"]["v"])
    k = len(panels)
    tight = len(data) > 24
    if c.narrow:
        lw, gap, rh = 0, 22, 36
    else:
        lw = max(text_width(r["label"], L, 600 if r.get("main") else 400) for r in data) + 16
        lw += max(max(text_width(f'{r["n"]:,}', S) for r in data), text_width(d["n_label"], S) - 30) + 14
        gap, rh = 26, 15 if tight else 18.5
    vw = 0 if c.narrow else 34
    pw = (c.w - lw - gap * (k - 1)) / k
    # the key: what the band, the hollow mark and an empty place say
    x, y = 0, 0
    for sign, says in (("band", "interval of the main analysis"), ("open", "interval includes the dashed line or lies beyond it"),
                       *([("none", "nothing drawn: not computed")] if any(e is None for r in data for e in r["est"]) else [])):
        w = text_width(says, S) + (0 if sign == "none" else 31)
        if x and x + w > c.w:
            x, y = 0, y + 16
        if sign == "band":
            c.rect(x, y + .5, 24, 11, "q1")
        if sign == "open":
            c.line(x, y + 6, x + 24, y + 6, "s2", 2.2, cap="round")
            c.marker(x + 12, y + 6, 2, r=4.6, hollow=True)
        c.text(x + (0 if sign == "none" else 31), y + 9.6, says, "small", color="body")
        x += w + 20
    y0 = y + 27
    head = y0 + 30
    y = head
    ys = {}
    for i, r in enumerate(rows):
        if "group" in r:
            y += 19 if c.narrow else 14
            ys[i] = y
            y += 2 if c.narrow else 3.5
            continue
        need_n(r, r["label"])
        ys[i] = y
        y += rh + (6 if r.get("main") else 0)
    bottom = y + 1
    c.text(lw - 14, y0 + 24, d["n_label"], "small", color="muted", anchor="end") if not c.narrow else None
    spots = [(i, r, ys[i]) for i, r in enumerate(rows) if "group" not in r]
    end = 0
    for j, p in enumerate(panels):
        x0 = lw + j * (pw + gap) + 4
        sc = Scale(p["x"], x0, x0 + pw - 8 - vw)
        c.text(x0 - 4, y0 + 9, p["name"], weight=600)
        m = main["est"][j]
        strips = [(yy + 17, yy + 33) for _, _, yy in spots] if c.narrow else [(head - 2, bottom)]
        for a, b in strips:
            c.rect(sc(sc.clip(m["lo"])), a, sc(sc.clip(m["hi"])) - sc(sc.clip(m["lo"])), b - a, "q1")
        end = x_axis(c, p["x"], sc, head - 2, bottom, strips=strips)
        ref = p["x"]["ref"]
        for a, b in strips:
            c.line(sc(ref["v"]), a, sc(ref["v"]), b, "muted", 1.4 if c.narrow else 1.2, "3.4 2.6" if c.narrow else "5 3.5")
        t = ref["label"]
        w = text_width(t, S)
        c.text(min(max(sc(ref["v"]) - w / 2, x0 - 4), c.w - w), y0 + 24, t, "small", color="muted")
        for _, r, yy in spots:
            e = r["est"][j]
            if e is None:
                continue
            where = f'{r["label"]} / {p["name"]}'
            interval_of(e, where)
            my = yy + (25 if c.narrow else rh / 2)
            odd = other(r, j)
            s = 2 if odd else p.get("s", 1)
            c.tip = f'{r["label"]}: {num(e["v"], dp, unit)} ({span(e["lo"], e["hi"], dp, unit)})'
            if sc.lo <= e["v"] <= sc.hi:
                whisker(c, sc, my, e["lo"], e["hi"], s, 2.4 if r.get("main") or odd else 1.8)
                c.marker(sc(e["v"]), my, s, r=5.4 if r.get("main") else 4.6 if odd else 4, hollow=odd)
            else:  # far beyond the axis: an arrow with the numbers, and no mark at a place that it does not have
                low = e["v"] < sc.lo
                a, q = (sc.x0, 1) if low else (sc.x1, -1)
                c.line(a, my, a + q * 15, my, f"s{s}", 2, cap="round")
                c.path(f"M{a + q * 5:.2f} {my - 4.2:.2f}L{a:.2f} {my:.2f}L{a + q * 5:.2f} {my + 4.2:.2f}", stroke=f"s{s}", width=2)
                says = num(e["v"], dp, unit) if c.narrow else span(e["lo"], e["hi"], dp, unit)
                if not c.narrow and 21 + text_width(says, S, 500) > sc.x1 - sc.x0 + 4:
                    says = ""  # a small panel: the estimate stands in its column, the interval in the table of numbers
                c.text(a + q * 21, my + 3.8, says, "small", 500, anchor="start" if low else "end", halo=True)
            c.tip = ""
            if not c.narrow:
                c.text(x0 + pw - 6, my + 4, num(e["v"], dp, unit), weight=600 if r.get("main") or odd else 400, color="alert" if odd else "ink", anchor="end")
    for i, r in enumerate(rows):
        yy = ys[i]
        if "group" in r:
            c.text(0, yy, r["group"], "small", 600, "muted")
            continue
        weight = 600 if r.get("main") else 400
        if c.narrow:
            nt = f'n {r["n"]:,}'
            c.text(0, yy + 14, r["label"], weight=weight, color="ink" if r.get("main") else "body")
            c.text(c.w, yy + 14, nt, "small", color="muted", anchor="end")
        else:
            c.text(0, yy + rh / 2 + 4, r["label"], weight=weight, color="ink" if r.get("main") else "body")
            c.text(lw - 14, yy + rh / 2 + 4, f'{r["n"]:,}', "small", color="muted", anchor="end")
    c.h = end


PLAIN = {"forest": forest, "matrix": matrix, "survival": survival, "trend": trend, "frontier": frontier,
         "flow": flow, "choices": choices,
         "trade": trade.trade, "hundred": shares.hundred, "columns": shares.columns, "pairs": reads.pairs}
KINDS = PLAIN | signature.KINDS


def draw(kind: str, data: dict, width: float, mode: str) -> Canvas:
    c = Canvas(width, mode)
    KINDS[kind](c, data)
    return c
