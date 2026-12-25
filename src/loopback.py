"""Runs inside the sandbox only (./box python3 -I /x/src/loopback.py). A server on 127.0.0.1 closes the connection early; the client is curl with a real shell.
The served script holds only marker commands. Prints JSON."""
import json, os, socket, ssl, subprocess, tempfile, threading, time
assert os.environ.get("CUT_SANDBOX") == "yes"
W = tempfile.mkdtemp(); LOG = f"{W}/log"; os.chdir(W)
SH = {"dash": "/x/sh/dash_0.5.12-12/usr/bin/dash", "bash": "/x/sh/bash_5.2.37-2+b11/usr/bin/bash"}
BODY = b"".join(b"mark %d\n" % i for i in range(1, 7)); CUT = BODY.index(b"mark 4") + 6  # "mark 4" whole, its newline missing
open("c.cnf", "w").write("[req]\ndistinguished_name=d\nx509_extensions=v\nprompt=no\n[d]\nCN=127.0.0.1\n[v]\nsubjectAltName=IP:127.0.0.1\n")
subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "k.pem", "-out", "c.pem", "-days", "2", "-config", "c.cnf"], check=True, capture_output=True)
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain("c.pem", "k.pem")

def head(kind, n): return b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nConnection: close\r\n" + {"length": b"Content-Length: %d\r\n" % n, "chunked": b"Transfer-Encoding: chunked\r\n", "none": b""}[kind] + b"\r\n"

def serve(kind, tls, body, cut, wait_for_log=False, note=None):
    s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(4)
    def one():
        c, _ = s.accept()
        if tls: c = ctx.wrap_socket(c, server_side=True)
        while b"\r\n\r\n" not in c.recv(4096): pass
        part = body[:cut]
        c.sendall(head(kind, len(body)) + (b"%x\r\n%s\r\n" % (len(part), part) if kind == "chunked" else part))
        if wait_for_log:  # the connection stays open until a command of the script has run
            t = time.time()
            while time.time() - t < 5 and not (os.path.exists(LOG) and os.path.getsize(LOG)): time.sleep(.01)
            note["ran_while_open"] = os.path.exists(LOG) and os.path.getsize(LOG) > 0
        if kind == "chunked" and cut >= len(body): c.sendall(b"0\r\n\r\n")
        if tls:
            try: c.unwrap()   # an orderly end of the encryption, although the content is not complete
            except (OSError, ssl.SSLError): pass
        c.close()
    threading.Thread(target=one, daemon=True).start()
    return f"{'https' if tls else 'http'}://127.0.0.1:{s.getsockname()[1]}/i.sh"

FORMS = {
    "pipe": 'curl {o} {u} | {sh}; e=("${{PIPESTATUS[@]}}"); echo "${{e[0]}} ${{e[1]}}" >&{fd}; (exit "${{e[1]}}")',
    "pipefail": 'set -o pipefail; curl {o} {u} | {sh}',
    "string": '{sh} -c "$(curl {o} {u})"',
    "subst": '{sh} <(curl {o} {u})',
    "file": 'curl {o} -o f.sh {u} && {sh} f.sh',
    "variable": 's=$(curl {o} {u}) && {sh} -c "$s"',
}
def client(form, shell, url, opts="-fsSL"):
    open(LOG, "w").close()
    r, w = os.pipe()
    cmd = FORMS[form].format(o=opts + " --cacert c.pem", u=url, sh=SH[shell], fd=w)
    p = subprocess.Popen([SH["bash"], "-c", cmd], pass_fds=(w,), env={"PATH": "/m:/usr/bin", "LOG": LOG}, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    os.close(w); err = p.communicate(timeout=20)[1].decode().replace(W, "").strip(); both = os.read(r, 99).decode().split(); os.close(r)
    return {"marks": [int(x) for x in open(LOG).read().split("\x1e") if x], "status": p.returncode, "curl": int(both[0]) if both else None, "says": err}

out = {"body_marks": 6, "cut_marks": 4, "forms": [], "whole": [], "records": []}
for tls in (False, True):
    for kind in ("length", "chunked", "none"):
        for form in FORMS:
            for shell in SH:
                out["forms"].append({"tls": tls, "kind": kind, "form": form, "shell": shell, **client(form, shell, serve(kind, tls, BODY, CUT))})
braced = b"{\n" + BODY + b"}\n"
for tls in (False, True):  # the same script in braces, in the forms that ran a part
    for kind in ("length", "chunked", "none"):
        for form in ("pipe", "string", "subst", "file"):
            for shell in SH: out.setdefault("braces", []).append({"tls": tls, "kind": kind, "form": form, "shell": shell, **client(form, shell, serve(kind, tls, braced, CUT + 2))})
for shell in SH:  # the cut inside the word "mark": the shell looks for a command "ma"
    out.setdefault("inside_a_word", []).append({"shell": shell, **client("pipe", shell, serve("length", False, BODY, CUT - 4))})
for form in FORMS:  # control: nothing is cut
    for shell in SH:
        out["whole"].append({"form": form, "shell": shell, **client(form, shell, serve("length", True, BODY, len(BODY)))})
long = BODY + b"# a comment\n" * 4000  # curl passes its output on in blocks: a short text waits for the end of the connection
for name, b, cut in (("short", BODY, CUT), ("long", long, 20000)):
    for shell in SH:
        n = {}; r = client("pipe", shell, serve("length", False, b, cut, True, n)); out.setdefault("while_open", []).append({"text": name, "sent": cut, "shell": shell, **r, **n})
r = client("pipe", "dash", serve("length", False, BODY, CUT), "-sL"); out["silent_flag"] = r

# TLS: a middle box lets only the first N bytes of the encrypted stream through. How much of a 40,000-byte text arrives?
big = b"#" * 39999 + b"\n"
def through(limit):
    up = serve("length", True, big, len(big)); port = int(up.split(":")[2].split("/")[0])
    s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(1)
    def mid():
        a, _ = s.accept(); b = socket.create_connection(("127.0.0.1", port)); left = limit
        def fwd():
            try:
                while d := a.recv(65536): b.sendall(d)
            except OSError: pass
        threading.Thread(target=fwd, daemon=True).start()
        while left > 0 and (d := b.recv(min(left, 65536))): a.sendall(d); left -= len(d)
        a.shutdown(socket.SHUT_RDWR); a.close(); b.close()
    threading.Thread(target=mid, daemon=True).start()
    p = subprocess.run(["curl", "-sS", "--http1.1", "--cacert", "c.pem", f"https://127.0.0.1:{s.getsockname()[1]}/i.sh"], capture_output=True, env={"PATH": "/usr/bin"})
    return {"passed": limit, "got": len(p.stdout), "curl": p.returncode}
out["records"] = [through(n) for n in range(2000, 44001, 1000)]
print(json.dumps(out, indent=0))
