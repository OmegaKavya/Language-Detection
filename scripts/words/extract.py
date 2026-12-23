"""Turn the downloads into token lists for building. Reads no test data except
to leave its sentences out.

    python -I scripts/words/extract.py DATA WORK
"""
import bz2
import collections
import os
import pickle
import random
import re
import sys

import pyarrow.parquet as pq

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import adult, comi, part, read_token, tokenise  # noqa: E402

DATA, WORK = sys.argv[1:3]
random.seed(7)
HIN_WORDS = 7_000_000
ENG_WORDS = 9_000_000
LETTER_FIRST = re.compile(r"\W*[^\W\d_][-\u2010\u2011]")


def web(path, limit=None, skip=()):
    lines, total, seen, dropped = [], 0, set(skip), 0
    caps = collections.Counter()
    f = pq.ParquetFile(path)
    for batch in f.iter_batches(batch_size=1000, columns=["text"]):
        for text in batch.column(0).to_pylist():
            if adult(text):
                dropped += 1
                continue
            for line in text.split("\n"):
                key = line.strip().lower()
                if key in seen or len(key) < 8:
                    continue
                seen.add(key)
                raw = tokenise(line)
                words = [read_token(t) for t in raw]
                keep = [w for w in words if w]
                if len(keep) < 2:
                    continue
                count_caps(raw, words, caps)
                lines.append(keep)
                total += len(keep)
        if limit and total > limit:
            break
    print(path, "lines", len(lines), "words", total, "adult pages dropped", dropped)
    return lines, caps


def count_caps(raw, words, caps):
    """Which words are capitalised inside lines that are mostly lowercase."""
    inner = [(t, w, before) for t, w, before in zip(raw[1:], words[1:], raw) if w]
    big = sum(t[:1].isupper() for t, _, _ in inner)
    if not inner or big > 0.4 * len(inner):
        return
    for t, w, before in inner:
        # The capital of "T-shirt" and "X-ray" is the letter's own.
        if before[-1] in ".!?:|\"" or LETTER_FIRST.match(t):
            continue
        caps[(w, t[:1].isupper() and not t.isupper())] += 1


def main():
    held = {s.strip().lower() for s, *_ in comi(f"{DATA}/comi/LID_test.csv")}
    out = {}
    pan_test = {l.strip().lower() for t in pq.read_table(f"{DATA}/fw2_pan_latn/test.parquet").column("text").to_pylist() for l in t.split("\n")}
    out["pan"], caps_p = web(f"{DATA}/fw2_pan_latn/train.parquet", skip=pan_test)
    out["hin"], caps_h = web(f"{DATA}/fw2_hin_latn/train.parquet", HIN_WORDS, skip=pan_test)

    eng, caps_e, total = [], collections.Counter(), 0
    sentences = [l.rstrip("\n").split("\t")[2] for l in bz2.open(f"{DATA}/tatoeba_eng/eng.tsv.bz2", "rt", encoding="utf-8")]
    random.shuffle(sentences)
    for s in sentences:
        raw = tokenise(s)
        words = [read_token(t) for t in raw]
        count_caps(raw, words, caps_e)
        words = [w for w in words if w]
        eng.append(words)
        total += len(words)
        if total > ENG_WORDS:
            break
    out["eng"] = eng
    out["caps"] = caps_p + caps_h + caps_e

    train, dev = [], []
    for sentence, tokens, gold, votes in comi(f"{DATA}/comi/LID_train.csv"):
        if sentence.strip().lower() in held:
            continue
        (dev if part(sentence, 0.15) == "dev" else train).append((sentence, tokens, gold, votes))
    out["comi_train"], out["comi_dev"] = train, dev
    print("eng", len(eng), total, "comi", len(train), len(dev))
    pickle.dump(out, open(f"{WORK}/corpus.pkl", "wb"))


main()
