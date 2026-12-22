"""Print the Python side of the browser check, as JSON on stdout.

That is scikit-learn's answer for every row of train_model.py's test split, and
what preprocess_text makes of every raw row. verify_browser_model.mjs runs this
and compares the browser implementation against both.
"""
import json
import os
import pickle
import sys

import pandas as pd
from sklearn.model_selection import train_test_split

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from data_cleaning import preprocess_text  # noqa: E402


def main():
    with open(os.path.join(ROOT, "language_detection_model.pkl"), "rb") as handle:
        pipeline = pickle.load(handle)

    data = pd.read_csv(os.path.join(ROOT, "Language_Detection_Cleaned.csv"))
    data = data.dropna(subset=["Text", "Language"])
    _, test = train_test_split(
        data, test_size=0.2, random_state=42, stratify=data["Language"]
    )

    texts = test["Text"].astype(str).tolist()
    probabilities = pipeline.predict_proba(texts)
    raw = pd.read_csv(os.path.join(ROOT, "Language Detection.csv"))
    raw = raw["Text"].dropna().astype(str).tolist()

    json.dump(
        {
            "raw": raw,
            "cleaned": [preprocess_text(text) for text in raw],
            "texts": texts,
            "pred": pipeline.classes_[probabilities.argmax(axis=1)].tolist(),
            "top": probabilities.max(axis=1).tolist(),
        },
        sys.stdout,
    )


if __name__ == "__main__":
    main()
