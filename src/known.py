"""The commands of a small Debian 13: every program in the packages of priority "required" or marked essential, and curl. -> data/known.txt"""
import gzip, lzma, re
R = "data/raw/"
pk = [p for p in lzma.open(R + "Packages.xz", "rt").read().split("\n\n") if re.search(r"^(Priority: required|Essential: yes)$", p, re.M)]
want = {re.search(r"^Package: (\S+)", p, re.M)[1] for p in pk} | {"curl"}
out = {"sh"}
for f in ("Contents-amd64.gz", "Contents-all.gz"):
    for l in gzip.open(R + f, "rt", errors="replace"):
        path, _, where = l.rstrip().rpartition(" ")
        m = re.fullmatch(r"(?:usr/)?s?bin/([^/]+)", path.strip())
        if m and {w.split("/")[-1] for w in where.split(",")} & want:
            out.add(m[1])
open("data/known.txt", "w").write("\n".join(sorted(out)) + "\n")
print(len(want), "packages", len(out), "commands")
