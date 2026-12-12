const test = require("node:test");
const assert = require("node:assert/strict");
const { JSDOM, VirtualConsole } = require("jsdom");
const fs = require("node:fs");
const path = require("node:path");
const root = path.resolve(__dirname, "../dist");
const slug =
  "2026-12-10-ai-models-know-more-than-they-say-a-field-guide-to-testing";
const article = `a/${slug}.html`;

async function page(file, { hash = "", storage = {}, reduced = false } = {}) {
  const errors = [],
    console = new VirtualConsole();
  console.on("jsdomError", (e) => errors.push(e));
  // Outside-only scripts never fetch remote resources or follow links.
  const dom = new JSDOM(fs.readFileSync(path.join(root, file), "utf8"), {
    url: `https://vikramlc.github.io/lucid/${file}${hash}`,
    runScripts: "outside-only",
    pretendToBeVisual: true,
    virtualConsole: console,
  });
  const w = dom.window;
  w.matchMedia = () => ({ matches: reduced, addEventListener() {} });
  w.Element.prototype.scrollIntoView = () => {};
  let animationCount = 0;
  w.Element.prototype.animate = () => {
    animationCount++;
    return { cancel() {} };
  };
  for (const [key, value] of Object.entries(storage))
    w.localStorage.setItem(`lucid:${key}`, JSON.stringify(value));
  const bootstrap = [...w.document.scripts].find(
    (s) => !s.src && s.textContent.includes("dataset[k]"),
  );
  if (bootstrap) w.eval(bootstrap.textContent);
  for (const script of ["labs.js", "app.js"])
    w.eval(fs.readFileSync(path.join(root, "static", script), "utf8"));
  await Promise.resolve();
  const $ = (s) => w.document.querySelector(s);
  return {
    w,
    $,
    errors,
    animations: () => animationCount,
    close: () => dom.window.close(),
  };
}

test("existing saved items survive and removing the last saved card updates the list", async () => {
  const p = await page("index.html", {
    hash: "#saved",
    storage: { saved: [slug], read: [slug] },
  });
  try {
    assert.equal(p.$("#feed .save").textContent, "Saved ✓");
    assert.equal(p.$("[data-discovery-intro]").hidden, true);
    assert.equal(p.$("#feed .read-label").textContent, "Marked as read");
    p.$("#feed .save").click();
    assert.equal(p.$("#feed .article-card"), null);
    assert.match(p.$("#feed").textContent, /A home for your next good idea/);
    assert.equal(p.w.document.activeElement.id, "library-title");
    assert.deepEqual(JSON.parse(p.w.localStorage.getItem("lucid:saved")), []);
    assert.deepEqual(p.errors, []);
  } finally {
    p.close();
  }
});

test("search and every topic option work, and empty results can be cleared", async () => {
  const p = await page("index.html");
  try {
    const total = p.w.document.querySelectorAll("#feed .article-card").length;
    p.$("#q").value = "something-that-is-not-a-paper";
    p.$("#q").dispatchEvent(new p.w.Event("input"));
    assert.equal(
      p.w.document.querySelectorAll("#feed .article-card").length,
      0,
    );
    p.$("[data-clear-filters]").click();
    assert.equal(
      p.w.document.querySelectorAll("#feed .article-card").length,
      total,
    );
    const topic = p.$("#all-topics");
    topic.value = topic.options[topic.options.length - 1].value;
    topic.dispatchEvent(new p.w.Event("change"));
    assert.ok(p.w.document.querySelectorAll("#feed .article-card").length > 0);
    assert.ok(
      [...p.w.document.querySelectorAll("#feed .save")].every((b) =>
        b.dataset.tags.includes(topic.value),
      ),
    );
    assert.deepEqual(p.errors, []);
  } finally {
    p.close();
  }
});

test("corrupt preference shapes do not break the page", async () => {
  const p = await page("index.html", {
    storage: { saved: {}, read: 42, affinity: "oops", sort: "invalid" },
  });
  try {
    assert.equal(p.$("#sort").value, "date");
    assert.ok(p.$("#feed .article-card"));
    assert.deepEqual(p.errors, []);
  } finally {
    p.close();
  }
});

test("article links reveal the correct reading mode without marking it read", async () => {
  const p = await page(article, { hash: "#limits" });
  try {
    assert.equal(p.$("#limits").hidden, false);
    assert.equal(p.$("#tldr").hidden, true);
    assert.equal(
      p.$('[data-mode="understand"]').getAttribute("aria-pressed"),
      "true",
    );
    assert.equal(p.w.localStorage.getItem("lucid:read"), null);
    p.$('[data-mode="practice"]').click();
    assert.equal(p.$("#mini-labs").hidden, false);
    assert.equal(p.$("#quiz").hidden, false);
    p.$('[data-mode="brief"]').click();
    assert.equal(p.$("#tldr").hidden, false);
    assert.equal(p.$("#quiz").hidden, true);
    p.$(".mark-read").click();
    assert.deepEqual(JSON.parse(p.w.localStorage.getItem("lucid:read")), [
      slug,
    ]);
    p.$(".mark-read").click();
    assert.deepEqual(JSON.parse(p.w.localStorage.getItem("lucid:read")), []);
    assert.deepEqual(p.errors, []);
  } finally {
    p.close();
  }
});

test("Evidence lens supports deep links and changes the displayed support", async () => {
  const p = await page("evidence.html", {
    hash: `#claim-${slug}-recovery-versus-use`,
  });
  try {
    const panel = p.$(`#claim-${slug}-recovery-versus-use`);
    assert.equal(panel.hidden, false);
    const lens = panel.closest("[data-evidence-lens]"),
      buttons = lens.querySelectorAll("button");
    buttons[0].click();
    assert.equal(panel.hidden, true);
    assert.equal(buttons[0].getAttribute("aria-pressed"), "true");
    assert.ok(
      lens
        .querySelector("[data-evidence-panel]:not([hidden]) a")
        .href.includes("#S1.p1.1"),
    );
    assert.deepEqual(p.errors, []);
  } finally {
    p.close();
  }
});

test("mini lab controls change results, reset accurately and persist completion", async () => {
  const p = await page("labs.html");
  let saved;
  try {
    p.$("#ranking-penalty").value = "1";
    p.$("#ranking-penalty").dispatchEvent(new p.w.Event("input"));
    assert.equal(p.$("#ranking-results li").dataset.document, "concise");
    p.$('[data-lab-reset="ranking"]').click();
    assert.equal(p.$("#ranking-results li").dataset.document, "repeated");
    p.$("#decision-threshold").value = "1";
    p.$("#decision-threshold").dispatchEvent(new p.w.Event("input"));
    assert.equal(p.$("#lab-precision").textContent, "N/A");
    assert.match(p.$("#threshold-explanation").textContent, /undefined/);
    p.$('[data-lab-reset="threshold"]').click();
    assert.equal(p.$("#lab-precision").textContent, "60%");
    p.$('[data-lab-complete="ranking"]').click();
    saved = JSON.parse(p.w.localStorage.getItem("lucid:labs-completed"));
    assert.match(p.$("#lab-progress").textContent, /1 of 2/);
    assert.deepEqual(p.errors, []);
  } finally {
    p.close();
  }
  const next = await page("labs.html", {
    storage: { "labs-completed": saved },
  });
  try {
    assert.equal(next.$('[data-lab-complete="ranking"]').checked, true);
  } finally {
    next.close();
  }
});

test("OS and saved reduced-motion settings suppress animation; theme persists", async () => {
  for (const options of [{ reduced: true }, { storage: { motion: "off" } }]) {
    const p = await page("index.html", options);
    try {
      p.$("#feed .save").click();
      assert.equal(p.animations(), 0);
      assert.equal(p.$("#motion-toggle").getAttribute("aria-pressed"), "true");
      p.$("#theme").value = "dark";
      p.$("#theme").dispatchEvent(new p.w.Event("change"));
      assert.equal(p.w.document.documentElement.dataset.theme, "dark");
      assert.equal(JSON.parse(p.w.localStorage.getItem("lucid:theme")), "dark");
      assert.deepEqual(p.errors, []);
    } finally {
      p.close();
    }
  }
});

test("quiz has text feedback and reveals its explanation", async () => {
  const p = await page(article, { hash: "#quiz" });
  try {
    const q = p.$(".q"),
      answer = q.querySelector(`[data-i="${q.dataset.answer}"]`);
    answer.click();
    assert.equal(q.querySelector(".explain").hidden, false);
    assert.match(q.querySelector(".explain").textContent, /^Correct/);
    assert.match(p.$("#quizscore").textContent, /1 correct/);
    assert.deepEqual(p.errors, []);
  } finally {
    p.close();
  }
});

test("all public pages initialize without script exceptions", async () => {
  const pages = [
    "index.html",
    "evidence.html",
    "labs.html",
    "radar.html",
    "weekly.html",
    "about.html",
    ...fs.readdirSync(path.join(root, "a")).map((f) => "a/" + f),
  ];
  for (const file of pages) {
    const p = await page(file);
    try {
      assert.deepEqual(p.errors, [], file);
    } finally {
      p.close();
    }
  }
});
