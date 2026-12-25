"""The READMEs of the N most starred public repositories. Resumes. -> data/raw/frame.json, data/raw/readmes/*.json
The list comes from the search of GitHub, one request at a time with a pause (the account is shared); the texts come from
raw.githubusercontent.com, which is not counted against the account."""
import concurrent.futures as cf, json, pathlib, subprocess, sys, time, urllib.error, urllib.request
N = int(sys.argv[1]); R = pathlib.Path("data/raw"); D = R / "readmes"; D.mkdir(parents=True, exist_ok=True)

def gql(q):
    for t in range(4):
        r = subprocess.run(["gh", "api", "graphql", "-F", "query=@-"], input=q, capture_output=True, text=True)
        try:
            d = json.loads(r.stdout)
        except json.JSONDecodeError:
            d = {}
        if d.get("data"):
            time.sleep(1.5)
            return d["data"]
        print("waiting five minutes:", (r.stderr or r.stdout)[:120], flush=True)
        time.sleep(320)
    raise SystemExit("GraphQL failed")

def frame():
    """by falling stars, 1,000 at a time: the next window begins at the last count seen"""
    state = json.load(open(R / "frame.json")) if (R / "frame.json").exists() else {"top": None, "seen": {}}
    seen, top = state["seen"], state["top"]
    while len(seen) < N:
        after, before = None, len(seen)
        for _ in range(10):
            q = "stars:>1 sort:stars-desc" if top is None else f"stars:<={top} sort:stars-desc"
            d = gql('{search(query:"%s",type:REPOSITORY,first:100%s){pageInfo{endCursor hasNextPage} nodes{... on Repository{id nameWithOwner stargazerCount isFork}}}}' % (q, f',after:"{after}"' if after else ""))["search"]
            for n in d["nodes"]:
                if not n["isFork"]:
                    seen.setdefault(n["id"], n)
            after = d["pageInfo"]["endCursor"]
            if not d["pageInfo"]["hasNextPage"]:
                break
        top = min(n["stargazerCount"] for n in seen.values())
        assert len(seen) > before, "the window did not move"
        json.dump({"top": top, "seen": seen}, open(R / "frame.json", "w"))
        print(len(seen), "down to", top, "stars", flush=True)
    f = sorted(seen.values(), key=lambda n: (-n["stargazerCount"], n["nameWithOwner"]))[:N]
    return f

NAMES = ["README.md", "readme.md", "README.rst", "Readme.md", ".github/README.md", "README", "README.adoc", "README.MD", "README.markdown", "docs/README.md", "README.txt", "README.org"]
def get(repo):
    for n in NAMES:
        for t in range(4):
            try:
                with urllib.request.urlopen(f"https://raw.githubusercontent.com/{repo}/HEAD/{n}", timeout=30) as r:
                    return n, r.read().decode("utf-8", "replace")
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    break
                time.sleep(int(e.headers.get("Retry-After") or 20 * (t + 1)))
            except OSError:
                time.sleep(3)
        else:
            return "failed", None
    return None, None

def batch(b):
    i, repos = b
    p = D / f"{i:04d}.json"
    if p.exists():
        return 0
    out = []
    for r in repos:
        n, t = get(r["nameWithOwner"])
        out.append({"repo": r["nameWithOwner"], "stars": r["stargazerCount"], "file": n, "text": t})
    json.dump(out, open(p, "w"))
    return 1

f = frame(); print(len(f), "repositories, stars", f[0]["stargazerCount"], "to", f[-1]["stargazerCount"], flush=True)
B = [(i // 40, f[i:i + 40]) for i in range(0, len(f), 40)]
with cf.ThreadPoolExecutor(8) as ex:
    print(sum(ex.map(batch, B)), "batches fetched")
