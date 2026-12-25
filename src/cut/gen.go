package main

import (
	"fmt"
	"math/rand"
	"strings"

	"mvdan.cc/sh/v3/syntax"
)

// Gen writes a new script with the grammar of a real one and none of its commands: every command is "mark N", which only
// notes that it was called. Names, words and here-documents become meaningless letters; quotes, line ends, functions, loops,
// pipes and the last byte stay as they were. Conditions are fixed so that the run is the same every time.
type Gen struct {
	r     *rand.Rand
	b     strings.Builder
	n     int
	src   []byte
	funcs map[string]int // name -> number, once defined
	in    int            // number of the function being written, 0 at the top level
	hdocs []string
	bash  bool
	depth int
	// straight: a script in which every branch is taken, so that what may run is what does run, and "unfinished" can be held against a real shell
	straight bool
	effect   map[int]bool // functions that call a marker
	names    map[int]string
}

func Straight(s *Script, seed int64, maxUnits int) string {
	g := &Gen{r: rand.New(rand.NewSource(seed)), src: s.Src, funcs: map[string]int{}, bash: s.Lang != syntax.LangPOSIX, straight: true, effect: map[int]bool{}, names: map[int]string{}}
	return g.write(s, maxUnits)
}

func Skeleton(s *Script, seed int64, maxUnits int) string {
	g := &Gen{r: rand.New(rand.NewSource(seed)), src: s.Src, funcs: map[string]int{}, bash: s.Lang != syntax.LangPOSIX}
	return g.write(s, maxUnits)
}

func (g *Gen) write(s *Script, maxUnits int) string {
	units := s.Units
	if len(units) > maxUnits { // the end always stays: it decides about protection
		a := g.r.Intn(len(units) - maxUnits + 1)
		units = append(append([]Unit{}, units[a:a+maxUnits-2]...), units[len(units)-2:]...)
	}
	ended := false
	for i, u := range units {
		if g.straight && i == len(units)-1 {
			ended = g.last(u)
			if ended {
				break
			}
		}
		if g.r.Intn(3) == 0 {
			g.b.WriteString("# " + g.letters("a comment, not more") + "\n")
		}
		for j, st := range u.Stmts {
			if j > 0 {
				g.b.WriteString("; ")
			}
			g.stmt(st)
		}
		if i < len(units)-1 || len(s.Src) > 0 && s.Src[len(s.Src)-1] == '\n' {
			g.nl()
		}
		if g.b.Len() > 2600 {
			break
		}
	}
	for _, h := range g.hdocs {
		g.b.WriteString("\n" + h)
	}
	return g.b.String()
}

func (g *Gen) nl() {
	g.b.WriteByte('\n')
	for _, h := range g.hdocs {
		g.b.WriteString(h)
	}
	g.hdocs = nil
}

// letters keeps the length, the breaks and a few harmless signs
func (g *Gen) letters(s string) string {
	if len(s) > 28 {
		s = s[:28]
	}
	return strings.Map(func(c rune) rune {
		switch {
		case c >= 'a' && c <= 'z', c >= 'A' && c <= 'Z', c >= '0' && c <= '9':
			return rune("bdghjkqvxyz"[g.r.Intn(11)])
		case strings.ContainsRune("/._-:,+% \n", c):
			return c
		}
		return 'z'
	}, s)
}

func (g *Gen) mark() string {
	g.n++
	t := fmt.Sprintf("mark %d", g.n)
	if g.straight {
		t += []string{"", "", "", ` "$1"`, ` "$@"`, " $1"}[g.r.Intn(6)]
	}
	return t
}

// last writes the last line of a straight script: mostly a call of the last function that does something, with one of the endings that real scripts have.
func (g *Gen) last(u Unit) bool {
	call := ""
	for i := len(g.funcs); i > 0 && call == ""; i-- {
		if g.effect[i] {
			call = g.names[i]
		}
	}
	end := "\n"
	if g.r.Intn(4) == 0 {
		end = ""
	}
	switch k := g.r.Intn(8); {
	case call != "" && k < 6:
		g.b.WriteString(call + []string{` "$@"`, ` "$1"`, ` "${@}"`, " bdg", ` "$0" "$@"`, ""}[g.r.Intn(6)] + []string{"", " || exit 1", " || " + g.mark(), " 2>&1 | /usr/bin/tee log.txt", " >>log.txt", " && : done"}[k] + end)
	case k == 6 && g.bash:
		g.b.WriteString("{\n" + g.mark() + "\n" + g.mark() + "\n} 1> >(/usr/bin/tee log.txt) 2>&1" + end)
	case k >= 6:
		g.b.WriteString("{\n" + g.mark() + "\n" + g.mark() + "\n} 2>&1 | /usr/bin/tee log.txt" + end)
	default:
		return false
	}
	return true
}

func (g *Gen) word(w *syntax.Word) string {
	var b strings.Builder
	for i, p := range w.Parts {
		b.WriteString(g.part(p, i == 0 && len(w.Parts) == 1, false))
		if i > 4 {
			break
		}
	}
	if b.Len() == 0 {
		return "x"
	}
	return b.String()
}

func (g *Gen) part(p syntax.WordPart, alone, quoted bool) string {
	switch x := p.(type) {
	case *syntax.Lit:
		t := strings.ReplaceAll(g.letters(x.Value), "\n", "z")
		if !quoted {
			t = strings.ReplaceAll(t, " ", "z")
		}
		if t == "" {
			return "z"
		}
		return t
	case *syntax.SglQuoted:
		if x.Dollar && g.bash {
			return "$'" + g.letters(x.Value) + "'"
		}
		return "'" + g.letters(x.Value) + "'"
	case *syntax.DblQuoted:
		var b strings.Builder
		for i, q := range x.Parts {
			b.WriteString(g.part(q, false, true))
			if i > 4 {
				break
			}
		}
		return `"` + b.String() + `"`
	case *syntax.ParamExp:
		v := fmt.Sprintf("v%d", 1+g.r.Intn(9))
		if x.Short {
			return "$" + v
		}
		if x.Exp != nil {
			return "${" + v + ":-" + strings.ReplaceAll(g.letters("word"), " ", "z") + "}"
		}
		return "${" + v + "}"
	case *syntax.CmdSubst:
		if g.depth > 3 {
			return "z"
		}
		if x.Backquotes {
			return "`" + g.mark() + "`"
		}
		if g.r.Intn(3) == 0 {
			return "$(" + g.mark() + " | " + g.mark() + ")"
		}
		return "$(" + g.mark() + ")"
	case *syntax.ArithmExp:
		return "$((1 + 2))"
	}
	return "z"
}

func (g *Gen) stmts(st []*syntax.Stmt, max int) {
	if len(st) > max {
		st = st[:max]
	}
	for i, x := range st {
		if i > 0 {
			if x.Pos().Line() == st[i-1].End().Line() && len(g.hdocs) == 0 {
				g.b.WriteString("; ")
			} else {
				g.nl()
			}
		}
		g.stmt(x)
	}
}

func (g *Gen) block(open string, st []*syntax.Stmt, close string, a, b syntax.Pos) {
	g.b.WriteString(open)
	one := a.Line() == b.Line()
	if one {
		g.b.WriteByte(' ')
	} else {
		g.nl()
	}
	if len(st) == 0 {
		g.b.WriteString(":")
	}
	g.stmts(st, 5)
	if one && len(g.hdocs) == 0 {
		g.b.WriteString("; ")
	} else {
		g.nl()
	}
	g.b.WriteString(close)
}

func (g *Gen) stmt(st *syntax.Stmt) {
	g.depth++
	defer func() { g.depth-- }()
	if g.depth > 6 {
		g.b.WriteString(g.mark())
		return
	}
	switch c := st.Cmd.(type) {
	case nil:
		g.b.WriteString(g.mark())
	case *syntax.CallExpr:
		g.call(c)
	case *syntax.FuncDecl:
		was := g.in
		num := len(g.funcs) + 1
		g.in = num
		name := fmt.Sprintf("fn%02d", num)
		if g.straight {
			if num > 1 && g.r.Intn(3) == 0 { // a name that begins with the name of an earlier function
				name = g.names[num-1] + "_z"
			}
			g.names[num] = name
		}
		if g.bash && c.RsrvWord {
			g.b.WriteString("function ")
		}
		var body []*syntax.Stmt
		if bl, ok := c.Body.Cmd.(*syntax.Block); ok {
			body = bl.Stmts
		} else {
			body = []*syntax.Stmt{c.Body}
		}
		from := g.b.Len()
		g.block(name+"() {", body, "}", c.Body.Pos(), c.Body.End())
		if g.straight {
			text := g.b.String()[from+len(name):]
			g.effect[num] = strings.Contains(text, "mark ")
			for i := 1; i < num; i++ {
				g.effect[num] = g.effect[num] || g.effect[i] && strings.Contains(text, g.names[i])
			}
		}
		g.in = was
		if c.Name != nil {
			g.funcs[c.Name.Value] = num
		}
	case *syntax.IfClause:
		if g.straight {
			g.block("if "+[]string{g.mark(), "[ -n bb ]", "[ bb = bb ]"}[g.r.Intn(3)]+"; then", c.Then, "fi", c.Pos(), c.End())
			break
		}
		g.ifs(c, "if ")
	case *syntax.WhileClause:
		if g.straight {
			g.block("for i in b d; do", c.Do, "done", c.Pos(), c.End())
			break
		}
		g.block([]string{"while false; do", "for i in b d; do", "until " + g.mark() + "; do"}[g.r.Intn(3)], c.Do, "done", c.Pos(), c.End())
	case *syntax.ForClause:
		g.block([]string{"for i in bb dd; do", "for i in $v1 gg; do"}[g.r.Intn(2)], c.Do, "done", c.Pos(), c.End())
	case *syntax.CaseClause:
		if g.straight {
			g.b.WriteString("case bb in")
			g.nl()
			g.b.WriteString("*) ")
			if len(c.Items) == 0 || len(c.Items[0].Stmts) == 0 {
				g.b.WriteString(":")
			} else {
				g.stmts(c.Items[0].Stmts, 3)
			}
			if len(g.hdocs) > 0 {
				g.nl()
			}
			g.b.WriteString(" ;;")
			g.nl()
			g.b.WriteString("esac")
			break
		}
		g.b.WriteString("case " + []string{"bb", `"$v1"`, "$(" + g.mark() + ")"}[g.r.Intn(3)] + " in")
		g.nl()
		for i, it := range c.Items {
			if i > 3 {
				break
			}
			g.b.WriteString([]string{"bb) ", "gg | hh) ", "k*) ", "(bb) "}[g.r.Intn(4)])
			if len(it.Stmts) == 0 {
				g.b.WriteString(":")
			}
			g.stmts(it.Stmts, 3)
			if len(g.hdocs) > 0 {
				g.nl()
			}
			g.b.WriteString(" ;;")
			g.nl()
		}
		if g.r.Intn(2) == 0 {
			g.b.WriteString("*) " + g.mark() + " ;;")
			g.nl()
		}
		g.b.WriteString("esac")
	case *syntax.Block:
		g.block("{", c.Stmts, "}", c.Pos(), c.End())
	case *syntax.Subshell:
		g.b.WriteString("( ")
		g.stmts(c.Stmts, 4)
		if len(g.hdocs) > 0 {
			g.nl()
		}
		g.b.WriteString(" )")
	case *syntax.BinaryCmd:
		if g.straight && c.Op == syntax.OrStmt { // a change that succeeds, so the rest never starts; or a test that fails, so it does
			g.b.WriteString([]string{g.mark(), "[ -z bb ]"}[g.r.Intn(2)] + " || ")
			g.stmt(c.Y)
			break
		}
		g.stmt(c.X)
		if len(g.hdocs) > 0 { // a here-document in the middle of a list: its body comes at the next line
			g.b.WriteString(" " + c.Op.String())
			g.nl()
		} else if c.Y.Pos().Line() != c.X.End().Line() {
			g.b.WriteString(" " + c.Op.String())
			g.nl()
			g.b.WriteString("  ")
		} else {
			g.b.WriteString(" " + c.Op.String() + " ")
		}
		g.stmt(c.Y)
	case *syntax.TestClause:
		if g.bash {
			g.b.WriteString("[[ -n " + g.letters("word") + " ]]")
		} else {
			g.b.WriteString("[ -n " + g.letters("word") + " ]")
		}
	default:
		g.b.WriteString(g.mark())
	}
	for _, r := range st.Redirs {
		g.redir(r)
	}
}

func (g *Gen) ifs(c *syntax.IfClause, word string) {
	cond := []string{g.mark(), "! " + g.mark(), "[ -n bb ]", "[ -z bb ]", "[ bb = \"$v1\" ] || " + g.mark(), "false"}
	open := word + cond[g.r.Intn(len(cond))] + "; then"
	end := c.End()
	g.b.WriteString(open)
	one := c.Pos().Line() == end.Line()
	sep := func() {
		if one && len(g.hdocs) == 0 {
			g.b.WriteString("; ")
		} else {
			g.nl()
		}
	}
	if one {
		g.b.WriteString(" ")
	} else {
		g.nl()
	}
	g.stmts(c.Then, 4)
	sep()
	if e := c.Else; e != nil {
		if len(e.Cond) > 0 {
			g.ifs(e, "elif ")
			return
		}
		g.b.WriteString("else ")
		if !one {
			g.nl()
		}
		g.stmts(e.Then, 4)
		sep()
	}
	g.b.WriteString("fi")
}

func (g *Gen) call(c *syntax.CallExpr) {
	for i, a := range c.Assigns {
		if i > 0 {
			g.b.WriteByte(' ')
		}
		g.b.WriteString(fmt.Sprintf("v%d=", 1+g.r.Intn(9)))
		if a.Value != nil {
			g.b.WriteString(g.word(a.Value))
		}
	}
	if len(c.Args) == 0 {
		if len(c.Assigns) == 0 {
			g.b.WriteString(g.mark())
		}
		return
	}
	if len(c.Assigns) > 0 {
		g.b.WriteByte(' ')
	}
	name := c.Args[0].Lit()
	switch name {
	case "set", "trap", "exit", "return", "exec", "break", "continue", "shift", "cd", "umask", "local", "readonly", "export", "unset", "read", "eval", ".", "source", "wait", "command":
		if name == "set" && g.r.Intn(2) == 0 {
			g.b.WriteString("set -e")
		} else if name == "export" {
			g.b.WriteString("export v3=" + g.letters("abc"))
		} else if name == "exit" && g.in == 0 && g.depth == 1 {
			g.b.WriteString("exit 0")
		} else {
			g.b.WriteString(":")
		}
		return
	case "[", "test":
		g.b.WriteString("[ -n " + g.letters("word") + " ]")
		return
	}
	if num, ok := g.funcs[name]; ok && (g.in == 0 || num < g.in) {
		name := fmt.Sprintf("fn%02d", num)
		if g.straight {
			name = g.names[num]
		}
		g.b.WriteString(name)
	} else {
		g.b.WriteString(g.mark())
	}
	line := c.Args[0].End().Line()
	for i, a := range c.Args[1:] {
		if i > 5 {
			break
		}
		if a.Pos().Line() != line {
			g.b.WriteString(" \\\n    ")
		} else {
			g.b.WriteByte(' ')
		}
		line = a.End().Line()
		if t := g.srcOf(a); isArgs(t) || g.straight && isEmpty(t) {
			g.b.WriteString(t)
		} else {
			g.b.WriteString(g.word(a))
		}
	}
}

func (g *Gen) srcOf(n syntax.Node) string { return string(g.src[off(n.Pos()):off(n.End())]) }

func (g *Gen) redir(r *syntax.Redirect) {
	n := ""
	if r.N != nil {
		n = r.N.Value
	}
	switch r.Op {
	case syntax.Hdoc, syntax.DashHdoc:
		word, quoted := []string{"EOF", "END"}[g.r.Intn(2)], len(r.Word.Parts) == 1 && r.Word.Lit() == ""
		body := ""
		if r.Hdoc != nil {
			for i, p := range r.Hdoc.Parts {
				if i > 3 {
					break
				}
				if l, ok := p.(*syntax.Lit); ok {
					body += g.letters(l.Value)
				} else if !quoted {
					body += g.part(p, false, true)
				}
			}
		}
		if body != "" && !strings.HasSuffix(body, "\n") {
			body += "\n"
		}
		op := "<<"
		tab := ""
		if r.Op == syntax.DashHdoc {
			op, tab = "<<-", "\t"
		}
		if quoted {
			g.b.WriteString(" " + op + "'" + word + "'")
		} else {
			g.b.WriteString(" " + op + word)
		}
		g.hdocs = append(g.hdocs, tab+strings.TrimSuffix(strings.ReplaceAll(body, "\n", "\n"+tab), tab)+word+"\n")
	case syntax.DplOut:
		g.b.WriteString(" " + n + ">&" + map[bool]string{true: "2", false: "1"}[r.Word.Lit() == "2" && n != "2"])
	case syntax.RdrOut:
		g.b.WriteString(" " + n + ">/dev/null")
	case syntax.AppOut:
		g.b.WriteString(" " + n + ">>out.txt")
	case syntax.RdrAll:
		if g.bash {
			g.b.WriteString(" &>/dev/null")
		}
	case syntax.WordHdoc:
		if g.bash {
			g.b.WriteString(` <<<"` + g.letters("abc def") + `"`)
		}
	}
}
