"""The example, line by line: R what the real run left behind, b the model, s the model in its strict reading."""
import json
e=json.load(open('data/example.json')); M=[json.loads(l) for l in open('data/example-model.jsonl')]
at=lambda rr,k:next(x["c"] for x in rr if x["a"]<=k<=x["b"])
for h,m in zip(e,M):
    t=e[h]["text"]; C=e[h]["cuts"]
    print(h, "dash!=bash", sum(c["dash"]["class"]!=c["bash"]["class"] or c["dash"]["home"]!=c["bash"]["home"] for c in C))
    n=0
    for line in t.split("\n")[:-1]:
        L=len(line)+1
        print("  ",line); print("  R",''.join(C[i]["dash"]["class"] for i in range(n,n+L)))
        for key in ("begun","strict"): print("  "+key[0],''.join(at(m[key],i+1) if i+1<len(t) else 'w' for i in range(n,n+L)))
        n+=L
k=e["plain"]["text"].index("$HOME/.tool/old")+5; print(e["plain"]["cuts"][k-1]["dash"]); print(e["plain"]["cuts"][-1]["dash"])
