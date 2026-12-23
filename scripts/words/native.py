"""Count words in native-script web pages (FineWeb-2, ODC-By) and spell them in
Latin letters the way people do, to learn

  - formal words the romanised pages lack,
  - which spellings stand for one word that both languages use at like rates,
  - which English-looking spellings are also Hindi or Punjabi words.

    python -I scripts/words/native.py DATA WORK
"""
import collections
import os
import pickle
import sys

import pyarrow.parquet as pq

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import tokenise  # noqa: E402
from sets import skeleton  # noqa: E402

DATA, WORK = sys.argv[1:3]
WORDS = 5_000_000

CONSONANT = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n", "च": "ch", "छ": "chh|ch", "ज": "j|z", "झ": "jh",
    "ञ": "n", "ट": "t", "ठ": "th", "ड": "d|r", "ढ": "dh|rh", "ण": "n", "त": "t", "थ": "th", "द": "d",
    "ध": "dh", "न": "n", "प": "p", "फ": "ph|f", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r",
    "ल": "l", "ळ": "l", "व": "v|w", "श": "sh", "ष": "sh", "स": "s", "ह": "h", "ऴ": "l",
    "\u095c": "r|d", "\u095d": "dh|rh"}
SIGN = {"ा": "a|aa", "ि": "i", "ी": "i|ee", "ु": "u", "ू": "u|oo", "े": "e", "ै": "ai|e", "ो": "o",
        "ौ": "au|o", "ृ": "ri", "ॅ": "e", "ॉ": "o", "ॆ": "e", "ॊ": "o"}
VOWEL = {"अ": "a", "आ": "a|aa", "इ": "i", "ई": "i|ee", "उ": "u", "ऊ": "u|oo", "ए": "e", "ऐ": "ai|e",
         "ओ": "o", "औ": "au|o", "ऋ": "ri", "ऑ": "o", "ऍ": "e"}
SECOND = 0.35  # weight of the less usual spelling of a sound


def spellings(word, limit=48):
    """{Latin spelling: weight} for a native word in the shared alphabet."""
    out = {"": 1.0}

    def add(options):
        nonlocal out
        new = collections.Counter()
        for i, o in enumerate(options):
            for k, v in out.items():
                new[k + o] += v * (SECOND ** i)
        out = dict(new.most_common(limit))

    n = len(word)
    for i, ch in enumerate(word):
        after = word[i + 1] if i + 1 < n else ""
        if ch in CONSONANT:
            add(CONSONANT[ch].split("|"))
            if after and after not in SIGN and after != "\u094d":
                # The unwritten vowel is dropped between a vowel and a syllable
                # that carries one: "karna", not "karana".
                later = word[i + 2] if i + 2 < n else ""
                earlier = i > 0 and word[i - 1] != "\u094d"
                if after in CONSONANT and earlier and later in SIGN:
                    add(["", "a"])
                else:
                    add(["a"])
        elif ch in SIGN:
            add(SIGN[ch].split("|"))
        elif ch in VOWEL:
            add(VOWEL[ch].split("|"))
        elif ch == "\u0902":
            add(["", "n"] if i == n - 1 else ["n", "m"])
        elif ch != "\u094d":
            return {}
    total = sum(out.values())
    return {k: v / total for k, v in out.items() if k}


def counts(folder):
    count, total, seen = collections.Counter(), 0, set()
    for batch in pq.ParquetFile(f"{DATA}/{folder}/test.parquet").iter_batches(batch_size=500, columns=["text"]):
        for text in batch.column(0).to_pylist():
            for line in text.split("\n"):
                if line not in seen:
                    seen.add(line)
                    w = tokenise(line)
                    count.update(w)
                    total += len(w)
        if total > WORDS:
            break
    by = collections.Counter()
    for w, n in count.items():
        s = skeleton(w)
        if s:
            by[s] += n
    total = sum(by.values())
    return {s: n * 5e6 / total for s, n in by.items() if n >= 3}


def main():
    rate = {"hin": counts("fw2_hin_deva"), "pan": counts("fw2_pan_guru")}
    spelled = {}
    for code in rate:
        table = collections.defaultdict(dict)
        for s, r in rate[code].items():
            for w, p in spellings(s).items():
                table[w][s] = r * p
        spelled[code] = dict(table)
        print(code, "native words", len(rate[code]), "spellings", len(table))
    pickle.dump({"rate": rate, "spelled": spelled}, open(f"{WORK}/native.pkl", "wb"))
    for w in "hai ke ki ek de nahi kal kar ghar the to main is are song party bharat sarkar vich nu da".split():
        print(w, {c: {s: round(v) for s, v in sorted(spelled[c].get(w, {}).items(), key=lambda x: -x[1])[:3]} for c in rate})


main()
