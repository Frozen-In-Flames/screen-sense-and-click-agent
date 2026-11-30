/* Browser port of the repo's NLTK topic text generator.
 *
 * The Python original (src/screen_sense/generator.py) tokenizes with NLTK,
 * tags with the averaged perceptron tagger, chunks named entities, and
 * extracts noun phrases and verb phrases with a RegexpParser grammar:
 *   NP: {<DT>?<JJ>*<NN.*>+}
 *   VP: {<VB.*><NP|PP|CLAUSE>+}
 * then joins one random noun phrase and one random verb phrase.
 *
 * This browser port keeps the same recombination and the same grammar
 * shape, but tags with a small word list plus suffix rules instead of
 * NLTK. Outputs therefore differ from the Python tool; both are
 * traceable, since every phrase is extracted from the source text.
 */

const CORPUS = [
  "Space exploration sends people and machines beyond Earth to study the planets, the Moon, and the distant stars.",
  "Rockets carry heavy payloads into orbit with controlled bursts of thrust.",
  "Engineers test heat shields in wind tunnels before every crewed flight.",
  "Astronauts train for years in simulators that copy the silence and weightlessness of orbit.",
  "The International Space Station circles Earth every ninety minutes while crews run experiments in microgravity.",
  "Scientists grow crystals in orbit that cannot form under gravity on the ground.",
  "Telescopes in space watch galaxies that ground instruments cannot resolve through the atmosphere.",
  "Rovers drive across the surface of Mars and send back photographs of ancient riverbeds.",
  "Mission planners schedule launches around narrow windows when the planets align.",
  "Fuel tanks hold cryogenic propellants at temperatures far below freezing.",
  "Navigation teams track each spacecraft with radio signals that take minutes to cross the solar system.",
  "Engineers design landers with legs that absorb the shock of touchdown on rocky ground.",
  "Astronomers map the cosmic microwave background to measure the age of the universe.",
  "Robotic probes fly past Jupiter and photograph storms larger than Earth.",
  "The Moon keeps a record of impacts in craters that never erode without wind or rain.",
  "Future crews will build habitats from lunar soil and harvest water ice from shadowed craters."
].join(" ");

const DETERMINERS = new Set(["the", "a", "an", "every", "each", "this", "that"]);
const ADJECTIVES = new Set([
  "heavy", "controlled", "crewed", "international", "distant", "ancient",
  "narrow", "cryogenic", "rocky", "cosmic", "lunar", "shadowed", "future",
  "deep", "powerful", "far", "solar", "radio", "space"
]);
const VERBS = new Set([
  "sends", "send", "carry", "test", "train", "circles", "run", "grow",
  "watch", "drive", "schedule", "hold", "track", "take", "design", "map",
  "fly", "keeps", "build", "harvest", "copy", "study", "observe", "launch",
  "photograph", "absorb", "measure", "erode", "form", "resolve", "align",
  "cross", "cannot", "will"
]);
const NOUNS = new Set([
  "exploration", "people", "machines", "earth", "planets", "moon", "stars",
  "rockets", "payloads", "orbit", "thrust", "engineers", "shields", "tunnels",
  "flight", "astronauts", "years", "simulators", "silence", "weightlessness",
  "station", "minutes", "crews", "experiments", "microgravity", "scientists",
  "crystals", "gravity", "ground", "telescopes", "galaxies", "instruments",
  "atmosphere", "rovers", "surface", "mars", "photographs", "riverbeds",
  "planners", "launches", "windows", "fuel", "tanks", "propellants",
  "temperatures", "freezing", "navigation", "teams", "spacecraft", "signals",
  "system", "landers", "legs", "shock", "touchdown", "astronomers",
  "background", "age", "universe", "probes", "jupiter", "storms", "record",
  "impacts", "craters", "wind", "rain", "habitats", "soil", "water", "ice",
  "bursts", "heat"
]);

function tagWord(word) {
  const lower = word.toLowerCase();
  if (DETERMINERS.has(lower)) return "DT";
  if (ADJECTIVES.has(lower)) return "JJ";
  if (VERBS.has(lower)) return lower.endsWith("s") ? "VBZ" : "VB";
  if (NOUNS.has(lower)) return lower.endsWith("s") ? "NNS" : "NN";
  if (/ing$/.test(lower)) return "VBG";
  if (/ed$/.test(lower)) return "VBD";
  if (/ly$/.test(lower)) return "RB";
  if (/s$/.test(lower)) return "NNS";
  return "NN";
}

function tokenize(text) {
  const sentences = text.split(/(?<=[.!?])\s+/);
  return sentences.map((sentence) => {
    const words = sentence.replace(/[.,!?;:()"]/g, "").split(/\s+/).filter(Boolean);
    return words.map((word) => ({ word, tag: tagWord(word) }));
  });
}

function isNoun(tag) { return tag.startsWith("NN"); }
function isVerb(tag) { return tag.startsWith("VB"); }

/* NP: {<DT>?<JJ>*<NN.*>+} over one tagged sentence. */
function extractNPs(tagged) {
  const phrases = [];
  let i = 0;
  while (i < tagged.length) {
    let j = i;
    if (tagged[j] && tagged[j].tag === "DT") j++;
    while (tagged[j] && tagged[j].tag === "JJ") j++;
    const nounStart = j;
    while (tagged[j] && isNoun(tagged[j].tag)) j++;
    if (j > nounStart) {
      phrases.push(tagged.slice(i, j).map((t) => t.word).join(" "));
      i = j;
    } else {
      i++;
    }
  }
  return phrases;
}

/* VP: {<VB.*><NP|PP|CLAUSE>+} approximated as a verb plus the words
 * that follow it up to the next verb, requiring at least one noun. */
function extractVPs(tagged) {
  const phrases = [];
  for (let i = 0; i < tagged.length; i++) {
    if (!isVerb(tagged[i].tag)) continue;
    let j = i + 1;
    let hasNoun = false;
    while (j < tagged.length && !isVerb(tagged[j].tag)) {
      if (isNoun(tagged[j].tag)) hasNoun = true;
      j++;
    }
    if (hasNoun && j > i + 1) {
      phrases.push(tagged.slice(i, j).map((t) => t.word).join(" "));
    }
  }
  return phrases;
}

/* Small seeded PRNG (mulberry32) so a seed reproduces its output. */
function mulberry32(seed) {
  let a = seed >>> 0;
  return function () {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function escapeHtml(text) {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function norm(text) {
  return text.toLowerCase().replace(/[^a-z0-9 ]/g, "").replace(/\s+/g, " ").trim();
}

function generate(topic, seed, count) {
  const taggedSentences = tokenize(CORPUS);
  const normCorpus = norm(CORPUS);
  /* Keep only phrases whose normalized text occurs in the normalized
   * corpus, so the traceability claim on the page always holds. */
  const nounPhrases = taggedSentences.flatMap(extractNPs)
    .filter((p) => normCorpus.includes(norm(p)));
  const verbPhrases = taggedSentences.flatMap(extractVPs)
    .filter((p) => normCorpus.includes(norm(p)));
  const rng = mulberry32(seed);
  const pick = (list) => list[Math.floor(rng() * list.length)];
  const out = [];
  for (let n = 0; n < count; n++) {
    const np = pick(nounPhrases);
    const vp = pick(verbPhrases);
    out.push({ np, vp, sentence: np + " " + vp + "." });
  }
  const title = topic.split(" ").map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(" ");
  return { title, sentences: out, npCount: nounPhrases.length, vpCount: verbPhrases.length };
}

document.getElementById("generate-btn").addEventListener("click", () => {
  const topic = document.getElementById("topic").value.trim() || "space exploration";
  const seed = parseInt(document.getElementById("seed").value, 10) || 0;
  const result = generate(topic, seed, 5);
  const output = document.getElementById("gen-output");
  let html = "<h3>" + escapeHtml(result.title) + "</h3><p>By Aries Hilton</p>";
  for (const s of result.sentences) {
    html += "<p><span class=\"np\">" + escapeHtml(s.np) + "</span> " +
      "<span class=\"vp\">" + escapeHtml(s.vp) + "</span>.</p>";
  }
  html += "<p class=\"small\">" + result.npCount + " noun phrases, " +
    result.vpCount + " verb phrases extracted from the corpus; seed " + seed +
    "; every noun phrase and verb phrase above occurs in the source text.</p>";
  output.innerHTML = html;
});

document.getElementById("generate-btn").click();
