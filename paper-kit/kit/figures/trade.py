"""What a rule costs against what it misses, one row for each rule: the price grows to the left of a spine, the miss to the right of it.
A rule whose bars are both longer than those of another one is beaten, and says by which."""
from __future__ import annotations

from . import theme as T
from .canvas import Canvas, text_width, wrap
from .parts import interval_of, need, num, span

L, S = T.SIZE["label"], T.SIZE["small"]


def beaten_by(e: dict, points: list[dict]):
    """The rule that costs no more and misses no more, and less in one of the two; of several the one with the fewest misses."""
    over = [b for b in points if b["x"] <= e["x"] and b["v"] <= e["v"] and (b["x"], b["v"]) != (e["x"], e["v"])]
    return min(over, key=lambda b: (b["v"], b["x"]), default=None)


def even(s: str, width: float) -> list[str]:
    """The fewest lines that fit, and those of about the same length."""
    lines = wrap(s, width, S, 500)
    while width > 20 and len(shorter := wrap(s, width - 2, S, 500)) == len(lines) and max(text_width(q, S, 500) for q in shorter) <= width:
        lines, width = shorter, width - 2
    return lines


def trade(c: Canvas, d: dict):
    X, Y, panels = d["x"], d["y"], d["panels"]
    dx, dy, unit = X.get("dp", 1), Y.get("dp", 0), Y.get("tick_unit", "")
    names = [e["label"] for e in panels[0]["points"]]
    for p in panels:
        need(isinstance(p.get("n_text"), str) and any(ch.isdigit() for ch in p["n_text"]), f'{p["name"]}: the panel does not state its n')
        need([e["label"] for e in p["points"]] == names, f'{p["name"]}: every panel has the same rules in the same order')
    lw = max(text_width(n, L, 600) for n in names) + (12 if c.narrow else 22)
    gap, side = 34, not c.narrow and len(panels) > 1
    bw = (c.w - lw - gap * (len(panels) - 1)) / len(panels) if side else c.w - lw
    nl = max(text_width(num(e["x"], dx), L, 600) for p in panels for e in p["points"]) + 7
    ci = lambda e: span(e["lo"], e["hi"], dy, unit) if e.get("lo") is not None else ""
    nr = max(max(text_width(num(e["v"], dy, unit), L, 600), text_width(ci(e), S)) for p in panels for e in p["points"]) + 7
    room = bw - nl - nr - 6
    wl, wr = room * .46, room * .54
    most = max(e["x"] for p in panels for e in p["points"])  # one scale for all panels, so that their bars may be compared
    hb, step, y0 = 12, 33, 0
    under = 14 if any(text_width(p["name"], L, 600) + 8 + text_width(p["n_text"], S) > bw + (0 if side else lw) for p in panels) else 0
    for i, p in enumerate(panels):
        x0 = lw + (i * (bw + gap) if side else 0)
        spine = x0 + nl + wl
        w = c.text(x0 if side else 0, y0 + 9, p["name"], weight=600)
        c.text((x0 if side else 0) + (0 if under else w + 8), y0 + 9 + under, p["n_text"], "small", color="muted")
        heads = [even(X["label"], nl + wl - 4), even(Y["label"], wr + nr - 4)]
        k = max(map(len, heads))
        for q, (words, at, anchor) in enumerate(zip(heads, (spine - 5, spine + 7), ("end", "start"))):
            for j, s in enumerate(words):
                c.text(at, y0 + under + 31 + 12.5 * (k - len(words) + j), s, "small", 500, "body", anchor)
        y = top = y0 + under + 31 + 12.5 * (k - 1) + 9
        c.line(spine, top, spine, top + step * len(names) + (13 if any(beaten_by(q["points"][r], q["points"]) for q in (panels if side else [p]) for r in range(len(names))) else 0), "line2", 1.2)
        for r, e in enumerate(p["points"]):
            iv = interval_of(e, f'{p["name"]} / {e["label"]}')
            by = beaten_by(e, p["points"])
            high = step + (13 if by or side and any(beaten_by(q["points"][r], q["points"]) for q in panels) else 0)
            c.line(0 if i == 0 or not side else x0, y, x0 + bw, y, "line")
            m = y + step / 2
            if i == 0 or not side:
                c.text(0, m + 4, e["label"], weight=600)
            c.tip = (f'{p["name"]}, {e["label"]}: {num(e["x"], dx)} {X["label"]}; {num(e["v"], dy, unit)} {Y["label"]}' + (f" ({ci(e)})" if ci(e) else "") + (f'; “{by["label"]}” beats it on both counts' if by else ""))
            a, b = wl * e["x"] / most, wr * e["v"] / Y["max"]
            for x, w, ink, pale in ((spine - 1 - a, a, "s1", "q0"), (spine + 1, b, "s2", "awash")):
                if w > .3 and by:
                    c.rect(x + .8, m - hb / 2 + .8, max(w - 1.6, .4), hb - 1.6, pale, rx=1, stroke=ink, width=1.6)
                elif w > .3:
                    c.rect(x, m - hb / 2, w, hb, ink, rx=1)
            if iv:
                lo, hi = (spine + 1 + wr * v / Y["max"] for v in iv)
                c.line(lo, m, hi, m, "ink", 1.3)
                for v in (lo, hi):
                    c.line(v, m - 3.2, v, m + 3.2, "ink", 1.3)
            c.tip = ""
            c.text(spine - 1 - a - 6, m + 4, num(e["x"], dx), weight=600, anchor="end")
            end = spine + 1 + max(b, wr * iv[1] / Y["max"] if iv else 0) + 6
            c.text(end, m + (-1.5 if iv else 4), num(e["v"], dy, unit), weight=600)
            if iv:
                c.text(end, m + 10.5, ci(e), "small", color="muted")
            if by:
                c.text(spine - 1 - wl, y + step + 7, f'beaten on both counts by “{by["label"]}”', "small", 500, "body", halo=True)
            y += high
        c.line(0 if i == 0 or not side else x0, y, x0 + bw, y, "line")
        c.h = max(c.h, y + 2)
        if not side:
            y0 = y + 26
