"""The figures a paper is remembered by. In each of them one mark is one recorded case, and the strong colour
marks one thing only, the thing the paper is about: no warning, work after the end, an older state, a wrong line. The
legend says which. It counts what happened; it is no verdict on a tool.

A signature figure takes a list of cases. The still version is complete without a page around it; on the web
page every mark opens its case: what was said, and what happened. Both come from the same file."""
from __future__ import annotations

from .canvas import Canvas, text_width, wrap, wrap_code
from .parts import need, num
from .reads import reads
from . import theme as T

L, S, N, B = T.SIZE["label"], T.SIZE["small"], T.SIZE["name"], T.SIZE["big"]


def check_cases(d: dict):
    """What every signature figure must carry: its unit, whether the data are final, and both halves of each case."""
    need(isinstance(d.get("unit"), str) and len(d["unit"]) > 8, "the figure does not say what one mark is")
    need("stamp" in d, "no 'stamp': say on the figure that the data are a pilot, or give an empty one for a final result")
    need(d.get("cases"), "no cases")
    for i, e in enumerate(d["cases"]):
        for k in ("head", "said", "got"):
            need(e.get(k), f"case {i}: no {k!r}")
        need(e.get("state") in d["states"], f"case {i}: unknown state {e.get('state')!r}")


def foot(c: Canvas, d: dict, y: float) -> float:
    """The unit, n and the standing of the data stand on the drawing itself, so they survive a screenshot."""
    if d.get("stamp"):
        y += 4
        c.path(f"M3.6 {y - 3.6:.1f}l3.6 3.6l-3.6 3.6l-3.6 -3.6Z", fill="alert" if d.get("invented") else "ink")
        for q, s in enumerate(wrap(d["stamp"], c.w - 13, S, 600)):
            c.text(12, y + 3.7 + 13.5 * q, s, "small", 600)
        y += 13.5 * q + 15
    else:
        y += 6
    for q, s in enumerate(wrap(d["unit"], c.w, S)):
        c.text(0, y + 3.7 + 13.5 * q, s, "small", color="muted")
    return y + 13.5 * q + 8


def square(c: Canvas, x, y, w, style):
    """alert: a full square. warned: an outline with a tick. caught: a dark square with a tick. unsure: a question mark. Told apart without colour."""
    a = w / 14
    tick = f"M{x + 4 * a:.2f} {y + 7.3 * a:.2f}l{2.2 * a:.2f} {2.2 * a:.2f}l{4 * a:.2f} {-4.6 * a:.2f}"
    if style == "alert":
        c.rect(x, y, w, w, "alert", rx=w * .2)
    elif style == "unsure":
        c.rect(x + .7, y + .7, w - 1.4, w - 1.4, "surface", rx=w * .16, stroke="ink", width=1.3)
        c.text(x + w / 2, y + w * .76, "?", w * .74, 600, anchor="middle")
        c.texts.pop()  # a sign inside its own mark, not a label
    elif style == "calm":
        c.rect(x + .7, y + .7, w - 1.4, w - 1.4, "wash", rx=w * .16, stroke="line2", width=1)
    elif style == "caught":
        c.rect(x, y, w, w, "ink", rx=w * .2)
        c.path(tick, stroke="surface", width=max(1.2, 1.7 * a))
    else:
        c.rect(x + .7, y + .7, w - 1.4, w - 1.4, "surface", rx=w * .16, stroke="trace", width=1.3)
        c.path(tick, stroke="trace", width=1.35)


# ---------------------------------------------------------------- one square per case
def key(c: Canvas, v: dict, count, x0: float, y: float, right: float) -> float:
    """The key, in words that need no caption, with the count of each state."""
    x = x0
    for name in v["order"]:
        k, t, w = str(count(name)), v["states"][name]["label"], 13
        kw = text_width(k, L, 600) + 4
        parts = wrap(t, right - x0 - w - 7 - kw, L, 500)  # in a narrow column an entry may take two lines
        need_w = w + 7 + kw + max(text_width(q, L, 500) for q in parts)
        if x > x0 and x + need_w > right:
            x, y = x0, y + 20
        square(c, x, y, w, v["states"][name]["style"])
        c.text(x + w + 7, y + 10.6, k, weight=600)
        for q, part in enumerate(parts):
            c.text(x + w + 7 + kw, y + 10.6 + 14 * q, part, weight=500)
        y += 14 * (len(parts) - 1)
        x += need_w + 22
    return y + 26


def squares(c: Canvas, d: dict):
    """Rows of squares that never wrap, so their lengths can be compared by eye. The strong ones come first.
    Rows may stand in blocks; then the count of the block is the number to see, and the rows are its detail."""
    check_cases(d)
    cases, states, told = d["cases"], d["states"], d["count"]
    blocks = d.get("blocks") or [{"rows": d["rows"]}]
    rows = [r for b in blocks for r in b["rows"]]
    need(sorted(i for r in rows for i in r["cases"]) == list(range(len(cases))), "every case stands in exactly one row")
    most, y = max(len(r["cases"]) for r in rows), 0
    for t in wrap(d["lead"], c.w, N, 600):
        c.text(0, y + 11, t, "name", 600)
        y += 17
    y = key(c, d, lambda s: sum(e["state"] == s for e in cases), 0, y + 6, c.w)
    nw = text_width("000", B, 600) + text_width(" of 000", L)
    if c.narrow:
        p = min(16, (c.w + 2) / most)
        s, x0 = p - 2, 0
    else:
        lw = max(text_width(r["label"], N, 500) for r in rows) + 18
        p = min(17.4, (c.w - lw - nw - 4) / most)
        s, x0 = p - 2.6, lw

    def count(ids, base, size, weight):
        w = c.text(c.w, base, f" of {len(ids)}", size=L if size == B else size, color="muted" if weight == 600 else "body", anchor="end")
        c.text(c.w - w, base, str(sum(cases[i]["state"] == told for i in ids)), size, weight, anchor="end", color="ink" if weight == 600 else "body")

    if not d.get("blocks"):
        c.text(0, y + 10, d["row_label"], "small", color="muted")
        c.text(c.w, y + 10, d["count_label"], "small", color="muted", anchor="end")
        y += 17 if c.narrow else 18
    for j, b in enumerate(blocks):
        if "label" in b:
            y += 16 if j else 4
            ids = [i for r in b["rows"] for i in r["cases"]]
            c.line(0, y, c.w, y, "ink", 1.6)
            big = 22
            w = text_width(f" of {len(ids)}", N) + 2
            c.text(c.w, y + 27, f" of {len(ids)}", N, 500, "body", "end")
            c.text(c.w - w, y + 27, str(sum(cases[i]["state"] == told for i in ids)), big, 600, anchor="end")
            c.text(0, y + 21, b["label"], B, 600)
            room = wrap(b["note"], c.w - text_width(f"{d['count_label']}, 100%", S) - 16, S)
            for q, t in enumerate(room):
                c.text(0, y + 36 + 13 * q, t, "small", color="muted")
            share = 100 * sum(cases[i]["state"] == told for i in ids) / len(ids)
            c.text(c.w, y + 41, f"{d['count_label']}, {share:.0f}%", "small", color="muted", anchor="end")
            y += 50 + 13 * (len(room) - 1)
        for r in b["rows"]:
            ids = sorted(r["cases"], key=lambda i: cases[i]["state"] != told)
            rh = 17 + s + 11 if c.narrow else max(s + 14, 29)
            c.line(0, y, c.w, y, "line")
            base = y + 17 if c.narrow else y + rh / 2 + 4.6
            c.text(0, base, r["label"], "label" if c.narrow else "name", 500)
            count(ids, base, *((L, 400) if "label" in b else (B, 600)))
            ys = y + 23 if c.narrow else y + (rh - s) / 2
            for q, i in enumerate(ids):
                x = x0 + q * p
                c.case(i, x + s / 2, ys + s / 2)
                square(c, x, ys, s, states[cases[i]["state"]]["style"])
                c.end()
                c.marks.append((x, ys, x + s, ys + s))
            y += rh + (7 if c.narrow else 0)
    c.line(0, y, c.w, y, "line")
    c.h = foot(c, d, y + 14)


def pair(c: Canvas, d: dict):
    """The same cases twice, side by side, under two rules. Every case has the same place in both halves.
    `rest` holds cases for which only the second rule has something to say; they stand below, on their own."""
    check_cases(d)
    cases, then = d["cases"], d["then"]
    need(all(e.get("then") in then["states"] for e in cases), "a case has no state for the second half")
    ids = sorted(range(len(cases)), key=lambda i: (cases[i]["state"] != d["count"], cases[i]["then"] == then["count"]))
    gap = 23 if c.narrow else 48
    w = (c.w - gap) / 2
    halves = [(d, "state", 0), (then, "then", w + gap)]
    top = 0
    for t in wrap(d["lead"], c.w, N, 600):
        c.text(0, top + 11, t, "name", 600)
        top += 17
    top += 12
    tops = []
    for v, field, x in halves:
        y = top
        c.line(x, y, x + w, y, "ink", 1.6)
        for t in wrap(v["name"], w, N, 600):
            c.text(x, y + 20, t, "name", 600)
            y += 16
        for t in wrap(v["what"], w, S):
            c.text(x, y + 20, t, "small", color="body")
            y += 13.5
        tops.append(y)
    y = max(tops) + 20
    y = max(key(c, v, lambda s: sum(e[field] == s for e in cases), x, y, x + w) for v, field, x in halves)
    cols = 11 if c.narrow else 17
    p = (w + 2.4) / cols
    for v, field, x in halves:
        for q, i in enumerate(ids):
            a, b = x + q % cols * p, y + q // cols * p
            style = v["states"][cases[i][field]]["style"]
            c.case(i, a + p / 2 - 1.2, b + p / 2 - 1.2, cls="in" if style == "caught" else "")
            square(c, a, b, p - 2.4, style)
            c.end()
            c.marks.append((a, b, a + p - 2.4, b + p - 2.4))
    y += -(-len(ids) // cols) * p + 18
    if d.get("rest"):
        m = d["rest"]
        c.line(0, y, c.w, y, "line2")
        for t in wrap(m["lead"], c.w, L, 600):
            c.text(0, y + 18, t, weight=600)
            y += 16
        y = key(c, m, lambda s: m["marks"].count(s), 0, y + 12, c.w)
        for q, name in enumerate(sorted(m["marks"], key=m["order"].index)):
            a, b = q % (2 * cols) * (p if not c.narrow else (c.w + 2.4) / (2 * cols)), y + q // (2 * cols) * p
            square(c, a, b, p - 2.4, m["states"][name]["style"])
            c.marks.append((a, b, a + p - 2.4, b + p - 2.4))
        y += -(-len(m["marks"]) // (2 * cols)) * p + 14
    for t in d.get("terms", []):
        for q in wrap(t, c.w, S):
            c.text(0, y + 6, q, "small", color="body")
            y += 14
    c.h = foot(c, d, y + 8)


# ---------------------------------------------------------------- two roads into a machine
def runs(ends):
    """Neighbours with the same ending, as (ending, first, one past the last)."""
    out = []
    for k, e in enumerate(ends):
        if out and out[-1][0] == e:
            out[-1][2] = k + 1
        else:
            out.append([e, k, k + 1])
    return out


def roads(c: Canvas, d: dict):
    """One thread per set-up, asked at the same port before and after the advice, by both kinds of address.
    A thread ends where the packet ended. A wall is drawn only where packets were stopped by the advice."""
    check_cases(d)
    cases, cols, rows = d["cases"], d["cols"], d["rows"]
    n = len(cases)
    gap = 18 if c.narrow else 44
    lw = 0 if c.narrow else 62
    pw = (c.w - lw - gap) / 2
    pitch = 2.5 if c.narrow else 2.7
    bh = n * pitch
    y = 11
    for j, col in enumerate(cols):
        x = lw + j * (pw + gap)
        c.text(x, y, col["name"], "label" if c.narrow else "name", 600)
        if col.get("note"):
            for q, s in enumerate(wrap(col["note"], pw, S)):
                c.text(x, y + 15 + 13 * q, s, "small", color="muted")
    y += 15 + 13 * (max(len(wrap(col.get("note", ""), pw, S)) for col in cols) - 1) + 20
    boxw = 11 if c.narrow else 14
    for i, row in enumerate(rows):
        order = sorted(range(n), key=lambda q: d["rank"][i][q])
        top = y + (40 if c.narrow else 21)
        if c.narrow:
            c.text(0, y + 7, row["name"], weight=600)
        else:
            c.text(0, top + bh / 2 + 4.6, row["name"], "name", 600)
        for j, _ in enumerate(cols):
            x0 = lw + j * (pw + gap)
            box, wall, early = x0 + pw - boxw, x0 + pw * .60, x0 + pw * .34
            ends = [cases[q]["roads"][i][j] for q in order]
            got_in = sum(e in ("open", "false") for e in ends)
            shut = sum(e == "shut" for e in ends)
            stopped = [k for k, e in enumerate(ends) if e == "wall"]
            yl = y + (32 if c.narrow else 12)
            w = c.text(x0, yl, str(got_in), "big", 600)
            c.text(x0 + w + 4, yl, f"of {n} {d['open_word']}", color="muted")
            for style, k1, k2 in runs(ends):
                if style == "false":
                    c.rect(x0, top + k1 * pitch - 1.5, pw - boxw - 1, (k2 - k1) * pitch + 3, "awash")
            for k, q in enumerate(order):
                e, ty = ends[k], top + (k + .5) * pitch
                xe = {"open": box - 1, "false": box - 1, "wall": wall - 1, "shut": early}[e]
                c.case(q, x0, ty, xe, ty, cls="ln")
                c.line(x0, ty, xe, ty, "alert" if e == "false" else "trace", 1.5 if e == "false" else 1.0)
                c.end()
            if shut:  # closed before the advice came: a fine edge, and it says so
                a = [k for k, e in enumerate(ends) if e == "shut"]
                y1, y2 = top + a[0] * pitch - .4, top + (a[-1] + 1) * pitch + .4
                c.line(early + 1, y1, early + 1, y2, "ink", 1.6)
                if y2 - y1 > 12:
                    c.text(early + 8, (y1 + y2) / 2 + 3.8, d["shut_label_short"] if c.narrow else d["shut_label"], "small", color="body")
            if stopped:
                y1, y2 = top + stopped[0] * pitch - 3, top + (stopped[-1] + 1) * pitch + 3
                c.rect(wall, y1, 5, y2 - y1, "ink", rx=1)
                c.marks.append((wall, y1, wall + 5, y2))
                lab = [str(len(stopped)), *wrap(d["wall_label"], box - wall - 20, S)]
                ym = (y1 + y2) / 2 - 13 * (len(lab) - 1) / 2
                c.text(wall + 12, ym, lab[0], "big", 600)
                for q, s in enumerate(lab[1:]):
                    c.text(wall + 12, ym + 15 + 13 * q, s, "small", color="body")
            # the far end takes the colour of what reached it, line by line
            c.rect(box, top - 3, boxw, bh + 6, "quiet", rx=2.5)
            for style, k1, k2 in runs(ends):
                if style in ("open", "false"):
                    y1 = top + k1 * pitch - (3 if k1 == 0 else 0)
                    c.rect(box, y1, boxw, top + k2 * pitch + (3 if k2 == n else 0) - y1, "alert" if style == "false" else "trace", rx=2.5 if k1 == 0 or k2 == n else 0)
            c.marks.append((box, top - 3, box + boxw, top + bh + 2))
        y = top + bh + (26 if c.narrow else 24)
    y -= 8
    for j, _ in enumerate(cols):  # what stands at the two ends of a road
        x0 = lw + j * (pw + gap)
        c.text(x0, y, d["from_label"], "small", color="muted")
        c.text(x0 + pw, y, d["to_label"], "small", color="muted", anchor="end")
    c.h = foot(c, d, y + 18)


# ---------------------------------------------------------------- what happens, one case
def tiles(c: Canvas, t: dict, y: float) -> float:
    """What was done before the case began: a row of files, and the one whose content was replaced by that of its neighbour."""
    for s in wrap(t["lead"], c.w, L, 600):
        c.text(0, y + 11, s, weight=600)
        y += 15.5
    n, gap = len(t["items"]), 8 if c.narrow else 14
    y += 9
    w = min((c.w - gap * (n - 1) - 4) / n, 100)
    names, holding = [wrap(a, w - 8, S, 500) for a, _ in t["items"]], [wrap(b, w - 8, S, 600) for _, b in t["items"]]
    na, nb = max(map(len, names)), max(map(len, holding))
    h = 14 * (na + nb) + 17
    for q in range(n):
        x, new = 1 + q * (w + gap), q == t["changed"]
        c.rect(x, y, w, h, "ink" if new else "wash", rx=4)
        for j, s in enumerate(names[q]):
            c.text(x + w / 2, y + 16 + 14 * j, s, "small", 500, "surface" if new else "ink", "middle")
        c.line(x + 8, y + 14 * na + 8.5, x + w - 8, y + 14 * na + 8.5, "surface" if new else "line2", .8)
        for j, s in enumerate(holding[q]):
            c.text(x + w / 2, y + 14 * na + 23 + 14 * j, s, "small", 600 if new else 400, "surface" if new else "body", "middle")
        if q == t["from"]:
            a, b, yb = x + w / 2, x + w / 2 + (t["changed"] - q) * (w + gap), y + h
            c.path(f"M{a:.1f} {yb + 3:.1f}V{yb + 14:.1f}H{b:.1f}V{yb + 8:.1f}", stroke="ink", width=1.8)
            c.path(f"M{b - 4.6:.1f} {yb + 9:.1f}L{b:.1f} {yb + 2:.1f}L{b + 4.6:.1f} {yb + 9:.1f}Z", fill="ink")
    c.text(1 + t["changed"] * (w + gap) + w, y + h + 28, t["by"], "small", 500, anchor="end")
    return y + h + 50


def moment(c: Canvas, d: dict):
    """One moment, two or more who may have learned of it. One upright bar runs through all lanes, so that "the same moment"
    needs no words, and no sign needs a legend: a line is what was going on, the bar has its words above it. Every lane says at the bar what became of it, and the recorded words stand under that (as they were printed, when there are two lanes). "axis" holds the
    marks of the time scale, [place, words]."""
    lanes, walls = d["lanes"], d["walls"]
    need(len({q["x"] for q in walls}) == 1 and walls[0]["kind"] == "solid", "a story of three or more lanes has one moment, the same for all")
    need(all(e["end"]["kind"] in ("cross", "stop", "arrow") for e in lanes), "a lane ends in a cross, a stop or an arrow")
    x0, x1 = 3, c.w - 8
    at = lambda u: x0 + u * (x1 - x0)
    xw = at(walls[0]["x"])
    w = text_width(d["wall_label"], N, 600)
    c.text(min(max(xw - 2, 0), c.w - w), 12, d["wall_label"], "name", 600)
    y, top, xt = 34, 18, xw + 21
    for i, lane in enumerate(lanes):
        e, xe = lane["end"], at(lane["end"]["x"])
        on = e["kind"] == "arrow"
        need(on or abs(xe - xw) < .01, f"{lane['name']}: a lane that ends does so at the bar")
        for a, b, style in lane["segs"]:
            c.line(at(a), y, at(b), y, style, 3.8 if style == "alert" else 2.4)
        if on:
            c.path(f"M{xe - 1:.1f} {y - 7:.1f}L{xe + 8:.1f} {y:.1f}L{xe - 1:.1f} {y + 7:.1f}Z", fill=e["style"])
        t = y + (25 if on else 5)  # a line that goes on has its words under it
        head = lane["name"] + (f' {lane["code"]}' if lane.get("code") else "")
        q, says = 0, " ".join(s for s, _ in lane["verdict"])
        for line in wrap(head, c.w - xt, N):
            q = c.text(xt, t, line, "name", color="body")
            t += 17
        if xt + q + 9 + text_width(says, N, 600) <= c.w:
            c.text(xt + q + 9, t - 17, says, "name", 600, "alert" if lane.get("false") else "ink")
        else:
            for line in wrap(says, c.w - xt, N, 600):
                c.text(xt, t, line, "name", 600, "alert" if lane.get("false") else "ink")
                t += 17
        if len(lanes) == 2:  # words of a program, a file or a log, letter by letter
            lines = [q for s in lane["says"] for q in wrap_code(s, c.w - xt - 18, S)]
            c.rect(xt, t - 9, c.w - xt, 15 * len(lines) + 10, "awash" if lane.get("false") else "wash", rx=4)
            for q, s in enumerate(lines):
                c.text(xt + 9, t + 7 + 15 * q, s, "small", mono=True)
            t += 15 * len(lines) + 12
        else:
            for s in lane["says"]:
                for q in wrap(s, c.w - xt, S):
                    c.text(xt, t, q, "small", color="body")
                    t += 14.5
        y = t + (14 if i < len(lanes) - 1 else 0)
    c.rect(xw - 2, top, 5, y - top - 8, "ink", rx=1.2)
    y += 6
    if d.get("axis"):
        c.line(xw, y, at(lanes[-1]["end"]["x"]), y, "line2", 1)
        for x, s in d["axis"]:
            c.line(at(x) + (.5 if x == walls[0]["x"] else 0), y, at(x) + (.5 if x == walls[0]["x"] else 0), y + 4, "trace", 1)
            c.text(at(x), y + 16, s, "small", color="muted", anchor="middle")
        y += 30
    c.h = foot(c, d, y + 3)


def story(c: Canvas, d: dict):
    """One recorded case as a drawing: two lanes, what stands in the way, and under each lane the recorded words."""
    need("stamp" in d, "no 'stamp': say on the figure whether the case is from a pilot")
    if len(d["lanes"]) > 2 or (any(q["kind"] == "ghost" for q in d.get("walls", [])) and len({q["x"] for q in d["walls"]}) == 1 and not (d.get("top") or d.get("tiles"))):
        return moment(c, d)
    lanes, y = d["lanes"], 0
    x0, x1 = 3, c.w - 8
    at = lambda u: x0 + u * (x1 - x0)
    if d.get("top"):
        for q, s in enumerate(wrap(d["top"], c.w, L)):
            c.text(0, 10 + 15 * q, s, color="body")
        y = 15 * (q + 1) + 8
        code = wrap_code(d["top_code"], c.w - 26, S) if d.get("top_code") else []
        if code:
            c.rect(0, y, c.w, 15 * len(code) + 12, "wash", rx=4)
        for q, s in enumerate(code):
            c.text(13, y + 17 + 15 * q, s, "small", mono=True)
        y += 15 * len(code) + 34 if code else 8
    if d.get("tiles"):
        y = tiles(c, d["tiles"], y)
    walls = d.get("walls", [])
    if d.get("wall_label"):
        xw = at(walls[0]["x"])
        w = text_width(d["wall_label"], L, 600)
        xt = min(max(xw + 3.5 - w / 2, 0), c.w - w)
        c.text(xt, y + 10, d["wall_label"], weight=600)
        y += 20
    for i, lane in enumerate(lanes):
        w = c.text(0, y + 12, lane["name"], "name", 600)
        if lane.get("code"):
            cw = text_width(lane["code"], S, 400, True)
            if w + 12 + cw <= (at(walls[0]["x"]) - 12 if walls else c.w):
                c.text(w + 12, y + 12, lane["code"], "small", color="body", mono=True)
            else:
                y += 16
                c.text(0, y + 12, lane["code"], "small", color="body", mono=True)
        mine = [q for q in walls if q["lane"] == i]
        if any(w > at(q["x"]) - 8 for q in mine):  # a long name stands above the wall, not in it
            y += 17
        ym = y + 38
        for q in mine:
            xw = at(q["x"])
            if q["kind"] == "solid":
                c.rect(xw, y + 1, 7, 60, "ink", rx=1.2)
                c.marks.append((xw, y + 1, xw + 7, y + 61))
            else:
                c.rect(xw + .6, y + 1.6, 5.8, 58.8, "none", rx=1.2, stroke="trace", width=1.1)
                c.strokes.append((xw, y + 1, xw + 7, y + 61))
            for q2, s in enumerate(q.get("label", [])):
                c.text(xw + 15, y + 54 + 13 * q2, s, "small", color="body")
        c.raw(f'<circle cx="{at(0):.1f}" cy="{ym:.1f}" r="3.4" {c.paint(fill="ink")}/>')
        e = lane["end"]
        xe, col = at(e["x"]), e["style"]
        for a, b, style in lane["segs"]:
            short = 17 if e["kind"] == "cross" and b == e["x"] else 0
            c.line(at(a) + (4.6 if a == 0 and style != "ink" else 0), ym, at(b) - short, ym, style, 3.4 if style == "alert" else 2.4)
        if e["kind"] == "arrow":
            c.path(f"M{xe - 1:.1f} {ym - 6.5:.1f}L{xe + 8:.1f} {ym:.1f}L{xe - 1:.1f} {ym + 6.5:.1f}Z", fill=col)
        elif e["kind"] == "cross":
            xq = xe - 11
            c.path(f"M{xq - 5:.1f} {ym - 5:.1f}l10 10M{xq + 5:.1f} {ym - 5:.1f}l-10 10", stroke=col, width=2.4)
        elif e["kind"] == "stop" and not any(q["x"] == e["x"] for q in mine):  # it ended by itself, away from any wall
            c.raw(f'<circle cx="{xe:.1f}" cy="{ym:.1f}" r="6" {c.paint(fill=col)}/>')
        # the verdict stands on the lane, beyond the wall
        past = max([xe, *(at(q["x"]) for q in mine)])
        px, anchor = (past + 18, "start") if e["kind"] in ("cross", "stop") and past < c.w * .7 else (c.w, "end")
        for q, (s, big) in enumerate(lane["verdict"]):
            c.text(px, (ym + 4.6 if anchor == "start" else ym - 12) + 15 * q, s, "name" if big else "small", 600 if big else 400,
                   "ink" if big else "body", anchor)
        y = ym + 30
        fs, lines = S, []
        for s in lane["says"]:
            lines += wrap_code(s, c.w - 26, fs)
        bh = 15 * len(lines) + 12
        c.rect(0, y, c.w, bh, "awash" if lane.get("false") else "wash", rx=4)
        if lane.get("false"):
            c.rect(0, y, 3, bh, "alert", rx=1)
        for q, s in enumerate(lines):
            c.text(13, y + 17 + 15 * q, s, "small", mono=True)
        y += bh + 26
    y -= 9
    c.h = foot(c, d, y)


# ---------------------------------------------------------------- work that goes on after a cancel
def runon(c: Canvas, d: dict):
    """One line per call. The upright line is the moment the caller gave up; a line that leaves it to the right is work
    that went on, drawn to the second at which its last sign was seen. A call whose work stopped has a small mark at the
    line and nothing after it. Rows stand in groups; the head of a group says in plain words what its rows share."""
    check_cases(d)
    groups, cases = d["groups"], d["cases"]
    rows = [r for g in groups for r in g["rows"]]
    need(sorted(i for r in rows for i in r["cases"]) == list(range(len(cases))), "every case stands in exactly one row")
    need(all(len({r["label"] for r in g["rows"]}) == len(g["rows"]) for g in groups), "two rows of one group have the same name")
    y = 0
    for t in wrap(d["lead"], c.w, N, 600):
        c.text(0, y + 11, t, "name", 600)
        y += 17
    y += 7
    for name in d["order"]:
        t, on = d["states"][name]["label"], name == d["count"]
        if on:
            c.line(3, y + 6.5, 28, y + 6.5, "alert", 3)
        else:
            c.rect(3.6, y + 3.8, 5.4, 5.4, "trace", rx=2.7)
        c.line(1.5, y - .5, 1.5, y + 13.5, "ink", 3)
        kw = c.text(37, y + 10.6, str(sum(e["state"] == name for e in cases)), weight=600)
        for q, s in enumerate(wrap(t, c.w - 42 - kw, L, 500)):
            c.text(41 + kw, y + 10.6 + 15 * q, s, weight=500)
        y += 15 * q + 20
    y += 14
    nw = text_width("0", B, 600) + text_width(" of 00", L) + 10
    # on a wide page the rows share a fixed height, so that the figure still fits a printed page when set-ups are added
    pitch = 3.4 if c.narrow else min(3.5, max(2.3, (480 / len(rows) - 12) / max(len(r["cases"]) for r in rows)))
    lw = 2 if c.narrow else max(max(text_width(r["label"], L, 500), text_width(r.get("note", ""), S)) for r in rows) + 26
    x_cut, x1 = lw, c.w - (4 if c.narrow else nw + 8)
    end = max(d["ticks"][-1], max(e["last"] for e in cases))
    at = lambda s: x_cut + s / end * (x1 - x_cut)
    c.text(0 if c.narrow else x_cut - 1.5, y + 9, d["cut_label"], weight=600)
    c.text(c.w, y + 9, d["count_label"], "small", color="muted", anchor="end")
    y += 17
    for j, g in enumerate(groups):
        y += 14 if j else 0
        c.line(0, y, c.w, y, "ink", 1.2)
        for t in wrap(g["label"], c.w, N, 600):
            c.text(0, y + 19, t, "name", 600)
            y += 16
        for t in wrap(g["note"], c.w, S):
            c.text(0, y + 18, t, "small", color="body")
            y += 13.5
        y += 13
        top = y
        for r in g["rows"]:
            ids = r["cases"]
            k = sum(cases[i]["state"] == d["count"] for i in ids)
            head = (22 + 13 * bool(r.get("note"))) if c.narrow else 6
            rh = pitch * len(ids) + head + 6
            c.line(0, y, c.w, y, "line")
            lx = x_cut + 7 if c.narrow else 0  # on a phone the name stands right of the upright line
            base = y + 14 if c.narrow else y + rh / 2 + (4.2 if not r.get("note") else -2.6)
            c.text(lx, base, r["label"], "label", 500)
            if r.get("note"):
                c.text(lx, base + 13, r["note"], "small", color="body")
            base = y + 14 if c.narrow else y + rh / 2 + 4.2
            w = c.text(c.w, base, f" of {len(ids)}", color="muted", anchor="end")
            c.text(c.w - w, base, str(k), "big", 600, anchor="end")
            for q, i in enumerate(ids):
                e, ty = cases[i], y + head + (q + .5) * pitch
                on = e["state"] == d["count"]
                xe = at(max(e["last"], 0))
                c.case(i, x_cut, ty, xe if on else x_cut + 5, ty, cls="ln")
                if on:
                    c.line(x_cut, ty, xe, ty, "alert", min(1.85, pitch * .58))
                    c.strokes.append((x_cut, ty - 1, xe, ty + 1))
                else:
                    c.line(x_cut + 4, ty, x_cut + 5.4, ty, "trace", 2.6, cap="round")
                c.end()
            y += rh
        c.line(0, y, c.w, y, "line")
        c.rect(x_cut - 1.5, top - 1, 3, y - top + 1, "ink")
        c.strokes.append((x_cut - 1.5, top, x_cut + 1.5, y))
    for t in d["ticks"]:
        c.line(at(t), y, at(t), y + 4, "line2")
        c.text(at(t), y + 16, f"{t}" + (" s" if t == d["ticks"][-1] else ""), "small", color="muted", anchor="middle" if t or not c.narrow else "start")
    c.text(at((d["ticks"][0] + d["ticks"][-1]) / 2), y + 31, d["axis"], "small", color="muted", anchor="middle")
    y += 48
    for t in d.get("terms", []):
        for s in wrap(t, c.w, S):
            c.text(0, y + 3.7, s, "small", color="body")
            y += 14
    c.h = foot(c, d, y + 6)


# ---------------------------------------------------------------- two ways in, and which guard stands where
def gates(c: Canvas, d: dict):
    """The same packets before and after a change. Each panel has two ways to the container, each with its own guard.
    A guard is drawn over the lanes it covers and nowhere else. A way or a lane that no packet took is not drawn."""
    need("stamp" in d and d.get("condition"), "a drawing of a mechanism states its condition on itself")
    for q, s in enumerate(wrap(d["condition"], c.w, L, 500)):
        c.text(0, 11 + 15.5 * q, s, weight=500)
    y0 = 15.5 * (q + 1) + 4
    for t in wrap(d["word"], c.w, L):
        c.text(0, y0 + 7, t, color="body")
        y0 += 15.5
    y0 += 18
    gap = 40
    pw = c.w if c.narrow else (c.w - gap) / 2
    bottom = 0
    for j, p in enumerate(d["panels"]):
        ox, y = (0, y0 + j * 318) if c.narrow else (j * (pw + gap), y0)
        c.line(ox, y, ox + pw, y, "line2")
        c.text(ox, y + 19, p["name"], "name", 600)
        for q, s in enumerate(wrap(p["note"], pw, S)):
            c.text(ox, y + 35 + 13.5 * q, s, "small", color="muted")
        y += 58
        xs, xw, xb, x1 = ox + 6, ox + 178, ox + pw - 63, ox + pw - 1
        ys = y + 90  # the stranger stands between the two ways
        lanes = {}
        for i, way in enumerate(d["ways"]):
            fams = [f for f in ("IPv4", "IPv6") if any(t["way"] == i and t["family"] == f for t in p["threads"])]
            if not fams:
                continue
            yt = y + i * 90
            hw = 6 + 26 * len(fams)
            yb = yt + 16 + (58 - hw) / 2
            c.text(ox + 80, yb - 7, way["name"], "small", 600)
            c.rect(ox + 80, yb, xb - ox - 80, hw, "wash", rx=5)
            for f, fam in enumerate(fams):
                lanes[i, fam] = yb + 18 + 26 * f
            mine = [lanes[i, f] for f in fams if f in way["covers"]]
            c.rect(xw, mine[0] - 13, 7, mine[-1] - mine[0] + 24, "ink", rx=1.2)
            c.marks.append((xw, mine[0] - 13, xw + 7, mine[-1] + 11))
            c.text(xw + 15, (mine[0] + mine[-1]) / 2 + 3, way["guard"], "small", 600)
            for fam in fams:
                if fam not in way["covers"]:
                    c.text(xw + 15, lanes[i, fam] - 6, way["gap"], "small", color="body")
        c.rect(xb, y + 16, x1 - xb, 148, "surface", rx=6, stroke="line2", width=1.2)
        c.text((xb + x1) / 2, y + 94, d["to_label"], "small", 500, anchor="middle")
        for t in p["threads"]:
            yl = lanes[t["way"], t["family"]]
            false = t["end"] == "false"
            xe = xb - 9 if false else xw - 7
            c.path(f"M{xs + 4:.1f} {ys:.1f}C{xs + 58:.1f} {ys:.1f} {ox + 50:.1f} {yl:.1f} {ox + 88:.1f} {yl:.1f}H{(xw if false else xe - 8):.1f}", stroke="ink", width=2.2)
            c.text(ox + 92, yl - 5, t["family"], "small", 500)
            if false:
                c.line(xw, yl, xe, yl, "alert", 3.4)
                c.path(f"M{xe - 1:.1f} {yl - 6.5:.1f}L{xe + 8:.1f} {yl:.1f}L{xe - 1:.1f} {yl + 6.5:.1f}Z", fill="alert")
            else:
                c.path(f"M{xe - 9:.1f} {yl - 4.5:.1f}l9 9M{xe:.1f} {yl - 4.5:.1f}l-9 9", stroke="ink", width=2.2)
        c.raw(f'<circle cx="{xs:.1f}" cy="{ys:.1f}" r="4.6" {c.paint(fill="ink")}/>')
        c.text(ox, ys - 13, d["from_label"], "small", 500)
        y += 178
        for q, (s, false) in enumerate(p["verdicts"]):
            c.rect(ox, y, pw, 22, "awash" if false else "wash", rx=4)
            if false:
                c.rect(ox, y, 3, 22, "alert", rx=1)
            c.text(ox + 12, y + 15, s, "label", 600 if false else 500)
            y += 26
        bottom = y
    c.h = foot(c, d, bottom + 12)


# ---------------------------------------------------------------- what was said, and what came back
def crossing(c: Canvas, d: dict):
    """What every check said, joined to what the restore gave. The cases that came back well are one plain band, with their
    number on it; each of the others is a line of its own. Lines of one origin (`pair`) stay together where they arrive."""
    check_cases(d)
    cases = d["cases"]
    told = [i for i, e in enumerate(cases) if e["state"] == d["count"]]
    well = [i for i, e in enumerate(cases) if e["state"] != d["count"]]
    need(told and well and set(d["states"]) == set(d["order"]), "two endings, each with cases")
    need(all(cases[i].get("pair") for i in told), "a line without its origin: 'pair' says which cases belong together")
    groups = {}
    for i in told:
        groups.setdefault(cases[i]["pair"], []).append(i)
    told = [i for g in groups.values() for i in g]
    y = 0
    for t in wrap(d["lead"], c.w, N, 600):
        c.text(0, y + 11, t, "name", 600)
        y += 17
    y += 16
    good = next(k for k in d["order"] if k != d["count"])
    w = c.text(0, y + 11, str(len(cases)), 22, 600)
    for q, t in enumerate(wrap(d["left"], c.w - w - 7, N, 600)):
        c.text(w + 7, y + 11 + 16 * q, t, "name", 600)
    y += 21 + 16 * q
    pitch, bar = (.48 if c.narrow else .5), (10 if c.narrow else 14)
    step, apart, thick = 5.2, 5.5, 2  # the lines that leave the band get room, so that each can be counted
    y2 = y + pitch * len(well) + 34
    xa, xb = bar + 1, c.w - bar - 1
    left_at = {i: y + (k + .5) * pitch for k, i in enumerate([*well, *told])}
    right_at = {i: y + (k + .5) * pitch for k, i in enumerate(well)}
    yr, ends = y2, []
    for g in groups.values():
        ends.append((yr, yr + step * len(g)))
        for i in g:
            right_at[i] = yr + step / 2
            yr += step
        yr += apart
    y3 = yr - apart
    c.rect(xa - 1, y, xb - xa + 2, pitch * len(well), "quiet")
    if c.mode == "web":  # unseen until one is opened
        for i in well:
            c.case(i, xa, left_at[i], xb, right_at[i], cls="ln")
            c.path(f"M{xa:.1f} {left_at[i]:.2f}H{xb:.1f}", stroke="none", width=.5)
            c.end()
    else:
        c.cases |= set(well)
    for i in told:
        a, b = left_at[i], right_at[i]
        k = (xb - xa) * .36
        pts = [v for t in (0, .25, .5, .75, 1) for v in (
            (1 - t) ** 3 * xa + 3 * (1 - t) ** 2 * t * (xa + k) + 3 * (1 - t) * t * t * (xb - k) + t ** 3 * xb,
            (1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * a + 3 * (1 - t) * t * t * b + t ** 3 * b)]
        c.case(i, *pts, cls="ln")
        c.path(f"M{xa:.1f} {a:.2f}C{xa + k:.1f} {a:.2f} {xb - k:.1f} {b:.2f} {xb:.1f} {b:.2f}", stroke="alert", width=thick)
        c.end()
    c.rect(0, y, bar, pitch * len(cases), "trace", rx=2)
    c.rect(c.w - bar, y, bar, pitch * len(well), "trace", rx=2)
    for a, b in ends:
        c.rect(c.w - bar, a, bar, b - a, "alert", rx=2)
        c.marks.append((c.w - bar, a, c.w, b))
    c.marks += [(0, y, bar, y + pitch * len(cases)), (c.w - bar, y, c.w, y + pitch * len(well))]
    lab = wrap(d["states"][good]["label"], c.w * .6, N, 600)
    ym = y + pitch * len(well) / 2 - 8 * (len(lab) - 1)
    w = text_width(str(len(well)), 22, 600) + 8
    x = (c.w - w - max(text_width(t, N, 600) for t in lab)) / 2
    c.text(x, ym + 6, str(len(well)), 22, 600)
    for q, t in enumerate(lab):
        c.text(x + w, ym + 6 + 16 * q, t, "name", 600)
    y = y3 + 24
    lab = wrap(d["states"][d["count"]]["label"], c.w * (.66 if c.narrow else .6), N, 600)
    wide = max(text_width(t, N, 600) for t in lab)
    c.text(c.w - wide - 8, y, str(len(told)), 22, 600, anchor="end")
    for q, t in enumerate(lab):
        c.text(c.w - wide, y + 16 * q, t, "name", 600)
    y += 16 * (len(lab) - 1) + 17
    for t in wrap(d["pairs_label"], c.w * (.92 if c.narrow else .7), L, 500):
        c.text(c.w, y, t, weight=500, anchor="end")
        y += 15.5
    y += 10
    for t in d.get("terms", []):
        for s in wrap(t, c.w, S):
            c.text(0, y + 3.7, s, "small", color="body")
            y += 14
    c.h = foot(c, d, y + 8)


# ---------------------------------------------------------------- how long a line was right, and then wrong
def lifelines(c: Canvas, d: dict):
    """One line per statement, laid so that the change that made it wrong stands on one upright line. To the left the
    days it was right, to the right the days it went on saying the same. A dot ends it; an arrow means it still stands.
    `lead` says what the count is made of, `scope` what is not in it; `quick` names the ends that came too soon to have a length."""
    check_cases(d)
    rows, cases = d["rows"], d["cases"]
    need(sorted(i for r in rows for i in r["cases"]) == list(range(len(cases))), "every case stands in exactly one row")
    need(d.get("scope"), "no 'scope': a reader takes the count for a share of all; say what is not counted")
    n = lambda key: sum(e["state"] == key for e in cases)
    y = 0
    for t in wrap(d["lead"], c.w, N, 600):
        c.text(0, y + 11, t, "name", 600)
        y += 17
    for t in wrap(d["scope"], c.w, L):
        c.text(0, y + 11, t, color="body")
        y += 15.5
    y += 8

    def tail(x, yl, still, r=1.7, a=2.4):
        if still:
            c.path(f"M{x:.1f} {yl - a:.2f}L{x + 2 * a:.1f} {yl:.2f}L{x:.1f} {yl + a:.2f}Z", fill="alert")
        else:
            c.line(x, yl, x + .1, yl, "ink", 2 * r, cap="round")

    for name in d["order"]:
        c.line(0, y + 6.5, 20, y + 6.5, "alert", 2.4)
        tail(19, y + 6.5, name == d["count"], 2.7, 4.2)
        kw = c.text(35, y + 10.6, str(n(name)), weight=600)
        for q, t in enumerate(wrap(d["states"][name]["label"], c.w - 40 - kw, L, 500)):
            c.text(39 + kw, y + 10.6 + 15 * q, t, weight=500)
        y += 15 * q + 20
    y += 12
    nw = text_width("00", B, 600) + text_width(" of 000", L) + 10
    pitch, lw = (3.3, 0) if c.narrow else (3.6, max(text_width(r["label"], L, 500) for r in rows) + 22)
    x0, x1 = lw + 2, c.w - (8 if c.narrow else nw + 14)
    before, after = max(e["before"] for e in cases), max(e["after"] for e in cases)
    k = (x1 - x0) / (before + after)
    x_cut = x0 + before * k
    if c.narrow:
        c.text(x_cut, y + 9, d["cut_label"], weight=600, anchor="middle")
        y += 16
        c.text(x_cut - 9, y + 9, d["before_label"], "small", color="body", anchor="end")
        c.text(x_cut + 9, y + 9, d["after_label"], "small", color="body")
        c.text(c.w, y - 7, d["count_label"], "small", color="muted", anchor="end")
    else:
        c.text(0, y + 9, d["row_label"], "small", color="muted")
        c.text(x_cut, y + 9, d["cut_label"], weight=600, anchor="middle")
        c.text(x_cut - text_width(d["cut_label"], L, 600) / 2 - 14, y + 9, d["before_label"], "small", color="body", anchor="end")
        c.text(x_cut + text_width(d["cut_label"], L, 600) / 2 + 14, y + 9, d["after_label"], "small", color="body")
        c.text(c.w, y + 9, d["count_label"], "small", color="muted", anchor="end")
    y += 17
    top = y

    def count(a, b, base):
        w = c.text(c.w, base, f" of {b}", color="muted", anchor="end")
        c.text(c.w - w, base, str(a), "big", 600, anchor="end")

    for r in rows:
        ids = sorted(r["cases"], key=lambda i: (d["order"].index(cases[i]["state"]), -cases[i]["after"], -cases[i]["before"]))
        bh = pitch * len(ids)
        rh = bh + (32 if c.narrow else 18)
        c.line(0, y, c.w, y, "line")
        base = y + 15 if c.narrow else y + 24
        c.text(0, base, r["label"], "label", 500)
        count(sum(cases[i]["state"] == d["count"] for i in ids), len(ids), base)
        yl = y + (24 if c.narrow else 9)
        for q, i in enumerate(ids):
            e, ty = cases[i], yl + (q + .5) * pitch
            xa, xe = x_cut - e["before"] * k, x_cut + e["after"] * k
            still = e["state"] == d["count"]
            c.case(i, xa, ty, xe + 3, ty, cls="ln")
            c.line(xa, ty, x_cut, ty, "trace", 1.1)
            if xe - x_cut > .5:
                c.line(x_cut, ty, xe, ty, "alert", 1.9)
            tail(max(xe, x_cut + 3.2), ty, still)
            c.end()
            if not c.narrow:
                c.strokes.append((xa, ty - 1, xe, ty + 1))
        quick = [q for q, i in enumerate(ids) if cases[i]["state"] != d["count"] and cases[i]["after"] < d["quick"]["under"]]
        if quick:  # dots without a line: say what they are, where they are
            ya, yb = yl + quick[0] * pitch, yl + (quick[-1] + 1) * pitch
            c.line(x_cut + 11, ya + .4, x_cut + 11, yb - .4, "ink", 1.2)
            c.text(x_cut + 18, (ya + yb) / 2 + 3.7, f"{len(quick)} {d['quick']['label']}", "small", color="body")
        y += rh
    c.line(0, y, c.w, y, "ink", 1.2)
    c.text(0, y + 48, d["all_label"], "label", 600)
    count(n(d["count"]), len(cases), y + 48)
    c.rect(x_cut - 1.5, top - 1, 3, y - top + 1, "ink")
    c.strokes.append((x_cut - 1.5, top, x_cut + 1.5, y))
    for m in d["ticks"]:  # months, with the same step on both sides
        for x in ((x_cut,) if not m else (x_cut - m * 30.4375 * k, x_cut + m * 30.4375 * k)):
            if x0 - 2 <= x <= x1 + 2:
                c.line(x, y, x, y + 4, "line2")
                c.text(x, y + 16, f"{m}", "small", color="muted", anchor="middle")
    c.text(x_cut, y + 30, d["axis"], "small", color="muted", anchor="middle")
    c.h = foot(c, d, y + 64)


KINDS = {"squares": squares, "pair": pair, "roads": roads, "story": story, "runon": runon, "gates": gates, "crossing": crossing, "lifelines": lifelines, "reads": reads}
EXPLORE = {"squares", "pair", "roads", "runon", "crossing", "lifelines"}
