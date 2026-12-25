// The print version. Two columns in a block of 7 by 9 inches, 10 on 12 points: the format JSys asks for,
// and a usual one elsewhere. Text in Source Serif 4, everything that is not running text in Geist.
#let ink = rgb("#0b0e13")
#let body-ink = rgb("#1b2028")
#let muted = rgb("#5a6370")
#let hair = rgb("#c4cad3")
#let alarm = rgb("#b8480b")
#let sans(..a) = text(font: "Geist", ..a)

// A heading or a title that needs more than one line gets lines of about equal length, so that no word stands alone.
#let balanced(body) = layout(room => {
  let body = { show regex("\\w+(-\\w+)+"): it => box(it); body }  // no line ends inside "set-up"
  let tall = w => measure(body, width: w).height
  let w = room.width
  if tall(w) > tall(2000pt) + 1pt { while w > 40% * room.width and tall(w - 4pt) == tall(room.width) { w = w - 4pt } }
  block(width: w, spacing: 0pt, body)
})

#let flag(status) = if status != "" {
  box(baseline: -0.6pt, rotate(45deg, rect(width: 4.4pt, height: 4.4pt, fill: alarm)))
  h(5pt)
  sans(size: 7.6pt, weight: 600, fill: ink, status)
}

// The line of the build, when the columns of the last page have no room for it: it then stands under the foot of that page.
#let late = state("late", none)
#let build-foot(body) = late.update(body)

#let paper(title: "", short: "", author: "", home: "", date: "", dt: none, status: "", series: "", abstract: [], keywords: (), description: "", body) = {
  set document(title: title, author: author, description: description, keywords: keywords, date: dt)
  set page(
    paper: "us-letter", columns: 2,
    margin: (x: 0.75in, top: 1in, bottom: 1in),
    header-ascent: 20pt, footer-descent: 20pt,
    header: context {
      set text(font: "Geist", size: 7.6pt, fill: muted)
      grid(columns: (1fr, auto), if counter(page).get().first() > 1 { short } else { series }, flag(status))
    },
    footer: context {
      set text(font: "Geist", size: 7.6pt, fill: muted)
      grid(columns: (1fr, auto), author, counter(page).display("1 of 1", both: true))
      if late.final() != none and here().page() == counter(page).final().first() { v(4pt); set par(justify: false, leading: 2.4pt); text(size: 7.2pt, late.final()) }
    },
  )
  set columns(gutter: 0.33in)
  set text(font: "Source Serif 4", size: 10pt, fill: body-ink, lang: "en", region: "us", hyphenate: true, top-edge: 0.72em, bottom-edge: -0.2em, number-type: "lining")
  set par(justify: true, leading: 2.8pt, spacing: 2.8pt, first-line-indent: 1.2em, linebreaks: "optimized",
    justification-limits: (spacing: (min: 78%, max: 150%), tracking: (min: -0.006em, max: 0.01em)))
  set heading(numbering: "1.1")
  show heading: it => {
    set text(font: "Geist", fill: ink, weight: 600, hyphenate: false, size: if it.level == 1 { 11.4pt } else { 9.8pt })
    set par(justify: false, first-line-indent: 0pt, leading: 3pt)
    block(sticky: true, above: if it.level == 1 { 15pt } else { 11pt }, below: 5.5pt, balanced({
      if it.numbering != none { text(weight: 500, fill: muted, counter(heading).display(it.numbering)); h(0.6em) }
      it.body
    }))
  }
  show link: it => if type(it.dest) == label { text(hyphenate: false, it) } else { it }  // "Section 5.2" is not cut within its word
  show regex("\bCtrl-[A-Z]\b"): box
  show raw: set text(font: "JetBrains Mono", size: 1.1em, features: (calt: 0))  // "--" and "://" keep their letters apart, as they are typed
  set list(indent: 2pt, body-indent: 6pt, marker: text(fill: muted, "–"), spacing: 4.4pt)
  set enum(indent: 2pt, body-indent: 6pt, spacing: 4.4pt, numbering: n => sans(size: 8.4pt, weight: 500, fill: muted, str(n)))
  // Typst 0.15 can lose a line of any block that breaks across pages when a figure is put off to the next page and the line may
  // not stand alone (github.com/typst/typst/issues/8890). In a list it may; for all other blocks kit/layout.py looks for lost text.
  show list: set text(costs: (orphan: 0%, widow: 0%))
  show enum: set text(costs: (orphan: 0%, widow: 0%))
  show list: set block(above: 6pt, below: 6pt)
  show enum: set block(above: 6pt, below: 6pt)
  show figure.where(kind: table, placement: none): it => block(above: 11pt, below: 13pt, it)

  place(top + center, scope: "parent", float: true, clearance: 20pt, {
    set align(left)
    set par(justify: false, first-line-indent: 0pt)
    v(2pt)
    layout(room => {
      // One line if 20 points or more allow it; otherwise 23 points with lines of about equal length.
      let set-title(size, body) = { set text(font: "Geist", size: size, weight: 600, fill: ink, tracking: -0.028em, hyphenate: false); set par(leading: 5pt); body }
      let one = measure(set-title(23pt, title)).width
      let size = if one <= room.width { 23pt } else if one * 20 / 23 <= room.width { 23pt * (room.width / one) * 0.995 } else { 23pt }
      let tall = w => measure(set-title(size, title), width: w).height
      let w = room.width
      while w > 40% * room.width and tall(w - 6pt) == tall(room.width) { w = w - 6pt }
      block(width: w, std.title(set-title(size, title)))
    })
    v(9pt)
    sans(size: 9.4pt, weight: 500, fill: ink, author)
    if home != "" { h(9pt); sans(size: 9.4pt, fill: muted, home) }
    h(9pt); sans(size: 9.4pt, fill: muted, date)
    v(11pt)
    line(length: 100%, stroke: 0.6pt + hair)
    v(9pt)
    grid(columns: (0.82in, 1fr), sans(size: 8.6pt, weight: 600, fill: ink, "Abstract"), {
      set par(justify: true, leading: 3.2pt, spacing: 7pt)
      set text(size: 10pt)
      abstract
    })
    v(10pt)
    line(length: 100%, stroke: 0.6pt + hair)
  })
  body
}

// After the heading of the appendix the sections are A.1, A.2 and so on.
#let appendix(body) = {
  counter(heading).update((0, 0))
  set heading(numbering: (..n) => "A." + str(n.pos().last()))
  body
}

// The appendix as one wide column, for a paper that asks for it: every table stands right under its heading, over the whole
// width; running text stands in two halves. A heading is as wide as one of them.
#let wide-appendix(body) = {
  set page(columns: 1)
  show heading: set block(width: 240pt)
  appendix(body)
}
// The same from a later section of the appendix on: what comes before it stands in the usual columns, right after the references.
#let wide-later(body) = {
  set page(columns: 1)
  show heading: set block(width: 240pt)
  body
}
// Text in two halves of the same height.
#let halves(body) = layout(room => {
  let gap = 0.33in
  let tall = measure(block(width: (room.width - gap) / 2, body)).height
  let line = 12pt  // 10 on 12 points
  block(breakable: false, width: 100%, height: (calc.ceil(tall / 2 / line) + 0.2) * line, columns(2, gutter: gap, body))
})

// A figure: the takeaway first, then what is plotted, the plot, and how to read it.
#let fig(n, key, svg, high, alt, wide, title, sub, note, foot: false) = [
  #figure(
    placement: if foot { bottom } else if wide { auto } else { top }, scope: if wide { "parent" } else { "column" }, kind: image, supplement: "Figure", numbering: "1", outlined: true,
    block(width: 100%, breakable: false, inset: (y: 1pt), {
      set align(left)
      set par(justify: false, first-line-indent: 0pt, leading: 2.6pt)
      set text(font: "Geist", hyphenate: false)
      line(length: 100%, stroke: 0.6pt + ink)
      v(5pt)
      balanced(text(size: 9pt, weight: 600, fill: ink, { text(fill: muted, weight: 500, "Figure " + str(n)); h(0.5em); title }))
      v(3.4pt)
      text(size: 7.8pt, fill: muted, sub)
      v(8pt)
      // The height is stated by the build: without it Typst crops an image that is taller than the room left in the column.
      image(svg, width: 100%, height: high, alt: alt)
      v(6pt)
      text(size: 7.4pt, fill: muted, note)
      v(4pt)
      line(length: 100%, stroke: 0.4pt + hair)
    }),
  ) #label(key)
]

// A table: number and title above, note below, as on a figure. The widths come from the build (kit/tables.py), gaps
// included, and add up to the room; a table that does not fit stops the build here. `here`: in the text, not floating.
// A cell with a drawing: the line of the work ends at the bar, or goes on past it as an arrow.
#let drawn(kind) = box(width: 13.2pt, height: 7pt, baseline: 1pt, {
  let on = rgb("#b8480b")
  place(dx: 0pt, dy: 2.9pt, rect(width: 4.4pt, height: 1.2pt, fill: ink))
  if kind == "on" { place(dx: 5.2pt, dy: 2.6pt, rect(width: 3.4pt, height: 1.8pt, fill: on)) }
  if kind == "some" { for x in (6pt, 7.6pt) { place(dx: x, dy: 2.6pt, rect(width: 1.4pt, height: 1.8pt, fill: on)) } }
  if kind != "stop" { place(dx: 8.5pt, dy: 0.6pt, polygon(fill: on, (0pt, 0pt), (4.4pt, 2.9pt), (0pt, 5.8pt))) }
  place(dx: 3.8pt, dy: -0.4pt, rect(width: 1.6pt, height: 7.8pt, radius: 0.3pt, fill: ink))
})
#let untested = box(width: 5.6pt, height: 5.6pt, baseline: 0.2pt, stroke: (paint: rgb("#a9b1bc"), thickness: 0.7pt, dash: (1.1pt, 1.1pt)))
#let place-now = here  // `here` is also the name of a choice of the table
#let signed(kind, body) = (kind, body)
#let tab(n, key, wide, widths, aligns, gutters, named, here: false, foot: false, long: false, broken: false, parts: (), cuts: (), title: [], over: (), head: (), rows: (), blank: "", note: "") = [
  #show figure: set block(breakable: true) if broken or cuts.len() > 0
  #figure(
    placement: if here or long { none } else if foot { bottom } else { auto }, scope: if wide and not long { "parent" } else { "column" }, kind: table, supplement: "Table", numbering: "1", outlined: true,
    block(width: 100%, breakable: broken or cuts.len() > 0, inset: (y: 1pt), layout(room => {
      let total = widths.sum() + gutters.sum(default: 0pt)
      assert(total <= room.width + 0.05pt, message: "Table " + str(n) + " is wider than its column: " + repr(total) + " in " + repr(room.width))
      set align(left)
      set par(justify: false, first-line-indent: 0pt, leading: 2.5pt, linebreaks: "simple")
      set text(font: "Geist", size: 8pt, hyphenate: false, number-width: "tabular", fill: body-ink)
      show emph: it => text(style: "normal", weight: 500, fill: ink, it.body)
      show raw: set text(size: 1em)
      let name(more) = {
        line(length: 100%, stroke: 0.6pt + ink)
        v(5pt)
        balanced(text(size: 9pt, weight: 600, fill: ink, number-width: "proportional", { text(fill: muted, weight: 500, "Table " + str(n)); h(0.5em); title; more }))
      }
      // A table of a wide appendix may go on over the page (kit/layout.py says which one). Its name is then a part of its head, which stands on every page of it.
      let up = if long { 1 } else { 0 }
      let named-again = table.cell(colspan: widths.len(), context {
        let began = query(selector(label(key)).before(place-now())).at(0, default: none)
        name(if began != none and began.location().page() < place-now().page() { text(weight: 400, fill: muted, ", continued") })
      })
      if not long { name(none); v(5pt) }
      let last = widths.len() - 1
      let first = if over.len() > 0 { 2 } else if head.len() > 0 { 1 } else { 0 }
      // A long table may go on over the page: anywhere (`broken`), or only where one of its parts begins (`cuts`).
      let slices = { let at = (0, ..cuts, rows.len()); range(at.len() - 1).map(i => rows.slice(at.at(i), at.at(i + 1))) }
      for (nth, rows) in slices.enumerate() {
      if nth > 0 { colbreak() }
      let same = rows.enumerate().filter(((i, r)) => r.at(1) == none).map(((i, r)) => i + first)
      let upper = {
        let (cells, j) = ((), 0)
        while j < widths.len() {
          let o = over.find(o => o.at(0) == j)
          if o == none { cells.push([]); j += 1 } else {
            cells.push(table.cell(colspan: o.at(1), { text(weight: 600, fill: ink, o.at(2)); v(2.6pt, weak: true); line(length: 100% - if j + o.at(1) <= last { gutters.at(j + o.at(1) - 1) } else { 0pt }, stroke: 0.5pt + hair) }))
            j += o.at(1)
          }
        }
        cells
      }
      let lead = rows.enumerate().filter(((i, r)) => r.at(0)).map(((i, r)) => i + first)
      let hold = if cuts.len() > 0 { it => block(width: 100%, breakable: false, it) } else { it => it }
      hold(table(
        columns: widths.enumerate().map(((j, w)) => w + if j < last { gutters.at(j) } else { 0pt }),
        align: (x, y) => aligns.at(x) + top,
        inset: (x, y) => if y < up { (left: 0pt, right: 0pt, top: 0pt, bottom: 5pt) } else { let y = y - up; (left: 0pt, right: if x < last { gutters.at(x) } else { 0pt }, top: if y in lead { if y > first { 8pt } else { 5pt } } else { 3.6pt }, bottom: 3.3pt) },
        stroke: (x, y) => if y > up { let y = y - up; if y > 0 and not (y == 1 and first == 2) { (top: if y == first { 0.5pt + ink.lighten(35%) } else if x == 0 and y in same { none } else if y - 1 in lead { none } else { 0.3pt + hair }) } },
        ..if first > 0 { (table.header(..if long { (named-again,) }, ..if first == 2 { upper }, ..head.map(c => text(weight: 600, fill: ink, c))),) },
        ..rows.map(r => if r.at(0) { (table.cell(colspan: widths.len(), text(weight: 600, fill: muted, r.at(1))),) } else {
          r.slice(1).enumerate().map(((j, c)) => if c == none { [] } else if type(c) == array and c.at(0) == "blank" { box(inset: (left: 4pt), untested) } else if type(c) == array {
            // the tint is a tile of its own: it ends where the words of the column end, not at the next column
            table.cell(inset: (left: 0pt, right: if j < last { gutters.at(j) } else { 0pt }, top: 0.9pt, bottom: 0.7pt),
              block(width: 100%, fill: if c.at(0) == "stop" { rgb("#eff2f6") } else { rgb("#f6d5c3") }, radius: 1.6pt, inset: (left: 4pt, top: 2.7pt, bottom: 2.6pt),
                { drawn(c.at(0)); h(2.6pt); text(weight: if c.at(0) == "stop" { 400 } else { 600 }, fill: ink, c.at(1)) }))
          } else if j == 0 and named { text(weight: 500, fill: ink, c) } else { c })
        }).flatten(),
      ))
      }
      if note != "" or blank != "" { v(4pt); text(size: 7.4pt, fill: muted, { if blank != "" { box({ untested; h(3.5pt); blank + "." }); h(0.7em) }; note }) }
      v(3pt)
      line(length: 100%, stroke: 0.4pt + hair)
    })),
  ) #label(key)
]
#let references(body) = {
  set text(size: 8.2pt, hyphenate: false)
  set par(justify: false, first-line-indent: 0pt, leading: 2.1pt, linebreaks: "simple")
  body
}
#let entry(n, key, body) = [#block(above: 4pt, below: 0pt, breakable: false, grid(columns: (17pt, 1fr), text(font: "Geist", size: 7.8pt, fill: muted, n), body)) #label(key)]
// Bold words that are a paragraph of their own: a small heading, which stays with what follows and is not hyphenated.
#let minor(body) = block(sticky: true, above: 8pt, below: 5pt, { set par(justify: false, first-line-indent: 0pt); set text(hyphenate: false); body })
#let quiet(body) = text(fill: muted, body)
// An address stands on one line; one that is longer than a line is cut after a slash and nowhere else.
#let address(url, shown) = link(url, text(fill: muted, context if measure(shown).width < 222pt { box(shown) } else if measure(shown).width < 236pt { box(text(size: 0.94em, shown)) } else { shown.split("/").map(box).join("/" + sym.zws) }))
#let build(body) = {
  v(9pt)
  line(length: 100%, stroke: 0.4pt + hair)
  v(3pt)
  set par(justify: false, first-line-indent: 0pt, leading: 2.4pt)
  text(font: "Geist", size: 7.2pt, fill: muted, body)
}
// A paragraph that begins with its point in bold, set a little apart, when the paper asks for it.
#let lead(body) = { v(8pt, weak: true); par(first-line-indent: 0pt, body) }
// Commands to be copied: whole, with the ends of lines that the author gave them. 45 letters fill a column.
#let shell(name, code) = block(width: 100%, breakable: false, above: 3.2pt, below: 3.2pt, fill: rgb("#eff2f6"), radius: 2pt, inset: (x: 6pt, top: 3.4pt, bottom: 3.8pt), {
  set par(justify: false, first-line-indent: 0pt, leading: 2.4pt, spacing: 2.6pt)
  set text(hyphenate: false)
  show raw: set text(size: 8.4pt)
  if name != "" { text(fill: muted, raw(name)); linebreak() }
  text(fill: ink, raw(code, block: true))
})
// A command on a line of its own. It is cut between its words only, and the rest of it stands in a little.
#let command(..words) = block(above: 4.5pt, below: 4.5pt, par(justify: false, first-line-indent: 0pt, hanging-indent: 14pt, linebreaks: "simple", words.pos().map(w => box(raw(w))).join(" ")))
