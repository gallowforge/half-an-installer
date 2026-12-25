"""Pieces the templates share: scales, axes, intervals and number formats."""
from __future__ import annotations

import math

from ..results import digits
from .canvas import Canvas, text_width
from . import theme as T


class FigureError(Exception):
    """The figure breaks a rule of the series (no interval, no n, sums that do not add up)."""


def need(cond, msg):
    if not cond:
        raise FigureError(msg)


def num(v: float, dp: int = 0, unit: str = "") -> str:
    return digits(v, dp).replace("-", "−") + unit


def span(lo, hi, dp=0, unit="") -> str:
    return f"{num(lo, dp)} to {num(hi, dp, unit)}"


def interval_of(e: dict, where: str):
    """Every estimate carries an interval, or says why it has none."""
    need(e.get("v") is not None, f"{where}: no value")
    if e.get("exact"):
        need(isinstance(e["exact"], str) and len(e["exact"]) > 8, f"{where}: 'exact' must say why there is no interval")
        return None
    need(e.get("lo") is not None and e.get("hi") is not None, f"{where}: an estimate without an interval")
    need(e["lo"] <= e["v"] <= e["hi"], f"{where}: the estimate lies outside its interval")
    return e["lo"], e["hi"]


def need_n(e: dict, where: str) -> int:
    need(isinstance(e.get("n"), int), f"{where}: no exact n")
    return e["n"]


class Scale:
    def __init__(self, a: dict, x0: float, x1: float):
        self.log = a.get("scale") == "log"
        self.lo, self.hi, self.x0, self.x1 = a["min"], a["max"], x0, x1
        self.f = math.log if self.log else (lambda v: v)

    def __call__(self, v):
        a, b = self.f(self.lo), self.f(self.hi)
        return self.x0 + (self.f(v) - a) / (b - a) * (self.x1 - self.x0)

    def clip(self, v):
        return min(max(v, self.lo), self.hi)


def tick_text(a: dict, t) -> str:
    s = f"{t:g}" if abs(t) < 1000 else f"{t:,.0f}"
    return s.replace("-", "−") + a.get("tick_unit", "")


def x_axis(c: Canvas, a: dict, sc: Scale, y0: float, y1: float, label=True, strips=None) -> float:
    """Hairlines from y0 to y1, tick text under y1. Returns the y below the axis."""
    for t in a["ticks"]:
        for u, v in strips or [(y0, y1)]:
            c.line(sc(t), u, sc(t), v, "line")
    for t in a["ticks"]:
        x, s = sc(t), tick_text(a, t)
        w = text_width(s, T.SIZE["small"])
        x = min(max(x, w / 2), c.w - w / 2)
        c.text(x, y1 + 13, s, "small", color="muted", anchor="middle")
    y = y1 + 13
    if label and a.get("label"):
        y += 15
        c.text(sc.x0, y, a["label"], "small", color="muted")
    return y + 4


def whisker(c: Canvas, sc: Scale, y: float, lo: float, hi: float, s: int, width=2.0):
    """An interval that leaves the axis ends in an arrow, never in a silent cut."""
    a, b = sc(sc.clip(lo)), sc(sc.clip(hi))
    c.line(a, y, b, y, f"s{s}", width, cap="round")
    if hi > sc.hi:
        c.path(f"M{b - 4:.2f} {y - 3.6:.2f}L{b + 1:.2f} {y:.2f}L{b - 4:.2f} {y + 3.6:.2f}", stroke=f"s{s}", width=1.6)
    if lo < sc.lo:
        c.path(f"M{a + 4:.2f} {y - 3.6:.2f}L{a - 1:.2f} {y:.2f}L{a + 4:.2f} {y + 3.6:.2f}", stroke=f"s{s}", width=1.6)


def spread(ys: list[float], gap: float, lo: float, hi: float) -> list[float]:
    """Moves labels apart as little as possible, keeping their order."""
    order = sorted(range(len(ys)), key=lambda i: ys[i])
    out = [min(max(ys[i], lo), hi) for i in order]
    for _ in range(200):
        moved = False
        for i in range(len(out) - 1):
            d = gap - (out[i + 1] - out[i])
            if d > 1e-6:
                out[i] -= d / 2
                out[i + 1] += d / 2
                moved = True
        out[0], out[-1] = max(out[0], lo), min(out[-1], hi)
        if not moved:
            break
    for i in range(1, len(out)):
        out[i] = max(out[i], out[i - 1] + gap)
    res = [0.0] * len(ys)
    for k, i in enumerate(order):
        res[i] = out[k]
    return res
