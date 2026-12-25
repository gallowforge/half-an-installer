package main

import (
	"bytes"
	"math/rand"
	"os/exec"
	"strings"
	"sync"
)

// NoExec compares, on random cuts of real texts, "is it a complete script?" as the model answers it with the answer of
// the real shell under -n, which reads and never runs. bash with -n warns about here-documents, as it does when it runs.
type NoExec struct {
	Name     string `json:"name"`
	Shell    string `json:"shell"`
	Cuts     int    `json:"cuts"`
	Differ   []int  `json:"differ"`
	Says     string `json:"says,omitempty"`
	WholeBad string `json:"whole_bad,omitempty"` // the whole text is already refused
}

func noexec(name, shell string, path []string, src []byte, n int, seed int64, known map[string]bool) NoExec {
	r := rand.New(rand.NewSource(seed))
	out := NoExec{Name: name, Shell: shell, Cuts: n, Differ: []int{}}
	ask := func(b []byte) (bool, string) {
		c := exec.Command(path[0], "-n")
		c.Stdin = bytes.NewReader(b)
		c.Env = []string{"PATH=/nowhere"}
		var e bytes.Buffer
		c.Stderr = &e
		err := c.Run()
		return err == nil, e.String()
	}
	if ok, says := ask(src); !ok {
		out.WholeBad = strings.TrimSpace(says)
	}
	s, err := Load(src, lang(shell), known)
	if err != nil {
		out.Says = err.Error()
		return out
	}
	ks := make([]int, n)
	for i := range ks {
		ks[i] = 1 + r.Intn(len(src)-1)
	}
	var mu sync.Mutex
	var wg sync.WaitGroup
	ch := make(chan int)
	for w := 0; w < 6; w++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for k := range ch {
				ok, says := ask(src[:k])
				mu.Lock()
				if i := s.unitAt(k); k <= s.Units[len(s.Units)-1].End && ok == (i >= 0 && s.Tail(i, k).Error == "syntax") {
					out.Differ = append(out.Differ, k)
					out.Says = strings.TrimSpace(says)
				}
				mu.Unlock()
			}
		}()
	}
	for _, k := range ks {
		ch <- k
	}
	close(ch)
	wg.Wait()
	return out
}
