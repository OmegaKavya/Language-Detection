"""Pack the learned counts into the one file the page loads.

    python -I scripts/words/build_model.py WORK OUT.json
"""
import base64
import gzip
import json
import os
import pickle
import sys
from inspect import signature

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import crude  # noqa: E402
from settings import SETTINGS  # noqa: E402

WORK, OUT = (sys.argv + ["", ""])[1:3]
# Always capitalised in English, but ordinary words.
NOT_NAMES = set("""monday tuesday wednesday thursday friday saturday sunday january february april june july august
september october november december african albanian algerian american arab arabian arabic armenian
asian australian austrian azerbaijani bangladeshi basque belarusian belgian bengali berber bosnian
brazilian british bulgarian burmese cambodian canadian cantonese caribbean catalan caucasian chilean
chinese colombian croatian cuban czech danish dutch egyptian english estonian ethiopian european
filipino finnish flemish french galician georgian german greek gujarati hawaiian hebrew hindi
hungarian icelandic indian indonesian iranian iraqi irish israeli italian jamaican japanese jewish
kannada kashmiri kenyan korean kurdish kuwaiti latin latvian lebanese libyan lithuanian macedonian
malayalam malaysian maltese marathi mediterranean mexican mongolian moroccan nepalese nepali nigerian
norwegian pakistani palestinian persian peruvian polish portuguese prussian punjabi romanian russian
sanskrit saudi scandinavian scottish serbian siberian sicilian sinhalese slovak slovenian somali
spanish sudanese swedish swiss syrian taiwanese tamil telugu thai tibetan tunisian turkish ukrainian
urdu venezuelan victorian vietnamese welsh yiddish anglican christian christianity christians
christmas democrat hindu hindus islam islamic jews muslim muslims republican sikh sikhs god internet
united dr mr mrs ms tv ok okay""".split())
# scikit-learn 1.10 renamed the penalty: alpha is 1 / C.
STRENGTH = "alpha" if "alpha" in signature(LogisticRegression).parameters else "C"
VOCABULARY, GRAMS = SETTINGS["vocabulary"], SETTINGS["grams"]


def b64(a):
    return base64.b64encode(a.tobytes()).decode()


def grams(word):
    w = f"^{word}$"
    return {w[i:i + n] for n in range(1, 6) for i in range(len(w) - n + 1) if w[i:i + n] not in "^$"}


def add_native(words, counts, spelled):
    """Give formal words from native-script pages some weight in both lists."""
    counts = counts.copy()
    for s, code in ((0, "hin"), (1, "pan")):
        table = spelled[code]
        for i, w in enumerate(words):
            if w in table:
                counts[i, s] += SETTINGS["native_share"] * sum(table[w].values())
    return counts


def shared_words(words, counts, native):
    """Spellings that stand for one word used at like rates in both languages.

    Judged on the native pages when they know the spelling, and otherwise on
    how alike its rates are in the romanised pages."""
    rate, spelled = native["rate"], native["spelled"]
    near = SETTINGS["both_ratio"]
    out = set()
    for i, w in enumerate(words):
        sides = []
        for code, other in (("hin", "pan"), ("pan", "hin")):
            uses = spelled[code].get(w, {})
            total = sum(uses.values())
            same = sum(v for s, v in uses.items() if 1 / near <= rate[code][s] / rate[other].get(s, 0.5) <= near)
            sides.append((total, same / total if total else 0))
        if sides[0][0] >= 2 and sides[1][0] >= 2:
            if min(sides[0][1], sides[1][1]) >= 0.5:
                out.add(w)
        elif sides[0][0] < 2 and sides[1][0] < 2:
            h, p, e = counts[i]
            if min(h, p) >= SETTINGS["both_count"] and max(h, p) / min(h, p) <= SETTINGS["both_loose"] and e < 0.1 * (h + p):
                out.add(w)
    return out


def main():
    d = pickle.load(open(f"{WORK}/counts.pkl", "rb"))
    words, counts = d["words"], d["counts"]
    # The same amount of text for every language, so that counts compare.
    counts = counts * (5e6 / counts.sum(0))
    native = pickle.load(open(f"{WORK}/native.pkl", "rb"))
    # Likely spellings of native words that no romanised page happened to hold.
    known_words = set(words)
    extra = sorted({w for table in native["spelled"].values() for w, uses in table.items()
                    if w not in known_words and max(uses.values()) >= SETTINGS["native_least"]})
    words = words + extra
    counts = np.vstack([counts, np.zeros((len(extra), 3))])
    counts = add_native(words, counts, native["spelled"])
    shared = shared_words(words, counts, native)
    total = counts.sum(1)
    clean = np.array([not crude(w) and 1 <= len(w) <= 18 and w[0] != "<" for w in words])

    # Letters: which language a spelling looks like, learned from word types.
    known = np.where(clean & (total >= 4) & (np.array([len(w) for w in words]) >= 2))[0]
    lists = [sorted(grams(words[i])) for i in known]
    df = {}
    for l in lists:
        for g in l:
            df[g] = df.get(g, 0) + 1
    index = {g: j for j, g in enumerate(sorted(g for g, n in df.items() if n >= 8))}
    rows, cols, ys, ws = [], [], [], []
    for r, (i, l) in enumerate(zip(known, lists)):
        share = counts[i] / total[i]
        weight = np.log1p(total[i])
        for s in range(3):
            if share[s] > 0.02:
                k = len(ys)
                ys.append(s)
                ws.append(share[s] * weight)
                for g in l:
                    if g in index:
                        rows.append(k)
                        cols.append(index[g])
    x = csr_matrix((np.ones(len(rows), np.float32), (rows, cols)), (len(ys), len(index)))
    ys, ws = np.array(ys), np.array(ws)
    for s in range(3):
        ws[ys == s] /= ws[ys == s].sum() / len(ys) * 3
    fit = LogisticRegression(**{STRENGTH: 3.0 if STRENGTH == "alpha" else 1 / 3.0}, max_iter=200, tol=1e-3).fit(x, ys, ws)
    weight = fit.coef_.T
    names = np.array(list(index))
    best = np.argsort(-np.abs(weight).max(1) * np.sqrt(np.asarray(x.sum(0)).ravel()))[:GRAMS]
    best = best[np.argsort(names[best])]
    step = np.abs(weight[best]).max() / 127

    # Names: capitalised inside otherwise lowercase lines, nearly every time.
    caps = pickle.load(open(f"{WORK}/corpus.pkl", "rb"))["caps"]
    # Those capitalised less often count only when typed with a capital.
    def capital(least):
        return {w for (w, up), n in caps.items() if up and n >= 5 and len(w) >= 3
                and n / (n + caps[(w, False)]) >= least and w not in NOT_NAMES and not w.startswith("i'")}
    is_name = capital(SETTINGS["name_share"])
    may_be = capital(SETTINGS["capital_share"]) - is_name

    top = np.where(clean)[0]
    top = top[np.argsort(-total[top], kind="stable")][:VOCABULARY]
    order = sorted(top, key=lambda i: words[i])
    # Rates are kept as logs in 255 steps.
    q = np.clip(np.round((np.log(counts[order] + 0.01) + 5) * 11), 0, 255).astype(np.uint8)
    model = {
        "settings": SETTINGS,
        "words": " ".join(words[i] for i in order),
        "names": " ".join(str(k) for k, i in enumerate(order) if words[i] in is_name),
        "capital": " ".join(str(k) for k, i in enumerate(order) if words[i] in may_be),
        "shared": " ".join(str(k) for k, i in enumerate(order) if words[i] in shared),
        "counts": b64(q),
        "grams": " ".join(names[best]),
        "weights": b64(np.round(weight[best] / step).astype(np.int8)),
        "step": float(step),
        "bias": [float(v) for v in fit.intercept_],
    }
    text = json.dumps(model, separators=(",", ":"))
    open(OUT, "w").write(text)
    print("words", len(order), "names", len(model["names"].split()), "shared", len(model["shared"].split()), "grams", len(best),
          "bytes", len(text), "gzip", len(gzip.compress(text.encode(), 9)))


if __name__ == "__main__":
    main()
