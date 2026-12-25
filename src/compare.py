"""compare.py FOLDER: model against shell, cut by cut."""
import json, sys, collections
m, r = (json.load(open(f"{sys.argv[1]}/{f}.json")) for f in ("model", "shells"))
bad = collections.Counter(); n = collections.Counter(); show = collections.defaultdict(list)
for a, b in zip(m, r):
    assert a["src"] == b["src"]
    for x, y in zip(a["seen"], b["seen"]):
        n[a["shell"]] += 1
        k = x["k"]
        w = []
        if sorted(x["t"].split("\x1e")) != sorted(y["t"].split("\x1e")): w.append("trace")
        if (x["s"] != 0) != (y["s"] != 0): w.append("error")
        elif x["s"] != y["s"]: w.append("status")
        if w:
            key = (a["shell"], "+".join(w)); bad[key] += 1
            show[key].append((a["name"], k, x["s"], y["s"], a["src"][max(0, k-60):k], y.get("e", "")[:90], x["t"][-40:], y["t"][-40:]))
print(dict(n)); print(dict(bad))
for key, v in show.items():
    print("==", key)
    seen = set()
    for s in v:
        q = (s[0], s[5][-40:])
        if q in seen: continue
        seen.add(q); print(s)
        if len(seen) > int(sys.argv[2]) if len(sys.argv) > 2 else 8: break
