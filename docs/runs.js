/* Renders the application's recorded runs from the record files in
 * this directory: recorded_run.json, web_run.json, browser_run.json,
 * goal_run.json. These files are byte-identical copies of the repo's
 * results/*.json (scripts/reproduce.py checks the copies against the
 * originals), so every value rendered here comes from a recorded run
 * of the Python tool, not from hand-typed summary copy.
 */

(function () {
  function esc(text) {
    return String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function box(b) {
    if (!b) return "none";
    return "(" + b.x + ", " + b.y + ", " + b.width + ", " + b.height + ")";
  }

  async function load(name) {
    const resp = await fetch(name);
    if (!resp.ok) throw new Error(name + ": " + resp.status);
    return resp.json();
  }

  function stepsTable(steps) {
    let html = "<table class=\"steps\"><tr><th>Step</th><th>Goal</th>" +
      "<th>Action</th><th>Observed</th><th>Verified</th></tr>";
    for (const s of steps) {
      html += "<tr><td>" + esc(s.step) +
        (s.attempt ? " (attempt " + s.attempt + ")" : "") + "</td><td>" +
        (s.goal === null || s.goal === undefined ? "" : "#" + (s.goal + 1)) +
        "</td><td>" + esc(s.action || "") + "</td><td>" +
        esc(s.observed || "") + "</td><td>" +
        (s.verified === null || s.verified === undefined
          ? "" : (s.verified ? "yes" : "NO")) + "</td></tr>";
    }
    return html + "</table>";
  }

  function provenanceList(record) {
    let html = "";
    for (const p of record.provenance || []) {
      html += "<p><span class=\"np\">" + esc(p.noun_phrase) + "</span> " +
        "<span class=\"vp\">" + esc(p.verb_phrase) + "</span>.</p>";
    }
    return html;
  }

  function renderRecorded(rec) {
    const g = rec.generator;
    const genMount = document.getElementById("record-generate");
    if (genMount) {
      let html = "<p class=\"small\">Recorded: <code>" + esc(g.command) +
        "</code><br>Source: " + esc(g.source) + "; " +
        g.noun_phrase_count + " noun phrases, " + g.verb_phrase_count +
        " verb phrases; traceable: " + g.traceable + ".</p>";
      html += provenanceList(g);
      genMount.innerHTML = html;
    }
    const loop = rec.loop;
    const senseMount = document.getElementById("record-sense");
    if (senseMount) {
      senseMount.innerHTML = "<p class=\"small\">Recorded: <code>" +
        esc(loop.command) + "</code><br>Image " + esc(loop.image) +
        " (" + loop.image_size[0] + " by " + loop.image_size[1] +
        "); OCR read " + loop.ocr_word_count + " words: " +
        loop.ocr_words.map(esc).join(", ") + ". Criterion \"" +
        esc(loop.criterion) + "\" matched at box " + box(loop.match) +
        ", confidence " + loop.match.confidence + ".</p>";
    }
    const actMount = document.getElementById("record-act");
    if (actMount) {
      let html = "<p class=\"small\">Located at " + box(loop.located) +
        ", score " + loop.located.score.toFixed(4) + " (threshold " +
        loop.threshold + "). Would move to (" + loop.would_move_to +
        ") over " + loop.move_duration_s + " s and click (" +
        loop.would_click_at + "), " + loop.click_button + " button, " +
        loop.clicks + " click. Clicked: " + loop.clicked +
        " (dry run).</p><ol class=\"small\">";
      for (const step of loop.steps) html += "<li>" + esc(step) + "</li>";
      actMount.innerHTML = html + "</ol>";
    }
  }

  function renderWeb(web) {
    const mount = document.getElementById("record-web");
    if (!mount) return;
    let html = "<p class=\"small\">Recorded: <code>" + esc(web.command) +
      "</code><br>Topic \"" + esc(web.topic) + "\" has no bundled " +
      "corpus, so the tool sourced its text from the web.<br>Source: " +
      esc(web.source) + "<br>" + web.noun_phrase_count +
      " noun phrases, " + web.verb_phrase_count +
      " verb phrases extracted from the fetched text; traceable: " +
      web.traceable + ".</p>";
    html += provenanceList(web);
    html += "<details><summary>The fetched source text, as recorded" +
      "</summary><pre class=\"ocr\">" + esc(web.fetched_text) +
      "</pre></details>";
    mount.innerHTML = html;
  }

  function renderBrowserRun(label, run) {
    let html = "<h4>" + esc(label) + "</h4>";
    html += "<p class=\"small\">Match " + box(run.match) +
      " (text \"" + esc(run.match.text) + "\", confidence " +
      run.match.confidence + "); located " + box(run.located) +
      ", score " + run.located.score.toFixed(4) + ". Clicked: " +
      run.clicked + "; page clicks recorded by the page itself: " +
      JSON.stringify(run.page_clicks) + "; element at the click point: " +
      esc(run.element_at_point || "none") + ".</p><ol class=\"small\">";
    for (const step of run.steps) html += "<li>" + esc(step) + "</li>";
    html += "</ol><details><summary>Full OCR text of the page, as " +
      "recorded (" + run.ocr_text.split(/\s+/).length +
      " words)</summary><pre class=\"ocr\">" + esc(run.ocr_text) +
      "</pre></details>";
    return html;
  }

  function renderBrowser(rec) {
    const mount = document.getElementById("record-browse");
    if (!mount) return;
    mount.innerHTML = "<p class=\"small\">Recorded against " +
      esc(rec.target) + ", criterion \"" + esc(rec.criterion) +
      "\".</p>" + renderBrowserRun("Dry run", rec.dry_run) +
      renderBrowserRun("Click run", rec.click_run);
  }

  function renderGoal(rec) {
    const mount = document.getElementById("record-goal");
    if (!mount) return;
    let html = "<p class=\"small\">Recorded against " + esc(rec.target) +
      " (page served locally), execute: " + rec.execute + ".</p>";
    html += "<h4>The goals, as parsed</h4>";
    rec.goals.forEach(function (g, i) {
      html += "<p class=\"small\">Given #" + (i + 1) + ": \"" +
        esc(g.statement) + "\"<br>noun phrases: " +
        g.noun_phrases.map(function (p) { return "\"" + esc(p) + "\""; })
          .join(", ") +
        "<br>verb phrases: " +
        g.verb_phrases.map(function (p) { return "\"" + esc(p) + "\""; })
          .join(", ") +
        "<br>criterion: \"" + esc(g.criterion) + "\"; expect after " +
        "click: \"" + esc(g.expect) + "\"</p>";
    });
    html += "<h4>The goal graph and the derived order</h4>";
    for (const e of rec.graph.edges) {
      html += "<p class=\"small\">Edge: goal #" + (e.before + 1) +
        " runs before goal #" + (e.after + 1) + ": " + esc(e.reason) +
        " (shared noun phrase \"" + esc(e.shared) + "\").</p>";
    }
    html += "<p class=\"small\">Derived execution order: " +
      rec.order.map(function (i) { return "#" + (i + 1); }).join(", then ") +
      ". Success: " + rec.success + ".</p>";
    if (rec.generated) {
      html += "<h4>The language step of this run</h4>" +
        "<p class=\"small\">Topic \"" + esc(rec.topic) + "\"; source: " +
        esc(rec.generated.source) + "; traceable: " +
        rec.generated.traceable + ".</p>";
      for (const s of rec.generated.sentences) {
        html += "<p>" + esc(s) + "</p>";
      }
    }
    html += "<h4>Every step, as recorded</h4>" + stepsTable(rec.steps);
    mount.innerHTML = html;
  }

  async function main() {
    const jobs = [
      ["recorded_run.json", renderRecorded],
      ["web_run.json", renderWeb],
      ["browser_run.json", renderBrowser],
      ["goal_run.json", renderGoal]
    ];
    for (const [name, render] of jobs) {
      try {
        render(await load(name));
      } catch (e) {
        const mounts = document.querySelectorAll("[data-record='" + name + "']");
        mounts.forEach(function (m) {
          m.innerHTML = "<p class=\"small\">The recorded run (" + name +
            ") could not be loaded here; it is in the repo under " +
            "results/.</p>";
        });
      }
    }
  }

  main();
})();
