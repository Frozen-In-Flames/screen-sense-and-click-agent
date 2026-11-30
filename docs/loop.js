/* One continuous run of the article's chain, on this page.
 *
 * Steps, in order:
 *   1. Language: generate sentences on the topic typed above, using
 *      this page's generator (the browser port of the NLTK phrase
 *      recombination). A bundled topic uses its bundled corpus; any
 *      other topic is sourced from the web (generateInteractive).
 *   2. Goals: two goal statements are parsed by the same phrase
 *      machinery (tokenize, tag, NP/VP extraction), their shared noun
 *      phrase is found, and the execution order is derived from the
 *      goal graph: the goal that targets the shared phrase runs
 *      before the goal that names it as context.
 *   3. Sense and locate: the recorded values from the Python tool
 *      (this static page carries no OCR engine), labeled as recorded.
 *   4. Move and click: a page cursor travels to the located word over
 *      0.5 seconds with the article's easeInOutQuad tween and clicks
 *      it, dispatching a real click event through the page's own
 *      event path, the same synthetic input path browser automation
 *      uses (CDP Input events in a real browser; see the repo's
 *      Python browser driver and goal mode). The cursor is a page
 *      element: this does not move the visitor's physical mouse.
 */

(function () {
  var DURATION_MS = 500; /* the article's 0.5 second move */
  /* "Settings" box on the 800x400 canned screen: (62, 85, 130, 27),
   * center (127, 98), as percentages of the screen wrap. */
  var TARGET = { leftPct: (62 + 130 / 2) / 800 * 100, topPct: (85 + 27 / 2) / 400 * 100 };
  var START = { leftPct: 58, topPct: 68 };
  var GOAL_STATEMENTS = [
    "click the save button in the settings panel",
    "open the settings panel"
  ];

  function easeInOutQuad(t) {
    return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
  }

  function esc(text) {
    return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function normPhrase(text) {
    return text.toLowerCase().replace(/\s+/g, " ").trim();
  }

  /* Parse goals with the same extractor the generator uses, find the
   * shared noun phrase, and derive the order: the goal whose primary
   * (first) noun phrase is the shared one runs first. */
  function planGoals(statements) {
    var parsed = statements.map(function (statement) {
      var tagged = tokenize(statement)[0];
      return {
        statement: statement,
        nps: extractNPs(tagged).map(normPhrase),
        vps: extractVPs(tagged).map(normPhrase)
      };
    });
    var order = parsed.map(function (_, i) { return i; });
    var shared = null;
    if (parsed.length === 2) {
      shared = parsed[0].nps.filter(function (np) {
        return parsed[1].nps.indexOf(np) !== -1;
      })[0] || null;
      if (shared) {
        var producer = parsed.findIndex(function (g) { return g.nps[0] === shared; });
        var consumer = 1 - producer;
        if (producer !== -1 && parsed[consumer].nps[0] !== shared) {
          order = [producer, consumer];
        }
      }
    }
    return { parsed: parsed, shared: shared, order: order };
  }

  var wrap = document.getElementById("screen-wrap");
  var cursor = document.getElementById("loop-cursor");
  var bbox = document.getElementById("loop-bbox");
  var button = document.getElementById("run-loop-btn");
  var status = document.getElementById("loop-status");
  var log = document.getElementById("loop-log");
  var languageBox = document.getElementById("chain-language");
  var goalsBox = document.getElementById("chain-goals");
  if (!wrap || !cursor || !bbox || !button) return;

  function addLog(text) {
    var li = document.createElement("li");
    li.textContent = text;
    log.appendChild(li);
  }

  function setCursor(leftPct, topPct) {
    cursor.style.left = leftPct + "%";
    cursor.style.top = topPct + "%";
  }

  bbox.addEventListener("click", function () {
    bbox.classList.add("clicked");
    var ripple = document.createElement("span");
    ripple.className = "click-ripple";
    ripple.style.left = TARGET.leftPct + "%";
    ripple.style.top = TARGET.topPct + "%";
    wrap.appendChild(ripple);
    window.setTimeout(function () { ripple.remove(); }, 900);
    status.textContent = "Loop complete: the click landed on \"Settings\" " +
      "at (127, 98), left button, 1 click, and the target received it.";
    addLog("8. click: left button, 1 click, received by the target element. " +
      "The chain is closed: topic in, language out, screen sensed, goal " +
      "acted on.");
  });

  var running = false;
  button.addEventListener("click", async function () {
    if (running) return;
    running = true;
    button.disabled = true;
    bbox.classList.remove("clicked");
    log.innerHTML = "";
    status.textContent = "Running the whole loop...";

    /* 1. Language: bundled corpus for a bundled topic, web-sourced
     * text for any other topic, the article's self-sourcing design. */
    var topic = document.getElementById("chain-topic").value.trim() || "space exploration";
    var generated = await generateInteractive(topic, 7, 5);
    var langHtml = "<h3>Language: " + esc(generated.title) + "</h3>" +
      "<p class=\"small\">Topic \"" + esc(topic) + "\": source is " +
      esc(generated.sourceName) + ".</p>";
    generated.sentences.forEach(function (s) {
      langHtml += "<p><span class=\"np\">" + esc(s.np) + "</span> " +
        "<span class=\"vp\">" + esc(s.vp) + "</span>.</p>";
    });
    languageBox.innerHTML = langHtml;
    addLog("1. language: generated 5 sentences on \"" + topic + "\" from " +
      generated.sourceName + ".");

    /* 2. Goals and the goal graph. */
    var plan = planGoals(GOAL_STATEMENTS);
    var goalsHtml = "<h3>Goals, parsed by the same phrase machinery</h3>";
    plan.parsed.forEach(function (g, i) {
      goalsHtml += "<p class=\"small\">Given #" + (i + 1) + ": \"" +
        esc(g.statement) + "\"<br>noun phrases: " +
        g.nps.map(function (p) { return "\"" + esc(p) + "\""; }).join(", ") +
        "<br>verb phrases: " +
        g.vps.map(function (p) { return "\"" + esc(p) + "\""; }).join(", ") +
        "</p>";
    });
    if (plan.shared) {
      goalsHtml += "<p class=\"small\">Shared noun phrase: \"" +
        esc(plan.shared) + "\". Derived order: " +
        plan.order.map(function (i) {
          return "\"" + esc(plan.parsed[i].statement) + "\"";
        }).join(", then ") +
        ". The goal that opens what the other goal needs runs first, " +
        "whatever order they were given in.</p>";
    }
    goalsBox.innerHTML = goalsHtml;
    addLog("2. goals: parsed both statements; shared noun phrase \"" +
      (plan.shared || "none") + "\"; derived order " +
      plan.order.map(function (i) { return "#" + (i + 1); }).join(" then ") + ".");

    /* 3. Sense and locate (recorded values, labeled). */
    addLog("3-4. sense: canned screen in this page; OCR read 6 words " +
      "(recorded run of the Python tool).");
    addLog("5. find: best match \"Settings\" at box (62, 85, 130, 27), " +
      "confidence 96.0 (recorded).");
    addLog("6. locate: template at (62, 85), score 1.0000, threshold 0.9 " +
      "(recorded).");
    addLog("7. move: cursor traveling to (127, 98) over 0.5 s, easeInOutQuad.");

    /* 4. Move and click, live. */
    cursor.style.display = "block";
    setCursor(START.leftPct, START.topPct);
    var startTime = null;
    function frame(now) {
      if (startTime === null) startTime = now;
      var t = Math.min((now - startTime) / DURATION_MS, 1);
      var e = easeInOutQuad(t);
      setCursor(
        START.leftPct + (TARGET.leftPct - START.leftPct) * e,
        START.topPct + (TARGET.topPct - START.topPct) * e
      );
      if (t < 1) {
        window.requestAnimationFrame(frame);
      } else {
        bbox.dispatchEvent(new MouseEvent("click", { bubbles: true }));
        running = false;
        button.disabled = false;
      }
    }
    window.requestAnimationFrame(frame);
  });
})();
