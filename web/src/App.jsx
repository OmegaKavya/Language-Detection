import React, { lazy, Suspense, useEffect, useState } from "react";
import Hero from "./components/Hero.jsx";
import Detector from "./components/Detector.jsx";
import Finding from "./components/Finding.jsx";
import Contain from "./components/Contain.jsx";
import Signature from "./components/Signature.jsx";
import SiteVideo from "./components/SiteVideo.jsx";
import "./App.css";

// The word view and its word list are fetched only when someone opens it.
const WordView = lazy(() => import("./words/WordView.jsx"));

export default function App() {
  const [model, setModel] = useState(null);
  const [failed, setFailed] = useState(false);
  const [detect, setDetect] = useState(null);
  // The sentence the word view was opened on, or null while it is closed. A
  // new object each time, so opening it again on the same text still counts.
  const [words, setWords] = useState(() => (window.location.hash === "#words" ? { text: "" } : null));

  useEffect(() => {
    // The model is 2 MB, so it is a separate chunk fetched after first paint:
    // the page is readable immediately and becomes interactive a moment later.
    let live = true;
    (async () => {
      try {
        const [{ loadModel, detect: fn }, raw] = await Promise.all([
          import("./detect.js"),
          import("./model.json"),
        ]);
        if (!live) return;
        setDetect(() => fn);
        setModel(loadModel(raw.default ?? raw));
      } catch {
        if (live) setFailed(true);
      }
    })();
    return () => { live = false; };
  }, []);

  return (
    <>
      <Hero />
      <main className="shell">
        {failed ? (
          <p className="load-error" role="alert">
            The model could not be loaded, so nothing can be identified. A
            reload usually fixes it.
          </p>
        ) : (
          <Detector model={model} detect={detect} onWords={(text) => setWords({ text })} />
        )}
        {words && (
          <Contain
            message="The word view could not be opened. The rest of the page still works, and a reload usually brings it back."
            onClose={() => setWords(null)}
          >
            <Suspense fallback={<p className="detector-status" role="status">Opening the word view…</p>}>
              <WordView start={words} onClose={() => setWords(null)} />
            </Suspense>
          </Contain>
        )}
        <SiteVideo />
        <Finding />
      </main>
      <footer className="footer">
        <hr className="rule" />
        <Signature note="Built and measured end to end" />
        <p>
          <a href="https://github.com/OmegaKavya/Language-Detection">Source and method</a>
          <span aria-hidden="true"> · </span>
          <a href="https://aggarwalkavya.web.app">More work</a>
        </p>
      </footer>
    </>
  );
}
