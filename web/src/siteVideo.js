// The short video about the site.
//
// The files are served from GitHub Pages, one copy for this site and the
// portfolio. Firebase's free plan allows 10 GB of transfer a month for all the
// sites in a project together and switches them off past it, so plays must not
// count there.
//
// The folder holds wide.mp4 and wide.webp (16:9), phone.mp4 and phone.webp
// (9:16), and must be online before the site is deployed with a length here.
export const VIDEO_BASE = "https://omegakavya.github.io/videos/language-detection";

// While `seconds` is 0 the page shows no video and no empty space. `about`
// tells a screen reader what the pictures show: the video has music and no
// speech.
export const siteVideo = {
  seconds: 56,
  about: "Hello is written in seventeen languages, a line that keeps only the letters a to z wipes out seven of them, and when it crosses back they return; then the site names the language of a typed sentence, says how sure it is and shows which letters gave it away. Last, a sentence that mixes Hindi, Punjabi and English is typed, and each word drops to the line of its own language.",
};
