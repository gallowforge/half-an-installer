"""What the paper is built from, without any name: paper/half-an-installer/data/*.json. The private list goes to for-the-projects/."""
import collections, json, pathlib, re
P = pathlib.Path("paper/half-an-installer/data"); P.mkdir(parents=True, exist_ok=True)
J = lambda f: json.load(open(f)); L = lambda f: {d["name"].removesuffix(".sh"): d for d in map(json.loads, open(f))}
sel, fam, found = J("data/raw/selection.json"), J("data/families.json"), J("data/raw/found.json")
cuts = {h: L(f"data/cuts/{h}.jsonl") for h in ("as-is", "as-bash", "braces", "function")}
family = {s: i for i, g in enumerate(fam) for s in g}
by = {s["id"]: s for s in sel["scripts"]}; refused = [k for k, d in cuts["as-is"].items() if d.get("refused")]
short = lambda rr: [[r["c"], r["a"], r["b"]] for r in rr]
def words(a): return a.split()
def shorter(got, want):  # a path that lost its end: the last word that both share only in part
    g, w = words(got), words(want)
    k = len(g) - 1
    return bool(g) and k < len(w) and g[:-1] == w[:k] and w[k].startswith(g[k]) and g[k] != w[k]
def names(k, rr):
    """Unfinished cuts inside the name of a function that is being defined: what is left of it is a call to another function."""
    t = pathlib.Path(f"data/scripts/{k}.sh").read_bytes(); n = 0
    for q in [q for c, a, b in rr if c == "h" for q in range(a, min(b, a + 3) + 1)]:
        m = re.search(rb"(?:^|\n)[ \t]*([\w:-]+)$", t[max(0, q - 200):q])
        n += bool(m and re.match(rb"[\w:-]+[ \t]*\([ \t]*\)", t[q:q + 200]) and re.search(rb"(?:^|\n)[ \t]*(?:function[ \t]+)?" + re.escape(m[1]) + rb"[ \t]*(?:\([ \t]*\)|\{)", t[:q]))
    return n
scripts = []
for k in sorted(set(by) - set(refused)):
    d, s = cuts["as-is"][k], by[k]; alt = d.get("altered") or []
    scripts.append({"id": k, "bytes": d["bytes"], "told": d["told"], "shell": d["shell"], "units": d["units"], "family": family[k], "habit": d["habit"], "readmes": s["readmes"], "forms": s["forms"], "http": s["http"], "length": s["length"], "chunked": s["chunked"],
        "begun": short(d["begun"]), "ran": short(d["ran"]), "strict": short(d["strict"]), "narrow": short(d["narrow"]), "both": short(d["both"]), "as_bash": None if cuts["as-bash"][k].get("refused") else short(cuts["as-bash"][k]["begun"]),
        "braces": None if cuts["braces"][k].get("refused") else short(cuts["braces"][k]["begun"]), "function": None if cuts["function"][k].get("refused") else short(cuts["function"][k]["begun"]),
        **{"narrow_" + h: None if cuts[h][k].get("refused") else short(cuts[h][k]["narrow"]) for h in ("braces", "function")},
        "names": names(k, short(d["begun"])), "changed": {"cuts": len(alt), "by": dict(sorted(collections.Counter(a["Name"] for a in alt).items())), "shorter_path": sum(shorter(a["Got"], a["Want"]) for a in alt), "rm_shorter": sum(a["Name"] == "rm" and shorter(a["Got"], a["Want"]) for a in alt)}})
def hides(r):
    """The options of the download keep even its own message back: curl -s without -S, wget -q."""
    o = [w for w in r["cmd"].split("|")[0].replace('"', " ").replace("(", " ").split() if w.startswith("-")]
    short = "".join(w[1:] for w in o if not w.startswith("--"))
    if r["tool"] == "wget": return "q" in short or "--quiet" in o
    return ("s" in short or "--silent" in o) and not ("S" in short or "--show-error" in o)
cmds = found["commands"]; stars = [r["stars"] for r in cmds]
json.dump({"scripts": scripts}, open(P / "cuts.json", "w"), separators=(",", ":"))
json.dump({"repositories": found["repositories"], "with_readme": found["with_readme"], "commands": len(cmds), "repositories_with": len({r["repo"] for r in cmds}), "forms": collections.Counter(r["form"] for r in cmds), "tools": collections.Counter(r["tool"] for r in cmds),
    "hides": sum(hides(r) for r in cmds), "hides_curl": sum(hides(r) and r["tool"] == "curl" for r in cmds), "options": sum(r["args"] for r in cmds if r["form"] == "pipe"), "commands_left_out": collections.Counter(r["left_out"] for r in cmds if r["left_out"]), "addresses": len({r["url"] for r in cmds if not r["left_out"]}), "addresses_left_out": sel["left_out_addresses"],
    "distinct": len(sel["scripts"]), "refused": len(refused), "least_stars": min(r["stars"] for f in sorted(pathlib.Path("data/raw/readmes").glob("*.json")) for r in J(f))}, open(P / "sample.json", "w"), indent=1)
for f in ("unfinished", "unfinished-old", "parse", "first-run", "review", "validation", "validation-braces", "validation-function", "validation-string", "loopback", "example", "refuse"): (P / f"{f}.json").write_text(pathlib.Path(f"data/{f}.json").read_text())
(P / "review.json").write_text(json.dumps({k: v if k != "own" else {q: v[q] for q in ("read", "weak")} for k, v in J("data/review.json").items() if k != "what"}, indent=1))  # the numbers without the words
m = [json.loads(l) for l in open("data/example-model.jsonl")]; json.dump([[short(x["begun"]), short(x["strict"])] for x in m], open(P / "example-model.json", "w"))
nx = [json.loads(l) for l in open("data/noexec.jsonl")]
def kind(x, k):
    t = pathlib.Path("data/scripts/" + x["name"]).read_bytes()[:k]
    return "in" if re.search(rb"\sin$", t) else "here" if "here-document" in x.get("says", "") else "other"
kinds = collections.Counter(kind(x, k) for x in nx if not x.get("whole_bad") for k in x["differ"])
json.dump({"kinds": kinds, "scripts": len(nx), "cuts": sum(x["cuts"] for x in nx if not x.get("whole_bad")), "differ": sum(len(x["differ"]) for x in nx if not x.get("whole_bad")), "whole_refused": sum(bool(x.get("whole_bad")) for x in nx)}, open(P / "noexec.json", "w"), indent=1)
F = pathlib.Path("for-the-projects"); F.mkdir(exist_ok=True)
with open(F / "PRIVATE-list.md", "w") as f:
    f.write("# Private. Which script is which. Never into the paper, the page or the released data.\n\n| id | addresses | habit | silent cuts | shown cuts | bytes |\n|---|---|---|---|---|---|\n")
    for s in sorted(scripts, key=lambda s: -sum(b - a + 1 for c, a, b in s["begun"] if c == "h") / s["bytes"]):
        n = lambda q: sum(b - a + 1 for c, a, b in s["begun"] if c == q)
        f.write(f"| {s['id']} | {' '.join(by[s['id']]['urls'])[:300]} | {s['habit']['kind']} | {n('h')} | {n('e')} | {s['bytes']} |\n")
    f.write("\n## Refused by the parser\n" + "".join(f"- {k}: {by[k]['urls'][0]}: {cuts['as-is'][k]['refused']}\n" for k in refused))
print(len(scripts), "scripts;", len(refused), "refused")
