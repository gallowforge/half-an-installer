"""unfinished.py FOLDER: is a cut "unfinished"? The class that the model gives, against what a real shell did with a marker script in which every branch is
taken. In the shell a cut is done when every marker of the whole run has been called with the same words and every file is there (log.txt is a log);
begun when any marker was called or any file made; an error when it did not end with 0. Knows nothing of the model's rules."""
import collections, json, re, sys
m, r = (json.load(open(f"{sys.argv[1]}/{f}.json")) for f in ("model", "shells"))
show = int(sys.argv[2]) if len(sys.argv) > 2 else 0
out = {}
marks = lambda s: collections.Counter("\x1f".join(w for w in x.split("\x1f") if w) for x in s["t"].split("\x1e")[:-1])  # an empty word counts as none
files = lambda s: set(s.get("f", "").split()) - {"log.txt"}
def cls(s, whole):
    done = not (marks(whole) - marks(s)) and files(whole) <= files(s)
    begun = bool(marks(s) or files(s))
    return "w" if begun and done else ("e" if s["s"] else "h") if begun else ("n" if s["s"] else "q")
for a, b in zip(m, r):
    assert a["src"] == b["src"]
    whole = b["seen"][-1]
    if not marks(whole): continue
    o = out.setdefault(a["shell"], collections.Counter(scripts=0, cuts=0, unfinished=0, verdict_differs=0, silent_differs=0, begun_differs=0, scripts_with_a_difference=0, silent_in_both=0, whole_fails=0, by_a_failing_test=0)); o["scripts"] += 1; bad = 0
    o["whole_fails"] += whole["s"] != 0
    for x, y in zip(a["seen"][:-1], b["seen"][:-1]):
        c = cls(y, whole); g = x["c"]; o["cuts"] += 1; o["unfinished"] += c in "eh"; o["silent_in_both"] += c == g == "h"
        d = (c in "eh") != (g in "eh"); o["verdict_differs"] += d; o["silent_differs"] += (c == "h") != (g == "h"); o["begun_differs"] += (c in "nq") != (g in "nq"); d |= (c == "h") != (g == "h"); bad += d
        o["by_a_failing_test"] += d and re.search(r"\[ -z bb \] *$", a["src"][:x["k"]]) is not None  # the test itself ends the script with 1; the model lets a test go either way
        if d and show and bad == 1:
            show -= 1; print(a["name"], a["shell"], "cut", x["k"], "model", g, "shell", c, "status", y["s"], repr(a["src"][max(0, x["k"] - 150):x["k"]]), "NEXT", repr(a["src"][x["k"]:x["k"] + 50]), y.get("e", "")[:100], file=sys.stderr)
    o["scripts_with_a_difference"] += bad > 0
print(json.dumps(out, indent=1))
