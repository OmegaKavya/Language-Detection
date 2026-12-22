"""Is the stated confidence as often right as it says?

Scores train_model.py's test split with the committed model, as it is and cut
to its first few words or characters. Nothing is fitted here. A cut takes the
start of each row, and only rows at least that long are used. Characters are
those of the cleaned text, spaces included, and a cut that ends on a space
drops it.

Languages written in the Latin alphabet are also reported apart from the rest:
a few characters of a script used by one language identify it, while a few
Latin letters are shared by ten. The page quotes these figures from
web/src/reliability.json, which this script writes.
"""
import json
import os
import pickle
import sys

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# The page warns about anything shorter than this many characters.
THIN = 12
CUTS = [("words", n) for n in (1, 2, 3, 6)] + \
    [("chars", n) for n in [*range(1, THIN), 20]]
LATIN = ["Danish", "Dutch", "English", "French", "German", "Italian",
         "Portugeese", "Spanish", "Sweedish", "Turkish"]
BINS = [0.0, 0.5, 0.7, 0.9, 0.99, 1.0]
ECE_BINS = 15


def cut(texts, unit, n):
    if unit == "words":
        return [" ".join(t.split()[:n]) for t in texts if len(t.split()) >= n], \
            np.array([len(t.split()) >= n for t in texts])
    return [t[:n].strip() for t in texts if len(t) >= n], \
        np.array([len(t) >= n for t in texts])


def ece(confidence, right):
    """Expected calibration error over equal width confidence bins."""
    which = np.minimum((confidence * ECE_BINS).astype(int), ECE_BINS - 1)
    return sum(
        abs(right[which == b].mean() - confidence[which == b].mean()) * (which == b).mean()
        for b in np.unique(which)
    )


def main():
    with open(os.path.join(ROOT, "language_detection_model.pkl"), "rb") as handle:
        model = pickle.load(handle)

    data = pd.read_csv(os.path.join(ROOT, "Language_Detection_Cleaned.csv"))
    data = data.dropna(subset=["Text", "Language"])
    _, test = train_test_split(
        data, test_size=0.2, random_state=42, stratify=data["Language"]
    )
    texts, labels = test["Text"].astype(str).tolist(), test["Language"].to_numpy()

    cases = [("whole row", texts, labels, None)]
    for unit, n in CUTS:
        shortened, kept = cut(texts, unit, n)
        cases.append((f"{n} {unit[:-1] if n == 1 else unit}", shortened, labels[kept],
                      n if unit == "chars" else None))

    summary, binned = [], []
    quoted = {"latin": [None] * (THIN - 1), "other": [None] * (THIN - 1)}
    for name, rows, truth, length in cases:
        probabilities = model.predict_proba(rows)
        confidence = probabilities.max(axis=1)
        right = model.classes_[probabilities.argmax(axis=1)] == truth
        latin = np.isin(truth, LATIN)
        for group, here in (("all", np.ones(len(rows), bool)), ("latin", latin),
                            ("other", ~latin)):
            sure = here & (confidence >= 0.99)
            summary.append((group, name, int(here.sum()), 100 * right[here].mean(),
                            100 * confidence[here].mean(),
                            100 * ece(confidence[here], right[here]), int(sure.sum()),
                            int((sure & ~right).sum())))
            if group in quoted and length and length < THIN:
                quoted[group][length - 1] = min(99, int(round(100 * right[here].mean())))
            for low, high in zip(BINS, BINS[1:]):
                band = here & (confidence >= low) & ((confidence < high) | (high == 1.0))
                if band.any():
                    binned.append((group, name, f"{100 * low:.0f} to {100 * high:.0f}",
                                   int(band.sum()), int(right[band].sum()),
                                   100 * right[band].mean(),
                                   100 * confidence[band].mean()))

    columns = ["languages", "input", "rows", "right %", "mean stated %", "ECE %",
               "stated 99%+", "of those wrong"]
    table = pd.DataFrame(summary, columns=columns)
    for group, part in table.groupby("languages", sort=False):
        print(part.to_string(index=False, float_format="%.1f"))
        print()
    columns = ["languages", "input", "stated %", "rows", "right", "right %", "mean stated %"]
    print(pd.DataFrame(binned, columns=columns).to_string(index=False, float_format="%.1f"))

    with open(os.path.join(ROOT, "web", "src", "reliability.json"), "w") as handle:
        json.dump(quoted, handle)
        handle.write("\n")


if __name__ == "__main__":
    sys.exit(main())
