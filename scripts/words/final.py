"""Score the test sets, or with --dev the development sets.

    python -I scripts/words/final.py DATA WORK MODEL.json RESULTS
"""
import gzip
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sets  # noqa: E402
from common import pieces  # noqa: E402
from model import Model  # noqa: E402
from score import MARKS, passes, score  # noqa: E402

DATA, WORK, PATH, RESULTS = sys.argv[1:5]
which = "dev" if "--dev" in sys.argv else "test"


def main():
    data = sets.load(DATA, which)
    m = Model(PATH)
    systems = {
        "word list": (lambda t: m.label_whole(t, "list"), False),
        "list and letters": (lambda t: m.label_whole(t, "letters"), False),
        "list, letters, neighbours": (lambda t: m.label_whole(t, "neighbours"), False)}
    out = {"which": which, "commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip(),
           "sentences": {k: len(data[k]) for k in "ABCE"}, "gold": data["notes"], "marks": {}, "answers": {}}
    for name, (label, free) in systems.items():
        r, tally, extra = score(label, data, free)
        out["marks"][name] = {k: round(v, 2) for k, v in r.items()}
        out["answers"][name] = {f"{k} {g}": dict(c) for k in tally for g, c in tally[k].items()}
        if name.startswith("list, letters, n"):
            out["counted"] = {str(k): v for part in extra.values() for k, v in part.items()}
    agree = [(sum(len(set(v)) == 1 for vs in data["votes"] for v in vs if len(v) == 3), sum(len(v) == 3 for vs in data["votes"] for v in vs))]
    pairs = [sum(v[i] == v[j] for vs in data["votes"] for v in vs if len(v) == 3 for i, j in ((0, 1), (0, 2), (1, 2))), 3 * agree[0][1]]
    out["people"] = {"all three agree": 100 * agree[0][0] / max(1, agree[0][1]), "two people agree": 100 * pairs[0] / max(1, pairs[1])}
    raw = open(PATH, "rb").read()
    out["model bytes"], out["model gzip bytes"] = len(raw), len(gzip.compress(raw, 9))
    answers, cut = [], 0
    for k in "ABCE":
        for whole, _ in data[k]:
            tokens = [p for t in whole for p in pieces(t, m.index)]
            cut += len(tokens) - len(whole)
            a = m.label(tokens)
            answers.append({"tokens": tokens, "answers": [x[0] for x in a], "sure": [x[1] for x in a]})
    out["tokens"], out["cuts inside tokens"] = sum(len(a["tokens"]) for a in answers), cut
    json.dump(answers, open(f"{WORK}/answers_{which}.json", "w"))
    json.dump(out, open(f"{RESULTS}/{which}.json", "w"), indent=1)
    print("mark        " + "".join(f"{n[-14:]:>18}" for n in systems))
    for k in MARKS:
        print(f"{k:4} {MARKS[k][0]} {MARKS[k][1]:3}  " + "".join(f"{out['marks'][n][k]:13.1f}{'     ' if passes(k, out['marks'][n][k]) else ' miss'}" for n in systems))
    print(out["people"], out["model gzip bytes"], out["sentences"], out["gold"])
    print(json.dumps(out["counted"]))


main()
