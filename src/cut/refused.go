package main

import (
	"strings"

	"mvdan.cc/sh/v3/syntax"
)

var folders = set("/ /bin /boot /dev /etc /home /lib /lib64 /media /mnt /opt /proc /root /run /sbin /srv /sys /tmp /usr /usr/bin /usr/lib /usr/local /usr/local/bin /usr/local/etc /usr/local/lib /usr/local/share /usr/sbin /usr/share /var /var/lib /var/log /var/tmp /etc/apt /etc/default . ..")

// folder says whether the cut left a redirection into a folder: the shell reports that and does not start the command.
func folder(st *syntax.Stmt) bool {
	for _, r := range st.Redirs {
		if w := r.Word.Lit(); writesAny(r) && w != "" && (strings.HasSuffix(w, "/") || folders[w]) {
			return true
		}
	}
	return false
}

// nestedFolder looks for the same inside a list or a pipe, and puts "false" in the place of the command that does not start.
func (s *Script) nestedFolder(st []*syntax.Stmt) (r bool) {
	for _, x := range st {
		syntax.Walk(x, func(n syntax.Node) bool {
			b, ok := n.(*syntax.BinaryCmd)
			if ok && !r && folder(b.Y) && !(b.Op == syntax.OrStmt && s.sure(b.X)) {
				r = true
				b.Y.Cmd, b.Y.Redirs = &syntax.CallExpr{Args: []*syntax.Word{{Parts: []syntax.WordPart{&syntax.Lit{Value: "false", ValuePos: b.Y.Pos(), ValueEnd: b.Y.Pos()}}}}}, nil
			}
			return true
		})
	}
	return
}

func writesAny(r *syntax.Redirect) bool {
	switch r.Op {
	case syntax.RdrOut, syntax.AppOut, syntax.RdrAll, syntax.AppAll, syntax.RdrInOut, syntax.RdrClob:
		return true
	}
	return false
}
