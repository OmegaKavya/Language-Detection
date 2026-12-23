"""The model in Python, reading the same file as the page. The page's copy is
web/src/words/label.js, and scripts/words/check_browser.mjs holds the two together.

Three versions share it: "list" (word list), "letters" (word list and
letters) and "neighbours" (the same evidence, solved over the sentence).
"""
import base64
import json
import math

import numpy as np

from common import pieces, read_token

LANGS = ("hi", "pa", "en")


class Model:
    def __init__(self, path, **changes):
        raw = json.load(open(path))
        self.s = {**raw["settings"], **changes}
        words = raw["words"].split(" ")
        self.words = words
        self.index = {w: i for i, w in enumerate(words)}
        q = np.frombuffer(base64.b64decode(raw["counts"]), np.uint8).reshape(-1, 3)
        self.counts = np.maximum(0.0, np.exp(q / 11 - 5) - 0.01)
        self.shared = {words[int(i)] for i in raw["shared"].split()}
        self.names = {words[int(i)] for i in raw["names"].split()}
        self.capital = {words[int(i)] for i in raw["capital"].split()}
        self.grams = {g: i for i, g in enumerate(raw["grams"].split(" "))}
        self.weights = np.frombuffer(base64.b64decode(raw["weights"]), np.int8).reshape(-1, 3) * raw["step"]
        self.bias = np.array(raw["bias"])

    def find(self, word):
        """A word's place in the list, allowing for a letter typed double."""
        if word in self.index:
            return self.index[word]
        single = "".join(ch for i, ch in enumerate(word) if i == 0 or word[i - 1] != ch)
        return self.index.get(single)

    def letters(self, word):
        w = f"^{word}$"
        score = self.bias.copy()
        for g in {w[i:i + n] for n in range(1, 6) for i in range(len(w) - n + 1)}:
            if g in self.grams:
                score += self.weights[self.grams[g]]
        score = np.exp(score - score.max())
        return score / score.sum()

    def evidence(self, word, version):
        i = self.find(word)
        seen = self.counts[i] if i is not None else np.zeros(3)
        if version == "list":
            return seen + 1e-3
        return seen + self.s["alpha"] * self.letters(word)

    def label(self, tokens, version="neighbours"):
        """One (answer, probability, by language) per token."""
        s = self.s
        words = [read_token(t) for t in tokens]
        places = [i for i, w in enumerate(words) if w]
        out = [("name", 1.0, None)] * len(tokens)
        if not places:
            return out
        ev = np.array([self.evidence(words[i], version) for i in places]) ** (1 / s["heat"])
        ev /= ev.sum(1, keepdims=True)
        if version == "neighbours":
            n = len(ev)
            side, out_, back_ = s["sideways"], s["to_english"], s["from_english"]
            turn = np.array([[1 - side - out_, side, out_], [side, 1 - side - out_, out_], [back_, back_, 1 - 2 * back_]])
            fwd = np.empty((n, 3))
            a = ev[0] / 3
            fwd[0] = a / a.sum()
            for k in range(1, n):
                a = (fwd[k - 1] @ turn) * ev[k]
                fwd[k] = a / a.sum()
            back = np.ones(3)
            prob = np.empty((n, 3))
            for k in range(n - 1, -1, -1):
                g = fwd[k] * back
                prob[k] = g / g.sum()
                back = turn @ (ev[k] * back)
                back /= back.sum()
        else:
            prob = ev
        big = [t[:1].isupper() and not t[1:2].isupper() for t in tokens]
        mostly_small = 2 * sum(big) <= len(tokens)
        for i, p in zip(places, prob):
            raised = big[i] and mostly_small and i > 0 and tokens[i - 1][-1] not in ".!?:"
            out[i] = self.decide(words[i], p, version, raised)
        return out

    def label_whole(self, tokens, version="neighbours"):
        """One answer per token as given, for text labelled before tokens were
        cut. Parts that disagree make the answer "split", which is never right."""
        parts = [pieces(t, self.index) for t in tokens]
        answers = iter(self.label([p for ps in parts for p in ps], version))
        out = []
        for ps in parts:
            got = [next(answers) for _ in ps]
            words = [a for a in got if a[0] != "name"] or got
            low = min(words, key=lambda a: a[1])
            out.append(low if len({a[0] for a in words}) == 1 else ("split", low[1], low[2]))
        return out

    def decide(self, word, p, version, raised):
        s = self.s
        i = self.find(word)
        if i is not None:
            listed = self.words[i]
            if version != "list" and (listed in self.names or (raised and listed in self.capital)):
                return ("name", 1.0, p)
            if listed in self.shared and p[0] + p[1] > 0.5:
                return ("both", float(p[0] + p[1]), p)
        elif version == "list":
            return ("unsure", 0.0, p)
        k = int(p.argmax())
        if p[k] < s["unsure"]:
            return ("unsure", float(p[k]), p)
        return (LANGS[k], float(p[k]), p)
