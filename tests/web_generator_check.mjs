/* Regression checks for the browser generator (docs/generator.js).
 *
 * Guards the v1.0.0 defect reported by Aries Hilton on the live demo
 * (Nov 30, 2026): Generate changed the title and the counts but kept
 * rendering space exploration sentences for every topic, because the
 * corpus was hardcoded and the topic never selected one.
 *
 * Checks:
 *   (a) two different topics produce different sentence sets;
 *   (b) two different seeds on one topic produce different selections;
 *   (c) the recorded v1.0.0 space exploration output (seed 7 and 8,
 *       tests/golden_web_v100.json) is unchanged by the fix;
 *   (d) an unmatched topic falls back to the default corpus with
 *       matched=false, never a silent swap;
 *   (e) each embedded corpus matches its corpus/*.txt file.
 *
 * Run: node tests/web_generator_check.mjs
 */

import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..");
const require = createRequire(import.meta.url);
const gen = require(join(root, "docs", "generator.js"));
const golden = JSON.parse(readFileSync(join(here, "golden_web_v100.json"), "utf8"));

let failures = 0;
function check(name, ok, detail) {
  if (ok) {
    console.log("ok   " + name);
  } else {
    failures++;
    console.log("FAIL " + name + (detail ? ": " + detail : ""));
  }
}
const sentences = (r) => r.sentences.map((s) => s.sentence);
const sameSet = (a, b) => JSON.stringify(a) === JSON.stringify(b);

/* (a) topics differ */
const space7 = gen.generate("space exploration", 7, 5);
const music7 = gen.generate("Music Production", 7, 5);
const garden7 = gen.generate("gardening", 7, 5);
check("topics produce different sentence sets (space vs music)",
  !sameSet(sentences(space7), sentences(music7)));
check("topics produce different sentence sets (space vs gardening)",
  !sameSet(sentences(space7), sentences(garden7)));
check("topics produce different sentence sets (music vs gardening)",
  !sameSet(sentences(music7), sentences(garden7)));
check("music topic selects the music corpus",
  music7.matched && music7.corpusKey === "music production");
check("gardening topic selects the gardening corpus",
  garden7.matched && garden7.corpusKey === "gardening");

/* (b) seeds differ on one topic */
const music8 = gen.generate("music production", 8, 5);
check("seeds 7 and 8 differ on the music corpus",
  !sameSet(sentences(music7), sentences(music8)));
const space8 = gen.generate("space exploration", 8, 5);
check("seeds 7 and 8 differ on the space corpus",
  !sameSet(sentences(space7), sentences(space8)));

/* (c) v1.0.0 recorded space output unchanged */
check("space seed 7 sentences match the v1.0.0 golden output",
  sameSet(sentences(space7), golden.space_seed7),
  JSON.stringify(sentences(space7)));
check("space seed 8 sentences match the v1.0.0 golden output",
  sameSet(sentences(space8), golden.space_seed8));
check("space phrase counts match v1.0.0 (64 NP, 29 VP)",
  space7.npCount === golden.space_np_count && space7.vpCount === golden.space_vp_count,
  "got " + space7.npCount + " NP, " + space7.vpCount + " VP");

/* (d) fallback is explicit */
const fallback = gen.generate("underwater basket weaving", 7, 5);
check("unmatched topic reports matched=false", fallback.matched === false);
check("unmatched topic falls back to the default corpus",
  fallback.corpusKey === "space exploration");
check("unmatched topic still renders the default corpus sentences",
  sameSet(sentences(fallback), golden.space_seed7));

/* (f) web self-sourcing: an unmatched topic fetches DuckDuckGo.
 * The fetch is stubbed with the real recorded Instant Answer response
 * for "jazz drumming" (tests/ddg_ia_jazz.json, fetched live from
 * api.duckduckgo.com on Nov 30, 2026); parsing, phrase extraction,
 * generation, and traceability all run for real. */
const iaFixture = JSON.parse(readFileSync(join(here, "ddg_ia_jazz.json"), "utf8"));
const iaParsed = gen.parseInstantAnswer(iaFixture);
check("recorded DuckDuckGo response parses to source text",
  !!iaParsed && iaParsed.text.includes("Jazz drumming is the art"));
check("recorded DuckDuckGo detail names the abstract source",
  !!iaParsed && iaParsed.detail.includes("Wikipedia") &&
  iaParsed.detail.includes("https://en.wikipedia.org/wiki/Jazz_drumming"));

const realFetch = globalThis.fetch;
globalThis.fetch = async (url) => {
  if (String(url).includes("api.duckduckgo.com")) {
    return { ok: true, json: async () => iaFixture };
  }
  throw new Error("unexpected fetch " + url);
};
const web = await gen.generateInteractive("jazz drumming", 7, 5);
check("unmatched topic sources from DuckDuckGo in the browser port",
  web.sourceKind === "web-ddg", web.sourceKind);
check("web generation differs from the bundled space output",
  !sameSet(sentences(web), sentences(space7)));
check("web sentences are traceable to the fetched text",
  web.sentences.every((s) =>
    gen.norm(iaParsed.text).includes(gen.norm(s.np)) &&
    gen.norm(iaParsed.text).includes(gen.norm(s.vp))));

/* Wikipedia fallback parses a search response. */
const wikiParsed = gen.parseWikipediaSearch({
  query: { pages: { "123": { title: "Jazz drumming",
    extract: "Jazz drumming is the art of playing percussion in jazz " +
      "styles from Dixieland to fusion. Drummers keep time with the " +
      "ride cymbal and answer the horns with syncopated accents while " +
      "the bass walks beneath them, and every soloist listens for the " +
      " drummer's accents before launching into a chorus." } } }
});
check("Wikipedia search response parses to source text",
  !!wikiParsed && wikiParsed.text.includes("ride cymbal") &&
  wikiParsed.detail.includes("Jazz drumming"));

/* Total web failure falls back explicitly, never silently. */
globalThis.fetch = async () => { throw new Error("network down"); };
const dead = await gen.generateInteractive("jazz drumming", 7, 5);
check("failed web fetch falls back with sourceKind=fallback",
  dead.sourceKind === "fallback", dead.sourceKind);
check("fallback renders the default corpus sentences",
  sameSet(sentences(dead), golden.space_seed7));
globalThis.fetch = realFetch;

/* (e) embedded corpora match corpus/*.txt (whitespace-normalized) */
const normText = (t) => t.replace(/\s+/g, " ").trim();
for (const [key, corpus] of Object.entries(gen.CORPORA)) {
  const fileText = readFileSync(join(root, corpus.file), "utf8");
  check("embedded corpus matches " + corpus.file,
    normText(fileText) === normText(corpus.text));
}

/* Every corpus yields a usable phrase inventory. */
for (const [key, corpus] of Object.entries(gen.CORPORA)) {
  const r = gen.generate(key, 7, 5);
  check(key + " corpus yields >= 20 noun phrases and >= 10 verb phrases",
    r.npCount >= 20 && r.vpCount >= 10,
    "got " + r.npCount + " NP, " + r.vpCount + " VP");
}

if (failures) {
  console.log(failures + " web generator check(s) FAILED");
  process.exit(1);
}
console.log("All web generator checks passed.");
