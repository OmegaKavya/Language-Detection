"""Pick the words that make the main page offer the word view.

A word is picked when it is common in romanised Hindi or Punjabi, rare in
English, and never seen in the detector's own training text in the ten Latin
script languages. Then the rule is measured on text not used to pick.

    python -I scripts/words/markers.py DATA WORK REPOSITORY OUT.json
"""
import collections
import csv
import io
import json
import os
import pickle
import re
import sys
import tarfile

import numpy as np
from sklearn.model_selection import train_test_split

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sets  # noqa: E402
from common import crude  # noqa: E402

DATA, WORK, SITE, OUT = sys.argv[1:5]
LATIN = {"Danish", "Dutch", "English", "French", "German", "Italian", "Portugeese", "Spanish", "Sweedish", "Turkish"}
SIZE = 400
split = lambda t: re.findall(r"[^\W\d_]+", t.lower())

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
    if len(w) >= 3 and w.isalpha() and w not in seen and d["seen"][i, 2] < 15 and not crude(w):
        picked.append(w)
    if len(picked) == SIZE:
        break
picked.sort()
marks = set(picked)


def offers(text):
    words = split(text)
    hits = {w for w in words if w in marks}
    return len(hits) >= 2 or (len(hits) == 1 and len(words) <= 4)


def share(name, texts):
    print(f"{name:38} {100 * np.mean([offers(t) for t in texts]):5.1f}% of {len(texts)}")


share("held-out rows, ten Latin languages", [t for t, _ in test])
f = tarfile.open(f"{DATA}/flores/f.tgz")
for code in "eng fra spa por ita swe nld tur deu dan fin pol ind vie swh".split():
    name = next(n for n in f.getnames() if n.endswith(f"devtest/{code}_Latn.devtest"))
    share("FLORES " + code, f.extractfile(name).read().decode().splitlines())
native, _ = sets.native_sets(DATA)
share("Punjabi sentences", [" ".join(t) for t, _ in native["pa"]["test"] if len(t) >= 4])
share("Hindi sentences", [" ".join(t) for t, _ in native["hi"]["test"] if len(t) >= 4])
tweets, _ = sets.tweets(DATA, "test")
both = [" ".join(t) for t, g in tweets if g.count("hi") >= 2]
share("tweets with two Hindi words or more", both)
open(OUT, "w").write(json.dumps(picked))
print(len(picked), " ".join(picked))
