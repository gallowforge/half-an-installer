package main

import (
	"bytes"
	"math"

	"mvdan.cc/sh/v3/syntax"
)

// Habit is read from the shape of the file alone; no outcome of a cut goes into it.
//
//	braces    one unit that begins with { or ( holds at least 90% of the code
//	function  definitions of functions hold at least 90% of the code, and the last command calls one of them
//	none      neither
type Habit struct {
	Kind     string  `json:"kind"`
	Block    float64 `json:"block"` // share of the code in the largest block
	Funcs    float64 `json:"funcs"` // share of the code in definitions of functions
	LastCall bool    `json:"last_call"`
	Code     int     `json:"code"` // bytes of code, without comments and blanks at the ends of lines
}

func (s *Script) code(a, b int) int { // bytes outside blank lines and whole-line comments
	n := 0
	for _, l := range bytes.Split(s.Src[a:min(b, len(s.Src))], []byte("\n")) {
		if t := bytes.TrimSpace(l); len(t) > 0 && t[0] != '#' {
			n += len(t)
		}
	}
	return n
}

func (s *Script) Habit(share float64) Habit {
	h := Habit{Kind: "none", Code: s.code(0, len(s.Src))}
	block, funcs := 0, 0
	for _, u := range s.Units {
		c := s.code(u.Start, u.End)
		switch u.Stmts[0].Cmd.(type) {
		case *syntax.Block, *syntax.Subshell:
			block = max(block, c)
		case *syntax.FuncDecl:
			funcs += c
		}
	}
	h.Block, h.Funcs = float64(block)/math.Max(1, float64(h.Code)), float64(funcs)/math.Max(1, float64(h.Code))
	for i := len(s.Units) - 1; i >= 0; i-- { // the last command that is not "exit"
		u := s.Units[i]
		if c, ok := u.Stmts[0].Cmd.(*syntax.CallExpr); ok && len(c.Args) > 0 && c.Args[0].Lit() == "exit" {
			continue
		}
		syntax.Walk(u.Stmts[0], func(n syntax.Node) bool {
			if c, ok := n.(*syntax.CallExpr); ok && len(c.Args) > 0 {
				for _, f := range s.funcs {
					h.LastCall = h.LastCall || f.name == c.Args[0].Lit()
				}
			}
			_, def := n.(*syntax.FuncDecl)
			return !def
		})
		break
	}
	if h.Block >= share {
		h.Kind = "braces"
	} else if h.Funcs >= share && h.LastCall {
		h.Kind = "function"
	}
	return h
}
