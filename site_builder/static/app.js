(() => {
  "use strict";
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const esc = (s) =>
    String(s ?? "").replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[c],
    );
  const store = {
    get(k, fallback) {
      try {
        return JSON.parse(localStorage.getItem("lucid:" + k)) ?? fallback;
      } catch {
        return fallback;
      }
    },
    set(k, value) {
      try {
        localStorage.setItem("lucid:" + k, JSON.stringify(value));
      } catch {
        /* Storage may be unavailable. */
      }
    },
    strings(k) {
      const value = this.get(k, []);
      return Array.isArray(value)
        ? value.filter((x) => typeof x === "string")
        : [];
    },
  };
  const saved = new Set(store.strings("saved")),
    read = new Set(store.strings("read"));
  const rawAffinity = store.get("affinity", {});
  const affinity = Object.fromEntries(
    Object.entries(
      rawAffinity &&
        typeof rawAffinity === "object" &&
        !Array.isArray(rawAffinity)
        ? rawAffinity
        : {},
    ).filter(([, v]) => typeof v === "number" && Number.isFinite(v)),
  );
  const root = document.documentElement;
  const motionQuery = window.matchMedia?.("(prefers-reduced-motion: reduce)");
  const reduced = () => motionQuery?.matches || root.dataset.motion === "off";
  function animate(el, frames, duration = 260) {
    if (!el?.animate || reduced()) return;
    el.getAnimations?.().forEach((a) => a.cancel());
    el.animate(frames, { duration, easing: "cubic-bezier(.22,1,.36,1)" });
  }
  const reveal = (el) =>
    animate(el, [
      { opacity: 0.25, transform: "translateY(8px)" },
      { opacity: 1, transform: "translateY(0)" },
    ]);
  let toastTimer;
  function notify(message) {
    const box = $("#notice");
    if (!box) return;
    clearTimeout(toastTimer);
    box.textContent = message;
    box.classList.add("show");
    toastTimer = setTimeout(() => box.classList.remove("show"), 2500);
  }

  // Appearance is available on every page; the OS motion preference always wins.
  const prefs = $("[data-preferences]");
  if (prefs) {
    prefs.hidden = false;
    const theme = $("#theme"),
      motion = $("#motion-toggle");
    theme.value = ["light", "dark"].includes(root.dataset.theme)
      ? root.dataset.theme
      : "auto";
    theme.addEventListener("change", () => {
      if (theme.value === "auto") delete root.dataset.theme;
      else root.dataset.theme = theme.value;
      store.set("theme", theme.value);
    });
    function syncMotion() {
      motion.setAttribute("aria-pressed", String(Boolean(reduced())));
      motion.textContent = motionQuery?.matches
        ? "Motion reduced by device"
        : "Reduce motion";
      motion.disabled = Boolean(motionQuery?.matches);
      if (reduced()) {
        document.getAnimations?.().forEach((a) => a.cancel());
        stopWalkthrough();
      }
    }
    motion.addEventListener("click", () => {
      if (root.dataset.motion === "off") delete root.dataset.motion;
      else root.dataset.motion = "off";
      store.set("motion", root.dataset.motion || "auto");
      syncMotion();
    });
    motionQuery?.addEventListener?.("change", syncMotion);
    // Run after the walkthrough state has been initialized below.
    queueMicrotask(syncMotion);
  }

  function syncSaves() {
    $$("button.save").forEach((b) => {
      b.hidden = false;
      const on = saved.has(b.dataset.slug);
      b.setAttribute("aria-pressed", String(on));
      b.textContent = on ? "Saved ✓" : "Save";
      b.setAttribute(
        "aria-label",
        `${on ? "Unsave" : "Save"} ${b.dataset.title || "article"}`,
      );
    });
    $$("[data-saved-count]").forEach((el) => {
      el.textContent = saved.size ? String(saved.size) : "";
    });
  }
  let renderFeed = null;
  document.addEventListener("click", (e) => {
    const b = e.target.closest("button.save");
    if (!b) return;
    const slug = b.dataset.slug,
      on = !saved.has(slug);
    if (on) saved.add(slug);
    else saved.delete(slug);
    store.set("saved", [...saved]);
    if (on) {
      (b.dataset.tags || document.body.dataset.tags || "")
        .split(",")
        .filter(Boolean)
        .forEach((t) => {
          affinity[t] = (affinity[t] || 0) + 2;
        });
      store.set("affinity", affinity);
    }
    syncSaves();
    notify(on ? "Saved in this browser" : "Removed from saved");
    animate(
      b,
      [
        { transform: "scale(.94)" },
        { transform: "scale(1.05)" },
        { transform: "scale(1)" },
      ],
      220,
    );
    if (renderFeed && location.hash === "#saved") {
      const oldIndex = $$("button.save", $("#feed")).indexOf(b);
      renderFeed();
      const remaining = $$("button.save", $("#feed"));
      (
        remaining[Math.min(oldIndex, remaining.length - 1)] ||
        $("#library-title")
      ).focus();
    }
  });

  const data = $("#data");
  if (data) {
    const items = JSON.parse(data.textContent),
      feed = $("#feed");
    $(".feed-controls").hidden = false;
    $("#library-title").tabIndex = -1;
    const sorts = ["date", "buzz", "pub", "quick", "foryou"];
    const st = {
      q: "",
      tag: "",
      level: "",
      kind: "",
      build: false,
      unread: false,
      sort: store.get("sort", "date"),
    };
    if (!sorts.includes(st.sort)) st.sort = "date";
    $("#sort").value = st.sort;
    const personal = (a) =>
      a.tags.reduce((sum, t) => sum + (affinity[t] || 0), 0) + a.score / 10;
    function resetFilters() {
      Object.assign(st, {
        q: "",
        tag: "",
        level: "",
        kind: "",
        build: false,
        unread: false,
      });
      $("#q").value = "";
      $("#all-topics").value = "";
      $("#buildonly").checked = false;
      $("#unread").checked = false;
      ["tags", "level", "kind"].forEach((id) =>
        $$(`#${id} button`).forEach((b, i) =>
          b.setAttribute("aria-pressed", String(i === 0)),
        ),
      );
      renderFeed();
      $("#q").focus();
    }
    function syncTopic(value) {
      st.tag = value;
      $("#all-topics").value = value;
      $$("#tags button").forEach((b) =>
        b.setAttribute("aria-pressed", String(b.dataset.tag === value)),
      );
    }
    const card = (a) =>
      `<article class="article-card"><p class="kicker">${esc(a.tags.slice(0, 2).join(" · "))}${a.kind === "video" ? " · VIDEO" : ""}</p><h3><a href="a/${esc(a.slug)}.html">${esc(a.headline)}</a></h3><p class="one">${esc(a.one)}</p><p class="meta">${esc(a.date)} · ${esc(a.min)} min deep read · ${esc(a.level)}${a.build ? " · Build guide" : ""}</p><div class="card-foot"><span${read.has(a.slug) ? ' class="read-label"' : ""}>${read.has(a.slug) ? "Marked as read" : esc(a.vlabel)}</span><button type="button" class="save" data-slug="${esc(a.slug)}" data-title="${esc(a.headline)}" data-tags="${esc(a.tags.join(","))}" aria-pressed="false">Save</button></div></article>`;
    renderFeed = function () {
      const savedOnly = location.hash === "#saved",
        words = st.q.toLowerCase().trim().split(/\s+/).filter(Boolean);
      $("#savedbar").hidden = !savedOnly;
      $("[data-discovery-intro]").hidden = savedOnly;
      $("#library-title").textContent = savedOnly
        ? "Your saved ideas"
        : "Ideas to explore";
      const savedLink = $("[data-saved-link]"),
        discover = $(".studio-nav a");
      if (savedOnly) {
        savedLink.setAttribute("aria-current", "page");
        discover.removeAttribute("aria-current");
      } else {
        savedLink.removeAttribute("aria-current");
        discover.setAttribute("aria-current", "page");
      }
      const list = items.filter(
        (a) =>
          (!savedOnly || saved.has(a.slug)) &&
          (!st.tag || a.tags.includes(st.tag)) &&
          (!st.level || a.level === st.level) &&
          (!st.kind || a.kind === st.kind) &&
          (!st.build || a.build) &&
          (!st.unread || !read.has(a.slug)) &&
          words.every((w) =>
            `${a.headline} ${a.one} ${a.tldr} ${a.title} ${a.by} ${a.tags.join(" ")}`
              .toLowerCase()
              .includes(w),
          ),
      );
      const by = {
        date: (a, b) => b.date.localeCompare(a.date) || b.score - a.score,
        buzz: (a, b) => b.score - a.score,
        pub: (a, b) => (b.pub || b.date).localeCompare(a.pub || a.date),
        quick: (a, b) => a.min - b.min,
        foryou: (a, b) => personal(b) - personal(a),
      };
      list.sort(by[st.sort]);
      $("#status").textContent =
        `${list.length} explanation${list.length === 1 ? "" : "s"}${st.sort === "foryou" ? " · Based on topics opened and saved in this browser" : ""}`;
      feed.innerHTML = list.length
        ? list.map(card).join("")
        : `<div class="empty"><h3>${savedOnly && !saved.size ? "A home for your next good idea." : "No ideas match those filters."}</h3><p>${savedOnly && !saved.size ? "Save an explanation to keep it here for later." : "Try a broader search or clear your filters."}</p>${savedOnly && !saved.size ? '<a class="btn" href="index.html#library">Explore ideas</a>' : '<button type="button" class="btn" data-clear-filters>Clear filters</button>'}</div>`;
      $("[data-clear-filters]", feed)?.addEventListener("click", resetFilters);
      syncSaves();
    };
    $("#tags").addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (b) {
        syncTopic(b.dataset.tag);
        renderFeed();
      }
    });
    $("#all-topics").addEventListener("change", (e) => {
      syncTopic(e.target.value);
      renderFeed();
    });
    ["level", "kind"].forEach((id) =>
      $(`#${id}`).addEventListener("click", (e) => {
        const b = e.target.closest("button");
        if (!b) return;
        $$(`#${id} button`).forEach((x) =>
          x.setAttribute("aria-pressed", String(x === b)),
        );
        st[id] = b.dataset.v;
        renderFeed();
      }),
    );
    $("#q").addEventListener("input", (e) => {
      st.q = e.target.value;
      renderFeed();
    });
    $("#sort").addEventListener("change", (e) => {
      st.sort = e.target.value;
      store.set("sort", st.sort);
      renderFeed();
    });
    ["buildonly", "unread"].forEach((id) =>
      $(`#${id}`).addEventListener("change", (e) => {
        st[id === "buildonly" ? "build" : id] = e.target.checked;
        renderFeed();
      }),
    );
    $("#clearsaved").addEventListener("click", (e) => {
      e.preventDefault();
      location.hash = "library";
    });
    window.addEventListener("hashchange", renderFeed);
    document.addEventListener("keydown", (e) => {
      if (
        e.key === "/" &&
        !e.ctrlKey &&
        !e.metaKey &&
        !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName) &&
        !document.activeElement.isContentEditable
      ) {
        e.preventDefault();
        $("#q").focus();
      }
    });
    renderFeed();
  }

  // Source mappings are useful without JavaScript. Enhancement adds claim selection.
  $$("[data-evidence-lens]").forEach((lens) => {
    const panels = $$("[data-evidence-panel]", lens),
      selector = $("[data-evidence-selector]", lens);
    if (!panels.length) return;
    lens.classList.add("is-enhanced");
    selector.hidden = false;
    selector.setAttribute("role", "group");
    const buttons = panels.map((panel, i) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = `${i + 1}. ${$("[data-claim-title]", panel).textContent}`;
      b.setAttribute("aria-controls", panel.id);
      selector.appendChild(b);
      b.addEventListener("click", () => {
        choose(i, true);
        history.replaceState(null, "", "#" + panel.id);
      });
      return b;
    });
    function choose(index, motion = false) {
      panels.forEach((p, i) => {
        p.hidden = i !== index;
        buttons[i].setAttribute("aria-pressed", String(i === index));
      });
      if (motion) reveal(panels[index]);
    }
    function fromHash() {
      const index = panels.findIndex((p) => "#" + p.id === location.hash);
      if (index >= 0) choose(index);
    }
    choose(0);
    fromHash();
    window.addEventListener("hashchange", fromHash);
  });

  const slug = document.body.dataset.slug;
  if (slug) {
    const visited = new Set(store.strings("visited"));
    if (!visited.has(slug)) {
      visited.add(slug);
      store.set("visited", [...visited]);
      (document.body.dataset.tags || "")
        .split(",")
        .filter(Boolean)
        .forEach((t) => {
          affinity[t] = (affinity[t] || 0) + 1;
        });
      store.set("affinity", affinity);
    }
    const controls = $(".reading-controls"),
      modes = $$(".reading-modes button"),
      indicator = $(".mode-indicator");
    controls.hidden = false;
    const groups = $$("[data-reading-group]");
    let mode = "brief";
    function positionIndicator() {
      const active = modes.find((b) => b.dataset.mode === mode);
      indicator.style.width = active.offsetWidth + "px";
      indicator.style.transform = `translateX(${active.offsetLeft - 5}px)`;
    }
    function selectMode(next, motion = false) {
      mode = next;
      groups.forEach((s) => {
        s.hidden = s.dataset.readingGroup !== mode;
      });
      modes.forEach((b) =>
        b.setAttribute("aria-pressed", String(b.dataset.mode === mode)),
      );
      positionIndicator();
      $("#reading-status").textContent = {
        brief: "The main idea and its source context.",
        understand: "The explanation, worked example, results and limitations.",
        practice: "Mini labs, the build guide and a short knowledge check.",
      }[mode];
      if (motion) reveal($(".prose"));
      updateProgress();
    }
    function fromHash() {
      const id = location.hash.slice(1);
      const target = document.getElementById(id);
      const group = target?.closest("[data-reading-group]");
      if (group) selectMode(group.dataset.readingGroup);
      if (target)
        requestAnimationFrame(() =>
          target.scrollIntoView?.({ block: "start" }),
        );
    }
    function updateProgress() {
      const prose = $(".prose"),
        r = prose.getBoundingClientRect();
      const value = Math.min(
        1,
        Math.max(0, -r.top / Math.max(1, r.height - innerHeight)),
      );
      $("#progress").style.width = (value * 100).toFixed(1) + "%";
    }
    modes.forEach((b) =>
      b.addEventListener("click", () => {
        selectMode(b.dataset.mode, true);
        const first = groups.find((s) => s.dataset.readingGroup === mode);
        if (first) history.replaceState(null, "", "#" + first.id);
      }),
    );
    window.addEventListener("resize", positionIndicator);
    window.addEventListener("hashchange", fromHash);
    $$(".toc a, .brief-caveat + a").forEach((link) =>
      link.addEventListener("click", () => {
        const target = document.getElementById(link.hash.slice(1));
        const group = target?.closest("[data-reading-group]");
        if (group) selectMode(group.dataset.readingGroup);
      }),
    );
    window.addEventListener("scroll", updateProgress, { passive: true });
    selectMode("brief");
    fromHash();
    const mark = $(".mark-read");
    function syncRead() {
      const on = read.has(slug);
      mark.setAttribute("aria-pressed", String(on));
      mark.textContent = on ? "Marked as read ✓" : "Mark as read";
    }
    mark.addEventListener("click", () => {
      if (read.has(slug)) read.delete(slug);
      else read.add(slug);
      store.set("read", [...read]);
      syncRead();
    });
    syncRead();
    $$(".codebox").forEach((box) =>
      $(".copy", box).addEventListener("click", async (e) => {
        const b = e.currentTarget;
        try {
          await navigator.clipboard.writeText($("code", box).textContent);
          b.textContent = "Copied ✓";
          notify("Code copied");
        } catch {
          b.textContent = "Select and copy";
          notify("Select the code to copy it manually");
        }
        setTimeout(() => {
          b.textContent = "Copy";
        }, 1800);
      }),
    );
    // Preserve inline glossary definitions for pointer and keyboard readers.
    const terms = $$(".gloss div")
      .map((d) => ({
        term: $("dt", d).textContent.trim(),
        definition: $("dd", d).textContent.trim(),
      }))
      .filter((t) => t.term.length > 2);
    const paragraphs = $$(".prose section:not(#glossary):not(#quiz) p");
    for (const { term, definition } of terms) {
      const needle = term.toLowerCase();
      outer: for (const paragraph of paragraphs) {
        const walker = document.createTreeWalker(
          paragraph,
          NodeFilter.SHOW_TEXT,
          {
            acceptNode: (n) =>
              n.parentElement.closest("code,a,abbr,pre")
                ? NodeFilter.FILTER_REJECT
                : NodeFilter.FILTER_ACCEPT,
          },
        );
        let node;
        while ((node = walker.nextNode())) {
          const text = node.nodeValue.toLowerCase(),
            index = text.indexOf(needle);
          if (
            index < 0 ||
            /[a-z0-9]/i.test(text[index - 1] || "") ||
            /[a-z0-9]/i.test(text[index + needle.length] || "")
          )
            continue;
          const selected = node.splitText(index);
          selected.splitText(term.length);
          const abbr = document.createElement("abbr");
          abbr.className = "term";
          abbr.tabIndex = 0;
          abbr.title = definition;
          abbr.dataset.definition = definition;
          abbr.textContent = selected.nodeValue;
          abbr.setAttribute("aria-label", `${term}: ${definition}`);
          selected.replaceWith(abbr);
          break outer;
        }
      }
    }
    const questions = $$(".quiz .q");
    let answered = 0,
      right = 0;
    questions.forEach((q) =>
      q.addEventListener("click", (e) => {
        const b = e.target.closest(".opt");
        if (!b || q.dataset.done) return;
        q.dataset.done = "true";
        answered++;
        const correct = Number(b.dataset.i) === Number(q.dataset.answer);
        if (correct) right++;
        b.classList.add(correct ? "right" : "wrong");
        $$(".opt", q).forEach((o) => {
          o.disabled = true;
          if (Number(o.dataset.i) === Number(q.dataset.answer))
            o.classList.add("right");
        });
        const explanation = $(".explain", q);
        explanation.hidden = false;
        const feedback = document.createElement("strong");
        feedback.textContent = correct
          ? "Correct. "
          : "Not quite. The correct answer is highlighted. ";
        explanation.prepend(feedback);
        $("#quizscore").textContent =
          `${right} correct · ${answered} of ${questions.length} answered`;
      }),
    );
  }

  // The lab models are deterministic and shared with the calculation tests.
  if ($("#ranking-penalty") && window.LucidLabs) {
    $$(".lab-controls").forEach((el) => {
      el.hidden = false;
    });
    const penalty = $("#ranking-penalty"),
      threshold = $("#decision-threshold");
    function ranking(motion = false) {
      const list = $("#ranking-results"),
        rows = $$("li", list),
        positions = new Map(
          rows.map((el) => [el, el.getBoundingClientRect().top]),
        );
      const ranked = window.LucidLabs.rank(penalty.value);
      $("#ranking-value").textContent = Number(penalty.value).toFixed(1);
      ranked.forEach((d, i) => {
        const row = rows.find((el) => el.dataset.document === d.id);
        $(".rank-position", row).textContent = String(i + 1);
        $(".rank-score b", row).textContent = d.score.toFixed(2);
        list.appendChild(row);
      });
      if (motion)
        rows.forEach((el) => {
          const dy = positions.get(el) - el.getBoundingClientRect().top;
          if (dy)
            animate(
              el,
              [
                { transform: `translateY(${dy}px)` },
                { transform: "translateY(0)" },
              ],
              360,
            );
        });
      $("#ranking-explanation").textContent =
        `${ranked[0].title} ranks first at penalty ${Number(penalty.value).toFixed(1)}. ${ranked[0].id === "repeated" ? "Repeated matches outweigh document length here." : "Length normalization changes the order."} A higher toy score does not establish better relevance.`;
    }
    const percent = (value) =>
      value === null ? "N/A" : `${Math.round(value * 100)}%`;
    function classification() {
      const r = window.LucidLabs.classify(threshold.value);
      $("#threshold-value").textContent = Number(threshold.value).toFixed(2);
      $("#lab-precision").textContent = percent(r.precision);
      $("#lab-recall").textContent = percent(r.recall);
      $("#lab-errors").textContent = `${r.fp} / ${r.fn}`;
      const outcomes = {
        tp: "Accept · relevant",
        fp: "Accept · false positive",
        fn: "Reject · miss",
        tn: "Reject · irrelevant",
      };
      $$("#threshold-results tr").forEach((tr, i) => {
        tr.dataset.outcome = r.rows[i].outcome;
        $("td:last-child", tr).textContent = outcomes[r.rows[i].outcome];
      });
      $("#threshold-explanation").textContent =
        `At ${Number(threshold.value).toFixed(2)}, ${r.tp} relevant results are accepted, ${r.fp} irrelevant results are accepted and ${r.fn} relevant results are missed.${r.precision === null ? " Precision is undefined because no results are accepted." : ""}`;
    }
    penalty.addEventListener("input", () => ranking(true));
    threshold.addEventListener("input", classification);
    $$("[data-lab-reset]").forEach((b) =>
      b.addEventListener("click", () => {
        if (b.dataset.labReset === "ranking") {
          penalty.value = "0";
          ranking(true);
        } else {
          threshold.value = ".5";
          classification();
        }
        notify("Baseline restored");
      }),
    );
    const completed = new Set(
      store
        .strings("labs-completed")
        .filter((id) => ["ranking", "threshold"].includes(id)),
    );
    function syncCompleted() {
      $("#lab-progress").textContent =
        `${completed.size} of 2 exercises marked complete · saved in this browser`;
    }
    $$("[data-lab-complete]").forEach((box) => {
      const id = box.dataset.labComplete;
      box.checked = completed.has(id);
      box.addEventListener("change", () => {
        if (box.checked) completed.add(id);
        else completed.delete(id);
        store.set("labs-completed", [...completed]);
        syncCompleted();
      });
    });
    ranking();
    classification();
    syncCompleted();
  }

  let walkthroughTimer;
  const play = $("[data-walkthrough]"),
    steps = $$(".walkthrough li");
  function stopWalkthrough() {
    clearTimeout(walkthroughTimer);
    steps.forEach((s) => s.classList.remove("active"));
    if (play) {
      play.disabled = false;
      play.textContent = "Play the walkthrough ▷";
    }
  }
  if (play) {
    play.hidden = false;
    play.addEventListener("click", () => {
      stopWalkthrough();
      if (reduced()) {
        notify(
          "Understand the claim → inspect its support → try a small experiment",
        );
        return;
      }
      let index = 0;
      play.disabled = true;
      play.textContent = "Following the idea…";
      function step() {
        steps.forEach((s, i) => s.classList.toggle("active", i === index));
        index++;
        walkthroughTimer = setTimeout(
          index < steps.length ? step : stopWalkthrough,
          900,
        );
      }
      step();
    });
    window.addEventListener("pagehide", stopWalkthrough);
  }
  const rq = $("#rq");
  if (rq) {
    rq.hidden = false;
    rq.addEventListener("input", () => {
      const words = rq.value.toLowerCase().split(/\s+/).filter(Boolean),
        rows = $$(".radar tbody tr");
      rows.forEach((tr) => {
        tr.hidden = !words.every((w) => (tr.dataset.text || "").includes(w));
      });
      $("#radar-status").textContent =
        `${rows.filter((tr) => !tr.hidden).length} items match`;
    });
  }
  $$(".stack").forEach((table) => {
    const headings = $$("thead th", table).map((th) => th.textContent);
    $$("tbody tr", table).forEach((tr) =>
      $$("td", tr).forEach((td, i) => {
        td.dataset.l = headings[i] || "";
      }),
    );
  });
  syncSaves();
})();
