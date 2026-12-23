"""Score answers against the marks of TEST_DESIGN.md."""
import collections

from sets import COLLISIONS
from common import read_token

MARKS = {"A1": (">=", 88), "A2": (">=", 85), "A3": ("<=", 4), "A4": (">=", 80), "A5": (">=", 80),
         "B1": (">=", 75), "B2": ("<=", 10), "B3": ("<=", 10),
         "C1": (">=", 75), "C2": ("<=", 10), "C3": ("<=", 10),
         "D1": (">=", 65), "D2": (">=", 65), "E1": (">=", 95),
         "F1": (">=", 70), "F2": (">=", 70), "F3": (">=", 70), "F4": ("<=", 3), "F5": ("<=", 3),
         "G1": (">=", 90), "G2": (">=", 90), "G3": (">=", 90), "N1": ("<=", 5)}
DEFINITE = ("hi", "pa", "en")


def passes(mark, value):
    sign, line = MARKS[mark]
    return value >= line if sign == ">=" else value <= line


def switches(answers):
    """(place of the word after the switch, place of the word before, from, to)"""
    out, last = [], None
    for i, a in enumerate(answers):
        if a not in DEFINITE:
            continue
        if last is not None and answers[last] != a:
            out.append((i, last, answers[last], a))
        last = i
    return out


def score(label, data, shared_free=False):
    """label(tokens) gives [(answer, probability, ...)]. Returns results and a tally."""
    tally = {k: collections.defaultdict(collections.Counter) for k in "ABCE"}
    sure = collections.defaultdict(lambda: [0, 0])
    same = collections.defaultdict(lambda: [0, 0])
    false = collections.Counter()
    size = collections.Counter()
    for k in "ABCE":
        for tokens, gold in data[k]:
            answers = label(tokens)
            only = [a[0] for a in answers]
            for t, g, a in zip(tokens, gold, answers):
                if not g:
                    continue
                tally[k][g][a[0]] += 1
                right = a[0] == g or (k == "A" and g == "hi" and a[0] == "both")
                if a[1] >= 0.9 and a[0] in DEFINITE:
                    sure[(k, a[0])][0] += right
                    sure[(k, a[0])][1] += 1
                if k == "A" and read_token(t) in COLLISIONS:
                    same[g][0] += right
                    same[g][1] += 1
            size[k] += len(tokens)
            false[k] += sum({x, y} == {"hi", "pa"} for _, _, x, y in switches(only))

    def share(k, g, *answers):
        c = tally[k][g]
        return 100 * sum(c[a] for a in answers) / max(1, sum(c.values()))

    def ratio(pair):
        return 100 * pair[0] / max(1, pair[1])

    both = ("both", "hi", "pa") if shared_free else ("both",)
    r = {"A1": share("A", "hi", "hi", "both"), "A2": share("A", "en", "en"), "A3": share("A", "hi", "pa"),
         "A4": ratio(same["hi"]), "A5": ratio(same["en"]),
         "B1": share("B", "pa", "pa"), "B2": share("B", "pa", "hi"), "B3": share("B", "pa", "both"),
         "C1": share("C", "hi", "hi"), "C2": share("C", "hi", "pa"), "C3": share("C", "hi", "both"),
         "D1": share("B", "both", *both), "D2": share("C", "both", *both), "E1": share("E", "en", "en")}
    for mark, pair in (("F1", "hi+pa"), ("F2", "hi+en"), ("F3", "pa+en")):
        found = 0
        for tokens, at, a, b in data["F"][pair]:
            found += any(x == a and y == b and (abs(i - at) <= 1 or abs(j + 1 - at) <= 1)
                         for i, j, x, y in switches([z[0] for z in label(tokens)]))
        r[mark] = 100 * found / len(data["F"][pair])
    r["F4"] = 100 * false["B"] / size["B"]
    r["F5"] = 100 * false["C"] / size["C"]
    r["G1"], r["G2"], r["G3"] = ratio(sure[("A", "hi")]), ratio(sure[("A", "en")]), ratio(sure[("B", "pa")])
    r["N1"] = max(share("A", "hi", "name"), share("A", "en", "name"), share("B", "pa", "name"))
    return r, tally, {"sure": dict(sure), "same": dict(same)}
