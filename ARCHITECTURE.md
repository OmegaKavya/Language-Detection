# Architecture

## Shape of the system

```mermaid
graph TD
    R[Language Detection.csv<br/>10,337 rows, 17 languages] -->|data_cleaning.py| C[Language_Detection_Cleaned.csv<br/>10,263 rows, deduplicated]
    C -->|train_model.py| M[language_detection_model.pkl<br/>TF-IDF char 1-3 + MultinomialNB]
    M -->|scripts/export_browser_model.py| J[web/src/model.json<br/>20,000 terms, 2.2 MB]
    J --> B[web/src/detect.js<br/>runs in the visitor's browser]
    B --> U[React client on Firebase Hosting]
    M -.->|scripts/verify_browser_model.mjs| B
```

There is no server. The dashed edge is the check that makes that safe: the
JavaScript implementation is compared against scikit-learn on the full
held-out set, and must agree on every row.

## The pipeline

**Cleaning** (`data_cleaning.py`) lowercases, keeps letters and the combining
marks attached to them, drops digits, punctuation and symbols, and collapses
whitespace. It deduplicates exact raw texts, which would otherwise straddle the
train/test split and flatter both sides of it. 17 rows still repeat another once
cleaned, and 5 test rows have such a twin in training. Leaving those 5 out
changes neither the overall nor the worst-class figure.

The rule is `ch.isalpha() or unicodedata.category(ch).startswith("M")`. Both
halves matter. `isalpha` alone is what the fix originally shipped with, and it
removes about 40% of the letters and marks in the dataset's Tamil, Kannada,
Malayalam and Hindi rows (41 to 44% on the test sentences), because those
scripts write vowels and the virama as categories `Mn` and `Mc`. The
classifier still worked, which is precisely why the loss would not have been
noticed by looking at accuracy.

**Features** are character n-grams of length one to three, TF-IDF weighted
with sublinear term frequency, capped at 20,000 terms. Characters rather than
words because languages differ in their letter sequences long before they
differ in vocabulary, and a short input may contain no word the model has seen.

**Refusal.** `detect.js` returns no verdict when the only n-grams it recognises
are spaces, which is what text in an unseen script looks like to it.

**Classifier** is multinomial naive Bayes with `alpha=0.01` and
`fit_prior=False`.

## Decisions, and what each one rules out

**alpha=0.01.** Once cleaning stopped deleting non-Latin scripts the vocabulary
grew from ASCII to 44,157 n-grams on the training split (49,618 once combining
marks were kept too). At scikit-learn's defaults (`alpha=1.0`, fitted priors,
raw term frequency) Laplace smoothing spread enough mass across it that German
fell to 16%, with 80.6% of its test rows predicted English, the class with the
most training data. Uniform priors alone brought German only to 37%.
`alpha=0.01` brought it to 99%, with fitted priors or without.

**Uniform class priors.** With fitted priors the classifier inherits the corpus
imbalance, and a language detector has no business treating English as more
likely a priori. In the shipped pipeline they lift the worst class from 92.9%
to 96.5%.

**20,000 features.** Measured against the full 49,618: it scores slightly
higher overall and raises the worst class from 94.1% to 96.5%, because the
discarded tail is mostly n-grams seen a handful of times. It also makes the
model small enough to ship to a browser.

**Naive Bayes, not something larger.** Logistic regression and a linear SVM
were fitted on the same features and both scored below it, 98.5% and 98.8%
against 99.1%. The model family was never the limitation, so changing it would have disguised a
pipeline fix as a modelling result.

**No backend.** The model is a sparse dot product and an argmax. Keeping a
Python process alive to compute that would add a cold start, a hosting cost
and a failure mode, and would send every visitor's text to a server for no
benefit.

## The word view

`web/src/words/` is a second model beside the first, not a change to it.
`mixed.js`, lists of about 450 words, and `read.js`, which cuts text into words,
ship with the page and decide when to offer the view. `WordView.jsx`, `label.js`
and `words.json` are separate chunks fetched when it is opened, or when the
address ends in `#words`. If they do not arrive, `Contain.jsx` shows a message in
their place and the rest of the page stays.

**Both is an answer.** Hindi and Punjabi share many words, and picking one would
be a guess shown as a fact. A spelling counts as shared when native-script pages
use the same word at like rates in both languages.

**Neighbours, not words alone.** A word list alone missed seven of its pass marks
and adding letter patterns still missed six. A forward and a backward pass with a small
chance of switching met them all, for no extra download.

**Not sure is allowed.** An answer under 50% is shown as not sure, and one under
90% carries its figure.

`scripts/words/` builds the list and scores it, and its README has the results.

## Evaluation

Per language, never on the aggregate alone. The original model reported 91%
while scoring exactly zero on seven of seventeen languages; an aggregate
assertion would have passed. `tests/test_model.py` asserts a floor on the
worst class, not on the mean.

Held-out set is a stratified 20% split of the cleaned dataset at
`random_state=42`, 2,053 rows, so a small class like Hindi cannot land mostly
on one side. `train_model.py`, the tests and the browser check all use it.

The before and after comparison in the README and on the page uses a
different split, because the original model has to be given raw text: a
stratified 20% of the deduplicated raw dataset, before any cleaning, 2,054
rows. Neither model was trained on that split, so it overlaps both training
sets, 1,225 rows for the original model and 365 for the new one.

**Confidence** is the classifier's own probability, unscaled.
`scripts/check_calibration.py` compares it with accuracy on the held-out set,
whole and cut short; the calibration error is at most 4.3 percentage points at
every length tried, and at most 6.1 for the Latin-script languages alone, so no
rescaling step was added. It also writes `web/src/reliability.json`, the figures
the page quotes under 12 characters, separately for Latin and other scripts. The table is in the README. It covers only text in the seventeen
languages: the model has no way to say that a text is in none of them.

## Tests

24 Python tests, run with `pytest`, and 21 JavaScript tests, run with `npm test`
in `web/`.

The Python tests cover the cleaner, the dataset and the model:

- Every script survives cleaning as a non-empty string, and keeps more than
  80% of its characters. This is the regression test for the original bug and
  for the combining-mark bug that the fix introduced.
- The committed cleaned dataset has no blank rows and no missing language.
- No language scores below 90% on held-out text; overall stays above 97%.
- The classifier's priors are uniform.
- A raw German sentence is recognised once it has been through the cleaner.

The JavaScript tests cover the text highlighting, the cut that keeps a long
quote short, the reproduction of the
original cleaning rule, the browser's whitespace handling and the refusal to
answer for a script the model never saw. For the word view they cover shared
words, one spelling read two ways, links, hyphens and punctuation between words,
contractions, names, text with no words in it, where switches are counted, and
that the view is offered for mixed text but not for the seventeen samples, short
text in other languages, or plain English with Indian names.

`scripts/verify_browser_model.mjs` is the other half, and is not a unit test:
it requires the JavaScript to reproduce scikit-learn's prediction on all 2,053
held-out rows, with probabilities within 1e-4, and to clean all 10,337 raw rows
exactly as `data_cleaning.py` does. It currently agrees on every row,
with probabilities within 1.9e-7. It gets scikit-learn's answers by running
`scripts/holdout_predictions.py`, so it needs the Python requirements as well
as Node; set `PYTHON` to use an interpreter other than `python3`.

GitHub Actions runs all three, and the build, on every push to `main` and on
every pull request (`.github/workflows/test.yml`).

## Deployment

The client builds with Vite and deploys to Firebase Hosting as a static site.
`model.json` is a separate chunk, so the page paints before the model, about
310 kB gzipped, arrives and becomes interactive once it has.

Files under `/assets` carry a hash in their name and are cached for a year. Every
other address is checked for a new version each time, so an old page does not go
on asking for files a deploy has replaced.

Every response also tells the browser not to guess file types, not to show the
site inside another page, to send other sites only its address and not the full
path, and to refuse camera, microphone and location, none of which it uses.

Nothing a visitor types is transmitted anywhere.
