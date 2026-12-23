"""The development and test sets of TEST_DESIGN.md.

Every item is (tokens, gold), where gold holds per token: "hi", "pa", "en",
"both", or None when the token is not scored.
"""
import bz2
import collections
import json
import random
import tarfile
import unicodedata
import zipfile

from common import bhasha, comi, part, pieces, read_token, tokenise

COLLISIONS = set("""to main the hum are me is in us do hi so he din par let bat ban man
tan sun mere pure use bus age fir log or be we ho no on of a i my pass tune sale jab dam
kit but""".split())
NUKTA = "\u093c"
DROP = {"\u0a71": "", "\u0a70": "\u0902", "\u0a02": "\u0902", "\u0901": "\u0902", NUKTA: "",
        "\u0a3c": "", "\u0a4d": "\u094d", "\u200d": "", "\u200c": ""}


# Letters the dot below turns into another sound. Other dotted letters are
# often typed without the dot, so there it is dropped.
DOTTED = {"\u0921": "\u095c", "\u0922": "\u095d", "\u0a21": "\u095c", "\u0a38": "\u0936"}


def skeleton(word):
    """A native word in one shared alphabet, so the two scripts can be compared."""
    out = []
    text = unicodedata.normalize("NFD", word)
    for i, ch in enumerate(text):
        if ch in DOTTED and text[i + 1:i + 2] in (NUKTA, "\u0a3c"):
            out.append(DOTTED[ch])
        elif ch in DROP:
            out.append(DROP[ch])
        elif "\u0a00" <= ch <= "\u0a7f":
            out.append(chr(ord(ch) - 0x0A00 + 0x0900))
        elif unicodedata.category(ch)[0] in "LM":
            out.append(ch)
    # Gurmukhi writes the breathy flap as two joined letters, Devanagari as one.
    return "".join(out).replace("\u095c\u094d\u0939", "\u095d")


def word_lists(data):
    """Every native word Aksharantar lists for each language."""
    lists = {}
    for code in ("hin", "pan"):
        z = zipfile.ZipFile(f"{data}/aksharantar/{code}.zip")
        lists[code] = {skeleton(json.loads(line)["native word"])
                       for name in z.namelist() for line in z.open(name)}
    return lists


def english_spellings(data):
    count = collections.Counter()
    for line in bz2.open(f"{data}/tatoeba_eng/eng.tsv.bz2", "rt", encoding="utf-8"):
        for t in tokenise(line.rstrip("\n").split("\t")[2]):
            if t[:1].islower():
                w = read_token(t)
                if w:
                    count[w] += 1
    return {w for w, n in count.items() if n >= 5 and len(w) >= 4} - {"main"}


def native_sets(data):
    rows = {"pa": bhasha(f"{data}/bhasha/b.zip", "Punjabi"), "hi": bhasha(f"{data}/bhasha/b.zip", "Hindi")}
    lists = word_lists(data)
    english = english_spellings(data)
    counts, totals = {}, {}
    for lang, rs in rows.items():
        counts[lang] = collections.Counter(s for r in rs for s in map(skeleton, tokenise(r["native sentence"])) if s)
        totals[lang] = sum(counts[lang].values())

    def kind(native, lang):
        other = "hi" if lang == "pa" else "pa"
        s = skeleton(native)
        mine, theirs = counts[lang][s], counts[other][s]
        ratio = ((mine + 0.5) / totals[lang]) / ((theirs + 0.5) / totals[other])
        if mine >= 3 and theirs >= 3 and 1 / 6 <= ratio <= 6:
            return "both"
        if s not in lists["hin" if other == "hi" else "pan"] or (mine >= 5 and ratio >= 15):
            return lang
        return None

    out, notes = {}, {}
    for lang, rs in rows.items():
        sets, note = {"dev": [], "test": []}, collections.Counter()
        for r in rs:
            roman, native = r["romanized sentence"].split(), r["native sentence"].split()
            if not roman or len(roman) != len(native):
                note["sentences not aligned"] += 1
                continue
            gold = []
            for a, b in zip(roman, native):
                w = [x for x in map(read_token, pieces(a)) if x]
                parts = [x for x in pieces(b) if skeleton(x)]
                if not w or not parts:
                    gold.append(None)
                elif english.intersection(w):
                    note["also an English spelling"] += 1
                    gold.append(None)
                else:
                    kinds = {kind(x, lang) for x in parts}
                    k = kinds.pop() if len(kinds) == 1 and len(w) == len(parts) else None
                    note[k or "unclear"] += 1
                    gold.append(k)
            sets[part(r["romanized sentence"], 0.25)].append((roman, gold))
        out[lang], notes[lang] = sets, dict(note)
    return out, notes


def english_set(data, which):
    f = tarfile.open(f"{data}/flores/f.tgz")
    name = {"dev": "dev/eng_Latn.dev", "test": "devtest/eng_Latn.devtest"}[which]
    lines = f.extractfile("./flores200_dataset/" + name).read().decode().splitlines()
    return [(l.split(), ["en" if read_token(t) else None for t in l.split()]) for l in lines]


def tweets(data, which):
    trained = {s.strip().lower() for s, *_ in comi(f"{data}/comi/LID_train.csv")}
    if which == "dev":
        rows = [r for r in comi(f"{data}/comi/LID_train.csv") if part(r[0], 0.15) == "dev"]
    else:
        rows = [r for r in comi(f"{data}/comi/LID_test.csv") if r[0].strip().lower() not in trained]
    items, votes = [], []
    for _, tokens, gold, v in rows:
        items.append((tokens, [g if g in ("hi", "en") and read_token(t) else None for t, g in zip(tokens, gold)]))
        votes.append(v)
    return items, votes


def joined(sets, seed=11, each=600):
    """Two runs of 4 to 7 words from different languages, joined."""
    rng = random.Random(seed)
    pools = {k: [t for t, _ in v if len(t) >= 8] for k, v in sets.items()}
    out = {}
    for a, b in (("hi", "pa"), ("hi", "en"), ("pa", "en")):
        items = []
        for i in range(each):
            first, second = (a, b) if i % 2 else (b, a)
            runs = []
            for lang in (first, second):
                s = rng.choice(pools[lang])
                n = rng.randint(4, 7)
                at = rng.randint(0, len(s) - n)
                runs.append(s[at:at + n])
            items.append((runs[0] + runs[1], len(runs[0]), first, second))
        out[a + "+" + b] = items
    return out


def load(data, which):
    native, notes = native_sets(data)
    a, votes = tweets(data, which)
    b, c, e = native["pa"][which], native["hi"][which], english_set(data, which)
    return {"A": a, "votes": votes, "B": b, "C": c, "E": e,
            "F": joined({"hi": c, "pa": b, "en": e}), "notes": notes}
