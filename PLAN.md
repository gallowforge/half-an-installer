# Plan: what a shell does with a part of an install script

**Question.** If the download of an install script stops at any byte, what does the shell do with the part it has?

**Population.** The 10,000 most starred public repositories on GitHub on the day of collection (no forks). From the README of each, a program takes
every command that hands curl or wget to a shell: `curl … | sh`, `sh -c "$(curl …)"`, `bash <(curl …)`. Each address is fetched once, with its hash.
One unit is one distinct script. **Left out, counted by reason:** addresses with a variable or a placeholder; answers that are no shell script (HTML, empty, error);
shells other than sh and bash; text that the parser refuses. **Pilot, not counted:** 25 well-known installers looked at before this plan (`pilot/`), by address
or by the same content. Everything below, thresholds included, was chosen with them in view.

**Model.** No installer is ever run. Each is parsed once (mvdan.cc/sh 3.15.0); a program derives for every cut k = 1 … n−1 what a shell has run after k bytes.
A script told to `sh` is judged as dash, one told to `bash` as bash; if it is no POSIX shell, as bash.
- *Has begun* means: a command has started that may change something. Not counted: definitions, variables, shell options, tests, `exit` (`settings` in `src/cut/reach.go`),
  commands that only print or read (`looks`, same file), redirections to `/dev/…`, loops over the script's own options. Every other command counts. Both branches
  of an `if` count and functions are followed, so it means *may have begun*. Assumed: no command fails and no earlier line ends the script.
- *Error* means: the shell itself reports a syntax error, an unknown command name (not in a small Debian 13 or the script) or a redirection into a folder, and ends with a number other than 0.
- *Outcomes:* nothing begun + error; nothing begun + no error; begun + error; **begun + no error**; all done. The wider reading, in which printing and reading count too, is reported beside it.
- *Changed command:* the last command still runs, but with other words than written, and is one of `filers` (`rm`, `mv`, `cp`, …).

**Error of the model.** Marker scripts (only a harmless command that notes its call) with the grammar of the counted scripts, new seed, cut at every byte, piped into
dash 0.5.12 and bash 5.2 in a sandbox: share of cuts in which commands run or error differ. Also `dash -n` and `bash -n`, which only parse, on random cuts of the real texts.

**Predictions** (shares of scripts; a script counts once)
1. In more than half, at least one cut leaves an installation that has begun and a shell that reports nothing. *Wrong if* 50% or fewer.
2. Where an installation has begun and is not finished, the shell mostly does report an error: the silent part of those cuts, averaged over the scripts that have any, is under 20%. *Wrong if* 20% or more.
3. Fewer than a third protect themselves by the shape of the file (`src/cut/habit.go`: 90% of the code in one pair of braces, or in functions with a call at the end). *Wrong if* a third or more.
4. In at least 10%, some cut changes the words of a command on the list of `filers`, and it runs. *Wrong if* under 10%.

**Also computed:** the same scripts wrapped in `{ … }`, and in a function called on the last line, cut again; scripts by habit; loopback tests of what curl reports when a connection
closes early and of the forms `sh -c "$(…)"`, `<(…)`, `curl -o f && sh f`.

**Analysis.** All cuts of all scripts: a full count, so no sampling interval. Main numbers per script; again with one vote per family (code lines, Jaccard ≥ 0.5, single linkage), without the largest
family, and with bash for all. A byte is not a probability: nothing here says how often downloads are cut.

**Fairness.** Projects that protect themselves may be named; no project is named beside a bad number, in the paper or in the released data.
