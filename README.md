# Which Language Is This

**[Live](https://whichlanguage.web.app)** · seventeen languages, identified from
character patterns, with the model running entirely in the browser. A second
model reads Hinglish, and Punjabi mixed in with it, word by word.

A character n-gram TF-IDF vectoriser feeding multinomial naive Bayes. The
interesting part of this repository is not the model, it is what was wrong
with the pipeline around it.

## The headline number was hiding a total failure

The project reported 91% accuracy, measured on a test split from which the
cleaning step had already removed most of seven languages. Measured per
language on 2,054 rows taken before any cleaning (a stratified 20% of the
deduplicated raw dataset, `random_state=42`), each given to the model exactly
as the app received it, the deployed model scored 65.8% overall and
**exactly 0.0%** on seven of its seventeen languages, all 612 rows written in
them. Never once correct, not merely poor. All of the 65.8% came from the ten
Latin-script languages.

The cause was the cleaning step:

```python
text = re.sub(r'[^a-z\s]', '', text)   # keeps lowercase ASCII, deletes the rest
```

On a corpus of seventeen languages that is not a cleaning step, it is a
filter. It left 0.2% of the characters in the Tamil rows and blanked 98.1% of
them outright. Across the corpus it destroyed **27.5% of the data**, and every
destroyed row but one (a Spanish row reading "(2008).") belonged to a
non-Latin script.

Characters surviving is the average over each language's rows.

| | rows blanked | characters surviving |
| --- | ---: | ---: |
| Tamil | 98.1% | 0.2% |
| Kannada | 96.2% | 0.2% |
| Malayalam | 95.6% | 0.6% |
| Arabic | 92.7% | 0.6% |
| Greek | 89.0% | 0.8% |
| Russian | 85.4% | 1.9% |
| Hindi | 79.4% | 0.3% |
| every Latin-script language | 0.0% | ~92% |

## Three bugs, each found by fixing the one before it

1. **The cleaner deleted the evidence.** Cleaning is Unicode aware now, and
   keeps combining marks as well as letters: Indic scripts write vowels and
   the virama as Unicode categories `Mn` and `Mc`, for which `str.isalpha` is
   False, and dropping them removes about 40% of the letters and marks in the
   dataset's Tamil, Kannada, Malayalam and Hindi rows (41 to 44% on the test
   sentences). That second bug was caught by a test, not by reading.
2. **Training and serving disagreed.** The app passed raw text to a model
   fitted on cleaned text. The browser now applies the training rule before the
   model sees anything. It is a second implementation, in JavaScript, so
   `scripts/verify_browser_model.mjs` compares its output with Python's on all
   10,337 raw rows.
3. **Fixing those collapsed the small classes.** Letting the scripts through
   grew the vocabulary from ASCII to 44,157 character n-grams on the training
   split (49,618 once combining marks were kept too). With the vectoriser and
   classifier still on scikit-learn's defaults, Laplace smoothing spread so much
   mass across it that German fell to 16%, 80.6% of its test rows predicted
   English, the largest class. Lowering the smoothing to `alpha=0.01` fixed
   that. Uniform class priors alone only brought German to 37%, but in the
   shipped pipeline they lift the worst language from 92.9% to 96.5%, and a
   language detector has no business assuming English is more likely than
   Kannada anyway.

## Results

Measured end to end on those same 2,054 raw rows, each model given exactly
what its own version of the app handed it. Neither model was trained on this
split, so the rows are not fully held out from either: 1,225 of them were in
the original model's training data, which flatters the before column, and 365
in the new one's. On the 2,053 rows of `train_model.py`'s own test split,
which the new model never trained on, it scores 99.1% overall and 96.5% on its
worst language. Five of those rows match a training row once cleaned; leaving
them out changes neither figure.

| | before | after |
| --- | ---: | ---: |
| Tamil, Kannada, Malayalam, Arabic, Greek, Hindi | 0.0% | 100.0% |
| Russian | 0.0% | 98.6% |
| Danish | 72.9% | 96.5% |
| German | 84.9% | 98.9% |
| **Worst language** | **0.0%** | **96.5%** |
| **Overall** | **65.8%** | **99.1%** |

Overall accuracy is the least interesting number here. The original 91% was
not a model that needed improving, it was a pipeline reporting an average over
data it had deleted.

Logistic regression and a linear SVM were fitted on the same features to check
that naive Bayes was not the limitation. Both scored below it, 98.5% and 98.8%
against 99.1%, so the model family was never the problem.

## Is the confidence honest?

Naive Bayes is usually overconfident, so it was measured: the same 2,053 test
rows, whole and cut to their first few words or characters (only rows at least
that long are used). Characters are counted after cleaning, spaces included.
Nothing was fitted on them.

| input | rows | right | mean stated | calibration error | stated 99% or more, and wrong |
| --- | ---: | ---: | ---: | ---: | ---: |
| whole row | 2,053 | 99.1% | 98.5% | 0.8 | 0 of 1,904 |
| 1 word | 2,053 | 69.9% | 67.5% | 4.3 | 1 of 749 |
| 2 words | 2,022 | 87.9% | 85.8% | 2.6 | 1 of 1,010 |
| 3 words | 1,904 | 95.1% | 91.9% | 3.2 | 0 of 1,137 |
| 6 words | 1,632 | 99.0% | 97.9% | 1.1 | 1 of 1,354 |
| 1 character | 2,053 | 37.8% | 40.7% | 4.0 | 0 of 421 |
| 2 characters | 2,053 | 50.9% | 50.0% | 3.1 | 0 of 617 |
| 3 characters | 2,052 | 62.3% | 62.7% | 2.7 | 0 of 672 |
| 4 characters | 2,052 | 69.6% | 69.7% | 2.9 | 0 of 714 |
| 5 characters | 2,052 | 73.7% | 73.1% | 1.8 | 1 of 750 |
| 10 characters | 2,006 | 86.7% | 85.0% | 2.9 | 0 of 960 |
| 20 characters | 1,838 | 96.8% | 94.0% | 2.8 | 0 of 1,219 |

Those averages hide two different cases. Each non-Latin script here belongs to
one language, so a character or two settles it; the ten Latin-script languages
share their letters.

| input | Latin: right | calibration error | 99% or more, and wrong | other scripts: right |
| --- | ---: | ---: | ---: | ---: |
| whole row | 98.8% | 1.2 | 0 of 1,293 | 100.0% |
| 1 word | 57.6% | 6.1 | 1 of 149 | 99.2% |
| 2 words | 82.9% | 3.8 | 1 of 413 | 99.7% |
| 3 words | 93.2% | 4.6 | 0 of 593 | 99.8% |
| 6 words | 98.6% | 1.5 | 1 of 930 | 100.0% |
| 1 character | 11.9% | 5.3 | 0 of 1 | 99.2% |
| 2 characters | 30.4% | 4.4 | 0 of 21 | 99.2% |
| 3 characters | 46.7% | 3.9 | 0 of 66 | 99.2% |
| 4 characters | 57.1% | 3.9 | 0 of 108 | 99.2% |
| 5 characters | 62.8% | 2.6 | 1 of 144 | 99.3% |
| 10 characters | 81.3% | 4.2 | 0 of 367 | 99.5% |
| 20 characters | 95.6% | 4.0 | 0 of 688 | 99.8% |

The page quotes these for the length typed, up to 11 characters, from
`web/src/reliability.json`, which the script writes.

Calibration error is the expected calibration error over 15 equal width bins, in
percentage points. The stated figure tracks how often the answer is right, and
where it misses it is mostly on the cautious side, so it is shown as the model
gives it, with no rescaling. `python scripts/check_calibration.py` prints this
and the breakdown by stated confidence.

This holds for text in the seventeen languages, from the same source as the
training data. The model cannot answer "none of these": Finnish or Polish gets
one of the seventeen, sometimes with high confidence.

A rule for saying "probably none of the seventeen" was tried and **is not on the
page**, because it missed one of the pass marks committed before its test. It
flagged 71.2% of whole sentences in 18 other languages (12,966 of 18,216) and
cost 0.1 points of accuracy on the test split (99.0% against 99.1%), but it also
flagged 6.7% of Arabic sentences from a second source (68 of 1,012), where the
mark was at most 2%. It does not attempt Devanagari, and caught few Norwegian
(4.0%) or Afrikaans (1.5%) sentences. `scripts/check_rejection.py` holds the
design, the marks and the source of the sentences.

## Hindi, Punjabi and English, word by word

The seventeen language model knows Hindi only in its own script. Typed in
English letters, "kya kar raha hai bhai" comes back Turkish. The page usually
notices text like that and offers a second view, which gives every word its own
language, marks words Hindi and Punjabi share as both, and shows where the
sentence switches.

It is a separate, smaller model: a list of 60,000 spellings, letter patterns for
the rest, and a pass over the sentence so neighbours settle spellings like "to",
which Hindi and English both have. Its pass marks were set before it was built,
and it met all of them.

| words answered correctly | right | pass mark |
| --- | ---: | ---: |
| Hindi words in 208 real tweets | 95.2% | 88% |
| English words in the same tweets | 86.8% | 85% |
| Punjabi words in written sentences | 90.2% | 75% |
| Hindi words in written sentences | 92.8% | 75% |
| shared words marked as both, in Punjabi and in Hindi sentences | 82.6%, 86.5% | 65% |

People labelled the tweets; the written sentences were checked by a rule. Real
chat that mixes all three languages has not been measured. It misses many names,
counts Urdu words as Hindi, and can put a short word like "do" on the wrong
side. [scripts/words](scripts/words/README.md) has the design, every mark, the
limits and the sources.

The view and its list, 400 kB compressed, load only when someone opens it.

## No server

A TF-IDF character n-gram vectoriser followed by multinomial naive Bayes is a
sparse dot product and an argmax, so the trained pipeline is exported to
20,000 terms and reimplemented in JavaScript. It agrees with scikit-learn on
every one of the 2,053 rows in `train_model.py`'s test split, with
probabilities matching to 1.9e-7.

The page therefore has no backend: no cold start, no hosting cost, and nothing
typed into it leaves the browser.

Capping the vocabulary at 20,000 was measured rather than assumed. It scores
slightly higher than the full 49,618 features and lifts the worst class from
94.1% to 96.5%, because the discarded tail is mostly n-grams seen a handful of
times.

## Running it

The Python needs 3.10 to 3.13, and `requirements.txt` pins exact versions.
`language_detection_model.pkl` is a Python pickle, and loading a pickle can run
any code inside it. Load only one you trained yourself or got from this
repository.

```bash
pip install -r requirements.txt

python data_cleaning.py                  # rebuild the cleaned dataset
python train_model.py                    # train, report per language, save
python scripts/export_browser_model.py   # write web/src/model.json
pytest                                   # 24 tests

python scripts/check_calibration.py      # stated confidence against accuracy
node scripts/verify_browser_model.mjs    # JS against scikit-learn on the test split

cd web && npm install
npm test                                 # 21 JavaScript tests
npm run dev
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for the pipeline and the decisions
behind it.

## License

The code is [MIT](LICENSE). The sentences in the dataset files were written by others and stay under their own
terms. `web/src/words/words.json` holds word counts learned from FineWeb-2 (ODC-By
1.0), Tatoeba (CC BY 2.0 FR) and COMI-LINGUA (CC BY 4.0); keep those credits with
it.
