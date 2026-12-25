"""Inside the sandbox: does the real program refuse these words? Every command of FILERS, and curl and wget, with too few words, with an option that
waits for its value, and with enough. Files x, y and the folders d, e exist. Prints JSON: [line, exit number]."""
import json, os, shutil, subprocess, tempfile
assert os.environ.get("CUT_SANDBOX") == "yes"
L = """rm|rm -r|rm -f|rm x|rmdir|rmdir e|mv|mv x|mv x d|mv -t d|mv -t d x|mv -f x|cp|cp x|cp -r d|cp x z|ln|ln -s|ln -s /a/b|mkdir|mkdir -p|mkdir -m|mkdir -m 755|mkdir -p q/r|install|install x|install -m|install -m 755|install -m 755 x|install -m 755 x z|install -d|install -d q|touch|touch z|touch -d|chmod|chmod 755|chmod +x|chmod 755 x|chown|chown 0|chgrp|chgrp 0|truncate|truncate -s|truncate -s 0|truncate -s 0 x|unlink|unlink x|shred|shred x|tar|tar -xzf|tar -xzf t.tgz|tar -xzf t.tgz -C|tar -xzf t.tgz -C d|tar xzf|tar xzf t.tgz|tar xzf t.tgz -C|tar -C|tar -C d|tar -x -f t.tgz|tar -zxvf t.tgz --strip-components|tar --extract --file t.tgz|unzip x -d|curl|curl -fsSL|curl -o|curl -o z|curl -o z file:///etc -H|curl -fsSL file://$PWD/x|curl -fsSL file://$PWD/x -o|curl -fsSL file://$PWD/x -o z|curl -fsSLo z file://$PWD/x|curl --retry 3|curl --retry 3 -o z file://$PWD/x|wget|wget -q|wget -O|wget -O z|rsync -a""".split("|")
out = []
for l in L:
    if not shutil.which(l.split()[0]): continue
    w = tempfile.mkdtemp()
    subprocess.run("echo a >x; echo b >y; mkdir d e; tar -czf t.tgz y", shell=True, cwd=w, check=True)
    r = subprocess.run(["/bin/sh", "-c", l], cwd=w, stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
    out.append([l, r.returncode])
print(json.dumps(out))
