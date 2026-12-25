"""compare_final.py FOLDER: the error of the model, cut by cut, on marker scripts. Marks that run side by side in a pipe may change places."""
import collections, json, sys
m, r = (json.load(open(f"{sys.argv[1]}/{f}.json")) for f in ("model", "shells"))
out = {}
for a, b in zip(m, r):
    assert a["src"] == b["src"] and len(a["seen"]) == len(b["seen"]) == len(a["src"])
    o = out.setdefault(a["shell"], collections.Counter(scripts=0, cuts=0, ran_differs=0, error_differs=0, any_differs=0, number_differs=0, by_the_test=0, with_error=0, something_ran=0, scripts_with_a_difference=0))
    o["scripts"] += 1; bad = 0
    for x, y in zip(a["seen"], b["seen"]):
        o["cuts"] += 1
        t = sorted(x["t"].split("\x1e")) != sorted(y["t"].split("\x1e")); e = (x["s"] != 0) != (y["s"] != 0)
        o["ran_differs"] += t; o["error_differs"] += e; o["any_differs"] += t or e; o["number_differs"] += x["s"] != y["s"] and not e
        o["by_the_test"] += e and not t and x["s"] == 2 and y["s"] == 0  # the interpreter of the test does not know "export" in dash; the model that counts does
        o["with_error"] += y["s"] != 0; o["something_ran"] += bool(y["t"]); bad += t or e
    o["scripts_with_a_difference"] += bad > 0
print(json.dumps(out, indent=1))
