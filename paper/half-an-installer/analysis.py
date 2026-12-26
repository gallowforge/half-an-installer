"""Every number and both figures of the paper, from data/. Full counts of all cuts of all scripts: no sampling interval."""
import json
import statistics as st
from collections import Counter
from pathlib import Path

from kit.results import Results

D = Path(__file__).parent / "data"
J = lambda n: json.loads((D / f"{n}.json").read_text())
TOLD, SILENT = "e", "h"


def count(runs, of):
    return sum(b - a + 1 for c, a, b in runs if c in of)


def at(runs, k):
    return next(c for c, a, b in runs if a <= k <= b)


def share(runs, of):
    return count(runs, of) / count(runs, "nqwehx")


def group(runs):
    """0: no cut leaves it unfinished; 1: some do, always with an error; 2: at least one without"""
    return 2 if count(runs, SILENT) else 1 if count(runs, TOLD) else 0


def summary(items):
    """items: (runs, weight). Shares of scripts and mean shares of cuts."""
    w = sum(x for _, x in items)
    m = lambda f: sum(f(r) * x for r, x in items) / w
    some = [(r, x) for r, x in items if group(r)]
    return {"silent": m(lambda r: group(r) == 2), "half": m(lambda r: group(r) > 0), "one": m(lambda r: share(r, SILENT) >= .01),
            "told_cuts": m(lambda r: share(r, TOLD)), "silent_cuts": m(lambda r: share(r, SILENT)), "most": m(lambda r: share(r, TOLD + SILENT) > .5),
            "quiet_part": sum(x * count(r, SILENT) / count(r, TOLD + SILENT) for r, x in some) / sum(x for _, x in some) if some else 0}


def verdicts(scripts):
    """The predictions of PLAN.md in their frozen wording, judged by the numbers."""
    s = summary([(x["begun"], 1) for x in scripts])
    shape = sum(x["habit"]["kind"] != "none" for x in scripts) / len(scripts)
    changed = sum(x["changed"]["cuts"] > 0 for x in scripts) / len(scripts)
    return {"p1": (s["silent"], s["silent"] > .5), "p2": (s["quiet_part"], s["quiet_part"] < .2), "p3": (shape, shape < 1 / 3), "p4": (changed, changed >= .1)}


def main():
    R = Results(Path(__file__).parent / "derived")
    put = R.put
    S, sample = J("cuts")["scripts"], J("sample")
    n = len(S)
    num = lambda name, v, says, dp=0: put(name, v, dp=dp, says=says)

    def kn(name, k, m, says, dp=0):
        put(name, k / m if m else 0, k=k, n=m, unit="pct", dp=dp, says=says)
        num(name + ".count", k, says)

    # the sample
    num("repos", sample["repositories"], "repositories looked at"); num("readmes", sample["with_readme"], "of them with a README")
    num("with", sample["repositories_with"], "repositories whose README hands curl or wget to a shell"); num("commands", sample["commands"], "such commands")
    num("addresses", sample["addresses"], "addresses fetched"); num("distinct", sample["distinct"], "distinct scripts before the parser"); num("refused", sample["refused"], "refused by the parser"); num("stars", sample["least_stars"], "stars of the last repository")
    num("n", n, "scripts counted"); num("cuts", sum(s["bytes"] - 1 for s in S), "cuts, one after every byte but the last"); num("mcuts", sum(s["bytes"] - 1 for s in S) / 1e6, "cuts in millions", 1)
    for k, name in (("looked at in the pilot", "pilot"),):
        num(f"out.{name}", sample["addresses_left_out"].get(k, 0), k)
    num("out.other", sum(v for k, v in sample["addresses_left_out"].items() if k not in ("kept", "looked at in the pilot")), "addresses that gave no sh or bash script")
    num("out.variable", sum(sample["commands_left_out"].values()), "commands without a fixed address")
    kn("forms.pipe", sample["forms"].get("pipe", 0), sample["commands"], "commands that use a pipe"); kn("forms.string", sample["forms"].get("string", 0), sample["commands"], "commands of the form sh -c \"$(curl)\"")
    kn("hides", sample["hides"], sample["commands"], "commands whose options keep the message of the download back: curl -s without -S, wget -q")
    kn("hides.curl", sample["hides_curl"], sample["tools"]["curl"], "commands with curl whose options keep its message back: -s without -S")
    kn("http2", sum(s["http"].startswith("2") for s in S), n, "scripts served over HTTP/2")
    pa = J("parse")
    kn("dash", pa["dash_refuses"], pa["told_bash"], "scripts meant for bash that dash cannot read to the end"); num("extglob", pa["extglob_or_alias"], "scripts that switch extglob on or set an alias"); kn("hashbang", pa["hash_bang"], pa["scripts"], "scripts that begin with a #! line"); num("braced.refused", pa["braced_refused"], "scripts that their shell reads as they are and refuses in braces")
    own = pa["own"]; num("ext.breaks", int(own["extglob"] == [["M1"], 0] and not own["extglob_in_braces"][0] and own["alias"] == [["M1"], 0] and not own["alias_in_braces"][0]), "1 if extglob and an alias, set inside the braces, break our small scripts, and only there")
    num("dash.part", int(own["bash_text_in_dash"][0] == ["M1"] and own["bash_text_in_dash"][1] != 0), "1 if dash ran the first line of a small bash script and then stopped at the line it cannot read")
    num("loop.quiet", sum(bool(r["says"]) for r in [J("loopback")["silent_flag"]]), "with curl -sL: a message after an early close")
    num("median.bytes", st.median(s["bytes"] for s in S), "median size in bytes")
    kn("record", sum(s["bytes"] <= 16384 for s in S), n, "scripts that fit one TLS record of 16,384 bytes")
    kn("nolength", sum(not s["length"] and not s["chunked"] and s["http"] == "1.1" for s in S), n, "scripts served over HTTP/1.1 with neither a length nor chunks")
    num("families", len({s["family"] for s in S}), "families"); big = Counter(s["family"] for s in S).most_common(1)[0]; num("families.largest", big[1], "scripts in the largest family")

    # outcomes
    items = [(s["begun"], 1) for s in S]
    main_ = summary(items)
    g = Counter(group(s["begun"]) for s in S)
    kn("silent", g[2], n, "scripts with at least one cut that leaves a begun installation and no error")
    kn("told", g[1], n, "scripts that can be left unfinished, but always with an error"); kn("safe", g[0], n, "scripts that no cut leaves unfinished"); kn("half", g[1] + g[2], n, "scripts that some cut leaves unfinished")
    # the narrow reading: NARROW.md, added after the results
    narrow = [s for s in S if group(s["narrow"]) == 2]
    kn("narrow", len(narrow), n, "narrow reading: scripts with a cut after which something lasting is in place, something lasting is missing, and there is no error")
    kn("both", sum(group(s["both"]) == 2 for s in S), n, "the narrow reading, with every command whose words were cut failing")
    put("narrow.silent_cuts", summary([(s["narrow"], 1) for s in S])["silent_cuts"], unit="pct", dp=1, says="narrow reading: mean share of silent cuts")
    num("wide_only", g[2] - len(narrow), "scripts that are silent in the plan's reading only"); num("narrow.outside", sum(group(s["begun"]) != 2 for s in narrow), "scripts silent in the narrow reading and not in the plan's")
    first, review = J("first-run")["values"], J("review")
    for k in ("silent", "told", "safe", "strict", "changed"): num("first." + k, first[k + ".count"], f"first counted run: {k}")
    num("first.function", first["habit.function.half.count"], "first counted run: scripts of the function shape that some cut leaves unfinished"); put("first.p2", first["p2.value"], unit="pct", dp=1, says="first counted run: prediction 2")
    num("review.read", review["read"], "silent scripts of the first run that the reader of the review read"); num("own.read", review["own"]["read"], "scripts of the narrow reading that we read"); num("own.weak", review["own"]["weak"], "of them with a cut that is weaker than the rule wants"); num("review.none", review["none_survives"], "of them without a cut that the reader accepts")
    kn("one", sum(share(s["begun"], SILENT) >= .01 for s in S), n, "scripts in which at least 1% of the cuts are silent")
    kn("most", sum(share(s["begun"], "eh") > .5 for s in S), n, "scripts that more than half of all cuts leave unfinished")
    for k, says in (("told_cuts", "mean share of cuts that leave a script unfinished with an error"), ("silent_cuts", "mean share of cuts that leave a script unfinished without an error"), ("quiet_part", "of the cuts that leave a script unfinished, the share without an error, mean over the scripts that have any")):
        put("mean." + k, main_[k], unit="pct", dp=1, says=says)
    put("mean.calm", 1 - main_["told_cuts"] - main_["silent_cuts"], unit="pct", dp=1, says="mean share of cuts with nothing begun or all done")
    opened = [s["begun"] for s in S if group(s["begun"]) == 2]
    put("open.silent", st.mean(share(r, SILENT) for r in opened), unit="pct", dp=1, says="mean share of silent cuts in the scripts that have any")
    put("open.half", st.mean(share(r, "eh") for r in opened), unit="pct", dp=0, says="mean share of cuts that leave it unfinished, in the scripts with a silent cut")
    kn("ran.silent", sum(group(s["ran"]) == 2 for s in S), n, "the wider reading, printing and asking count too: scripts with a silent cut")
    put("quiet.nothing", st.mean(share(s["begun"], "q") for s in S), unit="pct", dp=1, says="mean share of cuts with nothing begun and no error")

    # other choices
    nf = Counter(s["family"] for s in S)
    other = {"family": [(s["begun"], 1 / nf[s["family"]]) for s in S], "without": [(s["begun"], 1) for s in S if s["family"] != big[0]], "bash": [(s["as_bash"], 1) for s in S if s["as_bash"]], "wide": [(s["ran"], 1) for s in S], "strict": [(s["strict"], 1) for s in S]}
    for k, it in other.items():
        x = summary(it)
        put(f"alt.{k}.silent", x["silent"], unit="pct", says=f"scripts with a silent cut; choice: {k}")
        put(f"alt.{k}.quiet", x["quiet_part"], unit="pct", dp=1, says=f"share without an error; choice: {k}")
    st_ = summary(other["strict"])
    kn("strict", sum(group(s["strict"]) == 2 for s in S), n, "strict reading: a command with changed words always fails; scripts with a silent cut")
    put("strict.silent_cuts", st_["silent_cuts"], unit="pct", dp=1, says="strict reading: mean share of silent cuts")
    N = lambda T: sum(w for r, w in T if group(r) == 2) / sum(w for _, w in T)
    nar = [N([(s["narrow"], 1 / nf[s["family"]]) for s in S]), N([(s["narrow"], 1) for s in S if s["family"] != big[0]]), N([(s["both"], 1) for s in S]), N([(s["narrow"], 1) for s in S])]
    put("alt.narrow.lo", min(nar), unit="pct", says="narrow reading: smallest share over the other choices"); put("alt.narrow.hi", max(nar), unit="pct", says="narrow reading: largest")
    lo = [summary(it)["silent"] for k, it in other.items() if k != "wide"]
    put("alt.lo", min(lo), unit="pct", says="smallest share of scripts with a silent cut over the other choices"); put("alt.hi", max(lo), unit="pct", says="largest")

    # habits: read from the shape of the file, never from the outcome
    for h in ("braces", "function", "none"):
        T = [s for s in S if s["habit"]["kind"] == h]
        num(f"habit.{h}", len(T), f"scripts with the shape {h}"); kn(f"habit.{h}.share", len(T), n, f"share of scripts with the shape {h}")
        kn(f"habit.{h}.half", sum(group(s["begun"]) > 0 for s in T), len(T), f"{h}: left unfinished by some cut"); kn(f"habit.{h}.silent", sum(group(s["begun"]) == 2 for s in T), len(T), f"{h}: silent cut")
        kn(f"habit.{h}.narrow", sum(group(s["narrow"]) == 2 for s in T), len(T), f"{h}: silent cut in the narrow reading")
        kn(f"habit.{h}.one", sum(share(s["begun"], "eh") >= .01 for s in T), len(T), f"{h}: at least 1% of the cuts leave it unfinished")
        put(f"habit.{h}.cuts", st.mean(share(s["begun"], "eh") for s in T) if T else 0, unit="pct", dp=2, says=f"{h}: mean share of cuts that leave it unfinished"); put(f"habit.{h}.quiet", st.mean(share(s["begun"], SILENT) for s in T) if T else 0, unit="pct", dp=1, says=f"{h}: mean share of silent cuts")
    kn("shape", sum(s["habit"]["kind"] != "none" for s in S), n, "scripts protected by their shape")
    kn("names", sum(s["names"] > 0 for s in S), n, "scripts in which a cut turns the definition of one function into a call of another")
    # remedies on the same scripts
    for how in ("braces", "function"):
        T = [s for s in S if s[how]]
        num(f"wrap.{how}.n", len(T), f"scripts that still parse when wrapped: {how}"); num(f"wrap.{how}.half", sum(group(s[how]) > 0 for s in T), f"wrapped in {how}: still left unfinished by some cut")
        num(f"wrap.{how}.silent", sum(group(s[how]) == 2 for s in T), f"wrapped in {how}: scripts with a silent cut")
        num(f"wrap.{how}.narrow", sum(group(s["narrow_" + how]) == 2 for s in T), f"wrapped in {how}: silent in the narrow reading")
        put(f"wrap.{how}.cuts", st.mean(share(s[how], "eh") for s in T), unit="pct", dp=2, says=f"wrapped in {how}: mean share of cuts that leave it unfinished")
        num(f"wrap.{how}.bytes", sum(count(s[how], "eh") for s in T), f"wrapped in {how}: cuts that leave it unfinished, all scripts together")
    num("wrap.lost", sum(not s["braces"] for s in S), "scripts that do not parse in braces")
    num("bytes.half", sum(count(s["begun"], "eh") for s in S), "cuts that leave it unfinished, all scripts together")

    # changed commands
    C = [s for s in S if s["changed"]["cuts"]]
    kn("changed", len(C), n, "scripts in which a cut changes the words of a command that changes files, and it runs"); num("changed.cuts", sum(s["changed"]["cuts"] for s in C), "such cuts")
    kn("changed.path", sum(s["changed"]["shorter_path"] > 0 for s in S), n, "of them with a shorter last word"); kn("changed.rm", sum(s["changed"]["rm_shorter"] > 0 for s in S), n, "scripts in which a cut shortens the path of an rm")

    # the error of the model
    V = {k: J(f) for k, f in (("plain", "validation"), ("braces", "validation-braces"), ("function", "validation-function"), ("string", "validation-string"))}
    tot = lambda v, f: sum(x[f] for x in v.values())
    num("val.scripts", tot(V["plain"], "scripts"), "marker scripts"); num("val.cuts", tot(V["plain"], "cuts"), "cuts of marker scripts in real shells"); num("val.differ", tot(V["plain"], "any_differs"), "cuts in which the model and the shell differ")
    num("val.test", tot(V["plain"], "by_the_test"), "of them: the test's own interpreter does not know export in dash"); put("val.share", tot(V["plain"], "any_differs") / tot(V["plain"], "cuts"), unit="pct", dp=2, says="share of the cuts that differ")
    put("val.upper", 3 / tot(V["plain"], "cuts") * 1e5 if not tot(V["plain"], "any_differs") else 0, dp=1, says="upper end of a 95% interval for the error, per 100,000 cuts, if cuts were independent")
    num("val.wrapped", tot(V["braces"], "cuts") + tot(V["function"], "cuts"), "cuts of wrapped marker scripts"); num("val.wrapped.differ", tot(V["braces"], "any_differs") + tot(V["function"], "any_differs"), "differences there")
    num("val.string", tot(V["string"], "cuts"), "cuts of marker scripts given as a string"); num("val.string.differ", tot(V["string"], "any_differs"), "differences there")
    U, UO = J("unfinished"), J("unfinished-old")
    for k, v in (("un", U), ("un.old", UO)):
        num(k + ".scripts", tot(v, "scripts"), "marker scripts in which every branch is taken"); num(k + ".cuts", tot(v, "cuts"), "their cuts in real shells"); num(k + ".differ", tot(v, "verdict_differs"), "cuts in which model and shell disagree whether the script is unfinished"); num(k + ".silent", tot(v, "silent_differs"), "cuts in which they disagree whether it is unfinished without an error")
        num(k + ".test", tot(v, "by_a_failing_test"), "of the silent ones: the script ends with a test that fails")
    x = J("noexec"); num("nx.cuts", x["cuts"], "random cuts of the real texts, parsed by the real shells without running"); num("nx.differ", x["differ"], "differences there"); num("nx.in", x["kinds"].get("in", 0), "of them: the letters in, an unknown command for the model and a syntax error for the shell"); num("nx.here", x["kinds"].get("here", 0), "of them: inside a here-document that fails only when it runs"); num("nx.other", x["kinds"].get("other", 0), "of them: real errors of the model"); num("nx.refused", x["whole_refused"], "real texts that the shell itself refuses when whole")

    num("refuse.n", len(J("refuse")), "command lines given to the real programs, to see which words they refuse")

    # loopback
    P = J("loopback"); rows = P["forms"]
    for form in ("pipe", "pipefail", "string", "subst", "file", "variable"):
        for kind in ("length", "chunked", "none"):
            T = [r for r in rows if r["form"] == form and r["kind"] == kind]
            num(f"loop.{form}.{kind}.ran", sum(bool(r["marks"]) for r in T), f"{form}, {kind}: tries in which a part ran"); num(f"loop.{form}.{kind}.zero", sum(r["status"] == 0 for r in T), "tries that ended with 0"); num(f"loop.{form}.{kind}.n", len(T), "tries")
    B, W_ = P["braces"], P["inside_a_word"]
    num("loop.braces.ran", sum(bool(r["marks"]) for r in B), "script in braces, cut: tries in which a part ran"); num("loop.braces.n", len(B), "tries"); num("loop.braces.none", sum(r["kind"] == "none" for r in B), "of them without a length")
    num("loop.word", len({r["status"] for r in W_}) == 1 and W_[0]["status"], "status of the pipe when the cut lies inside the name of a command")
    num("loop.whole", sum(r["marks"] == list(range(1, P["body_marks"] + 1)) and r["status"] == 0 for r in P["whole"]), "control: whole downloads that ran whole"); num("loop.whole.n", len(P["whole"]), "controls")
    num("loop.lengths", len({r["got"] for r in P["records"]}), "different lengths that arrived over TLS"); num("loop.records", len(P["records"]), "places at which the encrypted stream was cut")
    num("loop.open", sum(r["ran_while_open"] for r in P["while_open"] if r["text"] == "long"), "long text: a command ran while the connection was still open"); num("loop.open.short", sum(r["ran_while_open"] for r in P["while_open"] if r["text"] == "short"), "short text: the same")

    v = verdicts(S)
    for k, (x, ok) in v.items():
        put(f"{k}.value", x, unit="pct", dp=1 if k == "p2" else 0, says=f"prediction {k}: the number"); num(f"{k}.held", int(ok), f"prediction {k}: 1 if it held")

    # Figure 1
    rank = lambda s: group(s["begun"]) + (group(s["narrow"]) == 2)
    order = sorted(S, key=lambda s: (rank(s), share(s["begun"], "eh"), s["id"]))
    ranks = Counter(map(rank, S))
    rows = [{"id": f"{i + 1}", "bytes": s["bytes"], "shell": s["told"], "raw": s["begun"], "narrow": [[a, b] for c, a, b in s["narrow"] if c == SILENT], "share": [share(s["begun"], q) for q in ("nq", "w", TOLD, SILENT)] + [share(s["narrow"], SILENT)],
             "runs": [[{"e": 1, "h": 2, "w": 3}[c], (a - 1) / (s["bytes"] - 1), b / (s["bytes"] - 1)] for c, a, b in s["begun"] if c in "ehw"]} for i, s in enumerate(order)]
    i0 = n - ranks[3] // 2
    h0 = max((q for q in order[i0]["narrow"] if q[0] == "h"), key=lambda q: q[2] - q[1])
    R.figure("bars", {"rows": rows, "pitch": 272 / n, "pitch_narrow": 330 / n, "axis": "the download stops here",
                      "key": {"calm": "nothing has begun", "told": "unfinished, and the shell reports an error", "silent": "unfinished, and no error", "done": "all is done"},
                      "groups": [x for x in ({"n": g[0], "says": "never left unfinished"}, {"n": g[1], "says": "can be left unfinished, always with an error"}, {"n": ranks[2], "says": "can be left unfinished with no error, by the wide rule of the plan alone", "strong": "some"}, {"n": ranks[3], "says": "can be left unfinished with no error, by the narrow rule too: one lasting thing is in place, another is missing", "strong": True}) if x["n"]],
                      "unit": f"One line: one of {n:,} scripts, drawn at the same length. {sum(s['bytes'] - 1 for s in S):,} cuts, one after every byte but the last. Sorted by group, then by the share of cuts that leave the script unfinished.",
                      "words": {"n": "Nothing has begun. The shell reports an error.", "q": "Nothing has begun. The shell reports nothing.", "e": "A part of the installation has run. The shell reports an error.", "h": "A part of the installation has run, and the shell reports nothing.", "narrow": " Something lasting is in place, something lasting is missing.", "wide": " By the wide rule only.", "w": "Everything that changes something has run."},
                      "first": [i0, (h0[1] + h0[2]) // 2], "social_of": "scripts that READMEs hand to a shell", "social": f"can stop unfinished with no error from the shell, {len(narrow)} by a narrow rule"})

    # Figure 2: the example as it really ran, dash; bash did the same at every byte
    E, M = J("example"), J("example-model")
    text = E["plain"]["text"]
    cls = {how: "".join(c["dash"]["class"] for c in E[how]["cuts"]) for how in E}
    num("ex.differ", sum({k: v for k, v in c["dash"].items() if k != "says"} != {k: v for k, v in c["bash"].items() if k != "says"} for how in E for c in E[how]["cuts"]), "cuts of the example after which dash and bash left anything different")
    num("ex.out", sum((c == "h") > (m == "h") or (c == "h") < (q == "h") for how, (b, t) in zip(E, M) for k, c in enumerate(cls[how][:-1], 1) for m in [at(b, k)] for q in [at(t, k)]), "cuts of the example that do not lie between the two readings of the model")
    num("ex.bytes", len(text), "bytes of the example"); num("ex.cuts", len(cls["plain"]) + len(cls["braces"]) - 2, "cuts of the example, both versions")
    num("ex.silent", cls["plain"].count("h"), "silent cuts of the example"); num("ex.told", cls["plain"].count("e"), "cuts of the example that leave it unfinished, with an error")
    num("ex.braces.half", cls["braces"].count("h") + cls["braces"].count("e"), "cuts of the wrapped example that leave it unfinished")
    gone = [k for k, c in enumerate(E["plain"]["cuts"], 1) if c["dash"]["home"] is None and c["dash"]["status"] == 0]
    num("ex.k", gone[0], "the first cut after which the home folder of the example is gone and the status is 0"); num("ex.gone", len(gone), "such cuts")

    def lines(how):
        out, i = [], 0
        for l in E[how]["text"].split("\n")[:-1]:
            out.append([l, cls[how][i:i + len(l) + 1]])
            i += len(l) + 1
        return out
    R.figure("textmap", {"key": {"calm": "nothing begun", "told": "unfinished, error", "silent": "unfinished, no error", "done": "all done"}, "cls": {"n": "calm", "q": "calm", "w": "done", "e": "told", "h": "silent"},
                         "panels": [{"name": "Without protection", "says": "Each line runs when it arrives.", "lines": lines("plain"), "notes": [f"After byte {gone[0]} line 7 reads rm -rf $HOME. The home folder was gone, and the shell ended with 0."]},
                                    {"name": "The same lines in braces", "says": "Nothing runs before the closing brace.", "lines": lines("braces")}],
                         "unit": "The ground of a letter says what a cut right after it left behind; the field after a line is its line end. Script written for this figure.",
                         "example": {"text": text, "cuts": [[c["dash"][x] for x in ("ran", "status", "says", "home", "class")] for c in E["plain"]["cuts"]], "first": gone[0]}})
    R.save()


if __name__ == "__main__":
    main()
