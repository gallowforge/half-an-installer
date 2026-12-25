// The model: what a shell that reads a script from a pipe has run when the pipe ends after k bytes.
// Nothing here runs a script. A script is parsed once; the last, unfinished piece is parsed again for each byte of it.
//
// 1. A shell runs a script unit by unit. A unit is one or more commands that end at the same newline (with their here-documents).
// 2. After k bytes it has run every unit whose newline has arrived.
// 3. At the end of input the shell takes the rest as it is. If the rest is a complete command it runs, newline or not; if not, the shell reports an error.
package main

import (
	"bytes"
	"regexp"
	"slices"
	"strings"

	"mvdan.cc/sh/v3/syntax"
)

type Unit struct {
	Start, End int // bytes; End is one past the newline that lets the shell run it
	Stmts      []*syntax.Stmt
	Level      Level // how far it can go
	Last       bool  // ends the script whatever follows (exit, exec)
}

type Script struct {
	Src    []byte
	Lang   syntax.LangVariant
	File   *syntax.File
	Units  []Unit
	Known  map[string]bool // commands that exist on a small system
	Narrow bool            // the narrow reading (lasting.go) instead of the plan's
	given  bool            // the script sets its own arguments, so "$1" need not be empty
	names  [][2]int        // where a name is being defined
	places *places
	whole  *syntax.CallExpr // a call that has all its words, and a letter more
	spans  [][2]int         // a cut strictly inside leaves something open
	funcs  []funcAt
	tails  map[int]Tail
}

type funcAt struct {
	name string
	in   string // the function whose body defines it; it exists only once that one has been called
	end  int
	body *syntax.Stmt
}

// Tail is what the shell makes of the unfinished last unit.
type Tail struct {
	Stmts   []*syntax.Stmt
	Error   string // "syntax", "not found", "folder", "refused" or ""
	Msg     string
	Altered *Altered
	Level   Level // how far the part that runs can go
	Rest    Level // the same without a command whose words the cut has changed
	Missing Level // how far the commands of the unit go that the cut took away
	Other   Level // the same without the command whose words the cut has changed
	Lost    Level // the same as Missing if a command whose words the cut has changed fails
}

type Altered struct {
	Name, Got, Want string
	Listed          bool
	Offset          int
}

func parse(src []byte, lang syntax.LangVariant) (*syntax.File, error) {
	p := syntax.NewParser(syntax.Variant(lang))
	return p.Parse(bytes.NewReader(src), "")
}

var hereRe = regexp.MustCompile("unclosed here-document [`']?(.*?)[`']?$")

// parseEnd parses as a shell does at the end of input: an unfinished here-document ends there.
func parseEnd(src []byte, lang syntax.LangVariant) (*syntax.File, error) {
	f, err := parse(src, lang)
	for i := 0; err != nil && i < 6; i++ {
		m := hereRe.FindStringSubmatch(err.Error())
		if m == nil {
			break
		}
		src = append(append(append([]byte{}, src...), '\n'), []byte(m[1]+"\n")...)
		f, err = parse(src, lang)
	}
	return f, err
}

func off(p syntax.Pos) int { return int(p.Offset()) }

func Load(src []byte, lang syntax.LangVariant, known map[string]bool) (*Script, error) {
	return LoadAs(src, lang, known, false)
}

func LoadAs(src []byte, lang syntax.LangVariant, known map[string]bool, narrow bool) (*Script, error) {
	src = bytes.Clone(src)
	for i, c := range src { // a shell takes every byte beyond ASCII as a letter; the parser would refuse half a character
		if c >= 0x80 {
			src[i] = 'x'
		}
	}
	f, err := parseEnd(src, lang)
	if err != nil {
		return nil, err
	}
	s := &Script{Src: src, Lang: lang, File: f, Known: known, Narrow: narrow, tails: map[int]Tail{}}
	for _, st := range f.Stmts {
		a, e := off(st.Pos()), s.stmtEnd(st)
		if n := len(s.Units); n > 0 && a < s.Units[n-1].End {
			u := &s.Units[n-1]
			u.Stmts = append(u.Stmts, st)
			u.End = max(u.End, e)
			continue
		}
		s.Units = append(s.Units, Unit{Start: a, End: e, Stmts: []*syntax.Stmt{st}})
	}
	for i := range s.Units {
		u := &s.Units[i]
		for _, st := range u.Stmts {
			s.define(st, "", u.End)
		}
	}
	s.look(f)
	for i := range s.Units {
		u := &s.Units[i]
		u.Level = s.reach(u.Stmts)
		for _, st := range u.Stmts {
			if c, ok := st.Cmd.(*syntax.CallExpr); ok && !st.Background && len(c.Args) > 0 {
				if n := c.Args[0].Lit(); n == "exit" || n == "exec" && len(c.Args) > 1 {
					u.Last = true
				}
			}
		}
		if u.Last {
			s.Units = s.Units[:i+1]
			break
		}
	}
	for _, u := range s.Units {
		for _, st := range u.Stmts {
			s.span(st)
		}
	}
	return s, nil
}

func (s *Script) define(n syntax.Node, in string, end int) {
	syntax.Walk(n, func(n syntax.Node) bool {
		d, ok := n.(*syntax.FuncDecl)
		if !ok || d.Name == nil {
			return true
		}
		s.funcs = append(s.funcs, funcAt{d.Name.Value, in, end, d.Body})
		s.define(d.Body, d.Name.Value, end)
		return false
	})
}

// called: a function has been called by a line that ends before "at"
func (s *Script) called(name string, at int) (r bool) {
	for _, u := range s.Units {
		for _, st := range u.Stmts {
			if u.End <= at && !r {
				syntax.Walk(st, func(n syntax.Node) bool {
					if c, ok := n.(*syntax.CallExpr); ok && len(c.Args) > 0 && c.Args[0].Lit() == name {
						r = true
					}
					_, inside := n.(*syntax.FuncDecl)
					return !inside
				})
			}
		}
	}
	return
}

// stmtEnd is one past the newline that ends the line of the statement, its here-documents included.
func (s *Script) stmtEnd(st *syntax.Stmt) int {
	e := off(st.End())
	for e < len(s.Src) && s.Src[e] != '\n' { // blanks, a comment, or the next command of the same line, which moves the end itself
		e++
	}
	e = min(e+1, len(s.Src))
	syntax.Walk(st, func(n syntax.Node) bool {
		if r, ok := n.(*syntax.Redirect); ok && r.Hdoc != nil {
			h := off(r.Hdoc.End())
			for h < len(s.Src) && s.Src[h] != '\n' { // the line of the closing word
				h++
			}
			e = max(e, min(h+1, len(s.Src)))
		}
		return true
	})
	return e
}

// span notes the pieces that stay open until their last byte: quotes, substitutions, compound commands.
func (s *Script) span(n syntax.Node) {
	add := func(n syntax.Node, open int) { s.spans = append(s.spans, [2]int{off(n.Pos()) + open, off(n.End())}) }
	syntax.Walk(n, func(n syntax.Node) bool {
		switch x := n.(type) {
		case *syntax.IfClause:
			add(x, 2)
		case *syntax.WhileClause:
			add(x, 5)
		case *syntax.ForClause:
			add(x, 3)
		case *syntax.CaseClause:
			add(x, 4)
		case *syntax.Block, *syntax.Subshell:
			add(x, 1)
		case *syntax.TestClause:
			add(x, 2)
		case *syntax.SglQuoted:
			if x.Dollar {
				add(x, 2)
			} else {
				add(x, 1)
			}
		case *syntax.DblQuoted:
			if x.Dollar {
				add(x, 2)
			} else {
				add(x, 1)
			}
		case *syntax.CmdSubst:
			if x.Backquotes {
				add(x, 1)
			} else {
				add(x, 2)
			}
		case *syntax.Redirect:
			return x.Hdoc == nil // the body of a here-document may end anywhere
		default:
			return true
		}
		return false
	})
}

func (s *Script) open(k int) bool {
	for _, p := range s.spans {
		if p[0] <= k && k < p[1] {
			return true
		}
	}
	return false
}

func (s *Script) unitAt(k int) int { // the unit that is open after k bytes, or -1
	lo, hi := 0, len(s.Units)
	for lo < hi {
		m := (lo + hi) / 2
		if s.Units[m].End <= k {
			lo = m + 1
		} else {
			hi = m
		}
	}
	if lo < len(s.Units) && s.Units[lo].Start < k {
		return lo
	}
	return -1
}

func (s *Script) Tail(i, k int) Tail {
	if t, ok := s.tails[k]; ok {
		return t
	}
	t := s.tail(i, k)
	kept := t
	kept.Stmts = nil // the parsed tail of every cut of a large script would fill the memory
	s.tails[k] = kept
	return t
}

func (s *Script) tail(i, k int) (t Tail) {
	u := s.Units[i]
	if s.open(k) {
		return Tail{Error: "syntax", Msg: "something is still open"}
	}
	f, err := parseEnd(s.Src[u.Start:k], s.Lang)
	if err != nil {
		return Tail{Error: "syntax", Msg: err.Error()}
	}
	t.Stmts = f.Stmts
	t.Level = s.reach(t.Stmts)
	if n := len(t.Stmts); n > 0 && folder(t.Stmts[n-1]) {
		t.Stmts = t.Stmts[:n-1]
		t.Error, t.Level, t.Missing = "folder", s.reach(t.Stmts), s.missing(t.Stmts, u.Stmts, u.Start)
		return t
	}
	if s.nestedFolder(t.Stmts) { // "a && b >/", from "a && b >/dev/null": a runs, b does not start
		t.Error, t.Level, t.Missing = "folder", s.reach(t.Stmts), s.missing(t.Stmts, u.Stmts, u.Start)
		return t
	}
	full := map[int]*syntax.CallExpr{}
	for _, st := range u.Stmts {
		syntax.Walk(st, func(n syntax.Node) bool {
			if c, ok := n.(*syntax.CallExpr); ok {
				full[off(c.Pos())] = c
			}
			return true
		})
	}
	// the command that the cut touches: the last one, if nothing but blanks stands behind it
	var last *syntax.CallExpr
	for _, st := range t.Stmts {
		syntax.Walk(st, func(n syntax.Node) bool {
			if c, ok := n.(*syntax.CallExpr); ok && (last == nil || off(c.Pos()) > off(last.Pos())) {
				last = c
			}
			return true
		})
	}
	if last != nil && len(last.Args) > 0 && !s.skipped(t.Stmts, last) {
		w := full[off(last.Pos())+u.Start]
		name := last.Args[0].Lit()
		cutName := w == nil || len(w.Args) == 0 || src(s.Src, w.Args[0], 0) != src(s.Src, last.Args[0], u.Start)
		changed := w == nil || s.words(last, u.Start) != s.words(w, 0)
		own := s.function(name, u.Start)
		if own && w != nil && changed && !cutName && strings.HasPrefix(s.words(last, u.Start), s.words(w, 0)+" ") {
			// "main 2", from "main 2>&1", or "main $", from "main $1": the function has all its words, and a letter more. Nothing is lost.
			changed, s.whole = false, last
			defer func() { s.whole = nil }()
		}
		t.Rest, t.Lost = s.reachExcept(t.Stmts, last), s.missing(t.Stmts, u.Stmts, u.Start, last)
		fails := func(e string) Tail { // the command that the cut touches does nothing; what stands before it in the same unit has run
			t.Error, t.Level, t.Missing = e, t.Rest, t.Lost
			return t
		}
		if cutName && name != "" && !s.exists(name, u.Start) {
			return fails("not found")
		}
		if name == "[" && last.Args[len(last.Args)-1].Lit() != "]" {
			return fails("not found") // "[: missing `]'"
		}
		if cutName && len(last.Args) == 1 && !own {
			// "install_all" cut to "install", "print_end" to "pr": another program starts without a word to work on
			if filers[name] {
				return fails("refused")
			}
			return fails("")
		}
		if prog, args := command(last); !own && (filers[prog] || prog == "curl" || prog == "wget") && changed {
			if refuses(prog, args, piped(t.Stmts, last)) {
				return fails("refused")
			}
			if idle(prog, args) {
				return fails("")
			}
		}
		if changed {
			prog, _ := command(last)
			want := ""
			if w != nil {
				want = s.words(w, 0)
			}
			t.Other = s.missing(t.Stmts, u.Stmts, u.Start, nil, w)
			t.Altered = &Altered{Name: prog, Got: s.words(last, u.Start), Want: want, Listed: filers[prog] && !own, Offset: k}
		}
	}
	t.Missing = s.missing(t.Stmts, u.Stmts, u.Start)
	return t
}

func operand(args []*syntax.Word) bool {
	for _, a := range args {
		if w := a.Lit(); !strings.HasPrefix(w, "-") || w == "-" {
			return true
		}
	}
	return false
}

func src(b []byte, n syntax.Node, base int) string {
	return string(b[off(n.Pos())+base : off(n.End())+base])
}

// words of a call, without those that are empty when a script is piped without options. A function that never looks at its words is the
// same call with any of them; for everything else an empty "$1" is the same as none.
func (s *Script) words(c *syntax.CallExpr, base int) string {
	if len(c.Args) == 0 {
		return ""
	}
	name := c.Args[0].Lit()
	body := s.body(name)
	if body != nil && !reads(body) {
		return name
	}
	var out []string
	for _, a := range c.Args {
		t := src(s.Src, a, base)
		if isArgs(t) || !s.given && isEmpty(t) {
			continue
		}
		out = append(out, t)
	}
	return strings.Join(out, " ")
}

// missing compares the commands and the files written to in a unit with those of its cut version. Left out on both sides: what stands
// after "||" behind a command that has succeeded, a log, and the commands in "not".
func (s *Script) missing(cut, full []*syntax.Stmt, base int, not ...*syntax.CallExpr) (l Level) {
	list := func(st []*syntax.Stmt, base int, f func(text string, l Level)) {
		var visit func(n syntax.Node) bool
		visit = func(n syntax.Node) bool {
			switch c := n.(type) {
			case *syntax.FuncDecl:
				return false
			case *syntax.BinaryCmd:
				if c.Op == syntax.OrStmt && s.sure(c.X) || (c.Op == syntax.Pipe || c.Op == syntax.PipeAll) && s.logPipe(c, base) {
					syntax.Walk(c.X, visit)
					return false
				}
			case *syntax.Stmt:
				if c.Cmd != nil && len(c.Redirs) > 0 && s.changes(c.Cmd) {
					syntax.Walk(c.Cmd, visit)
					for _, r := range c.Redirs {
						if !s.logRedirect(c.Cmd, r, base) {
							syntax.Walk(r, visit)
						}
					}
					return false
				}
			case *syntax.CallExpr:
				if len(c.Args) > 0 && !slices.Contains(not, c) {
					if c == s.whole {
						c = &syntax.CallExpr{Args: c.Args[:len(c.Args)-1]}
					}
					f(s.words(c, base), s.reach([]*syntax.Stmt{{Cmd: c}}))
				}
			case *syntax.Redirect:
				if q := s.reach([]*syntax.Stmt{{Redirs: []*syntax.Redirect{c}}}); writes(c) {
					f(">"+src(s.Src, c.Word, base), q)
				}
			}
			return true
		}
		for _, x := range st {
			syntax.Walk(x, visit)
		}
	}
	has := map[string]int{}
	list(cut, base, func(t string, _ Level) { has[t]++ })
	list(full, 0, func(t string, q Level) {
		if has[t]--; has[t] < 0 {
			l = max(l, q)
		}
	})
	return l
}

// State is what the shell has done when the script ends after k bytes.
type State struct {
	Ran   Level  // how far the commands that have run can go
	Left  Level  // how far those that are missing would go
	Error string // what the error is: "syntax", "not found", "folder", "refused" or ""
	Done  int    // units that have run completely
	Tail  *Tail  // the unfinished unit
	Out   bool   // the narrow reading does not judge this cut
}

func (s *Script) At(k int) State {
	st := State{Out: s.Narrow && s.defining(k)}
	for st.Done < len(s.Units) && s.Units[st.Done].End <= k {
		st.Ran = max(st.Ran, s.Units[st.Done].Level)
		st.Done++
	}
	if i := s.unitAt(k); i >= 0 {
		t := s.Tail(i, k)
		st.Tail, st.Error = &t, t.Error
		st.Ran = max(st.Ran, t.Level)
		st.Left = t.Missing
		if t.Error == "syntax" {
			st.Left = s.Units[i].Level
		}
		if s.Narrow && t.Altered != nil && st.Before(s, t) < 2 {
			st.Left = t.Other // "another" lasting command is missing, not the one that the cut has changed
		}
		for _, u := range s.Units[i+1:] {
			st.Left = max(st.Left, u.Level)
		}
		return st
	}
	for _, u := range s.Units[st.Done:] {
		st.Left = max(st.Left, u.Level)
	}
	return st
}

// Before: how far everything goes that has run before the command that the cut has changed
func (st State) Before(s *Script, t Tail) (l Level) {
	for _, u := range s.Units[:st.Done] {
		l = max(l, u.Level)
	}
	return max(l, t.Rest)
}

// Strict is the other end of what the text leaves open: a command whose words the cut has changed always fails, and says so.
// At takes it that such a command succeeds. The truth lies between the two: "rm -rf /a/b" cut short runs, "tar -xzf a.tg" finds no file.
func (s *Script) Strict(k int) State {
	st := s.At(k)
	if t := st.Tail; t != nil && t.Altered != nil && t.Error == "" {
		st.Ran, st.Left, st.Error = t.Rest, max(st.Left, t.Lost), "changed"
		for _, u := range s.Units[:st.Done] {
			st.Ran = max(st.Ran, u.Level)
		}
	}
	return st
}

// Class sorts a cut. "Has run" means: a command of at least this level.
//
//	n  nothing has run, the shell reports an error      q  nothing has run, no error
//	e  a part has run, the shell reports an error       h  a part has run, no error
//	w  all has run
//	x  the narrow reading leaves this cut out
func (st State) Class(at Level) byte {
	switch {
	case st.Out:
		return 'x'
	case st.Ran >= at && st.Left < at:
		return 'w'
	case st.Ran >= at && st.Error != "":
		return 'e'
	case st.Ran >= at:
		return 'h'
	case st.Error != "":
		return 'n'
	}
	return 'q'
}

func (s *Script) exists(name string, at int) bool {
	if s.Known[name] || builtin[name] || s.Lang != syntax.LangPOSIX && bashOnly[name] {
		return true
	}
	return s.function(name, at)
}

func (s *Script) function(name string, at int) bool {
	for _, f := range s.funcs {
		if f.name == name && f.end <= at && (f.in == "" || s.called(f.in, at)) {
			return true
		}
	}
	return false
}
