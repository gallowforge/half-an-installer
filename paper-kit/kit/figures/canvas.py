"""A small SVG canvas that knows how wide its text is, so it can report collisions and clipping."""
from __future__ import annotations

from functools import lru_cache
from html import escape

from fontTools.ttLib import TTFont

from .. import ROOT
from . import theme as T

FACE = {400: "Geist-Regular.ttf", 500: "Geist-Medium.ttf", 600: "Geist-SemiBold.ttf"}
MONO = {400: "JetBrainsMono-Regular.ttf", 500: "JetBrainsMono-Medium.ttf"}


@lru_cache(None)
def _font(weight: int, mono=False):
    f = TTFont(ROOT / "fonts/print" / (MONO if mono else FACE)[weight])
    return f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm


def text_width(s: str, size: float, weight: int = 400, mono=False) -> float:
    cmap, hmtx, upm = _font(weight, mono)
    missing = [c for c in s if ord(c) not in cmap]
    if missing:
        raise ValueError(f"the figure typeface has no glyph for {missing!r} in {s!r}")
    return sum(hmtx[cmap[ord(c)]][0] for c in s) * size / upm


def wrap(s: str, width: float, size: float, weight: int = 400) -> list[str]:
    lines, cur = [], ""
    for w in s.split():
        t = f"{cur} {w}".strip()
        if cur and text_width(t, size, weight) > width:
            lines.append(cur)
            cur = w
        else:
            cur = t
    return lines + [cur] if cur else lines


def wrap_code(s: str, width: float, size: float) -> list[str]:
    """Recorded output is cut only where it must be: at a space if there is one, else inside the word."""
    n, out = max(8, int(width / text_width("0", size, 400, True))), []
    while len(s) > n:
        k = s.rfind(" ", int(n * .55), n + 1)
        out.append(s[:k] if k > 0 else s[:n])
        s = s[k + 1:] if k > 0 else s[n:]
    return out + [s]


def n2(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".") if "." in f"{x:.2f}" else f"{x:.2f}"


def hit(a, b, pad=0.0) -> bool:
    return a[0] < b[2] - pad and b[0] < a[2] - pad and a[1] < b[3] - pad and b[1] < a[3] - pad


class Canvas:
    def __init__(self, width: float, mode: str = "web"):
        self.w, self.h, self.mode = width, 0.0, mode
        self.out: list[str] = []
        self.texts: list[tuple[tuple, str]] = []
        self.marks: list[tuple] = []
        self.strokes: list[tuple] = []  # lines that no label may stand on
        self.cases: set[int] = set()
        self.tip = ""

    @property
    def narrow(self) -> bool:
        return self.w < 500

    # -- paint ------------------------------------------------------------------------------------
    def paint(self, **kw) -> str:
        """fill/stroke by token name. The page resolves variables, print gets the literal colour."""
        css, attr = [], []
        for prop, token in kw.items():
            if token is None:
                continue
            if token == "none":
                attr.append(f'{prop}="none"')
            elif self.mode == "web":
                css.append(f"{prop}:var(--k-{token})")
            else:
                attr.append(f'{prop}="{(T.DARK if self.mode == "dark" else T.PRINT)[token]}"')
        return " ".join(attr + ([f'style="{";".join(css)}"'] if css else []))

    def raw(self, s: str):
        self.out.append(s)

    def _tip(self) -> str:
        return f' data-t="{escape(self.tip, quote=True)}"' if self.tip and self.mode == "web" else ""

    def line(self, x1, y1, x2, y2, color="line", width=1.0, dash="", cap="butt"):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.raw(f'<line x1="{n2(x1)}" y1="{n2(y1)}" x2="{n2(x2)}" y2="{n2(y2)}" stroke-width="{n2(width)}" '
                 f'stroke-linecap="{cap}"{d} {self.paint(stroke=color)}/>')

    def rect(self, x, y, w, h, fill="wash", rx=0.0, stroke=None, opacity=1.0, width=1.0):
        o = f' fill-opacity="{n2(opacity)}"' if opacity < 1 else ""
        s = f' stroke-width="{n2(width)}"' if stroke else ""
        self.raw(f'<rect x="{n2(x)}" y="{n2(y)}" width="{n2(w)}" height="{n2(h)}" rx="{n2(rx)}"{o}{s} '
                 f'{self.paint(fill=fill, stroke=stroke)}{self._tip()}/>')

    def path(self, d, fill="none", stroke=None, width=1.5, dash="", opacity=1.0):
        o = f' fill-opacity="{n2(opacity)}"' if opacity < 1 else ""
        s = f' stroke-width="{n2(width)}" stroke-linejoin="round"' if stroke else ""
        k = f' stroke-dasharray="{dash}"' if dash else ""
        self.raw(f'<path d="{d}"{o}{s}{k} {self.paint(fill=fill, stroke=stroke)}/>')

    def marker(self, x, y, s: int = 1, r=4.6, hollow=False, kind=None):
        """The shape belongs to the series, so it survives greyscale. A surface ring keeps it off lines."""
        kind = kind or T.MARKER[s]
        fill = "surface" if hollow else f"s{s}"
        p = self.paint(fill=fill, stroke=f"s{s}" if hollow else "surface")
        sw = 1.8 if hollow else 1.4
        rr = r - 0.4 if hollow else r + 0.7
        if kind == "circle":
            g = f'<circle cx="{n2(x)}" cy="{n2(y)}" r="{n2(rr)}"'
        elif kind == "square":
            q = rr * 0.9
            g = f'<rect x="{n2(x - q)}" y="{n2(y - q)}" width="{n2(2 * q)}" height="{n2(2 * q)}"'
        elif kind == "triangle":
            q = rr * 1.18
            g = f'<path d="M{n2(x)} {n2(y - q)}L{n2(x + q)} {n2(y + q * .78)}H{n2(x - q)}Z"'
        else:
            q = rr * 1.2
            g = f'<path d="M{n2(x)} {n2(y - q)}L{n2(x + q)} {n2(y)}L{n2(x)} {n2(y + q)}L{n2(x - q)} {n2(y)}Z"'
        self.raw(f'{g} stroke-width="{sw}" stroke-linejoin="round" {p}/>')
        self.marks.append((x - r, y - r, x + r, y + r))
        if self.tip and self.mode == "web":
            self.raw(f'<circle cx="{n2(x)}" cy="{n2(y)}" r="13" fill="transparent"{self._tip()}/>')

    def case(self, i: int, *pts, cls=""):
        """Opens the group of one recorded case. The points say where it lies, so that the page can find the
        nearest case to a finger; a print figure carries none of this."""
        self.cases.add(i)
        if self.mode == "web":
            self.raw(f'<g class="m{" " + cls if cls else ""}" data-i="{i}" data-p="{" ".join(n2(v) for v in pts)}">')

    def end(self):
        if self.mode == "web":
            self.raw("</g>")

    def text(self, x, y, s, size="label", weight=400, color="ink", anchor="start", halo=False, mono=False):
        """y is the baseline."""
        px = T.SIZE[size] if isinstance(size, str) else size
        w = text_width(s, px, weight, mono)
        x0 = {"start": x, "middle": x - w / 2, "end": x - w}[anchor]
        self.texts.append(((x0, y - px * .74, x0 + w, y + px * .2), s))
        a = f' text-anchor="{anchor}"' if anchor != "start" else ""
        fw = f' font-weight="{weight}"' if weight != 400 else ""
        fw += ' font-family="JetBrains Mono, ui-monospace, monospace" xml:space="preserve"' if mono else ""
        if halo:
            self.raw(f'<rect x="{n2(x0 - 2.5)}" y="{n2(y - px * .84)}" width="{n2(w + 5)}" height="{n2(px * 1.14)}" {self.paint(fill="surface")}/>')
        at = n2(x)
        if mono and anchor == "start" and any(q in s for q in ("--", "://", "&&", "::", "==", "!=", "->", "=>")):  # the typeface would join these letters; each at its own place stays apart
            at = " ".join(n2(x + w / len(s) * i) for i in range(len(s)))
        self.raw(f'<text x="{at}" y="{n2(y)}" font-size="{px}"{a}{fw} {self.paint(fill=color)}>{escape(s, quote=False)}</text>')
        return w

    def text_up(self, x, y, s, size="small", weight=400, color="ink"):
        """Written from below to above. (x, y) is where the first letter stands on its line."""
        px = T.SIZE[size]
        w = text_width(s, px, weight)
        self.texts.append(((x - px * .74, y - w, x + px * .2, y), s))
        fw = f' font-weight="{weight}"' if weight != 400 else ""
        self.raw(f'<text transform="translate({n2(x)} {n2(y)}) rotate(-90)" font-size="{px}"{fw} {self.paint(fill=color)}>{escape(s, quote=False)}</text>')
        return w

    # -- self-inspection --------------------------------------------------------------------------
    def problems(self) -> list[str]:
        bad = []
        for (b, s) in self.texts:
            if b[0] < -0.6 or b[2] > self.w + 0.6 or b[1] < -0.6 or b[3] > self.h + 0.6:
                bad.append(f"text runs off the figure at width {self.w}: {s!r}")
        for i, (a, s) in enumerate(self.texts):
            for (b, t) in self.texts[i + 1:]:
                if hit(a, b, 0.8):
                    bad.append(f"labels overlap at width {self.w}: {s!r} and {t!r}")
            for m in self.marks:
                if hit(a, m, 1.6):
                    bad.append(f"a label covers a marker at width {self.w}: {s!r}")
                    break
            for m in self.strokes:
                if hit(a, m, 0.8):
                    bad.append(f"a line runs through a label at width {self.w}: {s!r}")
                    break
        return bad

    def svg(self, extra: str = "") -> str:
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n2(self.w)} {n2(self.h)}" '
                f'width="{n2(self.w)}" height="{n2(self.h)}" font-family="Geist, system-ui, sans-serif"{extra}>'
                + "".join(self.out) + "</svg>")
