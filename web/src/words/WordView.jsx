import React, { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import Panel from "../components/Panel.jsx";
import { label, LANGS, loadModel, switches } from "./label.js";
import { tokenise } from "./read.js";
import RESULTS from "./results.json";
import "./WordView.css";

const SAMPLES = [
  ["All three", "bhai meeting late ho gayi, mainu lagda ab kal milte hain"],
  ["Hindi and English", "aaj ka match dekha kya tune"],
  ["Mostly Punjabi", "tussi kithe ja rahe ho, assi vi chalde haan"],
  ["Same spelling, two languages", "mujhe to pata hi nahi, the plan was to go"],
  ["One it gets wrong", "mainu nahi pata yaar, tum hi bata do what to do"],
];
const NAME = { hi: "Hindi", pa: "Punjabi", en: "English", both: "Hindi and Punjabi", name: "a name or number", unsure: "not sure" };
const LANE = { hi: 0, both: 1, pa: 2, en: 3 };
const LANES = ["Hindi", "Both", "Punjabi", "English"];
const MAX_WORDS = 80;
const SURE = 0.9;
// Below this share of words found in the list, the text is likely in some other
// language. Most Hindi, Punjabi and English is far above it.
const FOUND = 0.6;

const percent = (v) => (v > 0.99 ? "over 99%" : v < 0.01 ? "under 1%" : `${Math.round(100 * v)}%`);
const trim = (t) => t.replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "") || t;
const list = (a) => (a.length < 2 ? a.join("") : `${a.slice(0, -1).join(", ")} and ${a[a.length - 1]}`);
const otherScript = (t) => /[^\p{Script=Latin}\P{L}]/u.test(t);
const doubtful = (l) => l.answer !== "name" && l.sure < SURE;

let canvas;
function widths(words, size) {
  canvas ??= document.createElement("canvas").getContext("2d");
  canvas.font = `500 ${size}px Fraunces, Georgia, serif`;
  return words.map((w) => canvas.measureText(w).width);
}

/** Words set left to right on as many staves as the width needs. */
function layout(tokens, width) {
  const small = width < 620;
  const size = small ? 20 : 26, step = small ? 38 : 46, gap = small ? 20 : 28;
  const left = small ? 66 : 88, head = small ? 26 : 32;
  const measured = widths(tokens, size);
  const rows = [];
  let row = null, x = 0;
  measured.forEach((natural, i) => {
    const w = Math.min(natural, width - left);
    if (!row || x + w > width) { row = []; rows.push(row); x = left; }
    row.push({ i, x, w });
    x += w + gap;
  });
  return { rows, size, step, head, gap, left, width, height: head + 3 * step + (small ? 34 : 40) };
}

function summary(tokens, labels) {
  const count = {};
  labels.forEach((l) => { count[l.answer] = (count[l.answer] || 0) + 1; });
  const parts = [["hi", "Hindi"], ["pa", "Punjabi"], ["both", "in both"], ["en", "English"]]
    .filter(([k]) => count[k]).map(([k, n]) => `${count[k]} ${n}`);
  const other = tokens.some(otherScript);
  if (!parts.length) {
    return other ? "This view reads only English letters, so there is nothing here it can place." : "No words it can place yet.";
  }
  const found = switches(labels);
  if (!found.length) return `${list(parts)}.${LANGS.some((k) => count[k]) ? " No switches." : ""}`;
  const times = ["once", "twice"][found.length - 1] ?? `${found.length} times`;
  const moves = found.slice(0, 4).map((s) => `to ${NAME[s.to]} at “${trim(tokens[s.at])}”`);
  const more = found.length > 4 ? `, and ${found.length - 4} more` : "";
  return `${list(parts)}. You switch ${times}: ${moves.join(", ")}${more}.`;
}

function why(model, token, l) {
  const w = trim(token);
  if (l.answer === "name") {
    if (l.word) return `“${w}” is usually written with a capital inside a sentence, so it is read as a name.`;
    return otherScript(w)
      ? `“${w}” is not in English letters, which are all this view reads.`
      : `“${w}” holds no word to read, so it is left out.`;
  }
  const at = model.index.get(l.word) ?? model.index.get(l.word.replace(/(.)\1+/g, "$1"));
  // The counts are per 5 million words.
  const rate = (k) => {
    const v = model.counts[3 * at + k] / 5;
    return v < 1 ? "under 1" : Math.round(v).toLocaleString("en");
  };
  const seen = at === undefined
    ? `“${w}” is not in the word list, so its letters and its neighbours decide.`
    : `In a million words of each language, this spelling turns up about ${rate(0)} times in Hindi, ${rate(1)} in Punjabi and ${rate(2)} in English.`;
  if (l.answer === "both") return `“${w}” is a word in both languages. ${seen}`;
  const [h, p, e] = l.by.map(percent);
  return `${seen} With its neighbours read, that makes it ${h} Hindi, ${p} Punjabi and ${e} English.`;
}

function Stave({ row, g, tokens, labels, lanes, turns, chosen, onChoose }) {
  const y = (lane) => g.head + lane * g.step;
  return (
    <div className="stave" style={{ height: g.height }}>
      <svg aria-hidden="true">
        {LANES.map((n, k) => <line key={n} className="stave-lane" x1={g.left - 14} x2={g.width} y1={y(k)} y2={y(k)} />)}
        {row.map((b, k) => {
          const l = labels[b.i], at = y(lanes[b.i]), next = row[k + 1];
          const doubt = doubtful(l) ? " doubt" : "";
          const thread = (dy, kind) => <path key={kind} className={`thread ${kind}${doubt}`} d={`M${b.x} ${at + dy}H${b.x + b.w}`} />;
          const end = b.x + b.w;
          let join = null, ring = null;
          if (next) {
            const to = y(lanes[next.i]), mid = (end + next.x) / 2;
            join = <path className="thread plain" d={`M${end} ${at}C${mid} ${at} ${mid} ${to} ${next.x} ${to}`} />;
            if (turns.has(next.i)) ring = [mid, (at + to) / 2];
          } else if (turns.has(b.i + 1)) {
            ring = [Math.min(end + g.gap / 2, g.width - 5), at];
          }
          return (
            <g key={b.i}>
              {l.answer === "both" ? [thread(-2, "hi"), thread(2, "pa")] : thread(0, LANGS.includes(l.answer) ? l.answer : "plain")}
              {join}
              {ring && <circle className="stave-turn" cx={ring[0]} cy={ring[1]} r="4.5" />}
            </g>
          );
        })}
      </svg>
      {LANES.map((n, k) => <span key={n} className="stave-name" style={{ top: y(k) }} aria-hidden="true">{n}</span>)}
      {row.map((b) => {
        const l = labels[b.i];
        return (
          <button
            key={b.i}
            type="button"
            className={`stave-word ${l.answer}`}
            style={{ fontSize: g.size, maxWidth: g.width - g.left, transform: `translate(${b.x}px, ${y(lanes[b.i]) - g.size - 5}px)` }}
            aria-pressed={chosen === b.i}
            aria-label={`${tokens[b.i]}, ${otherScript(tokens[b.i]) && !l.word ? "not in English letters" : NAME[l.answer]}${doubtful(l) ? `, ${percent(l.sure)} sure` : ""}`}
            onClick={() => onChoose(chosen === b.i ? null : b.i)}
          >
            <span>{tokens[b.i]}</span>
            {doubtful(l) && <small>{l.answer === "unsure" ? "not sure" : percent(l.sure)}</small>}
          </button>
        );
      })}
    </div>
  );
}

export default function WordView({ start, onClose }) {
  const [text, setText] = useState(start.text || SAMPLES[0][1]);
  const [chosen, setChosen] = useState(null);
  const [model, setModel] = useState(null);
  const [failed, setFailed] = useState(false);
  const [width, setWidth] = useState(0);
  const [fonts, setFonts] = useState(0);
  const boxRef = useRef(null), headRef = useRef(null), areaRef = useRef(null);

  useEffect(() => {
    let live = true;
    import("./words.json")
      .then((raw) => { if (live) setModel(loadModel(raw.default ?? raw)); })
      .catch(() => { if (live) setFailed(true); });
    // Words are placed by their measured width, so they are placed again once
    // the page's own font has arrived.
    document.fonts?.load("500 26px Fraunces").then(() => { if (live) setFonts(1); }).catch(() => {});
    return () => { live = false; };
  }, []);

  // Each opening brings its own sentence and moves the reader here.
  useEffect(() => {
    if (start.text) setText(start.text);
    setChosen(null);
    headRef.current?.focus({ preventScroll: true });
    headRef.current?.scrollIntoView({ block: "start" });
  }, [start]);

  useLayoutEffect(() => {
    const box = boxRef.current;
    const watch = new ResizeObserver(() => setWidth(box.clientWidth));
    watch.observe(box);
    setWidth(box.clientWidth);
    return () => watch.disconnect();
  }, []);

  useLayoutEffect(() => {
    const area = areaRef.current;
    area.style.height = "auto";
    area.style.height = `${area.scrollHeight}px`;
  }, [text, width, fonts]);

  const typed = useMemo(() => tokenise(text, model?.index), [text, model]);
  const tokens = useMemo(() => typed.slice(0, MAX_WORDS), [typed]);
  const labels = useMemo(() => (model ? label(model, tokens) : []), [model, tokens]);
  const g = useMemo(() => (width ? layout(tokens, width) : null), [tokens, width, fonts]);
  const ready = model && g && tokens.length > 0;

  // Names, numbers and unsure words stay on the line the sentence was on.
  const lanes = [];
  let at = labels.map((l) => LANE[l.answer]).find((v) => v !== undefined) ?? 1;
  labels.forEach((l) => { at = LANE[l.answer] ?? at; lanes.push(at); });
  const words = labels.filter((l) => l.word);
  const unlisted = words.length >= 3 && words.filter((l) => l.known).length < FOUND * words.length;
  const turns = new Set(switches(labels).map((s) => s.at));

  const pick = (sentence) => { setText(sentence); setChosen(null); };
  const { tweets, written, chat } = RESULTS;
  const rows = [
    ...(chat ? [["Hindi words in mixed chat", chat.hi], ["Punjabi words in mixed chat", chat.pa],
      ["Shared words in mixed chat", chat.both], ["English words in mixed chat", chat.en]] : []),
    ["Hindi words in real tweets", tweets.hindi], ["English words in the same tweets", tweets.english],
    ["Punjabi words in written sentences", written.punjabi], ["Hindi words in written sentences", written.hindi],
    ["Shared words marked as both, in Punjabi", written.bothInPunjabi], ["Shared words marked as both, in Hindi", written.bothInHindi],
  ].filter(([, v]) => v !== null && v !== undefined);

  return (
    <Panel className="words" id="words" aria-labelledby="words-heading">
      <div className="words-top">
        <h2 id="words-heading" ref={headRef} tabIndex={-1}>Which language is each word?</h2>
        <button type="button" className="chip" onClick={onClose}>Close</button>
      </div>
      <p className="note">
        For Hindi, Punjabi and English mixed together and typed in English letters. Each word goes to its own language, and you can see where you switch.
      </p>

      <textarea
        ref={areaRef}
        className="detector-input words-input"
        rows={1}
        value={text}
        maxLength={600}
        onChange={(e) => pick(e.target.value)}
        placeholder="Type a sentence the way you text."
        spellCheck="false" autoCapitalize="off" autoCorrect="off" autoComplete="off"
        aria-label="Sentence to read word by word"
      />
      <div className="detector-chips words-samples">
        {SAMPLES.map(([name, sentence]) => (
          <button key={name} type="button" className="chip" onClick={() => pick(sentence)}>{name}</button>
        ))}
      </div>

      {unlisted && <p className="words-doubt" role="status">Few of these words are in its list, so this may be another language. It can only answer Hindi, Punjabi or English.</p>}
      <div ref={boxRef} className="staves">
        {ready && g.rows.map((row, r) => (
          <Stave key={r} {...{ row, g, tokens, labels, lanes, turns, chosen }} onChoose={setChosen} />
        ))}
      </div>
      {failed && <p className="load-error" role="alert">The word list could not be loaded. A reload usually fixes it.</p>}
      {!failed && !model && <p className="detector-status">Loading the word list…</p>}
      {model && (
        <div className="words-reading">
          <p aria-live="polite">{tokens.length ? summary(tokens, labels) : "Type something above, or pick an example."}</p>
          {tokens.some(otherScript) && labels.some((l) => l.word) && <p>Words in other scripts are left out.</p>}
          {typed.length > MAX_WORDS && <p>Only the first {MAX_WORDS} words are read.</p>}
          {tokens.length > 0 && (
            <p className="words-why">
              {chosen !== null && labels[chosen] ? why(model, tokens[chosen], labels[chosen]) : "Tap a word to see why it went where it did."}
            </p>
          )}
        </div>
      )}

      <div className="words-more">
        <section>
          <h3>How to read it</h3>
          <p>Each language has its own line. Words that Hindi and Punjabi share, like hai and nahi, sit between the two and carry both threads. A ring marks a switch.</p>
          <p>A dotted thread with a figure means less than 90% sure. A word in grey italics is one it will not guess. Names and numbers stay on whichever line you were on.</p>
          <h3>What it gets wrong</h3>
          <p>Short words that exist in two languages, such as do, hun and to, can land on the wrong line. Text in any fourth language is still shared out among these three. It misses many names, counts Urdu words as Hindi, and will sometimes guess at a word that means nothing.</p>
        </section>
        <section>
          <h3>How often it is right</h3>
          <table>
            <tbody>
              {rows.map(([what, value]) => <tr key={what}><th scope="row">{what}</th><td>{Math.round(value)}%</td></tr>)}
            </tbody>
          </table>
          <p>
            The {tweets.sentences} tweets were labelled by people. The written sentences were checked by a rule, not by a person.{" "}
            {chat
              ? `The chat figures come from ${chat.words} words in ${chat.sentences} short sentences, labelled by one person who speaks all three languages.`
              : "Real chat that mixes all three has not been measured yet, so expect it to do worse there."}
          </p>
        </section>
      </div>
      <p className="words-credit">
        Word counts were learned from <a href="https://huggingface.co/datasets/HuggingFaceFW/fineweb-2">FineWeb-2</a> (<a href="https://opendatacommons.org/licenses/by/1-0/">ODC-By 1.0</a>),{" "}
        <a href="https://tatoeba.org">Tatoeba</a> (<a href="https://creativecommons.org/licenses/by/2.0/fr/">CC BY 2.0 FR</a>) and{" "}
        <a href="https://huggingface.co/datasets/LingoIITGN/COMI-LINGUA">COMI-LINGUA</a> (<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>), then combined and changed. Nothing you type leaves this page.
      </p>
    </Panel>
  );
}
