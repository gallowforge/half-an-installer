::: abstract
Many projects are installed with one line, `curl … | sh`. The shell runs the script while it arrives, so a download that stops early leaves a part that has run. That is long known; we found no count of what such parts do. We took the scripts that the READMEs of the {{repos}} most starred GitHub repositories hand to sh or bash from a fixed address, except {{out.pilot}} addresses of well-known installers that we had read before the plan: {{n}} distinct scripts. From the text of each we computed, for a cut after every byte but the last, what the shell has run and whether it reports an error. None was run. [{{silent:kn}} scripts can stop unfinished while the shell reports no error]{.claim holds="silent.v > 0"}. [By a narrow rule, added after the results, which asks for one lasting thing in place and another missing, it is {{narrow.count}}]{.claim holds="narrow.v > 0"}. Two lines help: with a brace before and after the same scripts, {{wrap.braces.half}} of {{wrap.braces.n}} can stop unfinished. [The computation reads what a script may do, not what it did on a machine, and it says nothing about how often downloads break.]{.limit}
:::

# What to do {#todo}

**If you publish a script,** put `{` on its first line, or on the line after `#!` if it begins with one, and `}` on its last line. The shell must then read up to the closing brace before it runs anything. The price is two lines, and a test if the script uses `extglob` or aliases (@sec:protects).

**If you run one,** save it first, and run it only if the download succeeded:

```{.shell}
curl -fsSLo i.sh URL && bash i.sh
```

Write `sh` there if the project's own line says `sh`. [The shell matters: dash, which is `sh` on some systems, cannot read {{dash:kn}} scripts meant for bash (one of the {{dash:n}} is the script our parser refused), and runs such a text up to the line where it fails]{.claim holds="dash.v > 0.5 and dash.part.v == 1"}. The price is a file to delete. A server that does not announce the length of its answer still defeats this command (@sec:forms).

![](figures/bars.toml)

# The line goes dead {#question}

A shell that reads a script from a pipe does not wait for the end. It runs each command as soon as it is complete; the standard even tells it not to read ahead into input meant for that command [@posix2024sh]. When the input ends, it takes what is left as the last line. If those letters happen to be a whole command, it runs. So `rm -rf $HOME/.tool/old`, cut after 12 characters, is `rm -rf $HOME`. @fig:bars shows for every byte of {{n}} scripts what a download that ends there leaves behind.

# How it was counted {#method}

**The scripts.** A program read the READMEs of the {{repos}} most starred public repositories (forks left out, down to {{stars}} stars) and took every command that hands curl or wget to a shell: {{commands}} commands in {{with}} repositories. {{out.variable}} of these commands had no fixed address. The others name {{addresses}} different addresses, and each was fetched once, on 25 December 2026. {{out.pilot}} gave scripts that we had looked at before the plan and are not counted; {{out.other}} gave no sh or bash script. That left {{distinct}} distinct texts, of which the parser refused {{refused}}. They are what READMEs hand to a shell. Not all of them install something, and nobody sorted them.

**A cut.** For a script of *n* bytes there are *n* − 1 cuts. For each, a program derives from the parsed text which commands the shell has started and whether it ends with an error: an open quote or block, an unknown command, a redirection into a folder, or too few words for a common file command. dash is assumed where the README says `sh`, bash where it says `bash`.

**Unfinished.** A script *has begun* when a command has started that may change something. Printing, reading, tests, variables, function definitions, `curl` that saves no file, `sed` without `-i` and loops over the script's own arguments do not count; every other command does. The script is *unfinished* when it has begun and another such command, or a part of the last one, is still missing. Both branches of an `if` count, and commands are assumed to succeed, so a result says what *may* have happened. From this follows what is not missing: the right side of `||` after a change that succeeded, a word such as `"$1"` that is empty in a pipe, and a log of what has run.

**A narrow rule.** The rule of the plan is wide: to it, one `mkdir` is a beginning. By the narrow rule a cut counts only if one command has left something *lasting* outside temporary folders (a file in its place, a package, a service, a fetched repository), another such command is missing, and the cut does not lie inside a name that is being defined. `mkdir`, checks, cleanup, logs and every program that the rule does not know count on neither side. We wrote it after we had seen the results, and committed it before we counted with it.

**A strict reading.** A command whose words were cut may fail for a reason that the text does not show: `tar -xzf a.tg` finds no file. The strict reading lets every such command fail. For these commands the truth lies between the two.

**How wrong is it?** We replaced every command of {{val.scripts}} scripts by a harmless one that notes its call, kept the grammar, and cut up to 14 pieces of each at every byte, in real dash and bash inside a sandbox. In {{val.differ}} of {{val.cuts}} cuts the shell had run other commands than computed, or differed on the error; {{val.test}} of these are a fault of the test, which does not know `export` in dash. A second set, in which every branch is taken, tests the word *unfinished* itself: model and shell disagree at {{un.differ}} of {{un.cuts}} cuts, and at {{un.silent}} on *unfinished without an error*. The model of our first run fails this test at {{un.old.differ}} cuts (@sec:deviations). The shells also parsed, without running, {{nx.cuts}} random cuts of the real texts, and {{nx.differ}} answers differed: {{nx.in}} only in the kind of error, {{nx.here}} in a text that fails only when it runs, and {{nx.other}} by a mistake of ours (`filename=`, cut to `fi`, closes an open `if`).

# What a cut leaves {#results .results}

[{{silent:kn}} scripts ({{silent}}) have at least one cut that leaves them unfinished without an error from the shell]{.claim holds="silent.v > 0"}. [By the narrow rule it is {{narrow:kn}} ({{narrow}})]{.claim holds="narrow.outside.v == 0"}. In the strict reading the two numbers are {{strict.count}} and {{both.count}}. The other {{safe.count}} scripts are never left unfinished: [no script that can stop unfinished always says so]{.claim holds="told.v == 0"}.

**Most of it is announced, but less than we expected.** On average {{mean.told_cuts}} of a script's cuts leave it unfinished with an error, {{mean.silent_cuts}} without one. Where a script can be left unfinished, {{mean.quiet_part}} of those cuts are silent; we had predicted under [20%]{.typed reason="wording of the plan"}. {{most:kn}} scripts are left unfinished by more than one cut in two. {{one:kn}} have silent cuts at one byte in a hundred or more; in the others they are single spots, such as the end of a line.

**Some cuts change a command.** In {{changed:kn}} scripts a cut shortens or changes the words of `rm`, `mv`, `cp`, `chmod` or another file command, and the shell runs it. In {{changed.path.count}} the last word is cut short, and in {{changed.rm.count}} it belongs to an `rm`.

**The definition matters, the other choices little.** With one vote for each of the {{families}} families of similar scripts, without the largest family, with bash for all, and in the strict reading, the share of scripts with a silent cut stays between {{alt.lo}} and {{alt.hi}}; by the narrow rule, without the try with bash, between {{alt.narrow.lo}} and {{alt.narrow.hi}}. If printing and reading also count as a beginning, it is {{ran.silent}}.

**Read by eye.** The reader of our review, another language model, read {{review.read}} of the silent scripts of the first run and found {{review.none}} in which no cut leaves half an installation. We read {{own.read}} of the {{narrow.count}} that the narrow rule keeps; in {{own.weak}} the case is weak, for example a finished file that still waits beside its place.

## What protects {#protects}

Two remedies are known: a function that holds the whole script and is called on the last line [@tournoij2019curl; @forret2025styles], and a pair of braces. {{shape:kn}} scripts have one of the two shapes, more than we had predicted. Good examples from our pilot are nvm and Nix with braces, rustup and Docker with functions: no cut leaves these unfinished.

[The function shape is no guarantee]{.claim holds="habit.function.half.v > 0"}: {{habit.function.half:kn}} scripts that have it can still stop unfinished, {{habit.function.narrow.count}} by the narrow rule, for example because a command stands before the functions, or more than one after them. A name is a trap of its own: in {{names:kn}} scripts a silent cut lies inside the name of a new function, as if `copy_all() {` became a call to `copy`. @tab:protect compares the shapes, then adds each remedy to the *same* scripts and cuts them again. @fig:textmap shows it on nine lines that we did run. [One exception: a script that switches on `extglob` or sets an alias for its own use can break inside braces]{.claim holds="ext.breaks.v == 1"}, because bash then reads all of it before the switch works. {{extglob}} scripts have such a line.

| Script | Scripts | Unfinished, no error | The same, narrow rule | Cuts that leave it unfinished, mean |
|---|---|---|---|---|
| **As published** | | | | |
| no protective shape | {{habit.none}} | {{habit.none.silent.count}} | {{habit.none.narrow.count}} | {{habit.none.cuts}} |
| functions, called at the end | {{habit.function}} | {{habit.function.silent.count}} | {{habit.function.narrow.count}} | {{habit.function.cuts}} |
| braces round the file | {{habit.braces}} | {{habit.braces.silent.count}} | {{habit.braces.narrow.count}} | {{habit.braces.cuts}} |
| **The same scripts, wrapped by us** | | | | |
| in one function | {{wrap.function.n}} | {{wrap.function.silent}} | {{wrap.function.narrow}} | {{wrap.function.cuts}} |
| in braces | {{wrap.braces.n}} | {{wrap.braces.silent}} | {{wrap.braces.narrow}} | {{wrap.braces.cuts}} |

: What each shape leaves open {#tab:protect note="A shape is read from the text alone: 90% of the code in one pair of braces, or in functions with a call to one of them as the last command."}

![](figures/textmap.toml)

## What the reader's command protects {#forms}

We closed connections early on a server of our own and gave curl's output to dash and bash in six ways. Where the cut left whole commands, `curl … | sh` ended with [0]{.typed reason="exit status"} each time: a pipe has the status of its last command. (Inside the name of a command it was {{loop.word}}, "not found".) curl itself ends with [18]{.typed reason="exit status"}, "partial file" [@curlman], and prints a line, unless its options hold it back, as in {{hides.curl:kn}} README commands with curl. `set -o pipefail` passes that error on, but the part has run.

[`sh -c "$(curl …)"` does not help]{.claim holds="loop.string.length.ran.v == loop.string.length.n.v and loop.string.length.zero.v == loop.string.length.n.v"}. It waits for curl to end, not to succeed, and ran the part each time, as did `sh <(curl …)`. A guide says that the first eliminates the partial download problem [@forret2025styles]; in our test it does not.

`curl -o f URL && sh f` ran nothing, as long as the server sent a length or chunks. Without either, [HTTP/1.1]{.typed reason="name of the protocol"} takes the end of the connection as the end of the text [@rfc9112], curl reports success, and every one of the six forms ran the part. [Braces protected there too, in all {{loop.braces.none}} tries]{.claim holds="loop.braces.ran.v == 0"}. {{nolength:kn}} scripts were served in that way. {{http2:kn}} came over [HTTP/2]{.typed reason="name of the protocol"}, which has its own sign for the end and which we did not test with an early close.

# When can it happen at all? {#when}

Not at every byte. Over HTTPS the text travels in sealed records of at most 16,384 bytes, and a broken one is thrown away [@rfc8446]. When we cut the encrypted stream at {{loop.records}} places, only {{loop.lengths}} different lengths reached the shell. {{record:kn}} scripts fit into one such record, though a server may use smaller ones. curl also holds text back: a short script of ours ran only after the connection had closed, a long one while it was open. So for one server only few of the cuts in @fig:bars are possible.

# The strongest objection {#objection}

*Connections seldom break in the moment that a small script needs, nobody shows a case here, and whoever sees half an installation starts the line again.* This may all be right; we have no data on it, and whether it ever mattered in practice stays open. The count shows only that, if it happens, the exit status is no evidence that the installation is whole.

# Predictions {#predictions .results}

A program judged the four predictions of the plan in their frozen wording (@tab:predictions). Two are refuted: silence and protection are both more common. [The first holds only by the wide rule of the plan.]{.claim holds="p1.held.v == 1 and narrow.v <= 0.5"}

| Prediction | Wrong if | Found | Verdict |
|---|---|---|---|
| More than half of the scripts have a silent cut | [50%]{.typed reason="wording of the plan"} or fewer | {{p1.value}} | [held]{.claim holds="p1.held.v == 1"} |
| The silent part of the cuts that leave a script unfinished, averaged over the scripts that have any, is under [20%]{.typed reason="wording of the plan"} | [20%]{.typed reason="wording of the plan"} or more | {{p2.value}} | [refuted]{.claim holds="p2.held.v == 0"} |
| Fewer than a third of the scripts protect themselves by their shape | a third or more | {{p3.value}} | [refuted]{.claim holds="p3.held.v == 0"} |
| In at least [10%]{.typed reason="wording of the plan"} a cut changes the words of a file command, and it runs | under [10%]{.typed reason="wording of the plan"} | {{p4.value}} | [held]{.claim holds="p4.held.v == 1"} |

: The predictions of the plan, and what became of them {#tab:predictions note="By the narrow rule, added after the results, the first prediction would have failed: {{narrow}} is less than half. The hash of the plan went to OpenTimestamps before the first script was fetched, but no public block had confirmed it when the run began: the order rests on our own log."}

# Limits {#limits .limits}

- **May, not did.** Branches that a machine would not take count as taken, which makes *has begun* more frequent. Scripts that a script downloads, and traps that run at its end, are not followed. A script that calls the package managers of several systems, one after the other, counts as if one machine had them all.
- **The lists are ours.** By the plan's rule a command counts unless it is on our list of those that only print or read; by the narrow rule only if it is on our list of those that leave something lasting. Both lists are in the program, `src/cut`.
- **Not tested:** wget and HTTP/2 with an early close, other shells, and other versions of curl.
- **Not covered:** less popular projects, and how likely a cut is.

# Changes from the plan {#deviations .deviations}

**Before the first counted script** was fetched, and on the pilot scripts only, the model was changed. *Refused words:* the plan let any command with changed words run; now `rm` or `mv` with too few words is an error, checked against {{refuse.n}} real calls. A command name cut to the name of another program counts as nothing begun. Functions inside functions exist only after a call. The strict reading is new. The first run ran out of memory after we had seen a part of its results, and everything was run again.

**After the results,** a review found faults in the model, and we repaired them and ran everything once more. `main "$@" || e`, cut from `|| exit 1`, had counted as unfinished with an error, although `main` has run and `e` never starts. A last call that lost only empty words, a log that alone was cut, and a wrapper that is called with nothing to run had counted as unfinished. The number of scripts with a silent cut went from {{first.silent}} to {{silent.count}}, of those left unfinished but always with an error from {{first.told}} to {{told.count}}, in the strict reading from {{first.strict}} to {{strict.count}}, and prediction 2 from {{first.p2}} to {{p2.value}}. No verdict changed. On one point we did not follow the review: where the last call loses a word that is not empty, such as the folder to install into, the script still counts as unfinished, because the function then works with nothing in its place. The new test also showed a small fault that the review had not named, a redirection into a folder inside a list of commands. The narrow rule and the count of cut function names were added with the results known.

# Related work {#related}

The idea of trying every prefix comes from research on crash consistency: ALICE builds, among others, the state after each prefix of the system calls [@pillai2014alice], and CrashMonkey crashes file systems after each persistence point of bounded workloads [@mohan2018crashmonkey]. SaSh analyses what a whole shell script does to files [@lazarek2026sash]; we ask it of every part. That a pipe may run a part of a script, and that a function helps, has been written many times, once with the remark that all examples at hand already do so [@tournoij2019curl]. We searched for a count like ours and found none; one may exist.

# How this was made {#made}

The author set the goals and the quality standard, directed and supervised the work through an agent harness, followed the runs and results throughout, and decided what was kept, changed or dropped. Language-model agents wrote code, ran the experiments, made labels and reviewed drafts, as stated in each section. In this study Claude Opus 5.6 wrote the plan, the programs and the text and ran everything. Claude Sonnet 5.6 reviewed the draft, recounted the main numbers with a program of its own and read the {{review.read}} scripts of @sec:results. No person checked single scripts by hand. No project is named beside a number that speaks against it, here or in the data; the data give the size of each script, so whoever fetches the same scripts could recognise one. Programs, data and a command that checks a script of your own: https://github.com/gallowforge/half-an-installer.

# Conclusion {#conclusion .conclusion}

[In {{silent:kn}} scripts that popular READMEs hand to a shell, a download can stop where a part is missing and the shell reports success; in {{narrow.count}} of them one lasting thing is then in place and another is not]{.claim holds="silent.v > 0 and narrow.outside.v == 0"}. [This is computed from the text, assumes that commands succeed, and does not say how often it happens.]{.limit} Two braces, after the `#!` line, close the gap for everyone who runs the script.
