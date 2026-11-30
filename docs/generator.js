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
 *
 * v1.1.0 fix: the topic now selects the corpus. v1.0.0 tokenized one
 * hardcoded space exploration corpus no matter what topic was typed;
 * the topic only changed the title, so Generate appeared to do nothing
 * (reported by Aries Hilton on the live demo, Nov 30, 2026). Each
 * bundled corpus below matches a file in the repo's corpus/ directory,
 * and the page states which corpus a topic selected.
 *
 * v1.1.1: self-sourcing, the article's design. An unmatched topic no
 * longer falls back to the bundled default as the first move: the page
 * fetches source text on the topic from the web, like the Python tool.
 * The browser route is the DuckDuckGo Instant Answer API
 * (api.duckduckgo.com answers cross-origin fetches with
 * Access-Control-Allow-Origin: *; the DuckDuckGo HTML and Lite
 * endpoints send no such header and serve a bot-challenge page, both
 * measured from a browser on Nov 30, 2026). When DuckDuckGo returns
 * no usable text to the browser, the page uses the Wikipedia API
 * (origin=*) and says so. The bundled default is the last resort,
 * when every web route fails, and the page states that too. The
 * source behind every generation is printed on the page.
 */

const CORPORA = {
  "space exploration": {
    file: "corpus/space_exploration.txt",
    label: "space exploration",
    text: [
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
    ].join(" ")
  },
  "music production": {
    file: "corpus/music_production.txt",
    label: "music production",
    text: [
      "Music production turns raw recordings into finished songs inside a digital audio workstation.",
      "Producers layer drum machines, synthesizers, and sampled loops beneath a lead vocal.",
      "Engineers ride faders on a mixing console to balance every track in the mix.",
      "A compressor tames loud peaks and lifts quiet passages toward the listener.",
      "Reverb places a dry vocal inside a virtual hall, a plate, or a small room.",
      "Songwriters sketch chord progressions on a piano before the band learns the parts.",
      "Session drummers track tight grooves to a click in a treated studio.",
      "Mastering engineers polish the final mix for radio, streaming, and vinyl.",
      "Sidechain compression ducks the bass whenever the kick drum hits.",
      "Producers chop vinyl samples into new hooks with a sampler and a grid of pads.",
      "A good microphone captures the breath and detail of a quiet performance.",
      "Automation curves raise the chorus and pull the verse back down.",
      "Mix engineers carve space for each instrument with careful equalization.",
      "The bridge strips the drums away and leaves the piano alone with the vocal.",
      "Home studios treat corners with bass traps and hang panels on the walls.",
      "Every release passes through loudness checks before it reaches the streaming services."
    ].join(" ")
  },
  "gardening": {
    file: "corpus/gardening.txt",
    label: "gardening",
    text: [
      "Vegetable gardening rewards patient growers with food from a small patch of ground.",
      "Gardeners amend tired soil with compost before the first spring planting.",
      "Tomato seedlings lean toward the light on a bright kitchen windowsill.",
      "A thick layer of mulch holds moisture in the beds through the dry weeks.",
      "Raised beds warm faster in spring and drain well after heavy rain.",
      "Gardeners prune suckers from tomato vines to push energy into the fruit.",
      "Bees move pollen between squash blossoms on warm June mornings.",
      "A soaker hose delivers water to the roots without wetting the leaves.",
      "Compost piles heat up as microbes break down leaves, straw, and kitchen scraps.",
      "Seed packets list the days to germination and the depth for sowing.",
      "Gardeners harden off seedlings with a few hours of outdoor air each day.",
      "Garlic cloves planted in autumn push green shoots through the first thaw.",
      "Aphids cluster on tender stems until lady beetles find the colony.",
      "The harvest basket fills with beans, zucchini, and cut flowers by August.",
      "Cover crops shield bare soil from wind and winter erosion.",
      "Every gardener keeps notes on frost dates, rainfall, and the beds that produced best."
    ].join(" ")
  }
};

const DEFAULT_CORPUS_KEY = "space exploration";

/* Aliases map a typed topic to a bundled corpus key. Matching is
 * case-insensitive and ignores surrounding whitespace. */
const TOPIC_ALIASES = {
  "space": "space exploration",
  "space exploration": "space exploration",
  "astronomy": "space exploration",
  "music": "music production",
  "music production": "music production",
  "audio production": "music production",
  "gardening": "gardening",
  "garden": "gardening",
  "vegetable gardening": "gardening"
};

function selectCorpus(topic) {
  const key = (topic || "").toLowerCase().replace(/\s+/g, " ").trim();
  if (Object.prototype.hasOwnProperty.call(TOPIC_ALIASES, key)) {
    const corpusKey = TOPIC_ALIASES[key];
    return { corpusKey, corpus: CORPORA[corpusKey], matched: true };
  }
  if (Object.prototype.hasOwnProperty.call(CORPORA, key)) {
    return { corpusKey: key, corpus: CORPORA[key], matched: true };
  }
  return {
    corpusKey: DEFAULT_CORPUS_KEY,
    corpus: CORPORA[DEFAULT_CORPUS_KEY],
    matched: false
  };
}

const DETERMINERS = new Set(["the", "a", "an", "every", "each", "this", "that"]);
const ADJECTIVES = new Set([
  "heavy", "controlled", "crewed", "international", "distant", "ancient",
  "narrow", "cryogenic", "rocky", "cosmic", "lunar", "shadowed", "future",
  "deep", "powerful", "far", "solar", "radio", "space",
  /* v1.1.0: vocabulary for the music production and gardening corpora.
   * None of these words occur in the space exploration corpus, so the
   * v1.0.0 space output is unchanged (see tests/golden_web_v100.json). */
  "digital", "raw", "finished", "lead", "dry", "virtual", "small", "tight",
  "treated", "final", "sampled", "careful", "good", "new", "quiet", "loud",
  "thick", "bright", "tired", "patient", "raised", "green", "tender",
  "bare", "outdoor", "first", "few", "cut"
]);
const VERBS = new Set([
  "sends", "send", "carry", "test", "train", "circles", "run", "grow",
  "watch", "drive", "schedule", "hold", "track", "take", "design", "map",
  "fly", "keeps", "build", "harvest", "copy", "study", "observe", "launch",
  "photograph", "absorb", "measure", "erode", "form", "resolve", "align",
  "cross", "cannot", "will",
  /* v1.1.0 additions for the new corpora (absent from the space corpus). */
  "turns", "layer", "ride", "tames", "lifts", "places", "sketch", "learns",
  "captures", "ducks", "hits", "chop", "carve", "strips", "treat", "hang",
  "raise", "pull", "passes", "reaches", "polish", "balance",
  /* Goal verbs for the goal-graph parse on the demo page (the Python
   * pipeline tags these as verbs; absent from all three corpora as
   * verbs, and "open" is absent from the corpora entirely). */
  "open", "click",
  "rewards", "amend", "lean", "holds", "warm", "drain", "prune", "push",
  "move", "delivers", "break", "list", "harden", "cluster", "fills",
  "find", "shield"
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
  "bursts", "heat",
  /* v1.1.0 additions for the new corpora (absent from the space corpus). */
  "music", "production", "recordings", "songs", "workstation", "audio",
  "producers", "drum", "synthesizers", "loops", "vocal", "faders", "console",
  "compressor", "compression", "peaks", "passages", "listener", "reverb",
  "hall", "plate", "room", "songwriters", "chord", "progressions", "piano",
  "band", "parts", "drummers", "grooves", "studio", "studios",
  "mix", "bass", "kick", "sampler", "samples", "hooks", "grid", "pads",
  "microphone", "breath", "detail", "performance", "automation", "curves",
  "chorus", "verse", "instrument", "equalization", "bridge", "drums",
  "corners", "traps", "panels", "walls", "release", "loudness", "checks",
  "services", "gardening", "growers", "food", "patch", "gardeners",
  "compost", "planting", "seedlings", "light", "windowsill", "mulch",
  "moisture", "beds", "suckers", "vines", "fruit", "bees", "pollen",
  "squash", "blossoms", "mornings", "hose", "roots", "leaves", "piles",
  "microbes", "straw", "scraps", "packets", "days", "germination", "depth",
  "sowing", "air", "hours", "cloves", "autumn", "shoots", "thaw", "aphids",
  "stems", "beetles", "colony", "basket", "beans", "zucchini", "flowers",
  "crops", "erosion", "notes", "dates", "rainfall", "cover", "gardener",
  "tomato", "june", "kitchen"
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

function generateFromText(corpusText, topic, seed, count) {
  const taggedSentences = tokenize(corpusText);
  const normCorpus = norm(corpusText);
  /* Keep only phrases whose normalized text occurs in the normalized
   * corpus, so the traceability claim on the page always holds. */
  const nounPhrases = taggedSentences.flatMap(extractNPs)
    .filter((p) => normCorpus.includes(norm(p)));
  const verbPhrases = taggedSentences.flatMap(extractVPs)
    .filter((p) => normCorpus.includes(norm(p)));
  if (!nounPhrases.length || !verbPhrases.length) {
    throw new Error("source text yielded no usable phrases");
  }
  const rng = mulberry32(seed);
  const pick = (list) => list[Math.floor(rng() * list.length)];
  const out = [];
  for (let n = 0; n < count; n++) {
    const np = pick(nounPhrases);
    const vp = pick(verbPhrases);
    out.push({ np, vp, sentence: np + " " + vp + "." });
  }
  const rawTopic = (topic || "").trim();
  const title = rawTopic
    ? rawTopic.split(" ").map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(" ")
    : "Generated Text";
  return {
    title,
    sentences: out,
    npCount: nounPhrases.length,
    vpCount: verbPhrases.length
  };
}

function generate(topic, seed, count) {
  const selection = selectCorpus(topic);
  const base = generateFromText(selection.corpus.text, topic, seed, count);
  return {
    ...base,
    corpusKey: selection.corpusKey,
    corpusFile: selection.corpus.file,
    corpusLabel: selection.corpus.label,
    matched: selection.matched
  };
}

/* Parse a DuckDuckGo Instant Answer API response into source text.
 * Mirrors the Python tool's fetch_duckduckgo_instant: the abstract
 * plus related-topic prose. Returns null when nothing usable. */
function parseInstantAnswer(data) {
  const parts = [];
  const abstract = (data.AbstractText || "").trim();
  if (abstract) parts.push(abstract);
  const definition = (data.Definition || "").trim();
  if (definition) parts.push(definition);
  const collect = (node) => {
    if (Array.isArray(node)) { node.forEach(collect); return; }
    if (node && typeof node === "object") {
      if (node.Text && node.Text.length > 40 && node.Text.includes(" ")) {
        parts.push(node.Text);
      }
      (node.Topics || []).forEach(collect);
    }
  };
  collect(data.RelatedTopics || []);
  const text = parts.join(" ");
  if (text.length < 200) return null;
  const source = data.AbstractSource || "DuckDuckGo";
  const url = data.AbstractURL || "";
  return {
    text,
    detail: "abstract source " + source + (url ? " (" + url + ")" : "")
  };
}

/* Parse a Wikipedia API generator-search response (the first hit's
 * plain-text extract) into source text. */
function parseWikipediaSearch(data) {
  const pages = data && data.query && data.query.pages;
  if (!pages) return null;
  for (const page of Object.values(pages)) {
    const extract = (page.extract || "").trim();
    if (extract.length >= 200) {
      const url = "https://en.wikipedia.org/wiki/" +
        encodeURIComponent((page.title || "").replace(/ /g, "_"));
      return {
        text: extract,
        detail: "article \"" + page.title + "\" (" + url + ")"
      };
    }
  }
  return null;
}

/* Fetch source text on ``topic`` from the web, browser routes.
 * DuckDuckGo first (its Instant Answer API is the DuckDuckGo route a
 * browser can fetch; see the header note), then the Wikipedia API.
 * Throws when no route returns usable text. */
async function fetchWebSource(topic) {
  const iaUrl = "https://api.duckduckgo.com/?q=" + encodeURIComponent(topic) +
    "&format=json&no_html=1&skip_disambig=1";
  try {
    const resp = await fetch(iaUrl);
    if (resp.ok) {
      const parsed = parseInstantAnswer(await resp.json());
      if (parsed) {
        return {
          text: parsed.text, kind: "web-ddg",
          name: "DuckDuckGo Instant Answer API", detail: parsed.detail
        };
      }
    }
  } catch (e) { /* DuckDuckGo unreachable from this browser: try Wikipedia */ }
  const wikiUrl = "https://en.wikipedia.org/w/api.php?action=query" +
    "&generator=search&gsrsearch=" + encodeURIComponent(topic) +
    "&gsrlimit=1&prop=extracts&explaintext=1&format=json&origin=*";
  const resp = await fetch(wikiUrl);
  if (resp.ok) {
    const parsed = parseWikipediaSearch(await resp.json());
    if (parsed) {
      return {
        text: parsed.text, kind: "web-wikipedia",
        name: "Wikipedia API", detail: parsed.detail
      };
    }
  }
  throw new Error("no web route returned usable text");
}

/* Generate for the page: bundled corpus for a bundled topic,
 * self-sourced web text for any other topic, bundled default only
 * when the web routes fail. The result names its source. */
async function generateInteractive(topic, seed, count) {
  const selection = selectCorpus(topic);
  if (selection.matched) {
    const r = generate(topic, seed, count);
    return {
      ...r, sourceKind: "bundled",
      sourceName: "the bundled " + r.corpusLabel + " corpus (" +
        r.corpusFile + ")"
    };
  }
  try {
    const web = await fetchWebSource(topic);
    const base = generateFromText(web.text, topic, seed, count);
    return {
      ...base, matched: false, corpusKey: null, corpusFile: null,
      corpusLabel: web.name, sourceKind: web.kind,
      sourceName: web.name + "; " + web.detail,
      fetchedText: web.text
    };
  } catch (e) {
    const r = generate(topic, seed, count);
    return {
      ...r, sourceKind: "fallback",
      sourceName: "the bundled default " + r.corpusLabel + " corpus (" +
        r.corpusFile + ")",
      webError: String(e)
    };
  }
}

/* Node export for the regression checks; harmless in the browser. */
if (typeof module !== "undefined" && module.exports) {
  module.exports = {
    CORPORA, selectCorpus, generate, generateFromText, generateInteractive,
    parseInstantAnswer, parseWikipediaSearch, tokenize, extractNPs,
    extractVPs, norm
  };
}

async function renderGeneration() {
  const topic = document.getElementById("topic").value.trim() || "space exploration";
  const seed = parseInt(document.getElementById("seed").value, 10) || 0;
  const button = document.getElementById("generate-btn");
  const note = document.getElementById("corpus-note");
  button.disabled = true;
  note.textContent = "Sourcing text on \"" + topic + "\"...";
  let result;
  try {
    result = await generateInteractive(topic, seed, 5);
  } finally {
    button.disabled = false;
  }
  /* The sentences live in #gen-sentences, rebuilt on every click, so a
   * Generate click always re-renders the sentences block itself. The
   * note names the source behind this generation, every time. */
  if (result.sourceKind === "bundled") {
    note.textContent = "Topic \"" + topic + "\" selected " +
      result.sourceName + ".";
  } else if (result.sourceKind === "web-ddg") {
    note.textContent = "No bundled corpus matches topic \"" + topic +
      "\", so the page sourced its text from the web: " +
      result.sourceName + ".";
  } else if (result.sourceKind === "web-wikipedia") {
    note.textContent = "No bundled corpus matches topic \"" + topic +
      "\", and DuckDuckGo returned no usable text to this browser, so " +
      "the page sourced its text from the " + result.sourceName +
      ". (The Python tool fetches DuckDuckGo directly.)";
  } else {
    note.textContent = "No bundled corpus matches topic \"" + topic +
      "\" and the web fetch failed from this browser, so " +
      result.sourceName + " was used as the stated fallback.";
  }
  const output = document.getElementById("gen-output");
  let html = "<h3>" + escapeHtml(result.title) + "</h3><p>By Aries Hilton</p>";
  html += "<div id=\"gen-sentences\">";
  for (const s of result.sentences) {
    html += "<p><span class=\"np\">" + escapeHtml(s.np) + "</span> " +
      "<span class=\"vp\">" + escapeHtml(s.vp) + "</span>.</p>";
  }
  html += "</div>";
  html += "<p class=\"small\">" + result.npCount + " noun phrases, " +
    result.vpCount + " verb phrases extracted from the source text; " +
    "seed " + seed + "; every noun phrase and verb phrase above occurs " +
    "in the source text.</p>";
  output.innerHTML = html;
  const sourceLine = document.getElementById("source-line");
  if (sourceLine) {
    sourceLine.textContent = "Source of the text above: " +
      result.sourceName + ". Bundled topics generate from their bundled " +
      "corpus; any other topic is sourced from the web automatically, " +
      "the article's design. The Python tool sources the same way " +
      "(DuckDuckGo HTML search, then its Instant Answer API).";
  }
}

if (typeof document !== "undefined" && document.getElementById("generate-btn")) {
  document.getElementById("generate-btn").addEventListener("click", renderGeneration);
  renderGeneration();
}
