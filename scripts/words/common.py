"""Reading text the same way everywhere: building, testing and the page."""
import ast
import collections
import csv
import functools
import hashlib
import json
import os
import re
import unicodedata
import zipfile

WORD = re.compile(r"[a-z]+(?:'[a-z]+)*")
NOT_WORD = re.compile(r"^(?:[@#].*|.*(?:://|[wW]{3}\.|\w\.(?:com|co|in|org|net|COM|CO|IN|ORG|NET)(?!\w)|@).*|[^A-Za-z]*\d.*)$")
HYPHENS = ("-", "\u2010", "\u2011")
WHOLE = re.compile(r"^\W*[^\W_]*\W*$")
RUN = re.compile(r"(.)\1\1+")
QUOTES = str.maketrans({"\u2019": "'", "\u2018": "'", "\u00b4": "'", "`": "'"})


def fold(token):
    """Lowercase, plain letters, and no letter more than twice in a row."""
    token = unicodedata.normalize("NFKD", token.translate(QUOTES)).lower()
    token = "".join(ch for ch in token if unicodedata.category(ch)[0] != "M")
    return RUN.sub(r"\1\1", token)


@functools.lru_cache(1 << 18)
def _split(token):
    """Where punctuation stands between two letters, and what it is."""
    kind = [unicodedata.category(ch)[0] if unicodedata.category(ch) != "Cf" else "M" for ch in token]
    letters = [i for i, k in enumerate(kind) if k == "L"]
    gaps = []
    for a, b in zip(letters, letters[1:]):
        gap = [i for i in range(a + 1, b) if kind[i] != "M"]
        if gap and all(kind[i] != "N" for i in gap) and token[gap[0]:b].translate(QUOTES) != "'":
            gaps.append((b, token[gap[0]:b]))
    return len(letters), gaps


def pieces(token, known=()):
    """A token cut where punctuation stands between two letters: "nahi,the" is
    two words. An apostrophe joins, links and handles stay whole, and so does
    a run of single letters such as "U.S.". A hyphen joins when either side is
    one letter, as in "x-ray", or when the joined spelling is in `known`."""
    if WHOLE.match(token) or NOT_WORD.match(token):
        return (token,)
    letters, gaps = _split(token)
    if len(gaps) + 1 == letters:
        return (token,)
    ends = [0] + [at for at, _ in gaps] + [len(token)]
    parts = [token[a:b] for a, b in zip(ends, ends[1:])]
    out = [parts[0]]
    for before, part, (_, gap) in zip(parts, parts[1:], gaps):
        if gap in HYPHENS and (single(before) or single(part) or read_token(before + part) in known):
            out[-1] += part
        else:
            out.append(part)
    return tuple(out)


def single(part):
    return sum(unicodedata.category(ch)[0] == "L" for ch in part) == 1


def tokenise(text, known=()):
    return [p for t in text.split() for p in pieces(t, known)]


def read_token(token):
    """The word inside a token, or None for a number, handle, tag or link."""
    if NOT_WORD.match(token):
        return None
    found = WORD.findall(fold(token))
    return "".join(found) if found else None


def part(text, dev_share):
    """Development or test, decided by a hash of the text."""
    h = int(hashlib.sha256(text.strip().lower().encode()).hexdigest()[:8], 16)
    return "dev" if h / 0xFFFFFFFF < dev_share else "test"


LABEL = {"h": "hi", "hi": "hi", "e": "en", "en": "en"}


def comi(path):
    """Latin-letter rows as (sentence, tokens, majority labels, each person's labels)."""
    csv.field_size_limit(10**9)
    with open(path, encoding="utf-8") as f:
        rows = csv.reader(f)
        next(rows)
        for row in rows:
            if any(ord(ch) > 0x2FF and unicodedata.category(ch)[0] in "LM" for ch in row[0]):
                continue
            people = []
            for cell in row[2:5]:
                try:
                    people.append(ast.literal_eval(cell) if cell.strip() else [])
                except (ValueError, SyntaxError):
                    pass
            people = [p for p in people if p]
            if not people:
                continue
            n = min(len(p) for p in people)
            tokens = [str(t.get("key")) for t in people[0][:n]]
            votes = [[LABEL.get(str(p[i].get("value")), "ot") for p in people] for i in range(n)]
            gold = []
            for v in votes:
                label, count = collections.Counter(v).most_common(1)[0]
                gold.append(label if 2 * count > len(v) else None)
            yield row[0], tokens, gold, votes


def bhasha(path, language):
    data = json.load(zipfile.ZipFile(path).open("bhasha-abhijnaanam.json"))["data"]
    return [r for r in data if r["language"] == language]


# Crude words, kept in a local file rather than in this repository. Without the
# file nothing is left out, so the word list comes out slightly different.
_PATH = os.environ.get("LEAVE_OUT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "leave_out.json"))
_LIST = json.load(open(_PATH)) if os.path.exists(_PATH) else None
_WORDS = set(_LIST["words"]) if _LIST else set()
_PATTERN = re.compile(_LIST["pattern"]) if _LIST else None
_PAGES = re.compile(_LIST["pages"], re.I) if _LIST else None


def crude(word):
    return bool(_LIST) and (word in _WORDS or bool(_PATTERN.search(word)))


def adult(page):
    """Whole pages are left out, so nothing learned from them can surface."""
    return bool(_LIST) and bool(_PAGES.search(page))
