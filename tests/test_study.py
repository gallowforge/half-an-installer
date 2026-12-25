"""Tests with a known answer. Run: ./check (they need out/cut, so ./build.sh first)."""
import copy, importlib.util, json, os, pathlib, re, subprocess, sys
import pytest
R = pathlib.Path(__file__).resolve().parents[1]; P = R / "paper/half-an-installer"
CUT = os.environ.get("CUT", R / "out/cut")  # another build of the program, to see that a test fails on it
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
A = load("analysis", P / "analysis.py"); FAM = load("families", R / "src/families.py")
def cut(text, tmp, how="as-is", shell="sh"):
    f = tmp / "x.sh"; f.write_text(text)
    r = subprocess.run([CUT, "cuts", R / "data/known.txt", how, "", f"{shell}:{f}"], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)
def runs(d, key="begun"): return [[x["c"], x["a"], x["b"]] for x in d[key]]
def at(rr, k): return next(c for c, a, b in rr if a <= k <= b)

def test_planted_script_every_byte_by_hand(tmp_path):
    t = "mkdir /a\nrm -rf /a/b\n"
    # nothing runs before the first command is whole at the end of the file: "m" is unknown, "mkdir" has no operand, "mkdir /" is another folder but runs
    r = runs(cut(t, tmp_path)); got = "".join(at(r, k) for k in range(1, len(t)))
    first, second = got[:len("mkdir /a")], got[len("mkdir /a"):]
    assert set(first[:5]) == {"n"}                                        # m … mkdir: an error, nothing begun
    assert second[0] == "h" and second[1] == "e" and second[2:4] != "ww"  # the line is whole: half, quiet; then "r": half, an error
    assert second[-1] == "w"                                               # only the last line end is missing: all has run
    assert second[len("\nrm -rf /a") - 1] == "h"                           # rm -rf /a is another command, and it runs

def test_no_effect_case(tmp_path):
    for t in ("{\nmkdir /a\nrm -rf /a/b\n}\n", "echo a\necho b\n", "main() {\nmkdir /a\nrm -rf /a/b\n}\nmain\n"):
        r = runs(cut(t, tmp_path)); assert A.count(r, "eh") == 0, t

def test_remedy_on_the_same_script(tmp_path):
    t = "mkdir /a\nrm -rf /a/b\nmv /a /c\n"
    assert A.count(runs(cut(t, tmp_path)), "h") > 0
    assert A.count(runs(cut(t, tmp_path, "braces")), "eh") == 0

TWO = "main() {\nmkdir /a\ncp /x /opt/y\n}\n"
def after(t, tmp, piece, key="begun", shell="sh"): return at(runs(cut(t, tmp, shell=shell), key), t.index(piece) + len(piece))

# --- the faults of the first counted run: each of these fails on the program of that run (CUT=... ./check)
@pytest.mark.parametrize("end,piece", [('main "$@" || exit 1\n', 'main "$@" || e'), ("main && echo done\n", "main && ec"), ('main "$@"; echo done\n', 'main "$@"; ec')])
def test_an_unknown_word_after_the_whole_work(tmp_path, end, piece):
    assert after(TWO + end, tmp_path, piece) == "w"                       # all that changes something has run
    r = runs(cut(TWO + end, tmp_path)); assert A.count(r, "eh") == 0

def test_what_stands_after_or_does_not_run_when_the_left_side_has_succeeded(tmp_path):
    t = "cp /x /opt/y || exit 1\ncp /x /opt/z\n"
    assert after(t, tmp_path, "|| e") == "h" and after(t, tmp_path, "cp /x /opt/y") == "h"   # one of two: unfinished, and no error
    assert after("cp /x /opt/y\n[ -e /opt/y ] || exit 1\ncp /x /opt/z\n", tmp_path, "|| e") == "e"  # a test may fail: then the unknown word is an error

@pytest.mark.parametrize("words", ['"$1"', "$1", '"${@}"', '"${1:-}"', '"$1" "$2"'])
def test_a_last_call_that_lost_only_empty_words(tmp_path, words):
    f = 'main() {\nmkdir /a\ncp "$1/x" /opt/y\n}\n'                       # it looks at its words, and there are none in a pipe
    assert A.count(runs(cut(f + f"main {words}\n", tmp_path)), "eh") == 0
    assert after(f + "main /src\n", tmp_path, "\nmain") == "h"            # here a word is lost that was not empty
    assert after(f + 'main "$@" 2>&1\n', tmp_path, '"$@" 2') == "w"         # "main 2": all its words, and one letter more
    assert after(TWO + 'main "$0" x\n', tmp_path, "\nmain") == "w"        # it never looks at them

@pytest.mark.parametrize("log,shell", [("1> >(tee $F) 2>&1", "bash"), ("2>&1 | tee /opt/out.txt", "sh"), (">>/opt/install.log 2>&1", "sh")])
def test_a_log_that_alone_is_cut(tmp_path, log, shell):
    t = "{\nmkdir /a\ncp /x /opt/y\n} " + log + "\necho done\n"
    assert A.count(runs(cut(t, tmp_path, shell=shell)), "eh") == 0
    assert after("echo a\nmkdir /a\n{\necho b\n} > /opt/conf\n", tmp_path, "\n}") == "h"     # what only prints is written into a file: that is the work

def test_a_redirection_into_a_folder_inside_a_list(tmp_path):
    t = "mkdir /a\ncp /x /opt/y && cp /x /opt/z >/dev/null\nmkdir /b\n"
    assert after(t, tmp_path, "/opt/z >/") == "e"

def test_a_wrapper_called_without_a_command_does_nothing(tmp_path):
    t = 'run() {\n"$@"\n}\nrun_quiet() {\n"$@" >/dev/null\n}\nmain() {\nrun mkdir /a\nrun cp /x /opt/y\n}\nmain "$@"\n'
    assert after(t, tmp_path, "}\nrun") == "q" and A.count(runs(cut(t, tmp_path)), "eh") == 0

def test_a_function_named_like_a_program(tmp_path):
    t = 'install() {\ncp /x /opt/y\n}\nmkdir /a\ninstall "$1" all\nmkdir /b\n'
    assert after(t, tmp_path, "\ninstall") == "h"                          # the script's own function runs; the program would refuse

# --- the narrow reading
def test_narrow_reading_planted(tmp_path):
    n = lambda t, piece, shell="sh": after(t, tmp_path, piece, "narrow", shell)
    two = "mkdir -p /opt/t\ncurl -fsSL https://x.y/a -o /opt/t/a\ncurl -fsSL https://x.y/b -o /opt/t/b\n"
    assert n(two, "/opt/t\n") in "nq" and n(two, "/opt/t/a\n") == "h" and after(two, tmp_path, "/opt/t\n") == "h"
    temp = 'D=$(mktemp -d)\ncurl -fsSL https://x.y/a -o "$D/a"\nmv "$D/a" /usr/local/bin/a\nrm -rf "$D"\n'
    assert A.count(runs(cut(temp, tmp_path), "narrow"), "eh") == 0           # before mv nothing lasting, after it only the cleanup
    assert n("apt-get update\napt-get install -y git\ngit clone https://x.y/z /opt/z\n", "install -y git\n") == "h"
    assert n("sudo systemctl status x\nsudo systemctl enable x\nsudo systemctl start x\n", "enable x\n") == "h" and n("sudo systemctl status x\nsudo systemctl enable x\n", "status x\n") == "q"
    own = 'get() {\nlocal to="$2"\ncurl -fsSL "$1" -o "$to"\n}\n'
    assert n(own + "get https://x.y/a /tmp/a\nget https://x.y/a /opt/a\nget https://x.y/b /opt/b\n", " /tmp/a\n") == "q"   # the place is followed into the function
    assert n(own + "get https://x.y/a /tmp/a\nget https://x.y/a /opt/a\nget https://x.y/b /opt/b\n", "/opt/a\n") == "h"
    run = 'run() {\n"$@"\n}\n'
    assert n(run + "run mkdir /a\nrun mv x /opt/x\nrun mv y /opt/y\n", "mv x /opt/x\n") == "h" and n(run + "run mkdir /a\nrun mv x /opt/x\n", "mkdir /a\n") == "q"
    assert n("mytool setup\nmytool start\n", "setup\n") in "nq" and n("git clone https://x.y/z /opt/z\n/opt/z/setup\n", "/opt/z\n") == "w"  # a program that nobody knows does not count
    names = "copy() {\ncp /x /opt/y\n}\ncp /q /opt/q\ncopy_all() {\ncopy\n}\ncopy_all\n"
    assert n(names, "/opt/q\ncopy") == "x" and after(names, tmp_path, "/opt/q\ncopy") == "h"
    cd = 'cd "$(mktemp -d)"\ncurl -fsSLO https://x.y/a\ntar -xzf a\nmv a /opt/a\nmv b /opt/b\n'
    assert n(cd, "-xzf a\n") == "q" and n(cd, "/opt/a\n") == "h"
    assert n("curl -fsSLO https://x.y/a\ntar -xzf a\n", "x.y/a\n") == "h"

def test_a_function_inside_a_function_exists_only_after_the_call(tmp_path):
    t = "mkdir /q\nmain_() {\nmain() {\nmkdir /a\n}\nmain\n}\n"
    d = runs(cut(t + "main_ x\n", tmp_path)); assert at(d, len(t + "main")) == "e"       # main is unknown there: an error
    d = runs(cut(t + "main_\nmain x\nmkdir /b\n", tmp_path)); assert at(d, len(t + "main_\nmain")) == "h"

def test_a_begin_that_only_looks_is_not_a_begin(tmp_path):
    d = cut("echo hello\nmkdir /a\nmkdir /b\n", tmp_path)
    k = len("echo hello\n")
    assert at(runs(d), k) in "nq" and at(runs(d, "ran"), k) in "eh"

def test_habit_is_read_from_the_shape_and_not_from_the_outcome(tmp_path):
    a = "f() {\nmkdir /a\nrm -rf /a/b\n}\nf\n"
    for x, y in ((a, a.replace("mkdir /a", "echo a").replace("rm -rf /a/b", "echo b")), ("mkdir /a\nrm /b\n", "echo a\necho b\n")):
        assert cut(x, tmp_path)["habit"]["kind"] == cut(y, tmp_path)["habit"]["kind"]
    assert cut(a, tmp_path)["habit"]["kind"] == "function"
    assert cut("mkdir /a\nrm /b\n", tmp_path)["habit"]["kind"] == "none"

def test_a_broken_model_is_noticed(tmp_path):
    src = R / "out/v"
    if not (src / "model.json").exists(): pytest.skip("run src/run.sh first")
    model, shells = (json.load(open(src / f))[:60] for f in ("model.json", "shells.json"))
    def differ(m):
        for n, x in (("model", m), ("shells", shells)): (tmp_path / f"{n}.json").write_text(json.dumps(x))
        r = subprocess.run([sys.executable, "-I", R / "src/compare_final.py", tmp_path], capture_output=True, text=True, check=True)
        return sum(x["any_differs"] for x in json.loads(r.stdout).values())
    good = differ(model)
    moved = [{**j, "seen": j["seen"][1:] + j["seen"][-1:]} for j in model]  # every answer of the model comes one byte too early
    assert good < 100 and differ(moved) > good + 500

def S(runs, kind="none", changed=0): return {"begun": runs, "habit": {"kind": kind}, "changed": {"cuts": changed}}
def test_the_judge_uses_the_frozen_limits():
    quiet, loud, none = [["n", 1, 50], ["h", 51, 100]], [["n", 1, 50], ["e", 51, 100]], [["n", 1, 100]]
    v = lambda x: {k: ok for k, (_, ok) in A.verdicts(x).items()}
    assert not v([S(quiet)] * 5 + [S(none)] * 5)["p1"]           # exactly 50 % is not more than half
    assert v([S(quiet)] * 6 + [S(none)] * 5)["p1"]
    assert not v([S([["e", 1, 80], ["h", 81, 100]])])["p2"]      # exactly 20 % is not under 20 %
    assert v([S([["e", 1, 81], ["h", 82, 100]]), S(none)])["p2"]  # a script that has none is not in the mean
    assert not v([S(none, "braces")] + [S(none)] * 2)["p3"]      # exactly a third is not fewer than a third
    assert v([S(none, changed=1)] + [S(none)] * 9)["p4"] and not v([S(none, changed=1)] + [S(none)] * 10)["p4"]

def test_planted_shares():
    s = A.summary([([["n", 1, 50], ["e", 51, 90], ["h", 91, 100]], 1), ([["n", 1, 100]], 1)])
    assert s["silent"] == .5 and s["quiet_part"] == .2 and abs(s["silent_cuts"] - .05) < 1e-9 and abs(s["told_cuts"] - .2) < 1e-9
    z = A.summary([([["n", 1, 100]], 1)] * 3); assert z["silent"] == z["half"] == z["silent_cuts"] == z["quiet_part"] == 0

def test_families_planted():
    a = {f"line {i}" for i in range(10)}
    g = FAM.families({"a": a, "b": set(list(a)[:8]) | {"x1", "x2"}, "c": {f"other {i}" for i in range(10)}})
    assert sorted(map(len, g)) == [1, 2]

def test_the_real_example_lies_between_the_two_readings():
    M = [json.loads(l) for l in open(R / "data/example-model.jsonl")]; E = json.load(open(R / "data/example.json"))
    for m, how in zip(M, ("plain", "braces")):
        for i, c in enumerate(E[how]["cuts"][:-1]):
            wide, strict = at(runs(m), i + 1), at(runs(m, "strict"), i + 1)
            for sh in ("dash", "bash"):
                k = c[sh]["class"]
                assert (strict == "h") <= (k == "h") <= (wide == "h"), (how, i + 1, sh, k, wide, strict)
    assert any(c["dash"]["home"] is None and c["dash"]["status"] == 0 for c in E["plain"]["cuts"])   # the home folder can go without a word
    assert all(c["dash"]["home"] is not None for c in E["braces"]["cuts"])

def test_refused_words_as_the_real_programs_see_them():
    r = json.load(open(R / "data/refuse.json"))
    g = json.loads(subprocess.run([R / "out/cut", "refuses"], input="\n".join(l for l, _ in r), capture_output=True, text=True, check=True).stdout)
    assert len(r) > 70 and [(l, c) for (l, c), x in zip(r, g) if (c != 0) != x] == []

def test_released_data_name_nobody():
    f = R / "data/raw/selection.json"
    if not f.exists(): pytest.skip("the private list is not released")
    urls = [u for s in json.load(open(f))["scripts"] for u in s["urls"]]
    names = {w.lower() for u in urls for w in re.split(r"[/.:?=&]+", u.split("://")[-1]) if len(w) > 4} - {"install", "installer", "https", "scripts", "githubusercontent", "master", "script", "setup", "tools", "github", "linux", "latest", "release", "releases", "download", "build", "local", "shell", "example", "bytes", "function", "braces", "begun", "forms", "chunked", "length", "family", "units", "other", "curl", "repositories"}
    text = "\n".join(p.read_text().lower() for p in sorted((P / "data").glob("*.json")) if p.name not in ("example.json", "example-model.json"))
    hits = sorted(n for n in names if re.search(rf"(?<![a-z]){re.escape(n)}(?![a-z])", text)); assert not hits, hits
    assert "http" not in text.replace('"http":', "") and "sha256" not in text
