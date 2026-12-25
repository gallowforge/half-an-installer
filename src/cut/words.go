package main

import (
	"strings"

	"mvdan.cc/sh/v3/syntax"
)

// What a cut leaves of a command may be words that the program itself refuses: "mv a", "tar -xzf a -C", "curl -o f". It then changes
// nothing and says so. TAKES names the options that need a word after them, NEEDS the least number of words that are no options.
// tests/test_study.py holds both against the real programs, in the sandbox.
var takes = map[string]string{
	"mv": "tS", "cp": "tS", "ln": "tS", "install": "mogtS", "mkdir": "m", "touch": "drt", "truncate": "sr", "shred": "ns", "rsync": "e",
	"unzip": "dP", "tar": "fCTXbIKNVg", "curl": "oHAeubdxmrCDEFKPQTUXYyzwct", "wget": "OPoaeitTwQUBDIRAXl",
}
var takesLong = map[string]map[string]bool{
	"curl": set(`--output --header --user-agent --proto --proto-default --proto-redir --connect-timeout --max-time --retry --retry-delay --retry-max-time --referer --data --user --proxy --output-dir --write-out --cacert --request --range --form --url --ciphers --tls-max --speed-limit --speed-time`),
	"tar":  set(`--file --directory --strip-components --exclude --transform`), "wget": set(`--output-document --directory-prefix --header --timeout --tries --user-agent`),
	"mv": set(`--target-directory`), "cp": set(`--target-directory`), "ln": set(`--target-directory`), "install": set(`--mode --owner --group --target-directory`),
}
var needs = map[string]int{"mv": 2, "cp": 2, "install": 2, "chmod": 2, "chown": 2, "chgrp": 2, "tee": 0, "tar": 0}

// refuses says whether the program ends with an error at these words alone. piped: it reads from another command.
func refuses(prog string, args []*syntax.Word, piped bool) bool {
	letters, plain, waiting, to, only := "", 0, 0, false, false
	for i, a := range args {
		w := a.Lit()
		switch {
		case only:
			plain++
		case waiting > 0:
			waiting--
		case w == "--":
			only = true
		case strings.HasPrefix(w, "--"):
			name, _, given := strings.Cut(w, "=")
			if takesLong[prog][name] && !given {
				waiting++
			}
			to = to || name == "--target-directory" || name == "--reference"
			switch {
			case name == "--url":
				plain++
			case name == "--file":
				letters += "f"
			case name == "--extract" || name == "--get":
				letters += "x"
			case name == "--create":
				letters += "c"
			case name == "--list":
				letters += "t"
			case name == "--directory" && prog == "install":
				letters += "d"
			}
		case len(w) > 1 && w[0] == '-' || prog == "tar" && i == 0 && w != "":
			old := w[0] != '-'
			for j, c := range strings.TrimPrefix(w, "-") {
				letters += string(c)
				if strings.ContainsRune(takes[prog], c) {
					if old || j == len(strings.TrimPrefix(w, "-"))-1 {
						waiting++
					}
					if !old {
						break // the rest of the word is what the option takes
					}
				}
			}
		default:
			plain++
		}
	}
	if waiting > 0 {
		return true
	}
	n, ok := needs[prog]
	if !ok {
		n = 1
	}
	switch prog {
	case "mv", "cp", "install":
		if to || strings.Contains(letters, "t") || prog == "install" && strings.Contains(letters, "d") {
			n = 1
		}
	case "chmod", "chown", "chgrp":
		if to {
			n = 1
		}
	case "rm":
		if strings.Contains(letters, "f") {
			n = 0
		}
	case "wget":
		if strings.Contains(letters, "i") {
			n = 0
		}
	case "tar":
		return !strings.ContainsAny(letters, "xctruA") || !strings.Contains(letters, "f") && !piped
	}
	return plain < n
}

// idle: a command of FILERS that accepts its words and yet has no file to change ("rm -f", "tee")
func idle(prog string, args []*syntax.Word) bool {
	return (prog == "rm" || prog == "tee") && !operand(args)
}

func piped(st []*syntax.Stmt, last *syntax.CallExpr) (r bool) {
	for _, x := range st {
		syntax.Walk(x, func(n syntax.Node) bool {
			if b, ok := n.(*syntax.BinaryCmd); ok && (b.Op == syntax.Pipe || b.Op == syntax.PipeAll) && off(last.Pos()) >= off(b.Y.Pos()) {
				r = true
			}
			return true
		})
	}
	return r
}
