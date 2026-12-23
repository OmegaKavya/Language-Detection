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
into `web/src/words/words.json`, 393 kB compressed.

A word's evidence is its counts plus what its letters suggest. A forward and a
backward pass over the sentence then let neighbours settle the rest.

## Result

Test parts were kept away from building and tuning. Every mark passes.

| what | pass mark | word list | with letters | with neighbours (used) |
| --- | ---: | ---: | ---: | ---: |
| A1 tweets: Hindi words answered Hindi or both | at least 88% | 87.6 | 89.7 | 95.2 |
| A2 tweets: English words answered English | at least 85% | 89.8 | 92.0 | 86.8 |
| A3 tweets: Hindi words answered Punjabi | at most 4% | 5.1 | 6.4 | 1.9 |
| A4 spellings Hindi and English share, Hindi uses | at least 80% | 76.5 | 76.5 | 87.8 |
| A5 the same spellings, English uses | at least 80% | 93.5 | 93.5 | 92.7 |
| B1 Punjabi's own words answered Punjabi | at least 75% | 69.8 | 78.9 | 90.2 |
| B2 and answered Hindi | at most 10% | 7.8 | 12.5 | 2.8 |
| B3 and answered both | at most 10% | 3.9 | 3.9 | 3.9 |
| C1 Hindi's own words answered Hindi | at least 75% | 75.6 | 85.7 | 92.8 |
| C2 and answered Punjabi | at most 10% | 3.2 | 5.6 | 0.9 |
| C3 and answered both | at most 10% | 3.2 | 3.1 | 3.1 |
| D1 shared words in Punjabi sentences answered both | at least 65% | 80.0 | 79.8 | 82.6 |
| D2 shared words in Hindi sentences answered both | at least 65% | 84.0 | 83.8 | 86.5 |
| E1 English sentences, words answered English | at least 95% | 88.8 | 94.3 | 97.0 |
| F1 joined Hindi and Punjabi, join found | at least 70% | 77.0 | 78.2 | 74.5 |
| F2 joined Hindi and English | at least 70% | 89.2 | 89.8 | 94.8 |
| F3 joined Punjabi and English | at least 70% | 82.2 | 77.8 | 88.8 |
| F4 false Hindi and Punjabi switches per 100 words, Punjabi text | at most 3 | 10.6 | 16.6 | 1.9 |
| F5 the same, Hindi text | at most 3 | 4.9 | 8.3 | 0.6 |
| G1 to G3 right when 90% sure: Hindi, English, Punjabi | at least 90% | 99, 98, 99 | 99, 98, 99 | 98, 99, 96 |
| N1 real words answered name, the worst group | at most 5% | 0.0 | 2.3 | 2.3 |

`results.json` has the same figures with the counts behind them. They are from
the fourth scoring. No setting or mark was changed for any of them, but each look
makes the test parts a little less unseen. The first was made before 48 crude
words were taken out of the list. The third and fourth followed fixes to bugs.
In the third, letters written with a dot below did not match across the two native
scripts, two words joined by punctuation were read as one, and I'm, I'll, I've
and I'd were listed as names. The first of these also moved some words between
"own", "shared" and "not scored", so B, C and D are not on quite the same words
as before. In the fourth, "good.come" was read as a link, names such as Manish
were barred from the list of names, and "x-ray" was cut in two. No mark moved by
more than 1.5 points between the third and the fourth.

A token such as "nahi,the" is cut in two and each part answered. It scores as
one, and as wrong if the parts disagree.

## What this does not show

- **Real chat in all three languages is not measured.** No licensed text found
  mixes the three with a label on each word.
- **The tweets are few and familiar.** COMI-LINGUA's test file repeats 593 of
  its 801 Latin-letter sentences from the train file, so only 208 were scored.
  Resampling them moves A2 between 84.4% and 89.2%, so that pass is thin.
  The list also learned from the same collection's train file.
  Two of its labellers agree on 91.5% of words.
- **B, C and D are labelled by rule.** The sentences come with the original in
  its own script. A word is "own" or "shared" by how often its native form is
  used in the other language. The text is formal.
- **F joins two sentences,** so its switches are more abrupt than real ones.

## When the page offers it

`markers.py` picks 400 words common in romanised Hindi or Punjabi, leaving out
English words, names, brands and the detector's training text. Two of them bring
up the offer. So does one beside two small words such as hai and ka, if the three
are a quarter of the text. In a text of up to four words one is enough, if it is
one of the 215 not found in FLORES development text in the 126 other languages
written in Latin letters. How often the offer appears, on the first words of a
text and on all of it:

| text | texts | 1 word | 2 words | 3 words | 4 words | all |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| held-out rows in the ten Latin-script languages | 1,982 | 0 | 0 | 0 | 0 | 0 |
| FLORES, the same ten | 10,120 | 0 | 0 | 0 | 0 | 0 |
| FLORES: Finnish, Polish, Indonesian, Vietnamese, Swahili | 5,060 | 0 | 0 | 1 | 1 | 4 |
| English sentences the list never read, most of them short | 873,392 | | | | | 0 |
| Hindi sentences | 3,355 | 5% | 9% | 13% | 17% | 72% |
| Punjabi sentences | 3,325 | 6% | 14% | 21% | 27% | 62% |
| tweets, from the first Hindi word | 208 | 15% | 23% | 29% | 39% | 82% |

So it seldom appears for the wrong language, and misses most very short Hindi
and Punjabi. A line under the box always leads to the same view.

## Sources

| used for | source | licence |
| --- | --- | --- |
| the word list | [FineWeb-2](https://huggingface.co/datasets/HuggingFaceFW/fineweb-2), `pan_Latn` and `hin_Latn` train, `pan_Guru` and `hin_Deva` test | ODC-By 1.0, and Common Crawl's terms of use |
| the word list | [Tatoeba](https://tatoeba.org/en/downloads) English sentences | CC BY 2.0 FR |
| the word list | [COMI-LINGUA](https://huggingface.co/datasets/LingoIITGN/COMI-LINGUA) language labels, train | CC BY 4.0 |
| testing only | [Dakshina](https://github.com/google-research-datasets/dakshina), through [Bhasha-Abhijnaanam](https://huggingface.co/datasets/ai4bharat/Bhasha-Abhijnaanam) | CC BY-SA 4.0 |
| testing, and choosing the words that bring up the offer | [FLORES-200](https://github.com/facebookresearch/flores) | CC BY-SA 4.0 |
| testing only | [Aksharantar](https://huggingface.co/datasets/ai4bharat/Aksharantar) word lists | CC BY and CC0 |

No sentence from any of them is in this repository. The counts in `words.json`
need the three credits shown under the word view.

## Running it

`DATA` holds one folder per source: `fw2_pan_latn`, `fw2_hin_latn`,
`fw2_pan_guru` and `fw2_hin_deva` with `train.parquet` or `test.parquet`,
`tatoeba_eng/eng.tsv.bz2`, `comi/LID_train.csv` and `LID_test.csv`,
`bhasha/b.zip`, `aksharantar/hin.zip` and `pan.zip`, and `flores/f.tgz`. It needs
`pyarrow` and `scipy` beside the main requirements. The list here was built with
scikit-learn 1.10.0. The scripts also run on older versions, where the fit stops
at a slightly different point: with 1.8.0, 99.9% of the answers on the
development parts are the same.

```bash
python scripts/words/extract.py DATA WORK
python scripts/words/native.py DATA WORK
python scripts/words/learn.py WORK
python scripts/words/build_model.py WORK web/src/words/words.json
python scripts/words/final.py DATA WORK web/src/words/words.json RESULTS
node scripts/words/check_browser.mjs web/src/words/words.json WORK/answers_test.json
python scripts/words/markers.py DATA WORK . web/src/words/words.json web/src/words/mixed.js
```

`check_browser.mjs` compares the page's JavaScript with the Python on all 157,830
test tokens. They give the same answer on every one. The crude words left out are
kept in a local file, so a rebuild without it gives a slightly different list.
