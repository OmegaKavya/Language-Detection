"""Settings chosen on the development sets."""
SETTINGS = {
    "alpha": 2.0,        # how many sightings the letters are worth
    "to_english": 0.13,  # chance of moving from Hindi or Punjabi to English
    "sideways": 0.05,    # chance of moving between Hindi and Punjabi
    "from_english": 0.11,  # chance of moving from English to each of the others
    "native_share": 0.4,  # weight of native-script pages beside romanised ones
    "native_least": 2.0,   # least use of a native word's spelling to list it
    "vocabulary": 60000,
    "grams": 16000,
    "both_ratio": 8.0,   # native rates within this factor count as shared
    "both_loose": 4.0,   # the same, for spellings the native pages do not know
    "both_count": 40.0,  # least sightings per 5 million words for those
    "unsure": 0.5,      # least probability for an answer
    "heat": 1.0,         # divides the log evidence of each word
    "name_share": 0.85,  # share of capitals that makes a name however it is typed
    "capital_share": 0.4,  # share that makes one when typed with a capital
}
