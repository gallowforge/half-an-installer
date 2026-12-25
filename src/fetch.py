"""Fetches every address once, as a reader's curl would, and stores the text as data. Nothing is run. Resumes. -> data/raw/fetch/ID.{body,head,json}"""
import concurrent.futures as cf, hashlib, json, pathlib, subprocess, datetime as dt
D = pathlib.Path("data/raw/fetch"); D.mkdir(parents=True, exist_ok=True)
rows = json.load(open("data/raw/found.json"))["commands"]
urls = sorted({r["url"] for r in rows if not r["left_out"]})
def one(u):
    i = hashlib.sha256(u.encode()).hexdigest()[:16]; j = D / f"{i}.json"
    if j.exists(): return
    full = u if u.startswith("http") else "http://" + u  # what curl makes of an address without a scheme
    r = subprocess.run(["curl", "-sSL", "--globoff", "--proto", "=http,https", "--max-redirs", "10", "--max-time", "30", "--max-filesize", "5000000", "-D", str(D / f"{i}.head"), "-o", str(D / f"{i}.body"),
                        "-w", "%{json}", "--url", full], capture_output=True, text=True)
    try: w = json.loads(r.stdout)
    except json.JSONDecodeError: w = {}
    b = (D / f"{i}.body").read_bytes() if (D / f"{i}.body").exists() else b""
    json.dump({"url": u, "at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"), "curl": r.returncode, "says": r.stderr.strip()[:200], "status": w.get("http_code"), "http": w.get("http_version"), "final": w.get("url_effective"),
               "type": w.get("content_type"), "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}, open(j, "w"))
with cf.ThreadPoolExecutor(8) as ex: list(ex.map(one, urls))
print(len(urls), "addresses fetched once")
