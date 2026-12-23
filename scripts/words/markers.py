"""Pick the words that make the main page offer the word view.

A word is picked when it is common in romanised Hindi or Punjabi, rare in
English, not a name, and never seen in the detector's own training text in the
ten Latin script languages. It is a clear one when it also never turns up in
the English sentences, nor in FLORES development text in any other language
written in Latin letters.

Two different words make an offer. One is enough only in four words or fewer,
and only if it is clear. The rule is measured on text not used to pick.

    python -I scripts/words/markers.py DATA WORK REPOSITORY MODEL.json MIXED.js
"""
import collections
import csv
import json
import os
import pickle
import re
import sys
import tarfile
import textwrap

import numpy as np
from sklearn.model_selection import train_test_split

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sets  # noqa: E402
from common import crude  # noqa: E402

DATA, WORK, SITE, MODEL, OUT = sys.argv[1:6]
LATIN = {"Danish", "Dutch", "English", "French", "German", "Italian", "Portugeese", "Spanish", "Sweedish", "Turkish"}
SIZE = 400
split = lambda t: re.findall(r"[^\W\d_]+", t.lower())

flores = tarfile.open(f"{DATA}/flores/f.tgz")
lines = lambda name: flores.extractfile(name).read().decode().splitlines()
abroad = {w for n in flores.getnames() if n.endswith("_Latn.dev") for l in lines(n) for w in split(l)}
model = json.load(open(MODEL))
listed = model["words"].split(" ")
names = {listed[int(i)] for i in (model["names"] + " " + model["capital"]).split()}

rows = list(csv.DictReader(open(f"{SITE}/Language Detection.csv", encoding="utf-8")))
rows = [(r["Text"], r["Language"]) for r in rows if r["Language"] in LATIN]
rows = list(dict(rows).items())
train, test = train_test_split(rows, test_size=0.3, random_state=42, stratify=[l for _, l in rows])
seen = {w for t, _ in train for w in split(t)}
d = pickle.load(open(f"{WORK}/counts.pkl", "rb"))
c = d["counts"] / d["counts"].sum(0) * 1e6
score = c[:, 0] + c[:, 1]
picked = []
for i in np.argsort(-score):
    w = d["words"][i]
    if len(w) >= 3 and w.isalpha() and w not in seen and w not in names and d["seen"][i, 2] < 15 and not crude(w):
        picked.append(w)
    if len(picked) == SIZE:
        break
picked.sort()
marks = set(picked)
in_english = {w for w, n in zip(d["words"], d["seen"][:, 2]) if n}
clear = marks - abroad - in_english


def offers(text):
    words = split(text)
    hits = {w for w in words if w in marks}
    return len(hits) >= 2 or (len(words) <= 4 and bool(hits & clear))


def share(name, texts):
    """How often the offer is made, on the first 1 to 4 words and on it all."""
    texts = [w for w in map(split, texts) if len(w) >= 4]
    cells = []
    for size in (1, 2, 3, 4, None):
        n = sum(offers(" ".join(w[:size])) for w in texts)
        cells.append(f"{n:5} {100 * n / len(texts):5.1f}%")
    print(f"{name:34} {len(texts):6} " + " ".join(cells))


print(f"{'':34} {'texts':>6} " + " ".join(f"{h:>12}" for h in ("1 word", "2 words", "3 words", "4 words", "all")))
share("held-out rows, ten languages", [t for t, _ in test])
name = lambda code: next(n for n in flores.getnames() if n.endswith(f"devtest/{code}_Latn.devtest"))
for title, codes in (("FLORES, the same ten", "eng fra spa por ita swe nld tur deu dan"),
                     ("FLORES, five more", "fin pol ind vie swh")):
    share(title, [l for c in codes.split() for l in lines(name(c))])
native, _ = sets.native_sets(DATA)
share("Hindi sentences", [" ".join(t) for t, _ in native["hi"]["test"]])
share("Punjabi sentences", [" ".join(t) for t, _ in native["pa"]["test"]])
tweets, _ = sets.tweets(DATA, "test")
share("tweets, from the first Hindi word", [" ".join(t[g.index("hi"):]) for t, g in tweets if g.count("hi") >= 2])

js = open(OUT, encoding="utf-8").read()
for title, some in (("CLEAR", clear), ("MARKERS", marks - clear)):
    block = textwrap.fill(" ".join(sorted(some)), 96, break_on_hyphens=False)
    js, n = re.subn(rf"const {title} = new Set\(`.*?`", lambda _: f"const {title} = new Set(`\n{block}\n`", js, flags=re.S)
    assert n == 1, title
open(OUT, "w", encoding="utf-8").write(js)
print(len(clear), "clear,", len(marks - clear), "others")
