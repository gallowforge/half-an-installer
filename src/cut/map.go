package main

import (
	"encoding/json"
	"os"
	"strings"

	"mvdan.cc/sh/v3/syntax"
)

type Run struct {
	Class string `json:"c"`
	From  int    `json:"a"` // the first cut with this outcome
	To    int    `json:"b"` // the last
}

type Cuts struct {
	Name    string    `json:"name"`
	Shell   string    `json:"shell"` // the shell whose rules were used
	Told    string    `json:"told"`  // the shell the README names
	Bytes   int       `json:"bytes"`
	Units   int       `json:"units"`
	Refused string    `json:"refused,omitempty"`
	Begun   []Run     `json:"begun,omitempty"`  // "has begun": may change something
	Ran     []Run     `json:"ran,omitempty"`    // the wider reading: anything has run, printing included
	Strict  []Run     `json:"strict,omitempty"` // as Begun, but a command whose words the cut has changed always fails
	Narrow  []Run     `json:"narrow,omitempty"` // the narrow reading (NARROW.md); x: left out, inside a name that is being defined
	Both    []Run     `json:"both,omitempty"`   // the narrow reading and the strict one together
	Habit   *Habit    `json:"habit,omitempty"`
	Altered []Altered `json:"altered,omitempty"`
	Unknown []string  `json:"unknown,omitempty"` // commands on neither list, for reading over
}

func runs(s *Script, state func(int) State, at Level) (out []Run) {
	for k := 1; k < len(s.Src); k++ {
		c := string(state(k).Class(at))
		if n := len(out); n > 0 && out[n-1].Class == c {
			out[n-1].To = k
		} else {
			out = append(out, Run{c, k, k})
		}
	}
	return
}

func load(src []byte, told, force string, known map[string]bool) (*Script, string, error) {
	shell := told
	if force != "" {
		shell = force
	}
	s, err := Load(src, lang(shell), known)
	if err != nil && shell == "sh" {
		if t, e := Load(src, lang("bash"), known); e == nil {
			return t, "bash", nil
		}
	}
	return s, shell, err
}

// The two remedies. Neither touches the text of the script itself, a "#!" line at the top is only a comment to a shell that reads a pipe.
func wrap(src []byte, how string) []byte {
	t := strings.TrimRight(string(src), "\n")
	switch how {
	case "braces":
		return []byte("{\n" + t + "\n}\n")
	case "function":
		return []byte("main_() {\n" + t + "\n}\nmain_ \"$@\"\n")
	}
	return src
}

// cutAll: cut cuts KNOWN HOW FORCE SHELL:FILE...  one line of JSON for each script
func cutAll(a []string) {
	known, how, force := readKnown(a[0]), a[1], a[2]
	e := json.NewEncoder(os.Stdout)
	for _, x := range a[3:] {
		told, path, _ := strings.Cut(x, ":")
		b, err := os.ReadFile(path)
		fail(err)
		b = wrap(b, how)
		c := Cuts{Name: path[strings.LastIndexByte(path, '/')+1:], Told: told, Bytes: len(b)}
		s, shell, err := load(b, told, force, known)
		c.Shell = shell
		if err != nil {
			c.Refused = err.Error()
			fail(e.Encode(c))
			continue
		}
		c.Units, c.Begun, c.Ran, c.Strict = len(s.Units), runs(s, s.At, 2), runs(s, s.At, 1), runs(s, s.Strict, 2)
		q, err := LoadAs(b, lang(shell), known, true)
		fail(err)
		c.Narrow, c.Both = runs(q, q.At, 2), runs(q, q.Strict, 2)
		h := s.Habit(.9)
		c.Habit = &h
		for k := 1; k < len(b); k++ {
			if t, ok := s.tails[k]; ok && t.Altered != nil && t.Altered.Listed && t.Error == "" {
				c.Altered = append(c.Altered, *t.Altered)
			}
		}
		c.Unknown = s.unknown()
		fail(e.Encode(c))
	}
}

func (s *Script) unknown() (out []string) {
	seen := map[string]bool{}
	syntax.Walk(s.File, func(n syntax.Node) bool {
		if c, ok := n.(*syntax.CallExpr); ok && len(c.Args) > 0 {
			name, _ := command(c)
			own := false
			for _, f := range s.funcs {
				own = own || f.name == name || f.name == c.Args[0].Lit()
			}
			if !own && level(c) == 2 && !seen[name] {
				seen[name] = true
				out = append(out, name)
			}
		}
		return true
	})
	return
}
