"""Is the stated confidence as often right as it says?

Scores train_model.py's test split with the committed model, as it is and cut
to its first few words or characters. Nothing is fitted here. A cut takes the
start of each row, and only rows at least that long are used.
"""
import os
import pickle
import sys

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CUTS = [("words", n) for n in (1, 2, 3, 6)] + [("chars", n) for n in (5, 10, 20)]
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

    cases = [("whole row", texts, labels)]
    for unit, n in CUTS:
        shortened, kept = cut(texts, unit, n)
        cases.append((f"{n} {unit[:-1] if n == 1 else unit}", shortened, labels[kept]))

    summary, binned = [], []
    for name, rows, truth in cases:
        probabilities = model.predict_proba(rows)
        confidence = probabilities.max(axis=1)
        right = model.classes_[probabilities.argmax(axis=1)] == truth
        sure = confidence >= 0.99
        summary.append((name, len(rows), 100 * right.mean(), 100 * confidence.mean(),
                        100 * ece(confidence, right), int(sure.sum()),
                        int((sure & ~right).sum())))
        for low, high in zip(BINS, BINS[1:]):
            here = (confidence >= low) & ((confidence < high) | (high == 1.0))
            if here.any():
                binned.append((name, f"{100 * low:.0f} to {100 * high:.0f}", int(here.sum()),
                               int(right[here].sum()), 100 * right[here].mean(),
                               100 * confidence[here].mean()))

    columns = ["input", "rows", "right %", "mean stated %", "ECE %", "stated 99%+", "of those wrong"]
    print(pd.DataFrame(summary, columns=columns).to_string(index=False, float_format="%.1f"))
    print()
    columns = ["input", "stated %", "rows", "right", "right %", "mean stated %"]
    print(pd.DataFrame(binned, columns=columns).to_string(index=False, float_format="%.1f"))


if __name__ == "__main__":
    sys.exit(main())
