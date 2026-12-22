"""When should the answer be "probably none of the seventeen"?

    python scripts/check_rejection.py tune DIR    choose thresholds
    python scripts/check_rejection.py test DIR    score them against the marks

DIR is the unpacked flores200_dataset folder of FLORES-200 (CC BY-SA 4.0),
from https://dl.fbaipublicfiles.com/nllb/flores200_dataset.tar.gz, sha256
b8b0b76783024b85797e5cc75064eb83fc5288b41e9654dabc7be6ae944011f6. None of it
is kept in this repository.

The design. A text is scored against the language the model picked, using
only what the shipped model already holds: its vocabulary and, for each
language, which n-grams it never saw in training. Only texts of at least
MIN_LENGTH characters can be flagged, and only for a script that other
languages share.

    loglik   minus the mean log probability of the text's 1 to 3 grams, an
             unknown n-gram counting as never seen
    unseen   share of 2 and 3 grams never seen, plus four times the share of
             letters never seen
    letters  share of letters never seen

Under a verdict in a script other than Latin, words holding a Latin letter are
left out first: a name or a brand says nothing about the language around it.

Devanagari is not flagged. The training split holds about 50 Hindi sentences,
too few to place a 99.5th percentile, and the threshold they give, the highest
of them, misses most of the other Devanagari languages used for tuning.

Thresholds come from the training split only, by cross validation: for each
script and length band, the largest of the 99.5th percentiles of the score
over the cut lengths in that band. Unknown languages for tuning (FLORES dev)
decide which score each script uses. The languages for the test (FLORES
devtest) are different ones, read by the test command alone.

The pass marks are MARKS below. Wrongly flagging text that is in one of the
seventeen languages costs more than missing text that is not, so those marks
are tight; a flag that caught fewer than half the sentences of a foreign
language would teach readers to trust whatever it left unflagged.
"""
import json
import os
import pickle
import re
import sys

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold, train_test_split

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from data_cleaning import preprocess_text  # noqa: E402
from train_model import build_pipeline  # noqa: E402

RULE_PATH = os.path.join(ROOT, "web", "src", "rejection.json")

MIN_LENGTH = 20
LONG_LENGTH = 40
QUANTILE = 0.995
NEVER_LETTER_WEIGHT = 4

SCRIPT_OF = {name: "Latin" for name in (
    "Danish", "Dutch", "English", "French", "German", "Italian", "Portugeese",
    "Spanish", "Sweedish", "Turkish")}
SCRIPT_OF.update({"Russian": "Cyrillic", "Arabic": "Arabic", "Hindi": "Devanagari"})
SCORE_OF = {"Latin": "loglik", "Cyrillic": "letters", "Arabic": "unseen"}
SCORES = ("loglik", "unseen", "letters")
LATIN_LETTER = re.compile("[a-z\u00c0-\u024f\u1e00-\u1eff]")

SUFFIX = {"Latin": "Latn", "Cyrillic": "Cyrl", "Arabic": "Arab", "Devanagari": "Deva"}
TUNING = {"Latin": "ces hun ind cat slk lit swh tgl hrv isl", "Cyrillic": "bul bel mkd kir",
          "Arabic": "pes pbt", "Devanagari": "npi mai bho"}
TESTING = {"Latin": "fin pol ron nob vie est eus afr", "Cyrillic": "ukr srp kaz tgk",
           "Arabic": "urd uig ckb", "Devanagari": "mar san awa"}
KNOWN_IN_FLORES = {
    "Latin": "eng fra spa por ita swe nld tur deu dan", "Cyrillic": "rus",
    "Arabic": "arb", "Devanagari": "hin"}

LENGTHS = [("whole", None, None), ("1 word", "words", 1), ("2 words", "words", 2),
           ("3 words", "words", 3), ("6 words", "words", 6), ("5 chars", "chars", 5),
           ("10 chars", "chars", 10), ("20 chars", "chars", 20),
           ("30 chars", "chars", 30), ("50 chars", "chars", 50)]
# The lengths whose 99.5th percentiles set each band's threshold.
BANDS = {"short": ["20 chars", "30 chars"], "long": ["whole", "6 words", "50 chars"]}

# All in per cent. A group of fewer than 100 texts may always have one wrong.
MARKS = {
    "valid flagged, test split, whole text, each script": 1.0,
    "valid flagged, test split, each shorter length, each script": 2.0,
    "valid flagged, FLORES, whole sentences, each script": 2.0,
    "unknown flagged, whole sentences, each script, at least": 50.0,
    "unknown flagged, whole sentences, all scripts together, at least": 65.0,
    "accuracy lost on the test split, points, at most": 0.5,
}


def cut(text, unit, n):
    """The start of a cleaned text, or None when it is not that long."""
    if unit == "words":
        words = text.split()
        return " ".join(words[:n]) if len(words) >= n else None
    if unit == "chars":
        return text[:n].strip() if len(text) >= n else None
    return text


class Scorer:
    def __init__(self, pipeline):
        self.pipeline = pipeline
        self.vocabulary = pipeline.named_steps["tfidf"].vocabulary_
        classifier = pipeline.named_steps["clf"]
        self.classes = classifier.classes_
        # Rounded as the browser receives them.
        self.log_prob = classifier.feature_log_prob_.astype(np.float32).astype(np.float64)
        # Every n-gram a language never had in training shares its lowest value.
        self.floor = self.log_prob.min(axis=1)

    def scores(self, text, c):
        if SCRIPT_OF.get(self.classes[c], "Latin") != "Latin":
            text = " ".join(w for w in text.split() if not LATIN_LETTER.search(w))
        total, count, never, seen = 0.0, 0, [0, 0, 0, 0], [0, 0, 0, 0]
        for n in (1, 2, 3):
            for i in range(len(text) - n + 1):
                gram = text[i:i + n]
                column = self.vocabulary.get(gram)
                value = self.floor[c] if column is None else self.log_prob[c, column]
                total += value
                count += 1
                if gram != " ":
                    seen[n] += 1
                    never[n] += bool(value <= self.floor[c])
        longer = (never[2] + never[3]) / max(1, seen[2] + seen[3])
        letters = never[1] / max(1, seen[1])
        return {
            "length": len(text),
            "letters": float(letters),
            "loglik": float(-total / max(1, count)),
            "unseen": float(longer + NEVER_LETTER_WEIGHT * letters),
        }

    def run(self, texts):
        """One row per text: the language picked, its probability and both scores."""
        probabilities = self.pipeline.predict_proba(texts)
        best = probabilities.argmax(axis=1)
        return pd.DataFrame([
            {"language": self.classes[c],
             "confidence": probabilities[i, c], **self.scores(text, c)}
            for i, (text, c) in enumerate(zip(texts, best))
        ])


def score_cuts(scorer, texts, extra):
    """Every text at every length it reaches, with the extra columns alongside."""
    frames = []
    for name, unit, n in LENGTHS:
        kept = [(cut(t, unit, n), i) for i, t in enumerate(texts)]
        kept = [(t, i) for t, i in kept if t]
        frame = scorer.run([t for t, _ in kept])
        for column, values in extra.items():
            frame[column] = [values[i] for _, i in kept]
        frame["cut"] = name
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def flagged(frame, rule):
    out = np.zeros(len(frame), dtype=bool)
    for i, row in enumerate(frame.itertuples()):
        entry = rule["scripts"].get(SCRIPT_OF.get(row.language))
        if entry and row.length >= rule["minLength"]:
            band = "long" if row.length >= rule["longLength"] else "short"
            out[i] = getattr(row, entry["score"]) > entry[band]
    return out


def flores(directory, split, languages):
    """Cleaned sentences with the script and code each came from."""
    texts, scripts, codes = [], [], []
    for script, names in languages.items():
        for code in names.split():
            path = os.path.join(directory, split, f"{code}_{SUFFIX[script]}.{split}")
            with open(path, encoding="utf-8") as handle:
                for line in handle:
                    text = preprocess_text(line)
                    if text:
                        texts.append(text)
                        scripts.append(script)
                        codes.append(code)
    return texts, {"script": scripts, "code": codes}


def splits():
    data = pd.read_csv(os.path.join(ROOT, "Language_Detection_Cleaned.csv"))
    data = data.dropna(subset=["Text", "Language"])
    return train_test_split(data, test_size=0.2, random_state=42, stratify=data["Language"])


def committed_model():
    with open(os.path.join(ROOT, "language_detection_model.pkl"), "rb") as handle:
        return Scorer(pickle.load(handle))


def tune(directory):
    train, _ = splits()
    texts, labels = train["Text"].astype(str).to_numpy(), train["Language"].to_numpy()

    frames = []
    for fit, held in StratifiedKFold(5, shuffle=True, random_state=0).split(texts, labels):
        scorer = Scorer(build_pipeline().fit(texts[fit], labels[fit]))
        frames.append(score_cuts(scorer, list(texts[held]), {"truth": list(labels[held])}))
    valid = pd.concat(frames, ignore_index=True)
    valid["script"] = valid["truth"].map(SCRIPT_OF)

    unknown_texts, extra = flores(directory, "dev", TUNING)
    unknown = score_cuts(committed_model(), unknown_texts, extra)
    unknown = unknown[unknown["language"].map(SCRIPT_OF) == unknown["script"]]

    rule = {"minLength": MIN_LENGTH, "longLength": LONG_LENGTH, "scripts": {}}
    print("unknown tuning languages flagged, %, at each script's own threshold")
    for script in SUFFIX:
        chosen = SCORE_OF.get(script)
        for score in SCORES:
            entry = {"score": score}
            for band, lengths in BANDS.items():
                entry[band] = float(max(
                    valid[(valid["script"] == script) & (valid["cut"] == name)][score]
                    .quantile(QUANTILE, interpolation="higher")
                    for name in lengths))
            if score == chosen:
                rule["scripts"][script] = entry
            trial = {**rule, "scripts": {script: entry}}
            parts = []
            for name in ("whole", "50 chars", "30 chars", "20 chars"):
                here = unknown[(unknown["script"] == script) & (unknown["cut"] == name)]
                parts.append(f"{name} {100 * flagged(here, trial).mean():.0f}")
            print(f"  {script:10} {score:6} {'  '.join(parts)}"
                  f"{'  <- used' if score == chosen else ''}")

    with open(RULE_PATH, "w") as handle:
        json.dump(rule, handle, indent=1)
        handle.write("\n")
    print(f"wrote {RULE_PATH}")


def rate(mask):
    return f"{100 * mask.mean():5.1f}% ({int(mask.sum())}/{len(mask)})"


def test(directory):
    with open(RULE_PATH) as handle:
        rule = json.load(handle)
    scorer = committed_model()
    failures = []

    def mark(name, frame, limit):
        wrong = int(frame["flag"].sum())
        if 100 * wrong / len(frame) > limit and not (len(frame) < 100 and wrong <= 1):
            failures.append(f"{name}: {rate(frame['flag'])} against at most {limit}%")

    _, held = splits()
    valid = score_cuts(scorer, list(held["Text"].astype(str)),
                       {"truth": list(held["Language"])})
    valid["script"] = valid["truth"].map(SCRIPT_OF).fillna("other")
    texts, extra = flores(directory, "devtest", KNOWN_IN_FLORES)
    outside = score_cuts(scorer, texts, extra)
    texts, extra = flores(directory, "devtest", TESTING)
    unknown = score_cuts(scorer, texts, extra)
    for frame in (valid, outside, unknown):
        frame["flag"] = flagged(frame, rule)

    for title, frame in (("VALID text flagged, test split", valid),
                         ("VALID text flagged, FLORES sentences in known languages", outside),
                         ("UNKNOWN languages flagged", unknown)):
        print(f"\n{title}")
        for script, group in frame.groupby("script", sort=False):
            for name, _, _ in LENGTHS:
                here = group[group["cut"] == name]
                print(f"  {script:10} {name:9} {rate(here['flag'])}")

    print("\nUNKNOWN whole sentences by language")
    for code, group in unknown[unknown["cut"] == "whole"].groupby("code", sort=False):
        picked = group["language"].mode()[0]
        print(f"  {code}  {rate(group['flag'])}  usually read as {picked}")

    for script in SUFFIX:
        for name, _, _ in LENGTHS:
            here = valid[(valid["script"] == script) & (valid["cut"] == name)]
            limit = MARKS["valid flagged, test split, whole text, each script" if name == "whole"
                          else "valid flagged, test split, each shorter length, each script"]
            mark(f"test split {script} {name}", here, limit)
        mark(f"FLORES known {script}",
             outside[(outside["script"] == script) & (outside["cut"] == "whole")],
             MARKS["valid flagged, FLORES, whole sentences, each script"])
        here = unknown[(unknown["script"] == script) & (unknown["cut"] == "whole")]
        floor = MARKS["unknown flagged, whole sentences, each script, at least"]
        if script in SCORE_OF and 100 * here["flag"].mean() < floor:
            failures.append(f"unknown {script}: {rate(here['flag'])} against at least {floor}%")

    here = unknown[unknown["cut"] == "whole"]
    floor = MARKS["unknown flagged, whole sentences, all scripts together, at least"]
    print(f"\nall unknown whole sentences flagged {rate(here['flag'])}")
    if 100 * here["flag"].mean() < floor:
        failures.append(f"all unknown: {rate(here['flag'])} against at least {floor}%")

    print("\nHeadline accuracy on the test split, a flagged answer counting as wrong")
    whole = valid[valid["cut"] == "whole"]
    right = whole["language"] == whole["truth"]
    both = right & ~whole["flag"]
    for name, series in (("rule off", right), ("rule on", both)):
        worst = series.groupby(whole["truth"]).mean()
        print(f"  {name:8} {rate(series)}  worst {worst.idxmin()} {100 * worst.min():.1f}%")
    lost = 100 * (right.mean() - both.mean())
    if lost > MARKS["accuracy lost on the test split, points, at most"]:
        failures.append(f"accuracy falls by {lost:.2f} points")

    print("\nPASS" if not failures else "\nFAIL\n  " + "\n  ".join(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("tune", "test"):
        sys.exit(__doc__)
    sys.exit({"tune": tune, "test": test}[sys.argv[1]](sys.argv[2]))
