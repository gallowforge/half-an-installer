package main

import (
	"fmt"
	"regexp"
	"strings"

	"mvdan.cc/sh/v3/syntax"
)

// The narrow reading (NARROW.md): only a command whose own words show that it leaves something lasting outside temporary folders counts,
// as begun and as missing. Every program that is on none of these lists does not count, on either side.
var installers = set(`apt apt-get aptitude dnf yum microdnf zypper brew snap flatpak apk pkg pkg_add pkgin port eopkg opkg emerge xbps-install pacman yay paru dpkg rpm
 pip pip3 pipx uv conda mamba micromamba poetry gem cargo go npm pnpm yarn bun nix nix-env make gmake cmake ninja corepack asdf mise`)
var installWords = set(`install add reinstall upgrade dist-upgrade full-upgrade groupinstall localinstall in ci i --install -i -U -ivh -Uvh -iv -Uv`)
var services = set(`systemctl service launchctl rc-service rc-update update-rc.d chkconfig docker podman docker-compose nerdctl kubectl helm`)
var serviceWords = set(`enable start restart reload load bootstrap kickstart add defaults on run up pull build create apply upgrade install import`)
var accounts = set(`crontab useradd adduser groupadd addgroup usermod add-apt-repository apt-add-repository chsh`)
var gitWords = set(`clone pull fetch submodule checkout reset`)
var unpackers = set(`gunzip gzip bunzip2 bzip2 xz unxz zstd unzstd`)

// a place, as far as the text tells it
type place int

const (
	unknown place = iota
	temporary
	relative
	lasting
	nowhere // /dev/null and its like
)

type bound struct { // a word that a function is called with, and where that word itself has its words from
	w  *syntax.Word
	in *env
}
type env struct {
	name string
	args []bound // $1, $2, ...
}
type value struct {
	w  *syntax.Word
	in string // the function that sets it
}
type asked struct {
	name string
	in   *env
}
type places struct {
	asked  map[asked]bool
	set    map[string][]value
	toTemp bool // the script goes into a temporary folder
	memo   map[string]bool
	stack  map[string]bool
	round  bool
	by     string // the last command that was found to be lasting, for reading over
}

var tempName = regexp.MustCompile(`(?i)(^|[^a-z])(te?mp|staging|stage|work_?dir)([^a-z]|$)|te?mp_?(dir|file|path|folder)|(dir|file|path|folder)_?te?mp|^te?mp|[a-z]_?tmp$`)
var tempPart = regexp.MustCompile(`(?i)(^|[^a-z])te?mp([^a-z]|$)|staging`)
var home = regexp.MustCompile(`^(HOME|XDG_[A-Z]+_(HOME|DIR)|ZDOTDIR|PREFIX|HOMEBREW_PREFIX|USERPROFILE|BASH_SOURCE)$`)

func (s *Script) index() {
	p := &places{set: map[string][]value{}, memo: map[string]bool{}, stack: map[string]bool{}}
	s.places = p
	var walk func(n syntax.Node, in string)
	var gos []*syntax.Word
	walk = func(n syntax.Node, in string) {
		syntax.Walk(n, func(n syntax.Node) bool {
			switch c := n.(type) {
			case *syntax.FuncDecl:
				walk(c.Body, c.Name.Value)
				return false
			case *syntax.Assign:
				if c.Name != nil && c.Value != nil {
					p.set[c.Name.Value] = append(p.set[c.Name.Value], value{c.Value, in})
				}
			case *syntax.WordIter:
				for _, w := range c.Items {
					p.set[c.Name.Value] = append(p.set[c.Name.Value], value{w, in})
				}
			case *syntax.CallExpr:
				if len(c.Args) > 1 && set("local export readonly declare typeset")[c.Args[0].Lit()] { // in dash these are plain commands to the parser
					for _, a := range c.Args[1:] {
						if l, ok := a.Parts[0].(*syntax.Lit); ok {
							if name, rest, ok := strings.Cut(l.Value, "="); ok {
								v := &syntax.Word{Parts: append([]syntax.WordPart{}, a.Parts[1:]...)}
								if rest != "" {
									v.Parts = append([]syntax.WordPart{&syntax.Lit{Value: rest}}, v.Parts...)
								}
								p.set[name] = append(p.set[name], value{v, in})
							}
						}
					}
				}
				if len(c.Args) > 1 && (c.Args[0].Lit() == "cd" || c.Args[0].Lit() == "pushd") {
					gos = append(gos, c.Args[len(c.Args)-1])
				}
			}
			return true
		})
	}
	walk(s.File, "")
	for _, w := range gos {
		p.toTemp = p.toTemp || s.place(bound{w, nil}, 0) == temporary
	}
}

func text(p syntax.WordPart) (t string, plain bool) {
	switch x := p.(type) {
	case *syntax.Lit:
		return x.Value, true
	case *syntax.SglQuoted:
		return x.Value, true
	}
	return "", false
}

// place says where a file with this name lies.
func (s *Script) place(b bound, deep int) place {
	if deep == 0 {
		s.places.asked = map[asked]bool{}
	}
	if b.w == nil {
		return unknown
	}
	var parts []syntax.WordPart
	for _, p := range b.w.Parts {
		if q, ok := p.(*syntax.DblQuoted); ok {
			parts = append(parts, q.Parts...)
		} else {
			parts = append(parts, p)
		}
	}
	if len(parts) == 0 {
		return unknown
	}
	for i, p := range parts { // "$HOME/.cache/x.tmp"
		if t, ok := text(p); ok && (i > 0 || strings.ContainsAny(t, "/.")) && tempPart.MatchString(t) {
			return temporary
		}
	}
	if t, ok := text(parts[0]); ok {
		switch {
		case strings.HasPrefix(t, "/dev/"), t == "-":
			return nowhere
		case strings.HasPrefix(t, "/"), strings.HasPrefix(t, "~"):
			return lasting
		}
		return relative
	}
	var found []place
	switch x := parts[0].(type) {
	case *syntax.CmdSubst:
		syntax.Walk(x, func(n syntax.Node) bool {
			c, ok := n.(*syntax.CallExpr)
			if ok && len(c.Args) > 0 {
				switch c.Args[0].Lit() {
				case "mktemp":
					found = append(found, temporary)
				case "pwd":
					found = append(found, relative)
				case "dirname", "readlink", "realpath", "cd", "echo":
					if len(c.Args) > 1 {
						found = append(found, s.place(bound{c.Args[len(c.Args)-1], b.in}, deep+1))
					}
				}
			}
			return true
		})
	case *syntax.ParamExp:
		if x.Param == nil {
			return unknown
		}
		n := x.Param.Value
		if n == "TMPDIR" || tempName.MatchString(n) {
			return temporary
		}
		if x.Exp != nil && x.Exp.Word != nil && len(x.Exp.Word.Parts) > 0 && strings.ContainsAny(x.Exp.Op.String(), "-=") {
			found = append(found, s.place(bound{x.Exp.Word, b.in}, deep+1))
		}
		if n[0] >= '1' && n[0] <= '9' {
			if i := int(n[0] - '1'); len(n) == 1 && b.in != nil && i < len(b.in.args) && !s.places.asked[asked{n, b.in}] {
				s.places.asked[asked{n, b.in}] = true
				found = append(found, s.place(b.in.args[i], deep+1))
			}
			break
		}
		if home.MatchString(n) {
			return lasting
		}
		if n == "PWD" {
			return relative
		}
		for i, v := range s.places.set[n] {
			e := b.in
			if e == nil || v.in != e.name {
				e = nil
			}
			if q := (asked{fmt.Sprint(n, i), e}); !s.places.asked[q] { // each value once: the answer is the same, also for x="$x/y"
				s.places.asked[q] = true
				found = append(found, s.place(bound{v.w, e}, deep+1))
			}
		}
	}
	best := unknown
	for _, p := range found {
		if p == temporary {
			return temporary
		}
		best = max(best, p)
	}
	return best
}

func (s *Script) kept(b bound) bool {
	switch s.place(b, 0) {
	case lasting:
		return true
	case relative:
		return !s.places.toTemp
	}
	return false
}

// lasting: 2 if a lasting command may start in this piece, else 0
func (s *Script) lasting(st []*syntax.Stmt, not *syntax.CallExpr, e *env) Level {
	if s.places == nil {
		s.index()
	}
	found := false
	var visit func(n syntax.Node) bool
	visit = func(n syntax.Node) bool {
		if found {
			return false
		}
		switch c := n.(type) {
		case *syntax.FuncDecl:
			return false
		case *syntax.WhileClause:
			if s.optionLoop(c) {
				return false
			}
		case *syntax.ForClause:
			if s.argLoop(c) {
				return false
			}
		case *syntax.BinaryCmd:
			if (c.Op == syntax.Pipe || c.Op == syntax.PipeAll) && s.isLog(c.Y) {
				syntax.Walk(c.X, visit)
				return false
			}
		case *syntax.Stmt:
			if x, ok := c.Cmd.(*syntax.CallExpr); ok && len(x.Args) == 1 && x.Args[0].Lit() == "exec" {
				return false // exec > >(tee log)
			}
			if c.Cmd != nil {
				syntax.Walk(c.Cmd, visit)
			}
			for _, r := range c.Redirs {
				t := s.text(r.Word)
				if r.Hdoc == nil && !logRe.MatchString(t) && !strings.HasPrefix(t, ">(") {
					if writes(r) && s.kept(bound{r.Word, e}) {
						found, s.places.by = true, "> "+t
					}
					syntax.Walk(r.Word, visit)
				}
			}
			return false
		case *syntax.CallExpr:
			if c == not {
				return false
			}
			if len(c.Args) > 0 && s.lastingCall(c, e) {
				found = true
				if s.body(c.Args[0].Lit()) == nil {
					s.places.by = s.text(c)
				}
			}
		}
		return true
	}
	for _, x := range st {
		syntax.Walk(x, visit)
	}
	if found {
		return 2
	}
	return 0
}

func (s *Script) isLog(st *syntax.Stmt) bool {
	c, ok := st.Cmd.(*syntax.CallExpr)
	if !ok || len(c.Args) == 0 {
		return false
	}
	name, args := command(c)
	if name == "tee" {
		for _, a := range args {
			if logRe.MatchString(s.text(a)) {
				return true
			}
		}
	}
	return false
}

func (s *Script) lastingCall(c *syntax.CallExpr, e *env) bool {
	var w []bound
	for _, a := range c.Args { // "$@" is what the function was called with
		if isArgs(s.text(a)) {
			if e != nil {
				w = append(w, e.args...)
			}
			continue
		}
		w = append(w, bound{a, e})
	}
	return s.lastingWords(w)
}

func (s *Script) lastingWords(w []bound) bool {
	// past sudo, env and the like
	for len(w) > 0 {
		n := w[0].w.Lit()
		base := n[strings.LastIndexByte(n, '/')+1:]
		if n == "" && len(w) > 1 { // $SUDO apt-get
			q := w[1].w.Lit()
			q = q[strings.LastIndexByte(q, '/')+1:]
			if installers[q] || services[q] || accounts[q] || filers[q] || unpackers[q] || passOn[q] || q == "git" || q == "curl" || q == "wget" || q == "sed" || s.body(q) != nil {
				w = w[1:]
				continue
			}
			return false
		}
		if !passOn[base] {
			break
		}
		if base == "command" && len(w) > 1 && strings.HasPrefix(w[1].w.Lit(), "-") {
			return false
		}
		for w = w[1:]; len(w) > 0; w = w[1:] {
			o := w[0].w.Lit()
			if (o == "-u" || o == "-g" || o == "-n" && base == "nice") && len(w) > 1 {
				w = w[1:]
			} else if !strings.HasPrefix(o, "-") && !strings.Contains(o, "=") && !strings.Contains(s.text(w[0].w), "=") {
				break
			}
		}
	}
	if len(w) == 0 {
		return false
	}
	name := w[0].w.Lit()
	if body := s.body(name); body != nil {
		return s.lastingFunc(name, body, w[1:])
	}
	name = name[strings.LastIndexByte(name, '/')+1:]
	args := w[1:]
	first := func(of map[string]bool, among int) bool { // one of the first words that are no options
		n := 0
		for _, a := range args {
			t := a.w.Lit()
			if of[t] {
				return true
			}
			if t != "" && t[0] != '-' {
				if n++; n >= among {
					return false
				}
			}
		}
		return false
	}
	switch {
	case name == "pacman" || name == "yay" || name == "paru":
		for _, a := range args {
			t := a.w.Lit()
			if len(t) > 1 && t[0] == '-' && (t[1] == 'S' && strings.Trim(t[2:], "yu") == "" && t != "-Sy" && t != "-Syy" || t[1] == 'U') || t == "--sync" {
				return true
			}
		}
		return false
	case name == "emerge" || name == "xbps-install" || name == "pkg_add":
		return len(args) > 0
	case name == "dpkg" || name == "rpm":
		return first(set("-i --install -U -ivh -Uvh -iv -Uv --upgrade --import"), 1)
	case installers[name]:
		return first(installWords, 3)
	case name == "python" || name == "python3" || name == "":
		return name != "" && first(set("pip"), 2) && first(installWords, 3)
	case services[name]:
		return first(serviceWords, 3)
	case accounts[name]:
		return len(args) > 0 && !first(set("-l"), 1)
	case name == "git":
		for i, a := range args {
			if t := a.w.Lit(); gitWords[t] {
				if t == "clone" {
					op := operands(args[i+1:], "bco", set("--branch --depth --origin --config --filter --reference --jobs"))
					if len(op) > 1 {
						return s.kept(op[len(op)-1])
					}
				} else if t == "checkout" || t == "reset" {
					return false
				}
				for j, b := range args[:i] {
					if b.w.Lit() == "-C" && j+1 < i {
						return s.kept(args[j+1])
					}
				}
				return !s.places.toTemp
			}
		}
		return false
	}
	at := func(op []bound) bool { return len(op) > 0 && s.kept(op[len(op)-1]) }
	op := operands(args, takes[name], takesLong[name])
	option := func(short byte, long string) (bound, bool) {
		for i, a := range args {
			t := a.w.Lit()
			if t == "" && len(a.w.Parts) > 0 {
				t, _ = text(a.w.Parts[0])
			}
			if long != "" && strings.HasPrefix(t, long+"=") {
				return bound{&syntax.Word{Parts: append([]syntax.WordPart{&syntax.Lit{Value: t[len(long)+1:]}}, a.w.Parts[1:]...)}, a.in}, true
			}
			if i+1 < len(args) && (t == long && long != "" || len(t) > 1 && t[0] == '-' && t[1] != '-' && t[len(t)-1] == short) {
				return args[i+1], true
			}
		}
		return bound{}, false
	}
	has := func(letters string) bool {
		for _, a := range args {
			if t := a.w.Lit(); len(t) > 1 && t[0] == '-' && t[1] != '-' && strings.ContainsAny(t[1:], letters) {
				return true
			}
		}
		return false
	}
	switch name {
	case "mv", "cp", "ln", "install", "rsync":
		if name == "install" && has("d") {
			return false
		}
		if t, ok := option('t', "--target-directory"); ok && name != "rsync" {
			return s.kept(t)
		}
		return len(op) > 1 && at(op) || name == "ln" && len(op) == 1 && !s.places.toTemp
	case "chmod", "chown", "chgrp":
		return len(op) > 1 && at(op)
	case "tee":
		for _, a := range op {
			if !logRe.MatchString(s.text(a.w)) && s.kept(a) {
				return true
			}
		}
		return false
	case "dd":
		for _, a := range args {
			if t := s.text(a.w); strings.HasPrefix(t, "of=") {
				return !strings.HasPrefix(t, "of=/dev/") && !strings.HasPrefix(t, "of=/tmp")
			}
		}
		return false
	case "tar":
		letters := ""
		for i, a := range args {
			if t := a.w.Lit(); t != "" && (i == 0 && t[0] != '-' || t[0] == '-' && len(t) > 1 && t[1] != '-') {
				letters += strings.TrimPrefix(t, "-")
			} else if t == "--extract" {
				letters += "x"
			}
		}
		if t, ok := option('C', "--directory"); ok {
			return strings.Contains(letters, "x") && s.kept(t)
		}
		return strings.Contains(letters, "x") && !strings.Contains(letters, "O") && !s.places.toTemp
	case "unzip":
		if has("plt") {
			return false
		}
		if t, ok := option('d', ""); ok {
			return s.kept(t)
		}
		return len(op) > 0 && !s.places.toTemp
	case "sed":
		inplace := false
		for _, a := range args {
			t := a.w.Lit()
			inplace = inplace || strings.HasPrefix(t, "-i") || strings.HasPrefix(t, "--in-place")
		}
		return inplace && at(op)
	case "curl":
		if t, ok := option('o', "--output"); ok {
			return s.kept(t)
		}
		if t, ok := option('\x00', "--output-dir"); ok {
			return s.kept(t)
		}
		return (has("O") || first(set("--remote-name"), 9)) && !s.places.toTemp
	case "wget":
		if t, ok := option('O', "--output-document"); ok {
			return s.kept(t)
		}
		if t, ok := option('P', "--directory-prefix"); ok {
			return s.kept(t)
		}
		return len(op) > 0 && !has("O") && !first(set("--spider"), 9) && !s.places.toTemp
	}
	if unpackers[name] {
		return !has("ct") && at(op)
	}
	return false
}

// operands: the words that are no options and no values of options
func operands(args []bound, takes string, long map[string]bool) (out []bound) {
	skip := false
	for _, a := range args {
		t := a.w.Lit()
		switch {
		case skip:
			skip = false
		case strings.HasPrefix(t, "--"):
			skip = long[t]
		case len(t) > 1 && t[0] == '-':
			skip = strings.ContainsRune(takes, rune(t[len(t)-1]))
		default:
			out = append(out, a)
		}
	}
	return
}

func (s *Script) lastingFunc(name string, body *syntax.Stmt, args []bound) bool {
	key := name
	for _, a := range args { // the answer depends on the words only through these
		key += "\x00" + string(rune('0'+s.place(a, 0))) + s.resolved(a, 0)
	}
	if r, ok := s.places.memo[key]; ok {
		return r
	}
	if s.places.stack[name] || len(s.places.stack) > 40 {
		s.places.round = true // a function that calls itself: this answer is not the whole one
		return false
	}
	before := s.places.round
	s.places.round = false
	s.places.stack[name] = true
	r := s.lasting([]*syntax.Stmt{body}, nil, &env{name, args}) == 2
	delete(s.places.stack, name)
	if r || !s.places.round {
		s.places.memo[key] = r
	}
	s.places.round = s.places.round || before
	return r
}

// resolved: the text of a word, with the words of the calls around it put in
func (s *Script) resolved(b bound, deep int) string {
	t := s.text(b.w)
	if b.in == nil || deep > 6 || !strings.Contains(t, "$") {
		return t
	}
	for _, a := range b.in.args {
		t += "\x01" + s.resolved(a, deep+1)
	}
	return t
}
