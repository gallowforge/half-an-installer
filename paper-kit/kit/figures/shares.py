"""Two figures of shares: what became of a hundred, by kind; and one share, period by period."""
from __future__ import annotations

from . import theme as T
from .canvas import Canvas, n2, text_width, wrap
from .parts import interval_of, need, need_n, num, span

L, S, N = T.SIZE["label"], T.SIZE["small"], T.SIZE["name"]
# A style is a fill, an outline and a sign. The signs carry the meaning without colour: a tick was put right, a half full square was
# wrong for a part of the time, a full one with a dot still is.
STYLES = {"calm": ("q2", None, ""), "open": ("none", "line2", ""), "mended": ("strong", None, "tick"), "late": ("awash", "alert", "half"), "alert": ("alert", None, "dot")}


def largest_remainder(v: list[float], total: int) -> list[int]:
    """Whole numbers that add up to the total: all are cut, and the largest remainders get what is missing."""
    out = [int(x + 1e-9) for x in v]
    need(0 <= total - sum(out) <= len(v), f"{v} cannot be written as {total} whole parts")
    for i in sorted(range(len(v)), key=lambda i: (out[i] - v[i], i))[:total - sum(out)]:
        out[i] += 1
    return out


def whole(shares: dict[str, float], keep: list[str]) -> dict[str, int]:
    """A hundred squares. The states in `keep` are first rounded as one, so that their sum is drawn as it was measured, and then
    shared out among themselves. Rounding each alone could draw three squares for a measured 2.2."""
    parts = [[k] for k in shares if k not in keep] + ([keep] if keep else [])
    out = {}
    for ks, n in zip(parts, largest_remainder([sum(shares[k] for k in ks) for ks in parts], 100)):
        out |= zip(ks, largest_remainder([shares[k] for k in ks], n))
    return {k: out[k] for k in shares}


def squares(c: Canvas, at: list[tuple[float, float]], w: float, style: str):
    """All squares of one state as one shape, so that a finger on any of them finds the words of the state."""
    fill, edge, sign = STYLES[style]
    t = (1.4 if fill != "none" else 1) if edge else 0
    q, r = w - t, min(1.5, w / 6)
    box = "".join(f"M{n2(x + t / 2 + r)} {n2(y + t / 2)}h{n2(q - 2 * r)}q{n2(r)} 0 {n2(r)} {n2(r)}v{n2(q - 2 * r)}q0 {n2(r)} {n2(-r)} {n2(r)}h{n2(2 * r - q)}"
                  f"q{n2(-r)} 0 {n2(-r)} {n2(-r)}v{n2(2 * r - q)}q0 {n2(-r)} {n2(r)} {n2(-r)}Z" for x, y in at)
    hold = ' pointer-events="all"' if c._tip() else ""
    c.raw(f'<path d="{box}"{hold} {f"stroke-width=\"{n2(t)}\" " if edge else ""}{c.paint(fill=fill, stroke=edge)}{c._tip()}/>')
    ink = "sign" if not edge else edge
    if sign == "half":  # the corner below the diagonal is full: another shape in grey print too, not only another shade
        d = "".join(f"M{n2(x + t / 2)} {n2(y + t / 2 + r)}V{n2(y + t / 2 + q - r)}q0 {n2(r)} {n2(r)} {n2(r)}H{n2(x + t / 2 + q - r)}Z" for x, y in at)
        c.raw(f'<path d="{d}" pointer-events="none" {c.paint(fill=ink)}/>')
    if sign == "tick":
        d = "".join(f"M{n2(x + w * .27)} {n2(y + w * .53)}L{n2(x + w * .44)} {n2(y + w * .7)}L{n2(x + w * .74)} {n2(y + w * .32)}" for x, y in at)
        c.raw(f'<path d="{d}" fill="none" stroke-width="{n2(max(1.3, w * .1))}" stroke-linejoin="round" pointer-events="none" {c.paint(stroke=ink)}/>')
    if sign == "dot":
        k = w * .2
        d = "".join(f"M{n2(x + w / 2 - k)} {n2(y + w / 2)}a{n2(k)} {n2(k)} 0 1 0 {n2(2 * k)} 0a{n2(k)} {n2(k)} 0 1 0 {n2(-2 * k)} 0Z" for x, y in at)
        c.raw(f'<path d="{d}" pointer-events="none" {c.paint(fill=ink)}/>')


def rows_of(d: dict):
    """Each row with its shares checked and its hundred squares. The drawing and the table read the same."""
    st, keep, order = d["states"], d.get("keep", []), [k for g in d["key"] for k in g["states"]]
    need(sorted(order) == sorted(st), "the key must name every state once")
    need(all(s["style"] in STYLES for s in st.values()), f"unknown state style; the styles are {', '.join(STYLES)}")
    need(len({s["style"] for s in st.values()}) == len(st), "two states have the same look")
    need(set(keep) <= set(st), "keep names an unknown state")
    for r in d["rows"]:
        where = r["label"]
        n = need_n(r, where)
        need(sorted(r["shares"]) == sorted(st), f"{where}: every state needs its share")
        for k in order:
            interval_of(r["shares"][k], f"{where} / {st[k]['label']}")
        need(abs(sum(e["v"] for e in r["shares"].values()) - 100) < .05, f"{where}: the shares do not add up to 100")
        need(isinstance(r.get("followed"), int) and 0 < r["followed"] <= n, f"{where}: say how many were followed to the end")
        yield r, whole({k: r["shares"][k]["v"] for k in order}, [k for k in order if k in keep])


def hundred(c: Canvas, d: dict):
    """What became of a hundred, for each kind: one square is one in a hundred. The shares are estimates, so the squares are
    rounded, by one rule, and the numbers under them are the measured ones. Every row says of how many it is an estimate and how
    many of them were followed to the end: `followed`, one or two short sentences. `standing` says what the reader must know about the
    origin of the numbers; it is drawn, so it survives a screenshot."""
    st = d["states"]
    rows = list(rows_of(d))
    order = list(rows[0][1])
    say = d["count"]
    need(say["state"] in st, "count names an unknown state")
    pct = lambda e: num(e["v"], dp, "%")
    y, mark, px, line = 0, 12 if c.narrow else 13, "small" if c.narrow else "label", 17 if c.narrow else 21
    for g in d["key"]:
        x = 0
        if g.get("lead"):
            x = c.text(0, y + 10, g["lead"], px, 600) + 14
            if c.narrow:
                x, y = 0, y + 16
        for k in g["states"]:
            w = mark + 5 + text_width(st[k]["label"], T.SIZE[px])
            if x and x + w > c.w:
                x, y = 0, y + line
            squares(c, [(x, y)], mark, st[k]["style"])
            c.text(x + mark + 5, y + 10, st[k]["label"], px, color="ink")
            x += w + (13 if c.narrow else 20)
        y += line
    y += 6 if c.narrow else 13
    need(isinstance(d["followed"], list), "followed is a list of one or two short sentences")
    lw = 0 if c.narrow else 168
    p = (c.w - lw + 2.4) / 25
    dp = d.get("dp", 1)
    for r, n in rows:
        words = f'{pct(r["shares"][say["state"]])} {say["label"]}'
        told = {k: f"{v:,}" for k, v in r.items() if isinstance(v, int)}
        note = [t.format(**told) for t in d["followed"]]
        if c.narrow and d.get("brief"):  # the same numbers in one line
            note = [d["brief"].format(**told)]
        if c.narrow:
            w = c.text(0, y + 11, r["label"], "name", 600)
            if r.get("like"):
                c.text(w + 7, y + 11, f'“{r["like"]}”', "small", color="muted")
            c.text(c.w, y + 11, words, "name", 600, "alert", "end")
            y += 17
        else:
            c.text(0, y + 12, r["label"], "name", 600)
            if r.get("like"):
                c.text(0, y + 27, f'“{r["like"]}”', "small", color="muted")
            c.text(0, y + 48, words, "name", 600, "alert")
        seq = [k for k in order for _ in range(n[k])]
        for k in order:
            e = r["shares"][k]
            c.tip = f'{r["label"]}: {st[k]["label"]}, {num(e["v"], e.get("dp", dp), "%")}' + (f' ({span(e["lo"], e["hi"], e.get("dp", dp), "%")})' if e.get("lo") is not None else "")
            if n[k]:
                squares(c, [(lw + i // 4 * p, y + i % 4 * p) for i, q in enumerate(seq) if q == k], p - 2.4, st[k]["style"])
        c.tip = ""
        y += 4 * p + 4
        x = lw
        for k in order:
            squares(c, [(x, y)], 9, st[k]["style"])
            x += 13 + c.text(x + 13, y + 8.3, pct(r["shares"][k]), "small", 600 if k == say["state"] else 400, "ink" if k == say["state"] else "body") + (11 if c.narrow else 16)
            e = r["shares"][k]
            if k == say["state"] and e.get("lo") is not None:  # the number in large letters has its interval where it stands, not in the note
                x += c.text(x - (7 if c.narrow else 11), y + 8.3, f'({span(e["lo"], e["hi"], e.get("dp", dp), "%")})', "small", color="muted")
        y += 9
        for t in note if c.narrow else ["; ".join(note)]:
            for q in wrap(t, c.w - lw, S):
                y += 13.5 if c.narrow else 14
                c.text(lw, y, q, "small", color="muted")
        c.h = y + 4
        y += 14 if c.narrow else 24
    if d.get("standing"):
        y = c.h + 8
        c.path(f"M0 {y + 6}l4.5 -4.5l4.5 4.5l-4.5 4.5Z", fill="ink")
        for i, q in enumerate(wrap(d["standing"], c.w - 14, S, 600)):
            c.text(14, y + 9.7 + 13.5 * i, q, "small", 600)
            c.h = y + 14 + 13.5 * i


def columns(c: Canvas, d: dict):
    """One share, period by period: a full column is all of them, the part that was done grows from below. Each column says its share, its interval
    and what it is a share of. Periods that are not drawn are named in the note."""
    es, yes, no = d["points"], d["done"], d["left"]
    dp, high, gap = d.get("dp", 0), 190, 8 if c.narrow else 22
    need(2 <= len(es) <= 6, "two to six columns; more periods are a trend")
    w = (c.w - gap * (len(es) - 1)) / len(es)
    fits = lambda s, px, k: text_width(s, px, k) <= w - 8
    need(fits(yes, S, 600) and fits(no, S, 600), "the words of a part are too long for its column")
    c.text(0, 9, d["n_label"][0].upper() + d["n_label"][1:] + f', by {d["by"]}', "small", color="muted")
    y0 = 18
    told = [False, False]
    for i, e in enumerate(es):
        where = f'{e["x"]} {e.get("sub", "")}'.strip()
        lo_hi, n = interval_of(e, where), need_n(e, where)
        need(isinstance(e.get("k"), int) and abs(100 * e["k"] / n - e["v"]) < .06, f"{where}: the share is not its count over its n")
        need(0 <= e["v"] <= 100, f"{where}: a share lies between 0 and 100")
        x, up = i * (w + gap), high * e["v"] / 100
        m, mid = y0 + high - up, x + w / 2
        rest, end = high - up, i in (0, len(es) - 1)
        c.tip = f'{where}: {num(e["v"], dp, "%")}' + (f' ({span(*lo_hi, dp, "%")})' if lo_hi else "") + f', {e["k"]:,} of {n:,}'
        if rest > 4:
            c.rect(x + .6, y0 + .6, w - 1.2, rest - 2.2, "awash", rx=2, stroke="alert", width=1.2)
        if up > 1:
            c.rect(x, m, w, up, "strong", rx=2)
        c.tip = ""
        ci = (span(*lo_hi, dp) if fits(span(*lo_hi, dp), S, 400) else f"{num(lo_hi[0], dp)}–{num(lo_hi[1], dp)}") if lo_hi else ""
        inside = up >= 44
        t = m + 21 if inside else m - 22
        need(inside or rest >= 46, f"{where}: no room for the share in its column")
        ink = "sign" if inside else "ink"
        c.text(mid, t, num(e["v"], dp, "%"), 17 if end else N, 600, ink, "middle")
        if ci:
            c.text(mid, t + 15, ci, "small", color=ink, anchor="middle")
        if not told[0] and inside and up >= 66:
            told[0] = c.text(mid, y0 + high - 9, yes, "small", 600, "sign", "middle")
        if not told[1] and rest >= (24 if inside else 66):
            told[1] = c.text(mid, y0 + 17, no, "small", 600, "ink", "middle")
        y = y0 + high + 15
        c.text(mid, y, e["x"], weight=600, anchor="middle")
        if e.get("sub"):
            y += 14
            c.text(mid, y, e["sub"], "small", color="muted", anchor="middle")
        c.text(mid, y + 14, f"of {n:,}", "small", color="muted", anchor="middle")
        c.h = y + 18
    need(all(told), "no column has room for the words of both parts")
