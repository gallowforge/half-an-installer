"""A figure is a small TOML file (words) and a JSON file (numbers). This module joins and draws them."""
from __future__ import annotations

import base64
import json
import re
import tomllib
from html import escape
from pathlib import Path

from .. import ROOT
from . import theme as T
from .canvas import Canvas, n2, wrap
from .parts import FigureError
from .templates import KINDS, PLAIN, draw

FIELDS = {"kind", "title", "holds", "subtitle", "alt", "data", "note", "print", "typed"}


def typeset(x):
    """The apostrophe of a printed page in the words of a figure, as pandoc sets it in the text. What was recorded stays as it was."""
    if isinstance(x, dict):
        return {k: typeset(v) for k, v in x.items()}
    return [typeset(v) for v in x] if isinstance(x, list) else re.sub(r"(?<=[^\W\d_])'(?=[^\W\d_])", "’", x) if isinstance(x, str) else x


class Figure:
    def __init__(self, path: Path, base: Path):
        self.path, self.name = path, path.stem
        self.spec = tomllib.loads(path.read_text())
        extra = set(self.spec) - FIELDS
        if extra:
            raise FigureError(f"{path.name}: unknown field {', '.join(sorted(extra))}")
        for f in ("kind", "title"):
            if not self.spec.get(f):
                raise FigureError(f"{path.name}: no {f}")
        if self.spec["kind"] not in KINDS:
            raise FigureError(f"{path.name}: unknown kind {self.spec['kind']!r}; the kinds are {', '.join(KINDS)}")
        self.wide = self.spec.get("print", "column") == "page"
        self.data_path = base / self.spec["data"] if self.spec.get("data") else None
        self.data = json.loads(self.data_path.read_text()) if self.data_path and self.data_path.exists() else None
        if self.spec["kind"] in PLAIN:  # the signature figures show recorded output
            self.data = typeset(self.data)

    def canvas(self, width: float, mode: str) -> Canvas:
        try:
            return draw(self.spec["kind"], self.data, width, mode)
        except FigureError as e:
            raise FigureError(f"{self.path.name}: {e}") from None

    def standalone(self, words: dict, status: str, dark=False) -> str:
        """The figure as one file that needs nothing around it: title, subtitle, plot, note and status."""
        c = self.canvas(T.WIDE, "web")
        pad, w = 28, T.WIDE
        head, y = Canvas(w, "web"), 18.0
        put = lambda x, y, s, px, weight, color: head.raw(
            f'<text x="{n2(x)}" y="{n2(y)}" font-size="{px}" font-weight="{weight}" {head.paint(fill=color)}>{escape(s, quote=False)}</text>')
        for s in wrap(words["title"], w, 19, 600):
            put(0, y, s, 19, 600, "ink")
            y += 24
        y -= 2
        for s in wrap(words.get("subtitle", ""), w, 12.5):
            put(0, y, s, 12.5, 400, "muted")
            y += 17
        y += 12
        foot, fy = Canvas(w, "web"), y + c.h + 24
        for s in wrap(words.get("note", ""), w, 10.5):
            foot.raw(f'<text x="0" y="{n2(fy)}" font-size="10.5" {foot.paint(fill="muted")}>{escape(s, quote=False)}</text>')
            fy += 14
        if status:
            foot.raw(f'<text x="0" y="{n2(fy + 3)}" font-size="10.5" font-weight="600" {foot.paint(fill="s2")}>{escape(status, quote=False)}</text>')
            fy += 16
        h = fy + pad
        face = base64.b64encode((ROOT / "fonts/web/geist.woff2").read_bytes()).decode()
        mono = ""
        if "JetBrains Mono" in "".join(c.out):
            b = base64.b64encode((ROOT / "fonts/web/jetbrains-mono.woff2").read_bytes()).decode()
            mono = f"@font-face{{font-family:'JetBrains Mono';font-weight:400 500;src:url(data:font/woff2;base64,{b}) format('woff2')}}"
        css = (f"@font-face{{font-family:Geist;font-weight:100 900;src:url(data:font/woff2;base64,{face}) format('woff2')}}{mono}"
               f"svg{{{T.css_tokens(T.DARK if dark else T.PRINT)}}}")
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w + 2 * pad} {n2(h + pad)}" width="{w + 2 * pad}" height="{n2(h + pad)}" '
                f'role="img" font-family="Geist, system-ui, sans-serif"><title>{escape(words["title"])}</title><desc>{escape(words.get("alt", ""))}</desc>'
                f'<style>{css}</style><rect width="100%" height="100%" {head.paint(fill="surface")}/>'
                f'<g transform="translate({pad} {pad})">{"".join(head.out)}<g transform="translate(0 {n2(y)})">{"".join(c.out)}</g>{"".join(foot.out)}</g></svg>\n')
