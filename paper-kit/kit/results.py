"""The results file: every number a paper may print has a name here, and nowhere else.

An analysis script fills a Results and calls save(). `./paper analyse` runs the script and then writes
manifest.json: the SHA-256 of every input and every output. The build compares them, so a result is
refused when the data or the script has changed since (stale) or when the file was edited by hand.
"""
from __future__ import annotations

import ast
import hashlib
import json
import operator
from pathlib import Path


class ResultError(Exception):
    pass


UNITS = {"": "", "pct": "%", "days": "", "int": ""}


class Results:
    def __init__(self, folder):
        self.folder, self.values = Path(folder), {}

    def put(self, name, v, lo=None, hi=None, k=None, n=None, unit="", dp=0, says=""):
        """unit 'pct' takes shares between 0 and 1 and prints them as percentages."""
        if name in self.values:
            raise ResultError(f"{name} is defined twice")
        if not says:
            raise ResultError(f"{name}: say in words what the number is")
        e = {"v": v, "dp": dp, "unit": unit, "says": says}
        for key, x in (("lo", lo), ("hi", hi), ("k", k), ("n", n)):
            if x is not None:
                e[key] = x
        self.values[name] = e
        return e

    def figure(self, name, data):
        self._write(self.folder / f"{name}.json", data)

    def save(self):
        self._write(self.folder / "results.json", {"values": dict(sorted(self.values.items()))})

    @staticmethod
    def _write(p, data):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(_round(data), indent=1, ensure_ascii=False) + "\n")


def _round(x):
    """Ten significant digits: far below any reported digit, and the same on every machine."""
    if isinstance(x, bool) or x is None or isinstance(x, (str, int)):
        return x
    if isinstance(x, float):
        return float(f"{x:.10g}")
    if isinstance(x, dict):
        return {k: _round(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_round(v) for v in x]
    return _round(x.item())  # a numpy number


def digits(x, dp: int = 0) -> str:
    """The one way a number is written, in the text, in a figure and in its table. First ten significant digits, as in the results
    file: without that 0.35 and 100 * 0.0035 are printed as 0.3 and 0.4."""
    s = f"{float(f'{x:.10g}'):,.{dp}f}"
    return s.lstrip("-") if not s.strip("-0.,") else s


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def fmt(e: dict, form: str = "") -> str:
    """How a value is printed: {{name}}, {{name:ci}}, {{name:full}}, {{name:kn}}, :k, :n, :lo, :hi."""
    pct = e["unit"] == "pct"
    dp = e["dp"]

    def one(x, unit=True):
        return digits(100 * x if pct else x, dp).replace("-", "−") + ("%" if pct and unit else "")

    def get(k):
        if e.get(k) is None:
            raise ResultError(f"has no {k!r}")
        return e[k]

    if form == "":
        return one(e["v"])
    if form in ("lo", "hi"):
        return one(get(form))
    if form == "ci":
        return f"{one(get('lo'), False)} to {one(get('hi'))}"
    if form == "full":
        return f"{one(e['v'])} (95% interval {one(get('lo'), False)} to {one(get('hi'))})"
    if form in ("k", "n"):
        return f"{get(form):,}"
    if form == "kn":
        return f"{get('k'):,} of {get('n'):,}"
    raise ResultError(f"unknown form {form!r}")


# -- tests that tie words to data ---------------------------------------------------------------------
_OPS = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge, ast.Eq: operator.eq,
        ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def holds(expr: str, values: dict) -> bool:
    """Evaluates e.g. "stale.version.lo > 2 * stale.path.hi and trend.rising.v == 1". Names end in .v .lo .hi .k .n"""

    def name(node):
        parts = []
        while isinstance(node, ast.Attribute):
            parts.append(node.attr)
            node = node.value
        if not isinstance(node, ast.Name):
            raise ResultError(f"cannot read {expr!r}")
        full = ".".join(reversed(parts + [node.id]))
        key, _, field = full.rpartition(".")
        if key not in values or field not in values[key]:
            raise ResultError(f"no value called {full!r}")
        return values[key][field]

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.BoolOp):
            r = [ev(v) for v in n.values]
            return all(r) if isinstance(n.op, ast.And) else any(r)
        if isinstance(n, ast.Compare):
            left = ev(n.left)
            for op, right in zip(n.ops, n.comparators):
                r = ev(right)
                if not _OPS[type(op)](left, r):
                    return False
                left = r
            return True
        if isinstance(n, ast.BinOp):
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, (ast.Attribute, ast.Name)):
            return name(n)
        raise ResultError(f"cannot read {expr!r}")

    r = ev(ast.parse(expr, mode="eval"))
    if not isinstance(r, bool):
        raise ResultError(f"{expr!r} is not a yes-or-no question")
    return r
