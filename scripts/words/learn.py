"""Learn how often each spelling is used in each language.

Web pages say only which language they were filed under, so the language of
each word is estimated: a hidden Markov model over Hindi, Punjabi and English,
refitted a few times (expectation maximisation). Pages filed under Hindi may
hold Hindi and English; pages filed under Punjabi may hold all three. English
sentences and hand-labelled tweets keep their labels.

    python -I scripts/words/learn.py WORK
"""
import collections
import pickle
import sys

import numpy as np

WORK = sys.argv[1]
H, P, E = 0, 1, 2
WINDOW = 24
ROUNDS = 6
TWEET_WEIGHT = 60.0
ENGLISH_SEEN, NATIVE_SEEN, HELD = 12, 12, 1e-3
STAY = 0.88
PRIOR = {"hin": np.array([0.75, 1e-6, 0.25]), "pan": np.array([0.15, 0.65, 0.20])}
# Chance of the next language given this one, before the page's own mix.
TURN = {"hin": np.array([[STAY, 1e-6, 1 - STAY], [1 / 3] * 3, [1 - STAY, 1e-6, STAY]]),
        "pan": np.array([[0.90, 0.03, 0.07], [0.01, 0.90, 0.09], [0.03, 0.17, 0.80]])}


def windows(lines, index):
    """Lines cut to WINDOW words, padded with -1."""
    rows = []
    for line in lines:
        ids = [index.get(w, 0) for w in line]
        for i in range(0, len(ids), WINDOW):
            piece = ids[i:i + WINDOW]
            rows.append(piece + [-1] * (WINDOW - len(piece)))
    return np.array(rows, dtype=np.int32)


def expected(ids, emission, kind):
    """Soft counts of every word in every language."""
    size = emission.shape[0]
    counts = np.zeros((size, 3))
    turn, prior = TURN[kind], PRIOR[kind]
    for start in range(0, len(ids), 20000):
        x = ids[start:start + 20000]
        real = x >= 0
        em = np.where(real[..., None], emission[np.maximum(x, 0)], 1.0)
        n, t = x.shape
        fwd = np.empty((n, t, 3))
        a = prior * em[:, 0]
        fwd[:, 0] = a / a.sum(1, keepdims=True)
        for i in range(1, t):
            a = (fwd[:, i - 1] @ turn) * em[:, i]
            fwd[:, i] = a / a.sum(1, keepdims=True)
        back = np.ones((n, 3))
        for i in range(t - 1, -1, -1):
            g = fwd[:, i] * back
            g /= g.sum(1, keepdims=True)
            r = real[:, i]
            for s in range(3):
                counts[:, s] += np.bincount(x[r, i], weights=g[r, s], minlength=size)
            back = (em[:, i] * back) @ turn.T
            back /= back.sum(1, keepdims=True)
    return counts


def main():
    data = pickle.load(open(f"{WORK}/corpus.pkl", "rb"))
    from_tweets = collections.Counter()
    sys.path.insert(0, sys.path[0])
    tally = {k: collections.Counter(w for l in data[k] for w in l) for k in ("hin", "pan", "eng")}
    for _, tokens, gold, _ in data["comi_train"]:
        for t, g in zip(tokens, gold):
            for w in map(read_token, pieces(t)):
                if w and g in ("hi", "en"):
                    from_tweets[(w, g)] += 1
    vocabulary = collections.Counter()
    for k in tally:
        vocabulary.update(tally[k])
    for (w, _), n in from_tweets.items():
        vocabulary[w] += n
    words = ["<rare>"] + sorted(w for w, n in vocabulary.items() if n >= 2)
    index = {w: i for i, w in enumerate(words)}
    size = len(words)

    raw = np.zeros((size, 3))
    for k, s in (("hin", H), ("pan", P), ("eng", E)):
        for w, n in tally[k].items():
            raw[index.get(w, 0), s] += n
    tweets = np.zeros((size, 3))
    for (w, g), n in from_tweets.items():
        tweets[index.get(w, 0), H if g == "hi" else E] += TWEET_WEIGHT * n

    # A common English spelling that is no Hindi or Punjabi word in the native
    # pages is taken as English wherever it appears.
    native = pickle.load(open(f"{WORK}/native.pkl", "rb"))["spelled"]
    held = np.ones((size, 3))
    english = 0
    for w, n in tally["eng"].items():
        i = index.get(w, 0)
        if not i or n < ENGLISH_SEEN:
            continue
        for s, code in ((H, "hin"), (P, "pan")):
            if sum(native[code].get(w, {}).values()) < max(NATIVE_SEEN, n / 400):
                held[i, s] = HELD
                english += 1
    print("spellings held to English", english)

    def rates(c):
        c = (c + 0.05) * held
        c[0] = c[0].mean()
        return c / c.sum(0)

    emission = rates(raw + tweets)
    ids = {"hin": windows(data["hin"], index), "pan": windows(data["pan"], index)}
    for r in range(ROUNDS):
        soft = {k: expected(ids[k], emission, k) for k in ids}
        counts = soft["hin"] + soft["pan"] + tweets
        counts[:, E] += raw[:, E]
        emission = rates(counts)
        print("round", r, "pan pages", (soft["pan"].sum(0) / soft["pan"].sum()).round(3),
              "hin pages", (soft["hin"].sum(0) / soft["hin"].sum()).round(3))
    pickle.dump({"words": words, "counts": counts, "seen": raw}, open(f"{WORK}/counts.pkl", "wb"))
    per = counts / counts.sum(0) * 1e6
    for s, name in enumerate(("Hindi", "Punjabi", "English")):
        rival = np.delete(per, s, 1).max(1)
        order = np.argsort(-per[:, s] * (per[:, s] > 3 * rival))[:60]
        print(name, " ".join(words[i] for i in order))
    for w in "hai nahi kal kar ghar bhai ki de te na ne ho kya raha reha main to the are is hun tan si vi ji yaar paani pyar gal gall".split():
        print(w, per[index[w]].round(0))


import os  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import pieces, read_token  # noqa: E402

main()
