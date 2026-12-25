package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"

	"mvdan.cc/sh/v3/expand"
	"mvdan.cc/sh/v3/interp"
	"mvdan.cc/sh/v3/syntax"
)

// Seen is what happened (or what the model says) when a marker script was cut after K bytes.
type Seen struct {
	K      int    `json:"k"`
	Trace  string `json:"t"` // the marks, with their words
	Status int    `json:"s"`
	Err    string `json:"e,omitempty"`
	Class  string `json:"c,omitempty"` // what the model that counts says of this cut
	Files  string `json:"f,omitempty"` // the files that the shell left
}

// foretell runs the parsed tree, not a shell: what the model says the shell will do.
func (s *Script) foretell(k int) Seen {
	st := s.At(k)
	var trace strings.Builder
	var mu sync.Mutex
	f := &syntax.File{}
	for _, u := range s.Units[:st.Done] {
		f.Stmts = append(f.Stmts, u.Stmts...)
	}
	if st.Tail != nil && st.Error != "syntax" {
		f.Stmts = append(f.Stmts, st.Tail.Stmts...)
	}
	r, err := interp.New(interp.StdIO(nil, io.Discard, io.Discard), interp.Env(expand.ListEnviron("PATH=/m")),
		interp.OpenHandler(func(ctx context.Context, path string, flag int, perm os.FileMode) (io.ReadWriteCloser, error) {
			return nopFile{}, nil
		}),
		interp.ExecHandlers(func(next interp.ExecHandlerFunc) interp.ExecHandlerFunc {
			return func(ctx context.Context, args []string) error {
				if args[0] != "mark" {
					return interp.ExitStatus(127)
				}
				mu.Lock()
				trace.WriteString(strings.Join(args[1:], "\x1f") + "\x1e")
				mu.Unlock()
				return nil
			}
		}))
	if err != nil {
		panic(err)
	}
	status := 0
	err = r.Run(context.Background(), f)
	var ex interp.ExitStatus
	if errors.As(err, &ex) {
		status = int(ex)
	} else if err != nil {
		status = -1
	}
	if st.Error == "syntax" && !r.Exited() {
		status = 2
	}
	if st.Error == "folder" && !r.Exited() {
		status = 1
	}
	return Seen{K: k, Trace: trace.String(), Status: status, Class: string(st.Class(2))}
}

type nopFile struct{}

func (nopFile) Read([]byte) (int, error)    { return 0, io.EOF }
func (nopFile) Write(p []byte) (int, error) { return len(p), nil }
func (nopFile) Close() error                { return nil }

// watch gives the first k bytes to a real shell through a pipe and notes what it did. Only for marker scripts, only in the sandbox.
func watch(shell []string, src []byte, k int, dir, how string) Seen {
	log := filepath.Join(dir, ".trace") // no script writes a file of this name
	os.WriteFile(log, nil, 0o600)
	var c *exec.Cmd
	if how == "string" { // sh -c "$(...)": the shell gets the text as a word, without the newlines at its end
		c = exec.Command(shell[0], append(append([]string{}, shell[1:]...), "-c", string(bytes.TrimRight(src[:k], "\n")))...)
	} else {
		c = exec.Command(shell[0], shell[1:]...)
		c.Stdin = io.MultiReader(bytes.NewReader(src[:k])) // not a file: a pipe
	}
	c.Dir = dir
	c.Env = []string{"PATH=/m", "LOG=" + log}
	var e bytes.Buffer
	c.Stderr = &e
	c.Run()
	b, _ := os.ReadFile(log)
	var files []string
	if all, err := os.ReadDir(dir); err == nil {
		for _, f := range all {
			if f.Name() != ".trace" {
				files = append(files, f.Name())
				os.Remove(filepath.Join(dir, f.Name()))
			}
		}
	}
	return Seen{K: k, Trace: string(b), Status: c.ProcessState.ExitCode(), Err: strings.TrimSpace(e.String()), Files: strings.Join(files, " ")}
}

type Job struct {
	Name  string `json:"name"`
	Shell string `json:"shell"`
	How   string `json:"how"`
	Src   string `json:"src"`
	Seen  []Seen `json:"seen"`
}

// shells reads jobs from stdin and writes them back with what the shells did.
func shells(paths map[string][]string, workers int) {
	var jobs []Job
	if err := json.NewDecoder(os.Stdin).Decode(&jobs); err != nil {
		panic(err)
	}
	type task struct{ j, k int }
	ch := make(chan task)
	var wg sync.WaitGroup
	for i := range jobs {
		jobs[i].Seen = make([]Seen, len(jobs[i].Src))
	}
	for w := 0; w < workers; w++ {
		dir, _ := os.MkdirTemp("", "w")
		wg.Add(1)
		go func() {
			defer wg.Done()
			for t := range ch {
				j := &jobs[t.j]
				j.Seen[t.k-1] = watch(paths[j.Shell], []byte(j.Src), t.k, dir, j.How)
			}
		}()
	}
	for i := range jobs {
		for k := 1; k <= len(jobs[i].Src); k++ {
			ch <- task{i, k}
		}
	}
	close(ch)
	wg.Wait()
	json.NewEncoder(os.Stdout).Encode(jobs)
}

func fail(err error) {
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
