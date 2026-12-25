"""One palette, one type scale. Everything a figure may draw with is named here.

The three series colours differ in lightness, so they stay apart in greyscale, and they stay apart
for the three common forms of colour blindness; tests/test_palette.py measures both. Colour is still
never the only sign: every series also has its own marker, its own line pattern and a direct label.
"""

PRINT = {
    "surface": "#ffffff", "ink": "#0b0e13", "body": "#36404d", "muted": "#5a6370",
    "line": "#dfe3e9", "line2": "#a9b1bc", "wash": "#eff2f6",
    "s1": "#1b3d9e", "s2": "#b8480b", "s3": "#1f9f8a", "s4": "#0b0e13",
    # magnitude: one hue from paper to deep; the text colour that reads on each step is q*t
    "q0": "#eef2fb", "q1": "#d5dff6", "q2": "#b0c2ee", "q3": "#7f9ae0", "q4": "#3f5fc0", "q5": "#1b3d9e",
    "q0t": "#0b0e13", "q1t": "#0b0e13", "q2t": "#0b0e13", "q3t": "#0b0e13", "q4t": "#ffffff", "q5t": "#ffffff",
    # states of a matrix cell; each is also drawn with its own sign
    "quiet": "#d3dae5", "strong": "#1b3d9e", "alert": "#b8480b", "dead": "#0b0e13", "odd": "#1f9f8a", "sign": "#ffffff",
    # the signature figures: alert is kept for the one thing a paper is about, named in its legend; trace is a
    # recorded case where it did not happen; awash is the paper behind the words of such a case;
    # after is the ground of a tile or a table cell in which the work went on: darker than wash also without colour
    "trace": "#7d8794", "awash": "#fcefe7", "after": "#f6d5c3",
}
WEB_LIGHT = PRINT | {"surface": "#f6f7f9", "line": "#dadfe6", "wash": "#e9edf3"}
DARK = {
    "surface": "#07090c", "ink": "#f3f5f8", "body": "#b3bcc9", "muted": "#8d96a4",
    "line": "#1d222b", "line2": "#4a5361", "wash": "#181e29",
    "s1": "#7ea2ff", "s2": "#d9662a", "s3": "#8ff0d6", "s4": "#ffffff",
    "q0": "#10162a", "q1": "#182548", "q2": "#23387a", "q3": "#3c5cc0", "q4": "#7ea2ff", "q5": "#c3d3ff",
    "q0t": "#f3f5f8", "q1t": "#f3f5f8", "q2t": "#f3f5f8", "q3t": "#ffffff", "q4t": "#07090c", "q5t": "#07090c",
    "quiet": "#2b333f", "strong": "#7ea2ff", "alert": "#d9662a", "dead": "#ffffff", "odd": "#8ff0d6", "sign": "#07090c",
    "trace": "#626c7a", "awash": "#26140b", "after": "#4a260f",
}

# Canvas widths in figure units. Printed at PT_PER_UNIT, a narrow figure is one column and a wide one is
# the full measure, so type has the same size in both. On a 375 px phone one narrow unit is one pixel.
NARROW, WIDE = 343, 720
PT_PER_UNIT = 0.7

SIZE = {"label": 11.5, "small": 10.5, "big": 15, "name": 13}
MIN_SIZE = 10.5

MARKER = {1: "circle", 2: "square", 3: "triangle", 4: "diamond"}
DASH = {1: "", 2: "7 3", 3: "3.5 1.8", 4: "10 3 2 3"}


def css_tokens(theme: dict) -> str:
    return "".join(f"--k-{k}:{v};" for k, v in theme.items())
