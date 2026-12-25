# The kit that sets the paper

It takes the text, the numbers and the figures of a paper and makes a PDF and a web page. Every number comes from the results file, and the build stops when the text and the data disagree. This is the copy that made the PDF of this repository; the main README says how to run it.

```
./paper setup                  fetch the pinned tools into .tools/ and .venv/ (the only step here that needs the network)
./paper all FOLDER --strict    run the analysis, check, build into out/
./paper check FOLDER           only the checks
./paper links FOLDER           open every cited link and note the day (needs the network)
```

The tools are pinned by SHA-256 in `tools.lock`, the Python packages in `uv.lock`. `kit/words/countries.txt` is a list of words: a paper that names one of them needs a reason.

Code: MIT (`../LICENSE-CODE.txt`). Typefaces: Geist, JetBrains Mono and Source Serif 4, SIL Open Font Licence (`fonts/`). Citation style: IEEE, from the Citation Style Language project, CC BY-SA 3.0.
