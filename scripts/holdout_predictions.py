"""Print scikit-learn's answer for every row of train_model.py's test split.

verify_browser_model.mjs runs this and compares the browser implementation
against it. The output is JSON on stdout.
"""
import json
import os
import pickle
import sys

import pandas as pd
from sklearn.model_selection import train_test_split

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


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
    json.dump(
        {
            "texts": texts,
            "pred": pipeline.classes_[probabilities.argmax(axis=1)].tolist(),
            "top": probabilities.max(axis=1).tolist(),
        },
        sys.stdout,
    )


if __name__ == "__main__":
    main()
