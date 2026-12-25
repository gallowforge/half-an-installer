package main

import (
	"encoding/json"
	"fmt"
	"io"
	"os"
	"strconv"
	"strings"

	"mvdan.cc/sh/v3/syntax"
)

func lang(name string) syntax.LangVariant {
	if name == "sh" {
		return syntax.LangPOSIX
	}
	return syntax.LangBash
}

func readKnown(path string) map[string]bool {
	b, err := os.ReadFile(path)
	if err != nil {
		panic(err)
	}
	return set(string(b))
}

func main() {
	switch os.Args[1] {
	case "map": // cut map KNOWN SHELL FILE: one letter for each cut 1..n-1
		b, _ := os.ReadFile(os.Args[4])
		s, err := Load(b, lang(os.Args[3]), readKnown(os.Args[2]))
		if err != nil {
			fmt.Println("ERR", err)
			os.Exit(1)
		}
		h := s.Habit(.9)
		fmt.Printf("%-8s b%.2f f%.2f %v ", h.Kind, h.Block, h.Funcs, h.LastCall)
		t := float64(len(b)-1) / 100
		fmt.Printf("%-14s %7d units %3d", os.Args[4][strings.LastIndexByte(os.Args[4], '/')+1:], len(b), len(s.Units))
		for _, l := range []Level{1, 2} {
			n := map[byte]int{}
			for k := 1; k < len(b); k++ {
				n[s.At(k).Class(l)]++
			}
			fmt.Printf("  |%d n %5.1f q %5.1f e %5.1f h %5.1f w %5.1f", l, float64(n['n'])/t, float64(n['q'])/t, float64(n['e'])/t, float64(n['h'])/t, float64(n['w'])/t)
		}
		fmt.Println()
	case "gen", "straight": // cut gen KNOWN SEED MAXUNITS SHELL:FILE...: marker scripts, as jobs
		known := readKnown(os.Args[2])
		seed, _ := strconv.ParseInt(os.Args[3], 10, 64)
		most, _ := strconv.Atoi(os.Args[4])
		var jobs []Job
		for i, a := range os.Args[5:] {
			shell, path, _ := strings.Cut(a, ":")
			b, err := os.ReadFile(path)
			fail(err)
			s, err := Load(b, lang(shell), known)
			if err != nil {
				continue
			}
			t := ""
			if os.Args[1] == "gen" {
				t = Skeleton(s, seed+int64(i), most)
			} else {
				t = Straight(s, seed+int64(i), most)
			}
			if _, err := Load([]byte(t), lang(shell), nil); err != nil {
				fmt.Fprintln(os.Stderr, "gen", path, err)
				continue
			}
			jobs = append(jobs, Job{Name: fmt.Sprintf("m%03d", i+1), Shell: shell, How: "pipe", Src: t})
		}
		fail(json.NewEncoder(os.Stdout).Encode(jobs))
	case "rejob": // cut rejob braces|function|string N: the first N jobs with a remedy, or given to the shell as a string
		var jobs []Job
		fail(json.NewDecoder(os.Stdin).Decode(&jobs))
		n, _ := strconv.Atoi(os.Args[3])
		jobs = jobs[:min(n, len(jobs))]
		for i := range jobs {
			if os.Args[2] == "string" {
				jobs[i].How = "string"
			} else {
				jobs[i].Src = string(wrap([]byte(jobs[i].Src), os.Args[2]))
			}
		}
		fail(json.NewEncoder(os.Stdout).Encode(jobs))
	case "shells": // cut shells WORKERS NAME=PATH...: runs jobs from stdin, in the sandbox only
		if os.Getenv("CUT_SANDBOX") != "yes" {
			fail(fmt.Errorf("only in the sandbox"))
		}
		w, _ := strconv.Atoi(os.Args[2])
		paths := map[string][]string{}
		for _, a := range os.Args[3:] {
			n, p, _ := strings.Cut(a, "=")
			paths[n] = strings.Fields(p)
		}
		shells(paths, w)
	case "cuts":
		cutAll(os.Args[2:])
	case "noexec": // cut noexec KNOWN SEED CUTS SH BASH SHELL:FILE...: only parses, in the sandbox
		if os.Getenv("CUT_SANDBOX") != "yes" {
			fail(fmt.Errorf("only in the sandbox"))
		}
		seed, _ := strconv.ParseInt(os.Args[3], 10, 64)
		n, _ := strconv.Atoi(os.Args[4])
		paths := map[string][]string{"sh": {os.Args[5]}, "bash": {os.Args[6]}}
		e := json.NewEncoder(os.Stdout)
		for i, a := range os.Args[7:] {
			shell, path, _ := strings.Cut(a, ":")
			b, err := os.ReadFile(path)
			fail(err)
			fail(e.Encode(noexec(path[strings.LastIndexByte(path, '/')+1:], shell, paths[shell], b, n, seed+int64(i), readKnown(os.Args[2]))))
		}
	case "lasting": // cut lasting KNOWN SHELL FILE: the lines of a script that the narrow reading counts, and why
		b, err := os.ReadFile(os.Args[4])
		fail(err)
		s, _, err := load(b, os.Args[3], "", readKnown(os.Args[2]))
		fail(err)
		s, err = LoadAs(b, s.Lang, s.Known, true)
		fail(err)
		for _, u := range s.Units {
			s.places = nil
			if s.reach(u.Stmts) == 2 {
				first, _, _ := strings.Cut(string(s.Src[u.Start:u.End]), "\n")
				fmt.Printf("%d\t%d\t%.60s\t%.140s\n", 1+strings.Count(string(s.Src[:u.Start]), "\n"), u.End, first, strings.ReplaceAll(s.places.by, "\n", " "))
			}
		}
	case "refuses": // one command to a line from stdin: does the program refuse these words?
		b, _ := io.ReadAll(os.Stdin)
		var out []bool
		for _, l := range strings.Split(strings.TrimSpace(string(b)), "\n") {
			f, err := parse([]byte(l), syntax.LangBash)
			fail(err)
			name, args := command(f.Stmts[0].Cmd.(*syntax.CallExpr))
			out = append(out, refuses(name, args, false))
		}
		fail(json.NewEncoder(os.Stdout).Encode(out))
	case "foretell": // the same jobs, answered by the model
		var jobs []Job
		fail(json.NewDecoder(os.Stdin).Decode(&jobs))
		for i := range jobs {
			j := &jobs[i]
			s, err := Load([]byte(j.Src), lang(j.Shell), nil)
			fail(err)
			j.Seen = nil
			for k := 1; k <= len(j.Src); k++ {
				j.Seen = append(j.Seen, s.foretell(k))
			}
		}
		fail(json.NewEncoder(os.Stdout).Encode(jobs))
	default:
		json.NewEncoder(os.Stdout).Encode("unknown")
	}
}
