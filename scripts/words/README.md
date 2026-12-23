# The word view: how it was built and measured

It labels every word of a sentence typed in English letters as Hindi, Punjabi,
both, English, a name or number, or not sure. The labels, the test sets and the
pass marks were written down before the model was built.

## Labels

- **Hindi, Punjabi:** a word you would say in one and not the other.
- **Both:** the same word with the same meaning in either (hai, nahi, kal),
  whatever the sentence around it.
- **English:** an English word, wherever it turns up.
- **Same spelling, different word:** go by the sentence. "to" is English in "go
  to sleep" and Hindi in "to kya hua".
- **A switch** lies between two words with different definite answers. Shared
  words, names and unsure words are skipped when looking for one.

Urdu is not a separate answer. Its words count as Hindi, or as both.

## Method

Web pages say only which language they were filed under, so `learn.py`
estimates the language of each word with a hidden Markov model over the three
languages, refitted six times. English sentences and labelled tweets keep their
labels. `native.py` counts words in native-script pages and spells them in
Latin letters, which shows the words both languages use at like rates and adds
formal words. `build_model.py` packs 60,000 spellings and 16,000 letter patterns
into `web/src/words/words.json`, 388 kB compressed.

A word's evidence is its counts plus what its letters suggest. A forward and a
backward pass over the sentence then let neighbours settle the rest.

## Result

Test parts were kept away from building and tuning. Every mark passes.

| what | pass mark | word list | with letters | with neighbours (used) |
| --- | ---: | ---: | ---: | ---: |
| A1 tweets: Hindi words answered Hindi or both | at least 88% | 87.5 | 89.6 | 95.3 |
| A2 tweets: English words answered English | at least 85% | 89.7 | 91.9 | 86.3 |
| A3 tweets: Hindi words answered Punjabi | at most 4% | 5.2 | 6.5 | 2.0 |
| A4 spellings Hindi and English share, Hindi uses | at least 80% | 76.5 | 76.5 | 87.8 |
| A5 the same spellings, English uses | at least 80% | 93.5 | 93.5 | 92.7 |
| B1 Punjabi's own words answered Punjabi | at least 75% | 67.6 | 77.3 | 89.5 |
| B2 and answered Hindi | at most 10% | 8.7 | 14.7 | 3.9 |
| B3 and answered both | at most 10% | 3.6 | 3.6 | 3.6 |
| C1 Hindi's own words answered Hindi | at least 75% | 74.9 | 85.5 | 93.0 |
| C2 and answered Punjabi | at most 10% | 3.4 | 6.2 | 0.9 |
| C3 and answered both | at most 10% | 3.0 | 2.9 | 2.9 |
| D1 shared words in Punjabi sentences answered both | at least 65% | 80.9 | 80.7 | 83.6 |
| D2 shared words in Hindi sentences answered both | at least 65% | 84.7 | 84.5 | 87.3 |
| E1 English sentences, words answered English | at least 95% | 88.3 | 94.1 | 96.9 |
| F1 joined Hindi and Punjabi, join found | at least 70% | 77.3 | 77.7 | 72.0 |
| F2 joined Hindi and English | at least 70% | 89.0 | 89.3 | 94.3 |
| F3 joined Punjabi and English | at least 70% | 81.8 | 76.3 | 88.3 |
| F4 false Hindi and Punjabi switches per 100 words, Punjabi text | at most 3 | 11.5 | 18.8 | 2.6 |
| F5 the same, Hindi text | at most 3 | 5.3 | 8.9 | 0.7 |
| G1 to G3 right when 90% sure: Hindi, English, Punjabi | at least 90% | 99, 98, 99 | 99, 98, 99 | 98, 99, 96 |
| N1 real words answered name, the worst group | at most 5% | 0.0 | 2.7 | 2.7 |

`results.json` has the same figures with the counts behind them. They are from
the second scoring. The first was made before 48 crude words were taken out of
the list, with no other change; the largest difference is F1, 73.3 before.

## What this does not show

- **Real chat in all three languages is not measured.** No licensed text found
  mixes the three with a label on each word.
- **The tweets are few and familiar.** COMI-LINGUA's test file repeats 593 of
  its 801 Latin-letter sentences from the train file, so only 208 were scored.
  Resampling them moved A2 between 83.8% and 88.7% in the first scoring, so that
  pass is thin. The list also learned from the same collection's train file.
  Two of its labellers agree on 91.5% of words.
- **B, C and D are labelled by rule.** The sentences come with the original in
  its own script. A word is "own" or "shared" by how often its native form is
  used in the other language. The text is formal.
- **F joins two sentences,** so its switches are more abrupt than real ones.

## When the page offers it

`markers.py` picks 400 words common in romanised Hindi or Punjabi and absent
from the detector's training text. Two of them, or one in a text of up to four
words, bring up the offer. It appeared for 0 of 2,162 held-out rows in the ten
Latin-script languages, for 1 of 10,120 FLORES sentences in those languages, for
68% of Punjabi and 73% of Hindi sentences, and for 85% of tweets with two or
more Hindi words.

## Sources

| used for | source | licence |
| --- | --- | --- |
| the word list | [FineWeb-2](https://huggingface.co/datasets/HuggingFaceFW/fineweb-2), `pan_Latn` and `hin_Latn` train, `pan_Guru` and `hin_Deva` test | ODC-By 1.0, and Common Crawl's terms of use |
| the word list | [Tatoeba](https://tatoeba.org/en/downloads) English sentences | CC BY 2.0 FR |
| the word list | [COMI-LINGUA](https://huggingface.co/datasets/LingoIITGN/COMI-LINGUA) language labels, train | CC BY 4.0 |
| testing only | [Dakshina](https://github.com/google-research-datasets/dakshina), through [Bhasha-Abhijnaanam](https://huggingface.co/datasets/ai4bharat/Bhasha-Abhijnaanam) | CC BY-SA 4.0 |
| testing only | [FLORES-200](https://github.com/facebookresearch/flores) English | CC BY-SA 4.0 |
| testing only | [Aksharantar](https://huggingface.co/datasets/ai4bharat/Aksharantar) word lists | CC BY and CC0 |

No sentence from any of them is in this repository. The counts in `words.json`
need the three credits shown under the word view.

## Running it

`DATA` holds one folder per source: `fw2_pan_latn`, `fw2_hin_latn`,
`fw2_pan_guru` and `fw2_hin_deva` with `train.parquet` or `test.parquet`,
`tatoeba_eng/eng.tsv.bz2`, `comi/LID_train.csv` and `LID_test.csv`,
`bhasha/b.zip`, `aksharantar/hin.zip` and `pan.zip`, and `flores/f.tgz`. It needs
`pyarrow`, `scipy` and `pandas` beside the main requirements.

```bash
python scripts/words/extract.py DATA WORK
python scripts/words/native.py DATA WORK
python scripts/words/learn.py WORK
python scripts/words/build_model.py WORK web/src/words/words.json
python scripts/words/final.py DATA WORK web/src/words/words.json RESULTS
node scripts/words/check_browser.mjs web/src/words/words.json WORK/answers_test.json
```

The last step compares the page's JavaScript with the Python on all 156,484 test
tokens. They give the same answer on every one. The crude words left out are
kept in a local file, so a rebuild without it gives a slightly different list.
