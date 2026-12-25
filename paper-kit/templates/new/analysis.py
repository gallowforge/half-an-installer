"""From the released data to every number and figure of the paper."""
import csv
from pathlib import Path

from kit.results import Results

HERE = Path(__file__).parent
R = Results(HERE / "derived")
rows = list(csv.DictReader(open(HERE / "data/rows.csv")))

R.put("rows", len(rows), says="rows in the released data")
# R.put("share", v, lo, hi, k, n, "pct", 1, "what this number is")        then {{share:full}} in the text
# R.figure("rates", {...})                                                 one JSON file per figure; see papers/example/analysis.py
R.save()
