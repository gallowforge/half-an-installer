"""Families of scripts that share their text: lines of code (trimmed, over 3 letters), Jaccard at least 0.5, single linkage. -> data/families.json"""
import collections, json, pathlib, re, sys
S = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "data/scripts")
def lines(p): return {l for l in (x.strip() for x in p.read_text(errors="replace").splitlines()) if len(l) > 3 and not l.startswith("#")}
def families(sets, least=.5):
    up = {k: k for k in sets}
    def root(k):
        while up[k] != k: k = up[k]
        return k
    ids = sorted(sets)
    for i, a in enumerate(ids):
        for b in ids[:i]:
            if sets[a] and sets[b] and min(len(sets[a]), len(sets[b])) >= least * max(len(sets[a]), len(sets[b])):
                x = len(sets[a] & sets[b])
                if x / (len(sets[a]) + len(sets[b]) - x) >= least: up[root(a)] = root(b)
    g = collections.defaultdict(list)
    for k in ids: g[root(k)].append(k)
    return sorted(g.values(), key=lambda v: (-len(v), v[0]))
if __name__ == "__main__":
    f = families({p.stem: lines(p) for p in sorted(S.glob("*.sh"))})
    json.dump(f, open("data/families.json", "w")); print(len(f), "families; the largest:", [len(x) for x in f[:8]])
