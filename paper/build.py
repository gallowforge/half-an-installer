"""Builds the paper with paper-kit and two figure kinds of its own. The kit is imported, not changed.
Run it with the kit's Python:  paper-kit/.venv/bin/python paper/build.py all paper/half-an-installer --strict"""
import pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "paper-kit")]
sys.dont_write_bytecode = True
import figs
from kit import cli, render, social
from kit.figures import templates
templates.KINDS.update(bars=figs.bars, textmap=figs.textmap)  # the same dictionary that the kit looks into
social.KINDS["bars"] = figs.social
table_of, web_figure, web = render.table_of, render.web_figure, render.web
render.table_of = lambda kind, d: figs.table(kind, d) if kind in ("bars", "textmap") else table_of(kind, d)


def with_widget(p, f, cls=""):
    h = web_figure(p, f, " large" if f.spec["kind"] == "bars" and cls else cls)
    return h.replace('<p class="fig-n">', figs.widget(f) + '<p class="fig-n">', 1) if f.spec["kind"] in ("bars", "textmap") else h


def with_script(p, out):
    h = web(p, out)
    h = h.replace("</style>", figs.CSS + "</style>", 1).replace("</body>", f"<script>{figs.JS}</script></body>", 1)
    (out / "index.html").write_text(h)
    return h


render.web_figure, render.web = with_widget, with_script
if __name__ == "__main__":
    cli.main()
