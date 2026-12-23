"""Pick the words that make the main page offer the word view.

A word is picked when it is common in romanised Hindi or Punjabi and is not an
English word, a name, a brand, or in the detector's own training text in the ten
Latin script languages. It is a clear one when it also never turns up in FLORES
development text in any other language written in Latin letters.

The small words are the commonest of all, such as hai, ka and ki, without those
that are just as common in one of the other nine. Some are still words of other
languages, so they only ever count beside a picked one.

Two different picked words make an offer. So does one with two small words, if
the three are a quarter of the text, and so does a clear one alone in four words
or fewer. The rule is measured on text not used to pick.

    python -I scripts/words/markers.py DATA WORK REPOSITORY MODEL.json MIXED.js

The English words and the Western names come from web2 and propernames, the word
lists of macOS and BSD, in /usr/share/dict.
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
import unicodedata

import numpy as np
from sklearn.model_selection import train_test_split

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sets  # noqa: E402
from common import RUN, crude, read_token, tokenise  # noqa: E402

DATA, WORK, SITE, MODEL, OUT = sys.argv[1:6]
CODES = {"Danish": "dan", "Dutch": "nld", "English": "eng", "French": "fra", "German": "deu", "Italian": "ita",
         "Portugeese": "por", "Spanish": "spa", "Sweedish": "swe", "Turkish": "tur"}
LATIN = set(CODES)
SIZE = 400
SMALL = 100
# The most a small word may be used per million words, in English and in each of the other nine.
MOST_ENGLISH, MOST_ABROAD = 60, 1000
DICTIONARY = "/usr/share/dict/"
# Hindi and Punjabi words that are as often a person or a brand in English text.
NAMES = set("""adi aman amar anand asha aujla badal bala bani bina chand chann deep dev dhillon dil
diya gill guddu guru heera jaan jai janam jas jaya jeet jinna jio jyoti kajal kala kamal karan kiran
khushi labh lata laxmi maan mala mandir mani matlab maya meena mehar mohan moti nazar neha noor pooja
naina prem priya puja pushpa raj raja rahu rakhi ram rana rani rashi ravi reena rekha roop roshan roz rup
sada sagar sajjna sajna sandhu sapna seema shah shanti shani sharma shri shubh sidhu singh sita sona
soni sukh suman suraj surya tara uma usha veer vijay yash""".split())


def split(text):
    """The words of a text, with a stretched one also in its plain spelling."""
    out = []
    for token in tokenise(text):
        if any(unicodedata.category(ch)[0] == "L" for ch in token):
            word = read_token(token) or ""
            plain = re.sub(r"(.)\1+", r"\1", word) if RUN.search(token.lower()) else word
            out.append((word, plain))
    return out


flores = tarfile.open(f"{DATA}/flores/f.tgz")
lines = lambda name: flores.extractfile(name).read().decode().splitlines()
abroad = {w for n in flores.getnames() if n.endswith("_Latn.dev") for l in lines(n) for ws in split(l) for w in ws}
model = json.load(open(MODEL))
listed = model["words"].split(" ")
names = {listed[int(i)] for i in (model["names"] + " " + model["capital"]).split()}

rows = list(csv.DictReader(open(f"{SITE}/Language Detection.csv", encoding="utf-8")))
rows = [(r["Text"], r["Language"]) for r in rows if r["Language"] in LATIN]
rows = list(dict(rows).items())
train, test = train_test_split(rows, test_size=0.3, random_state=42, stratify=[l for _, l in rows])
seen = {w for t, _ in train for ws in split(t) for w in ws}
entries = lambda name: {read_token(l.strip()) for l in open(DICTIONARY + name) if l.strip()}
people = entries("propernames") | names | NAMES
english = entries("web2")
d = pickle.load(open(f"{WORK}/counts.pkl", "rb"))
c = d["counts"] / d["counts"].sum(0) * 1e6
score = c[:, 0] + c[:, 1]
picked = []
for i in np.argsort(-score):
    w = d["words"][i]
    if len(w) >= 3 and w.isalpha() and w not in seen and w not in people and w not in english and not d["seen"][i, 2] and not crude(w):
        picked.append(w)
    if len(picked) == SIZE:
        break
picked.sort()
marks = set(picked)
clear = marks - abroad
busy = set()
for language in LATIN - {"English"}:
    code = CODES[language]
    use = collections.Counter(ws[0] for l in lines(next(n for n in flores.getnames() if n.endswith(f"/dev/{code}_Latn.dev"))) for ws in split(l))
    use.update(ws[0] for t, l in train if l == language for ws in split(t))
    busy |= {w for w, n in use.items() if n * 1e6 > MOST_ABROAD * sum(use.values())}
in_english = d["seen"][:, 2] / d["seen"][:, 2].sum() * 1e6
common = [w for w, i in ((d["words"][i], i) for i in np.argsort(-score)) if len(w) >= 2 and w.isalpha()
          and in_english[i] < MOST_ENGLISH and w not in people and w not in busy and not crude(w)][:SMALL]
small = set(common) - marks


def offers(text):
    return offers_on(split(text))


def offers_on(words):
    hits = {next((w for w in ws if w in marks or w in small), None) for ws in words} - {None}
    picked = hits & marks
    return (len(picked) >= 2 or (len(picked) == 1 and len(hits) >= 3 and 4 * len(hits) >= len(words))
            or (len(words) <= 4 and bool(picked & clear)))


def share(name, texts):
    """How often the offer is made, on the first 1 to 4 words and on it all."""
    texts = [w for w in map(split, texts) if len(w) >= 4]
    cells = []
    for size in (1, 2, 3, 4, None):
        n = sum(offers_on(w[:size]) for w in texts)
        cells.append(f"{n:5} {100 * n / len(texts):5.1f}%")
    print(f"{name:34} {len(texts):6} " + " ".join(cells))


print(f"{'':34} {'texts':>6} " + " ".join(f"{h:>12}" for h in ("1 word", "2 words", "3 words", "4 words", "all")))
share("held-out rows, ten languages", [t for t, _ in test])
name = lambda code: next(n for n in flores.getnames() if n.endswith(f"devtest/{code}_Latn.devtest"))
for title, codes in (("FLORES, the same ten", " ".join(CODES.values())),
                     ("FLORES, five more", "fin pol ind vie swh")):
    share(title, [l for c in codes.split() for l in lines(name(c))])
native, _ = sets.native_sets(DATA)
share("Hindi sentences", [" ".join(t) for t, _ in native["hi"]["test"]])
share("Punjabi sentences", [" ".join(t) for t, _ in native["pa"]["test"]])
tweets, _ = sets.tweets(DATA, "test")
share("tweets, from the first Hindi word", [" ".join(t[g.index("hi"):]) for t, g in tweets if g.count("hi") >= 2])

js = open(OUT, encoding="utf-8").read()
for title, some in (("CLEAR", clear), ("MARKERS", marks - clear), ("SMALL", small)):
    block = textwrap.fill(" ".join(sorted(some)), 96, break_on_hyphens=False)
    js, n = re.subn(rf"const {title} = new Set\(`.*?`", lambda _: f"const {title} = new Set(`\n{block}\n`", js, flags=re.S)
    assert n == 1, title
open(OUT, "w", encoding="utf-8").write(js)
print(len(clear), "clear,", len(marks - clear), "others,", len(small), "small")
