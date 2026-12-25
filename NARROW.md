# The narrow reading

Added on 25 December 2026, **after** the results of the counted run and a critical review of the draft were known, and committed before anything was
counted with it. The plan (`PLAN.md`) is unchanged; its definition stays the main count. This one is for a reader to whom one `mkdir` is not half an installation.

**A cut leaves a script unfinished in the narrow reading when all three hold:**
1. at least one *lasting* command has started;
2. another lasting command of the script is still missing;
3. the cut does not lie inside a name that is just being defined (a function or a variable).

It is *silent* when the shell also reports no error. Everything else is as in the plan: both branches of an `if` count, functions are followed, commands are
taken to succeed.

**A command is lasting when its own words show that it** (`src/cut/lasting.go`)
- *puts a file in place,* outside temporary folders: `mv`, `cp`, `install`, `ln`, `rsync`, `dd of=`, `tee`, `tar`, `unzip`, `gunzip` and its like, `sed -i`, `curl` and `wget`
  that save, `chmod`, `chown`, and a redirection into a file;
- *installs a package:* a package manager with a word such as `install` or `add`;
- *sets up a service, a container or an account:* `systemctl enable` or `start`, `docker run`, `crontab`, `useradd` and their like;
- *fetches a repository:* `git clone`, `git pull`, outside temporary folders.

**Not lasting, on neither side:** `mkdir`, `touch`, `cd`, `trap`, checks, messages, every removal, logs (`log` in the name of the file, or what `tee` copies of a
group of commands), whatever goes into a temporary folder, a place that cannot be told from the text, and **every program that is on none of these lists**,
also one that the script has just fetched. A place is temporary when it begins with `/tmp`, `/var/tmp` or `$TMPDIR`, comes from `mktemp`, has `tmp`, `temp`, `staging` or `workdir` in
its name, or is a variable that is set to such a place anywhere in the script. A relative place is temporary when the script goes into a temporary folder anywhere.
The words that a function is called with are followed into it.

So this reading leans to the smaller number wherever the text leaves a doubt about a command. It does not remove the doubt about branches: "may", not "did".
