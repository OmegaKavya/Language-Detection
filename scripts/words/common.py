"""Reading text the same way everywhere: building, testing and the page."""
import ast
import collections
import csv
import hashlib
import json
import os
import re
import unicodedata
import zipfile

WORD = re.compile(r"[a-z]+(?:'[a-z]+)*")
NOT_WORD = re.compile(r"^(?:[@#].*|.*(?:://|www\.|\.com|\.co\b|@).*|[^A-Za-z]*\d.*)$")
RUN = re.compile(r"(.)\1\1+")
QUOTES = str.maketrans({"\u2019": "'", "\u2018": "'", "\u00b4": "'", "`": "'"})


def fold(token):
    """Lowercase, plain letters, and no letter more than twice in a row."""
    token = unicodedata.normalize("NFKD", token.translate(QUOTES)).lower()
    token = "".join(ch for ch in token if not unicodedata.combining(ch))
    return RUN.sub(r"\1\1", token)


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
