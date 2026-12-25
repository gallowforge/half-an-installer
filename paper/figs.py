"""The two figures of this paper, drawn with the canvas, the colours and the type of paper-kit. The kit itself is not changed: build.py adds them to its list."""
import json
from html import escape
from kit.figures import theme as T
from kit.figures.canvas import Canvas, text_width, wrap, n2
from kit.figures.parts import need

L, S, N, B = T.SIZE["label"], T.SIZE["small"], T.SIZE["name"], T.SIZE["big"]
FILL = {"calm": "quiet", "told": "trace", "silent": "alert", "done": "surface"}  # done is the bare ground with a line round it: it stays apart without colour


def swatch(c, x, y, style):
    if style == "done":
        c.rect(x + .5, y + .5, 12, 10, "surface", stroke="line2")
    else:
        c.rect(x, y, 13, 11, FILL[style])
    return 19


def key(c, d, y):
    """The four states, each in words."""
    x = 0
    for k in ("calm", "told", "silent", "done"):
        lines = wrap(d["key"][k], c.w - 24, L, 600 if k == "silent" else 500)
        w = max(text_width(t, L, 600 if k == "silent" else 500) for t in lines)
        if x and x + 19 + w > c.w:
            x, y = 0, y + 18
        swatch(c, x, y, k)
        for q, t in enumerate(lines):
            c.text(x + 19, y + 9.6 + 14 * q, t, weight=600 if k == "silent" else 500)
        y += 14 * (len(lines) - 1)
        x += 19 + w + 22
    return y + 24


def bars(c: Canvas, d: dict):
    """One bar for each script, first byte left, last byte right, coloured at every byte by what a cut there leaves behind."""
    need(d["rows"], "no scripts")
    y = key(c, d, 2)
    groups, n = d["groups"], len(d["rows"])
    side = 0 if c.narrow else 158
    w = c.w - side - (0 if c.narrow else 16)
    pitch = d["pitch_narrow"] if c.narrow else d["pitch"]
    c.text(0, y + 8, "first byte", "small", color="muted")
    c.text(w, y + 8, "last byte", "small", color="muted", anchor="end")
    if w > 420:
        c.text(w / 2, y + 8, d["axis"], "small", color="muted", anchor="middle")
    y += 15
    c.bars_at = []
    i, low = 0, 0
    for g in groups:
        rows = d["rows"][i:i + g["n"]]
        if c.narrow:
            y += 5
            a = c.text(0, y + 13, f'{g["n"]:,}', B, 600, "alert" if g.get("strong") is True else "ink")
            for t in wrap(g["says"], c.w - a - 8, L, 500):
                c.text(a + 8, y + 12, t, weight=500)
                y += 14
            y += 8
        top, h = y, pitch * len(rows)
        c.rect(0, top, w, h, FILL["calm"])
        for style, cls in (("done", 3), ("told", 1), ("silent", 2)):
            p = []
            for q, r in enumerate(rows):
                last = None
                for k, a, b in r["runs"]:
                    if k != cls:
                        continue
                    xa, xb = round(a * w, 1), round(b * w, 1)
                    if xb <= xa:
                        xb = xa + .1
                    if last and xa <= last[1]:
                        last[1] = max(last[1], xb)
                        continue
                    if last:
                        p.append((q, *last))
                    last = [xa, xb]
                if last:
                    p.append((q, *last))
            if p:
                c.raw(f'<path d="{"".join(f"M{n2(a)} {n2(top + q * pitch)}h{n2(b - a)}v{n2(pitch)}h-{n2(b - a)}z" for q, a, b in p)}" {c.paint(fill=FILL[style])}/>')
        c.rect(.25, top - .25, w - .5, h + .5, "none", stroke="line2", width=.7)  # so that "all done", which is bare, still ends somewhere
        c.bars_at.append((top, pitch, len(rows), w))
        if not c.narrow:
            x = w + 16
            yy = max(low, top + min(max(h / 2 - 34, 14), max(14, h / 2 - 34)) if h > 90 else top + 12)
            c.line(w + 7, top + 1, w + 7, top + h - 1, "alert" if g.get("strong") else "line2", 2)
            c.text(x, yy + 4, f'{g["n"]:,}', 24, 600, "alert" if g.get("strong") is True else "ink")
            c.text(x + text_width(f'{g["n"]:,}', 24, 600) + 5, yy + 4, f"of {n:,}", color="muted")
            for q, t in enumerate(wrap(g["says"], side - 2, L, 500)):
                c.text(x, yy + 22 + 14.5 * q, t, weight=500)
            low = yy + 22 + 14.5 * q + 29
        y = top + h + (7 if c.narrow else 5)
        i += g["n"]
    y += 6
    for t in wrap(d["unit"], c.w, S):
        c.text(0, y + 8, t, "small", color="muted")
        y += 13.5
    c.h = y + 4


def textmap(c: Canvas, d: dict):
    """A small script, letter by letter: the ground behind each letter says what a cut right after it leaves behind."""
    y0 = key(c, d, 2) + 2
    px = 10.5
    cw = text_width("0", px, 400, True)
    two = not c.narrow
    pw = (c.w - 24) / 2 if two else c.w
    ends = []
    y = y0
    for j, p in enumerate(d["panels"]):
        x0 = j * (pw + 24) if two else 0
        y = y0 if two else (ends[-1] + 14 if ends else y0)
        c.text(x0, y + 10, p["name"], "name", 600)
        for q, t in enumerate(wrap(p["says"], pw, L)):
            c.text(x0, y + 26 + 14.5 * q, t, color="body")
        y += 26 + 14.5 * q + 12
        lh = 17
        for line, cls in p["lines"]:
            need((len(line) + 1) * cw <= pw + 1, f"a line is too long: {line}")
            a = 0
            while a < len(cls):  # neighbours of one colour are one piece of ground
                b = a
                while b < len(cls) and cls[b] == cls[a]:
                    b += 1
                c.rect(x0 + a * cw, y, (b - a) * cw, lh - 1, FILL[d["cls"][cls[a]]], opacity=1)
                a = b
            # words that stand on a strong ground are light
            a = 0
            while a < len(line):
                b = a
                while b < len(line) and d["cls"][cls[b]] == d["cls"][cls[a]]:
                    b += 1
                if line[a:b].strip():
                    c.text(x0 + a * cw, y + 11.6, line[a:b], px, 500, "ink" if d["cls"][cls[a]] in ("calm", "done") else "surface", mono=True)
                    c.out[-1] = c.out[-1].replace(f'x="{n2(x0 + a * cw)}"', 'x="' + " ".join(n2(x0 + q * cw) for q in range(a, b)) + '"', 1)  # every letter stands on its own ground
                a = b
            y += lh
        if p.get("notes"):
            y += 8
            for note in p["notes"]:
                for q, t in enumerate(wrap(note, pw, L)):
                    c.text(x0, y + 10, t, color="body", weight=500 if q == 0 else 400)
                    y += 14.5
                y += 4
        ends.append(y)
    y = max(ends) + 6
    for t in wrap(d["unit"], c.w, S):
        c.text(0, y + 8, t, "small", color="muted")
        y += 13.5
    c.h = y + 4


def table(kind, d):
    if kind == "bars":
        return ["Script", "Bytes", "Shell", "Nothing begun", "All done", "Unfinished, error shown", "Unfinished, no error", "The same, narrow rule"], [
            [r["id"], f'{r["bytes"]:,}', r["shell"], *(f"{100 * s:.1f}%" for s in r["share"])] for r in d["rows"]]
    says = {"calm": "nothing begun", "told": "unfinished, error shown", "silent": "unfinished, no error", "done": "all done"}
    return ["Version", "Line", "Cuts in this line, and what they leave behind"], [
        [p["name"], l, ", ".join(f"{sum(d['cls'][x] == k for x in cl)} {v}" for k, v in says.items() if any(d["cls"][x] == k for x in cl))] for p in d["panels"] for l, cl in p["lines"]]


# ------------------------------------------------------------------ the web page: put a cut into a bar
def widget(f):
    d = f.data
    if f.spec["kind"] == "bars":
        load = {"rows": [[r["id"], r["bytes"], r["shell"], r["raw"], r["narrow"]] for r in d["rows"]], "words": d["words"], "first": d["first"],
                "at": {m: [list(map(lambda v: round(v, 3), b)) for b in f.canvas(w, "web").bars_at] for m, w in (("w", T.WIDE), ("n", T.NARROW))}}
        body = ('<div class="cut" data-kind="bars"><p class="cut-h">Put a cut into a bar</p><label>Script<input type="range" class="r-s" min="0" value="0"></label>'
                '<label>Cut after byte<input type="range" class="r-k" min="1" value="1"></label><svg class="cut-bar" viewBox="0 0 1000 26" preserveAspectRatio="none" aria-hidden="true"></svg><p class="cut-w" role="status"></p><p class="cut-r"></p></div>')
    else:
        load = {"text": d["example"]["text"], "cuts": d["example"]["cuts"], "first": d["example"]["first"]}
        body = ('<div class="cut" data-kind="text"><p class="cut-h">Cut it yourself</p><label>Cut after byte<input type="range" class="r-k" min="1" value="1"></label>'
                '<pre class="cut-t"></pre><p class="cut-w" role="status"></p><div class="cut-2"><div><p class="cut-l">Commands that ran</p><pre class="cut-c"></pre></div><div><p class="cut-l">Files in the home folder afterwards</p><pre class="cut-f"></pre></div></div></div>')
    return body[:-6] + f'<script type="application/json">{json.dumps(load, separators=(",", ":"), ensure_ascii=False).replace("<", chr(92) + "u003c")}</script></div>'


CSS = """
.cut{margin-top:20px;padding:14px 16px;border:1px solid var(--line-2);border-radius:12px;background:var(--bg-1);font-size:14.5px;line-height:1.5}
html:not(.js) .cut{display:none}
.cut-h{color:var(--ink);font-weight:600;font-size:16px}
.cut label{display:grid;grid-template-columns:minmax(0,1fr);margin-top:8px;color:var(--muted);font-size:13.5px}
.cut input{width:100%;height:44px;margin:0;accent-color:var(--ink);cursor:pointer}
.cut-bar{display:block;width:100%;height:26px;border-radius:3px;background:var(--k-quiet);box-shadow:0 0 0 1px var(--k-line2)}
.cut-w{margin-top:10px;color:var(--ink);font-weight:560;min-height:3em}
.cut-w b{color:var(--k-alert);font-weight:600}
.cut-r,.cut-l{color:var(--muted);font-variant-numeric:tabular-nums}
.cut-l{margin-top:8px}
.cut pre{margin:6px 0 0;padding:10px 12px;border-radius:8px;background:var(--bg);font:400 12.5px/1.6 var(--mono);white-space:pre-wrap;overflow-wrap:anywhere;color:var(--ink);font-variant-ligatures:none}
.cut-t i{font-style:normal;color:var(--muted);opacity:.55}
.cut-t u{text-decoration:none;border-left:3px solid var(--k-alert);margin-left:1px}
.cut-c,.cut-f{min-height:10.4em}
@media (min-width:640px){.cut-2{display:grid;grid-template-columns:3fr 2fr;gap:14px}}
.plot.aim{cursor:crosshair;touch-action:pan-y;position:relative}
.plot .aim-m{position:absolute;width:3px;background:var(--ink);pointer-events:none;border-radius:1px}
@media (min-width:1100px){.large.fig .cut{margin-top:28px}}
"""
JS = r"""
(function(){
document.querySelectorAll('.cut').forEach(function(box){
  var d=JSON.parse(box.querySelector('script').textContent),q=function(s){return box.querySelector(s)},fig=box.closest('figure'),plot=fig.querySelector('.plot');
  var fmt=function(n){return n.toLocaleString('en-US')},rk=q('.r-k'),w=q('.cut-w');
  if(box.dataset.kind==='text'){
    var show=function(){var k=+rk.value,c=d.cuts[k-1],t=d.text;
      q('.cut-t').textContent='';q('.cut-t').append(t.slice(0,k),document.createElement('u'));var i=document.createElement('i');i.textContent=t.slice(k);q('.cut-t').append(i);
      q('.cut-c').textContent=c[0].map(function(r){return r[1]+(r[0]?'   (failed)':'')}).join('\n')||'none';
      q('.cut-f').textContent=c[3]?c[3].join('\n'):'the home folder is gone';
      w.innerHTML='';var b=document.createElement(c[4]==='h'?'b':'span');b.textContent=c[1]?'Reported: '+(c[2]||'nothing, but the status is '+c[1]):c[4]==='h'?'Nothing is reported. A part has run.':'Nothing is reported.';w.append(b);
      rk.setAttribute('aria-valuetext','byte '+k+' of '+t.length+'. '+w.textContent)};
    rk.max=d.text.length;rk.value=d.first;rk.addEventListener('input',show);show();return}
  var rs=q('.r-s'),mark=document.createElement('span'),bar=q('.cut-bar'),cur=-1;mark.className='aim-m';plot.classList.add('aim');plot.appendChild(mark);
  var col={n:'quiet',q:'quiet',w:'surface',e:'trace',h:'alert'};
  var place=function(){var svg=[].filter.call(plot.querySelectorAll('svg'),function(s){return s.getBoundingClientRect().width})[0];if(!svg)return;
    var m=svg.classList.contains('w')?'w':'n',r=svg.getBoundingClientRect(),o=plot.getBoundingClientRect(),z=r.width/svg.viewBox.baseVal.width;return{m:m,r:r,o:o,z:z}};
  var draw=function(){var i=+rs.value,row=d.rows[i];if(i!==cur){cur=i;rk.max=row[1]-1;if(+rk.value>row[1]-1)rk.value=row[1]-1;
      bar.innerHTML=row[3].map(function(u){return '<rect x="'+((u[1]-1)/(row[1]-1)*1000)+'" width="'+Math.max(.6,(u[2]-u[1]+1)/(row[1]-1)*1000)+'" height="26" style="fill:var(--k-'+col[u[0]]+')"/>'}).join('')+'<rect class="c" width="3" height="26" style="fill:var(--ink)"/>'}
    var k=+rk.value,u=row[3].find(function(u){return u[1]<=k&&k<=u[2]});
    bar.querySelector('.c').setAttribute('x',(k-1)/(row[1]-1)*997);
    w.innerHTML='';var b=document.createElement(u[0]==='h'?'b':'span');b.textContent=d.words[u[0]]+(u[0]==='h'?(row[4].some(function(v){return v[0]<=k&&k<=v[1]})?d.words.narrow:d.words.wide):'');w.append(b);
    q('.cut-r').textContent='Script '+(i+1)+' of '+d.rows.length+', told to '+row[2]+'. Cut after byte '+fmt(k)+' of '+fmt(row[1])+'. The same for every cut from '+fmt(u[1])+' to '+fmt(u[2])+'.';
    rs.setAttribute('aria-valuetext','script '+(i+1)+' of '+d.rows.length);rk.setAttribute('aria-valuetext','byte '+k+'. '+w.textContent);
    var p=place(),j=0,n=i;if(!p)return;while(n>=d.at[p.m][j][2]){n-=d.at[p.m][j][2];j++}var g=d.at[p.m][j];
    mark.style.left=(p.r.left-p.o.left+(k-1)/(row[1]-1)*g[3]*p.z-1.5)+'px';mark.style.top=(p.r.top-p.o.top+(g[0]+n*g[1])*p.z-7)+'px';mark.style.height=(g[1]*p.z+14)+'px'};
  var aim=function(e){var p=place(),x=(e.clientX-p.r.left)/p.z,y=(e.clientY-p.r.top)/p.z,i=0;for(var j=0;j<d.at[p.m].length;j++){var g=d.at[p.m][j];
      if(y>=g[0]&&y<g[0]+g[1]*g[2]&&x>=0&&x<=g[3]){i+=Math.floor((y-g[0])/g[1]);rs.value=i;cur=-1;rk.max=d.rows[i][1]-1;rk.value=1+Math.round(x/g[3]*(d.rows[i][1]-2));draw();return}i+=g[2]}};
  var held=false;plot.addEventListener('pointerdown',function(e){held=true;aim(e)});plot.addEventListener('pointermove',function(e){if(e.pointerType==='mouse'||held)aim(e)});
  ['pointerup','pointercancel','pointerleave'].forEach(function(n){plot.addEventListener(n,function(){held=false})});
  rs.max=d.rows.length-1;rs.value=d.first[0];rk.max=d.rows[d.first[0]][1]-1;rk.value=d.first[1];rs.addEventListener('input',draw);rk.addEventListener('input',draw);addEventListener('resize',draw);draw();if(document.fonts)document.fonts.ready.then(draw);
});})();
"""


def social(c, d, x, y, w, h):
    """The bars themselves, all of them, and the count that the paper is about."""
    a = c.text(x, y + 60, f'{sum(g["n"] for g in d["groups"] if g.get("strong")):,}', 78, 600, "alert")
    c.text(x + a + 16, y + 30, f'of {len(d["rows"]):,} {d["social_of"]}', 27, 600)
    c.text(x + a + 16, y + 60, d["social"], 27, 500, color="body")
    y, h = y + 88, h - 88
    p = h / len(d["rows"])
    c.rect(x, y, w, h, "quiet")
    for style, cls in (("surface", 3), ("trace", 1), ("alert", 2)):
        c.raw('<path d="' + "".join(f"M{n2(x + a * w)} {n2(y + q * p)}h{n2(max((b - a) * w, .2))}v{n2(p)}h-{n2(max((b - a) * w, .2))}z" for q, r in enumerate(d["rows"]) for k, a, b in r["runs"] if k == cls) + f'" {c.paint(fill=style)}/>')
