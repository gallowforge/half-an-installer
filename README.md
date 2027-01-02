# Half an Installer

`curl … | sh` runs a script while it arrives. If the download stops early, a part has run. We took the scripts that the READMEs of the 10,000 most starred GitHub repositories hand to a shell, 494 distinct ones, and worked out for a cut after **every byte but the last** what the shell has run by then and whether it reports an error. None of them was run. (22 addresses of well-known installers that we had read before the plan are left out.)

**Read the paper:** [5 pages](public/half-an-installer.pdf). Preprint, not peer reviewed.

![298 of 494 scripts can stop unfinished while the shell reports no error](public/social.png)

## The answer

1. **298 of 494 scripts** can stop unfinished while the shell reports no error: something has been changed, something else is missing. One byte where that can happen is enough to be counted. In the middle case such bytes are 3.6% of the script, and in 12 of the 298 there is only one.
   **By a narrow rule it is 182:** something lasting is in place (a file, a package, a service, a repository), and another such thing is missing.
2. **Two lines close the gap:** a `{` before the script and a `}` after it. The shell must then read to the end before it runs anything. If the script begins with a `#!` line, the `{` goes after that line. If the script switches on `extglob` or sets an alias for its own use, test it: that can break inside braces.
3. If you run someone else's script, save it first: `curl -fsSLo i.sh URL && bash i.sh`, or `sh i.sh` if the project's own line says `sh`.

**The limits.** This is computed from the text of the scripts: it says what *may* happen, not what did. It assumes that commands succeed. It treats every byte but the last as a place where the download can stop. Over HTTPS that is not so: the text arrives in sealed blocks of up to 16,384 bytes, and 198 of the 298 scripts fit into one. The block sizes of the servers were not measured, and nothing here says how often a download breaks.

## Try it on your own script

```
./build.sh                      # once; needs Linux with systemd, Go and gcc
./try.py install.sh             # or: ./try.py install.sh bash
```

`try.py` needs Python 3.12 or later. It runs nothing of your script. It shows the lines where a cut would go unnoticed. For the small script in the paper, `./try.py src/example.sh.txt`:

```
example.sh.txt, read as sh: 204 bytes, 203 places to cut
unfinished, and the shell reports no error: 74
  of these by the narrow rule:              14
unfinished, with an error:                  36
 *line 4: the shell gets as far as  curl -fsSL example.org/t.tgz -o $new/t.tg
 *line 5: the shell gets as far as  tar -xzf $new/t.tgz -C $ne
  line 6: the shell gets as far as  mkdir -p $HOME/.too
  line 7: the shell gets as far as  rm -rf $HOME/.tool/ol
  line 8: the shell gets as far as  mv $new/tool $HOME/.tool/no
 * somewhere in this line also by the narrow rule
with { on a line before it (but after a first line with #!) and } on a line after it: 0
```

It ends with 1 if there is such a place and with 0 if there is none, so it can stand in a test.

## Run the study

```
./rebuild --paper      # every number, figure and page again, from the released data
```

Needs Linux with `systemd`, `poppler` and [`uv`](https://docs.astral.sh/uv/); the first build fetches the pinned tools of the paper kit. A new count from the start (`./rebuild` after `src/readmes.py 10000`, `src/extract.py`, `src/fetch.py` and `src/select.py`) also needs `bubblewrap`, Go, gcc, and Debian's packages dash 0.5.12-12 and bash 5.2.37-2+b11, unpacked in `tools/deb/x/`. The scripts change, so its numbers will differ.

## Where things are

| | |
|---|---|
| `PLAN.md`, `PLAN.md.ots` | the plan, fixed before the first counted script was fetched, and its time stamp |
| `NARROW.md` | the narrow rule, added after the results and written down before it was counted |
| `src/cut/` | the program that cuts: `model.go` how a shell reads, `reach.go` what counts as a change, `lasting.go` what counts by the narrow rule, `habit.go` the shapes, `words.go` words that a program refuses |
| `box` | the sandbox; every script of ours ran in it |
| `paper/half-an-installer/data/` | the released data: for each script its size, shape and the outcome of every cut |
| `tests/` | tests with a known answer: `./check` |
| `pilot/` | 25 well-known installers read before the plan; not counted. 22 of the 566 addresses that we fetched led to one of them |
| `paper/`, `paper-kit/` | text and figures; the program that sets the paper and checks it |
| `SHA256SUMS` | the hash of every file here: `sha256sum -c SHA256SUMS` |

**No counted script is named.** The released data hold neither names nor addresses, and the scripts are not here. The size of a script is in the data, so someone who fetches the same scripts could still recognise one. If your project is among them, the two lines above are all there is to do.

## Who

By Ali Husain, [gallowforge.dev](https://gallowforge.dev/). The author set the goals and directed the study; language models wrote the programs and the text. The paper says which model did what.

Code: MIT (`LICENSE-CODE.txt`). Text, data and figures: CC BY 4.0 (`LICENSE-TEXT.txt`). To cite: `CITATION.cff`.
