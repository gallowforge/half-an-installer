package main

import (
	"regexp"
	"strings"

	"mvdan.cc/sh/v3/syntax"
)

// A Level says how far a piece of script can go, functions it calls included. Both branches of an "if" count, so it says "may".
//
//	0  it only defines functions, sets variables and shell options, tests a condition or ends the shell
//	1  it also prints, or asks the system something (LOOKS)
//	2  it starts a command that may change something: every command that is in neither list, and every redirection into a file
type Level int

func set(s string) map[string]bool {
	m := map[string]bool{}
	for _, w := range strings.Fields(s) {
		m[w] = true
	}
	return m
}

// The commands of SETTINGS only set the shell up, test a condition or end the shell. A unit made only of these, of assignments
// and of function definitions counts as "nothing has run".
var settings = set(`: true false set shopt setopt unsetopt emulate export readonly declare typeset local unset alias unalias trap umask
 test [ shift return break continue exit getopts let enable`)

var builtin = set(`. : [ alias bg break cd chdir command continue echo eval exec exit export false fg getopts hash jobs kill local printf pwd read readonly
 return set shift test times trap true type ulimit umask unalias unset wait`)
var bashOnly = set(`bind builtin caller compgen complete declare dirs disown enable fc help history let logout mapfile popd pushd readarray shopt source suspend typeset`)

// LOOKS only print or read. mktemp makes one empty file or folder under a name of its own and is not counted as a change.
var looks = set(`echo printf cat tput clear stty tty read sleep wait jobs times pwd cd pushd popd dirs type which hash whereis man
 uname arch id whoami hostname hostnamectl getconf nproc date uptime free df du ls stat file readlink realpath dirname basename find seq expr bc
 grep egrep fgrep zgrep awk gawk mawk cut tr head tail sort uniq wc rev tac nl fold fmt column comm diff cmp paste od xxd hexdump strings base64 jq yq
 sha256sum sha512sum sha1sum sha224sum sha384sum md5sum md5 shasum cksum sha256 openssl gpgv ldd lsb_release sw_vers system_profiler locale lscpu lsmod lspci lsblk
 ps pgrep pidof groups getent dpkg-query dpkg-architecture dpkg-deb rpm-query mktemp ulimit caller compgen printenv ping nslookup dig host nc
 mapfile readarray dscl plutil ioreg sysctl findmnt mountpoint ip ifconfig netstat ss lsof logname tsort yes`)

// FILERS change files; a cut may leave them with other words than were written.
var filers = set(`rm rmdir mv cp ln mkdir install touch tee dd chmod chown chgrp truncate unlink shred rsync tar unzip`)
var passOn = set(`sudo doas env command exec nohup time nice eval builtin xargs`) // the command is one of the next words

func (s *Script) reach(st []*syntax.Stmt) Level { return s.reachExcept(st, nil) }
func (s *Script) reachExcept(st []*syntax.Stmt, not *syntax.CallExpr) Level {
	if s.Narrow {
		return s.lasting(st, not, nil)
	}
	return s.collect(st, not, nil, !s.given)
}

// bare: the piece runs without any words of its own, so "$@" is nothing, also where it stands for a command: run() { "$@"; }
func (s *Script) collect(st []*syntax.Stmt, not *syntax.CallExpr, seen map[string]bool, bare bool) (r Level) {
	if seen == nil {
		seen = map[string]bool{}
	}
	local := map[string]*syntax.Stmt{} // functions defined in the piece itself
	for _, x := range st {
		syntax.Walk(x, func(n syntax.Node) bool {
			if d, ok := n.(*syntax.FuncDecl); ok && d.Name != nil {
				local[d.Name.Value] = d.Body
			}
			return true
		})
	}
	var visit func(n syntax.Node) bool
	visit = func(n syntax.Node) bool {
		switch c := n.(type) {
		case *syntax.FuncDecl:
			return false
		case *syntax.WhileClause: // a loop over the options of the script: it has none when it is piped as the README says
			if s.optionLoop(c) {
				return false
			}
		case *syntax.ForClause:
			if s.argLoop(c) {
				return false
			}
		case *syntax.Redirect:
			if writes(c) {
				r = max(r, 2)
			}
		case *syntax.CallExpr:
			if c == not || len(c.Args) == 0 {
				return c != not
			}
			name := c.Args[0].Lit()
			if settings[name] {
				return true
			}
			body := local[name]
			if body == nil {
				body = s.body(name)
			}
			args := c.Args
			if bare {
				args = nil
				for _, a := range c.Args {
					if !s.emptyWord(a) {
						args = append(args, a)
					}
				}
			}
			if body != nil && name != "" {
				key := name
				if len(args) == 1 {
					key += " bare"
				}
				if !seen[key] {
					seen[key] = true
					r = max(r, s.collect([]*syntax.Stmt{body}, nil, seen, len(args) == 1))
				}
				return true
			}
			if len(args) > 0 {
				r = max(r, level(&syntax.CallExpr{Args: args}))
			}
		}
		return true
	}
	for _, x := range st {
		syntax.Walk(x, visit)
	}
	return r
}

func isArgs(t string) bool {
	switch t {
	case `"$@"`, "$@", `"$*"`, "$*", `"${@}"`, "${@}", `"${*}"`, "${*}":
		return true
	}
	return false
}

var emptyRe = regexp.MustCompile(`^"?\$([1-9@*]|\{[1-9@*](:?-("")?)?\}|\{@:[0-9]+\})"?$`)

// isEmpty: a word that is nothing when the script or the function has been given no words
func isEmpty(t string) bool { return emptyRe.MatchString(t) }

func (s *Script) emptyWord(w *syntax.Word) bool {
	if len(w.Parts) != 1 {
		return false
	}
	p := w.Parts[0]
	if q, ok := p.(*syntax.DblQuoted); ok && len(q.Parts) == 1 {
		p = q.Parts[0]
	}
	_, ok := p.(*syntax.ParamExp)
	return ok && isEmpty(s.text(w))
}

func (s *Script) argLoop(c *syntax.ForClause) bool {
	w, ok := c.Loop.(*syntax.WordIter)
	return ok && (len(w.Items) == 0 || len(w.Items) == 1 && isArgs(s.text(w.Items[0])))
}

func (s *Script) body(name string) *syntax.Stmt { // the first definition in the script, as in the counted run
	for _, f := range s.funcs {
		if f.name == name && name != "" {
			return f.body
		}
	}
	return nil
}

// reads: the function looks at the words it is called with
func reads(body *syntax.Stmt) (r bool) {
	syntax.Walk(body, func(n syntax.Node) bool {
		switch x := n.(type) {
		case *syntax.FuncDecl:
			return false
		case *syntax.ParamExp:
			if x.Param != nil && (x.Param.Value == "@" || x.Param.Value == "*" || x.Param.Value == "#" || x.Param.Value != "" && x.Param.Value[0] >= '1' && x.Param.Value[0] <= '9') {
				r = true
			}
		case *syntax.CallExpr:
			if len(x.Args) > 0 && (x.Args[0].Lit() == "shift" || x.Args[0].Lit() == "getopts") {
				r = true
			}
		}
		return true
	})
	return r
}

// look notes once what later questions need: whether the script sets its own words, and where names are being defined.
func (s *Script) look(f *syntax.File) {
	in := 0
	var visit func(n syntax.Node) bool
	visit = func(n syntax.Node) bool {
		switch c := n.(type) {
		case *syntax.FuncDecl:
			a := off(c.Pos())
			b := off(c.Body.Pos())
			for i := a; i < b && i < len(s.Src); i++ {
				if s.Src[i] == '(' {
					b = i
				}
			}
			s.names = append(s.names, [2]int{a, b})
			in++
			syntax.Walk(c.Body, visit)
			in--
			return false
		case *syntax.CallExpr:
			for _, a := range c.Assigns {
				if a.Name != nil {
					s.names = append(s.names, [2]int{off(a.Pos()), off(a.Name.End())})
				}
			}
			if in == 0 && len(c.Args) > 2 && c.Args[0].Lit() == "set" && c.Args[1].Lit() == "--" {
				for _, a := range c.Args[2:] {
					s.given = s.given || !s.emptyWord(a)
				}
			}
		}
		return true
	}
	syntax.Walk(f, visit)
}

func (s *Script) defining(k int) bool {
	for _, n := range s.names {
		if n[0] < k && k <= n[1] {
			return true
		}
	}
	return false
}

// changes: by the plan's reading, this command may change something
func (s *Script) changes(c syntax.Command) bool {
	return s.collect([]*syntax.Stmt{{Cmd: c}}, nil, nil, !s.given) == 2
}

// sure: a command that is taken to succeed, as every command that changes something is. A test or a look may go either way.
func (s *Script) sure(st *syntax.Stmt) bool {
	if st == nil || st.Negated {
		return false
	}
	switch c := st.Cmd.(type) {
	case *syntax.CallExpr:
		return len(c.Args) > 0 && !settings[c.Args[0].Lit()] && (s.body(c.Args[0].Lit()) != nil || level(c) == 2) && s.changes(c)
	case *syntax.BinaryCmd:
		switch c.Op {
		case syntax.AndStmt:
			return s.sure(c.X) && s.sure(c.Y)
		case syntax.OrStmt:
			return s.sure(c.X) || s.sure(c.Y)
		}
		return s.sure(c.Y)
	case *syntax.Block:
		return len(c.Stmts) > 0 && s.sure(c.Stmts[len(c.Stmts)-1])
	case *syntax.Subshell:
		return len(c.Stmts) > 0 && s.sure(c.Stmts[len(c.Stmts)-1])
	}
	return false
}

// skipped: the command stands after "||" behind one that is taken to succeed, so it never starts
func (s *Script) skipped(st []*syntax.Stmt, last *syntax.CallExpr) (r bool) {
	for _, x := range st {
		syntax.Walk(x, func(n syntax.Node) bool {
			if b, ok := n.(*syntax.BinaryCmd); ok && b.Op == syntax.OrStmt && off(last.Pos()) >= off(b.Y.Pos()) && off(last.End()) <= off(b.Y.End()) && s.sure(b.X) {
				r = true
			}
			return true
		})
	}
	return r
}

var logRe = regexp.MustCompile(`(?i)(^|[^a-z])logs?(_?file|_?dir|_?path)?([^a-z]|$)`)

// A log is what a command that itself changes something prints, if it goes to a file with "log" in its name, or if "tee" copies the
// output of a whole group or function. Losing it takes nothing from the installation.
func (s *Script) logRedirect(cmd syntax.Command, r *syntax.Redirect, base int) bool {
	if !writes(r) || r.Word == nil {
		return false
	}
	t := src(s.Src, r.Word, base)
	return logRe.MatchString(t) || s.group(cmd) && strings.HasPrefix(t, ">(") && strings.Contains(t, "tee")
}

func (s *Script) logPipe(b *syntax.BinaryCmd, base int) bool {
	c, ok := b.Y.Cmd.(*syntax.CallExpr)
	if !ok || b.X.Cmd == nil || len(c.Args) == 0 {
		return false
	}
	name, _ := command(c)
	return name == "tee" && s.changes(b.X.Cmd) && (s.group(b.X.Cmd) || logRe.MatchString(src(s.Src, c, base)))
}

func (s *Script) group(c syntax.Command) bool {
	if x, ok := c.(*syntax.CallExpr); ok {
		return len(x.Args) > 0 && s.body(x.Args[0].Lit()) != nil
	}
	_, pipe := c.(*syntax.BinaryCmd)
	return !pipe
}

func (s *Script) text(n syntax.Node) string {
	var b strings.Builder
	syntax.NewPrinter().Print(&b, n)
	return b.String()
}

func (s *Script) optionLoop(w *syntax.WhileClause) bool {
	if w.Until || len(w.Cond) != 1 {
		return false
	}
	t := s.text(w.Cond[0])
	return strings.Contains(t, "$#") || strings.Contains(t, "getopts") || strings.Contains(t, `"$1"`) || strings.Contains(t, `"${1:-}"`) || strings.Contains(t, `"${1-}"`)
}

func writes(r *syntax.Redirect) bool {
	switch r.Op {
	case syntax.RdrOut, syntax.AppOut, syntax.RdrAll, syntax.AppAll, syntax.RdrInOut, syntax.RdrClob:
	default:
		return false
	}
	t := r.Word.Lit()
	return !strings.HasPrefix(t, "/dev/") && !(t != "" && strings.HasPrefix("/dev/", t)) // also not "/de", what a cut leaves of /dev/null
}

// command finds the program that a call starts, past sudo, env and the like; "" if a variable names it.
func command(c *syntax.CallExpr) (string, []*syntax.Word) {
	for i, a := range c.Args {
		w := a.Lit()
		if w == "" && i == 0 && len(c.Args) > 1 && c.Args[1].Lit() != "" && !strings.HasPrefix(c.Args[1].Lit(), "-") {
			if n := c.Args[1].Lit(); filers[n] || looks[n] || passOn[n] {
				continue // $SUDO rm ...
			}
		}
		base := w[strings.LastIndexByte(w, '/')+1:]
		if passOn[base] || i > 0 && w != "" && (w[0] == '-' || strings.Contains(w, "=")) {
			if base == "command" && i+1 < len(c.Args) && strings.HasPrefix(c.Args[i+1].Lit(), "-") {
				return "type", nil // command -v
			}
			continue
		}
		return base, c.Args[i+1:]
	}
	return "env", nil
}

func level(c *syntax.CallExpr) Level {
	name, args := command(c)
	switch name {
	case "env":
		return 1
	case "curl", "wget":
		if !saves(name, args) {
			return 1
		}
	case "sed":
		for _, b := range args {
			if strings.HasPrefix(b.Lit(), "-i") || b.Lit() == "--in-place" {
				return 2
			}
		}
		return 1
	default:
		if looks[name] {
			return 1
		}
		if settings[name] {
			return 0
		}
	}
	return 2
}

func saves(name string, args []*syntax.Word) bool {
	if name == "wget" {
		for _, a := range args {
			w := a.Lit()
			if w == "-" || strings.HasPrefix(w, "-") && !strings.HasPrefix(w, "--") && strings.Contains(w, "O-") || strings.HasPrefix(w, "--spider") || w == "/dev/stdout" {
				return false
			}
		}
		return true
	}
	for _, a := range args {
		w := a.Lit()
		if strings.HasPrefix(w, "--output") || strings.HasPrefix(w, "--remote-name") || strings.HasPrefix(w, "-") && !strings.HasPrefix(w, "--") && strings.ContainsAny(w, "oO") {
			return true
		}
	}
	return false
}
