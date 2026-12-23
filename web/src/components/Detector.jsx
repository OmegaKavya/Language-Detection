import React, { useEffect, useMemo, useRef, useState } from "react";
import Panel from "./Panel.jsx";
import { SAMPLES } from "../samples";
import { label } from "../labels";
import { excerpt, highlightRuns, isCloseCall, legacyClean, legacyKept } from "../explain";
// Times in 100 the model was right on held-out text cut to 1, 2, 3 ...
// characters. Written by scripts/check_calibration.py.
import RELIABILITY from "../reliability.json";
import { looksMixed } from "../words/mixed.js";
import "./Detector.css";

// The most characters quoted back under the verdict. The verdict still reads
// everything; quoting a long paste would bury the rest of the page.
const SHOWN = 600;

const pct = (v) => `${(100 * v).toFixed(1)}%`;

const LATIN = new Set(["Danish", "Dutch", "English", "French", "German",
  "Italian", "Portugeese", "Spanish", "Sweedish", "Turkish"]);

// A probability short of certainty is never rounded into it.
const odds = (v) => {
  if (v > 0.999) return "over 99.9%";
  if (v < 0.001) return "under 0.1%";
  return pct(v);
};

// The whole app, really: a textarea and a verdict that updates as you type.
// There is no request to wait for, so there is no loading state and no
// button; the result simply keeps up with the keyboard.
export default function Detector({ model, detect, onWords }) {
  const [text, setText] = useState("");
  const [showLegacy, setShowLegacy] = useState(false);
  const areaRef = useRef(null);

  useEffect(() => {
    // Start on a sample, so the page is never a blank box.
    setText(SAMPLES[0].text);
  }, []);

  const result = useMemo(
    () => (model && text.trim() ? detect(model, text) : null),
    [model, text, detect]
  );

  // Counted as the model reads it: digits and punctuation are not there.
  const chars = result ? Array.from(result.cleaned).length : 0;
  const latin = result && LATIN.has(result.language);
  const right = result && RELIABILITY[latin ? "latin" : "other"][chars - 1];
  const thin = right !== null && right !== undefined;
  const unit = chars === 1 ? "character" : "characters";
  const close = result && !thin && isCloseCall(result.ranked);
  const quoted = result ? excerpt(result.cleaned, SHOWN) : "";
  const runs = useMemo(
    () => (result ? highlightRuns(quoted, result.evidence) : []),
    [result, quoted]
  );
  const legacy = useMemo(() => legacyClean(text), [text]);
  const mixed = useMemo(() => looksMixed(text), [text]);
  // The word view starts on what was typed, but not on one of the samples here.
  const own = text.trim() && !SAMPLES.some((s) => s.text === text);
  const kept = useMemo(() => legacyKept(text), [text]);
  // What a screen reader hears as the text changes. Only the answer, so typing
  // does not read the whole panel out again.
  let heard = "";
  if (result) heard = `This looks like ${label(result.language)}.`;
  else if (model && text.trim()) heard = "No answer for this text.";
  if (close) heard += ` A close call with ${label(result.against)}.`;

  return (
    <Panel className="detector" aria-labelledby="detector-heading">
      <h2 id="detector-heading" className="visually-hidden">Detect a language</h2>
      <p className="visually-hidden" role="status">{heard}</p>

      <textarea
        ref={areaRef}
        className="detector-input"
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="Type or paste anything in one of seventeen languages."
        spellCheck="false"
        aria-label="Text to identify"
      />

      <div className="detector-samples">
        <span className="detector-samples-label">Try</span>
        <div className="detector-chips">
          {SAMPLES.map((s) => (
            <button key={s.language} type="button" className="chip"
              onClick={() => { setText(s.text); areaRef.current?.focus(); }}>
              {label(s.language)}
            </button>
          ))}
        </div>
      </div>

      {mixed ? (
        <div className="detector-mixed" role="status">
          <p>
            This may be Hindi or Punjabi typed in English letters. If it is,
            the answer below will not fit, because that is not one of the
            seventeen.
          </p>
          <button type="button" onClick={(e) => onWords(text, e.currentTarget)}>See the language of each word</button>
        </div>
      ) : (
        <p className="detector-words">
          Mixing Hindi, Punjabi and English?{" "}
          <button type="button" onClick={(e) => onWords(own ? text : "", e.currentTarget)}>See the language of each word</button>
        </p>
      )}

      {!model && <p className="detector-status">Loading the model into your browser…</p>}

      {model && !result && (
        <p className="detector-status">
          {/\p{L}/u.test(text)
            ? "None of these letters are ones the model knows. It reads the Latin, Cyrillic, Greek, Arabic, Devanagari, Tamil, Kannada and Malayalam scripts."
            : text.trim()
              ? "There are no letters here to read. Type some words."
              : "Nothing to read yet. Type something above."}
        </p>
      )}

      {result && (
        <div className="detector-result">
          <div className="verdict">
            <p className="eyebrow">This looks like</p>
            <h3>{label(result.language)}</h3>
            <p className="verdict-conf">
              {odds(result.confidence)} confident, against{" "}
              <b>{label(result.against)}</b> as the next best fit.
            </p>
            <p className="verdict-check">
              Checked on held-out text in these seventeen languages: answers
              given 99% or more were right about 99 times in 100,
              for whole sentences and short cuts alike. It cannot answer
              “none of these”.
            </p>
            {close && (
              <p className="verdict-warn">
                A close call: {label(result.ranked[0].language)} and{" "}
                {label(result.ranked[1].language)} are within{" "}
                {pct(result.ranked[0].probability - result.ranked[1].probability)} of
                each other. Related languages share most of their n-grams, and
                more text is what separates them.
              </p>
            )}
            {thin && latin && (
              <p className="verdict-warn">
                Short strings are genuinely ambiguous, and this one gives the
                model {chars} {unit} to read. Held-out Latin-script text cut
                to {chars} {unit} was identified correctly {right} times in 100.
              </p>
            )}
            {thin && !latin && (
              <p className="verdict-check">
                Only {chars} {unit} to read, but the script itself settles it:
                each script here other than Latin belongs to just one of the
                seventeen languages. Held-out text in those scripts, cut to
                this length, was identified correctly {right} times in 100.
              </p>
            )}
          </div>

          <div className="ranked">
            <p className="ranked-label">All seventeen, ranked</p>
            <ul>
              {result.ranked.slice(0, 6).map((row, i) => (
                <li key={row.language} className={i === 0 ? "top" : ""}>
                  <span className="ranked-name">{label(row.language)}</span>
                  <span className="ranked-track">
                    <span className="ranked-bar" style={{ width: `${Math.max(0.4, 100 * row.probability)}%` }} />
                  </span>
                  <span className="ranked-value">{odds(row.probability)}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {result && result.evidence.length > 0 && (
        <div className="evidence">
          <p className="ranked-label">
            Why {label(result.language)} and not {label(result.against)}
          </p>
          <p className="evidence-note">
            The character sequences that moved the decision, and by how much.
            This is the model's own arithmetic, not a description of it: each
            bar is one n-gram's weight times the difference it makes between
            the two languages.
          </p>
          <p className="highlighted">
            <span className="visually-hidden">The text as the model reads it, with the deciding sequences marked: </span>
            {runs.map((r, i) => (r.strength > 0
              ? <mark key={i} style={{ "--strength": r.strength.toFixed(2) }}>{r.text}</mark>
              : <span key={i}>{r.text}</span>))}
          </p>
          {quoted.length < result.cleaned.length && (
            <p className="evidence-note">Only the start of your text is shown. The answer reads all of it.</p>
          )}
          <ul className="evidence-list">
            {result.evidence.slice(0, 8).map((e) => {
              const max = result.evidence[0].contribution || 1;
              return (
                <li key={e.column}>
                  <code>{e.ngram === " " ? "␣" : e.ngram.replace(/ /g, "␣")}</code>
                  <span className="evidence-track">
                    <span className="evidence-bar"
                      style={{ width: `${Math.max(2, 100 * (e.contribution / max))}%` }} />
                  </span>
                </li>
              );
            })}
          </ul>
        </div>
      )}
      {text.trim() && (
        <div className="legacy">
          <button type="button" className="legacy-toggle" aria-expanded={showLegacy}
            onClick={() => setShowLegacy((v) => !v)}>
            {showLegacy ? "Hide" : "Show"} what the original cleaning made of this
          </button>
          {showLegacy && (
            <div className="legacy-body">
              <p className="evidence-note">
                The first version cleaned its training data
                with <code>re.sub(r'[^a-z\s]', '', text)</code>, before the model
                ever saw it.{" "}
                {kept === null
                  ? "What you typed has no letters, so there is nothing for it to keep or lose."
                  : <>Had what you typed been a training sentence, it would have kept <b>{pct(kept)}</b> of the letters and become:</>}
              </p>
              {kept !== null && (
                <p className={`legacy-text${legacy ? "" : " empty"}`}>
                  {legacy
                    ? excerpt(legacy, SHOWN) + (legacy.length > SHOWN ? " …" : "")
                    : "Nothing: an empty string, and the row was then dropped from training altogether."}
                </p>
              )}
              <p className="evidence-note">
                The original app passed whatever was typed to the model
                unchanged. The damage was done in training: only the letters a
                to z survived the cleaning, so the model never saw a single
                letter of Tamil, Kannada, Malayalam, Arabic, Greek, Russian or
                Hindi, and scored zero on all seven.
              </p>
            </div>
          )}
        </div>
      )}
    </Panel>
  );
}
