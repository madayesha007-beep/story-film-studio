/* Story Film Studio UI. Talks to Python through window.pywebview.api (see studio/api.py). */
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
let API = null;
const ic = (n) => (typeof ICONS !== "undefined" && ICONS[n]) || "";
const S = { boot: null, project: null, templates: [], settings: null, view: "home", stepView: null, activeJob: null };

const STEPS = [
  ["idea", "1. Idea"],
  ["color", "2. Color"],
  ["options", "3. Length"],
  ["outline", "4. Outline"],
  ["script", "5. Script"],
  ["film", "6. Film plan"],
  ["render", "7. Render"],
  ["publish", "8. Publish"],
];
const COLOR_CHIPS = ["Gold", "Blue", "Purple", "Pink", "Green", "Orange", "Teal", "Red and Purple", "Gold and Pink", "White"];

function toast(msg, err = false) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "toast" + (err ? " err" : "");
  clearTimeout(t._h);
  t._h = setTimeout(() => t.classList.add("hidden"), err ? 7000 : 3500);
}
async function call(name, ...args) {
  const r = await API[name](...args);
  if (!r || r.ok === false) throw new Error((r && r.error) || "Something went wrong");
  return r;
}
function fmtTime(sec) {
  sec = Math.round(sec || 0);
  return `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}`;
}
function money(v) {
  return "$" + (v || 0).toFixed(2);
}

/* ------------------------------------------------------------------ jobs */
async function runJob(startPromise, label) {
  const r = await startPromise;
  if (!r.ok) throw new Error(r.error);
  return new Promise((resolve, reject) => {
    const id = r.job;
    S.activeJob = id;
    const panel = $("#activity");
    panel.classList.remove("hidden");
    $("#act-stage").textContent = label;
    $("#act-log").textContent = "";
    $("#act-live").textContent = "";
    let since = 0;
    let shownPaste = 0;
    const tick = async () => {
      let j;
      try {
        j = (await API.job(id, since)).job;
      } catch {
        return setTimeout(tick, 1500);
      }
      if (!j) return setTimeout(tick, 1000);
      if (j.log.length) {
        const lg = $("#act-log");
        lg.textContent += j.log.join("\n") + "\n";
        lg.scrollTop = lg.scrollHeight;
      }
      since = j.log_count;
      if (j.live) {
        const lv = $("#act-live");
        lv.textContent = j.live;
        lv.scrollTop = lv.scrollHeight;
      }
      if (j.paste && j.paste.n !== shownPaste) {
        shownPaste = j.paste.n;
        showPaste(id, j.paste, label);
      } else if (!j.paste) hidePaste();
      $("#act-stage").textContent = label + (j.stage ? ` — ${j.stage}` : "") + (j.paste ? " — waiting for your paste" : "");
      $("#act-time").textContent = fmtTime(j.elapsed);
      const bar = $("#act-bar");
      if (j.progress === null || j.progress === undefined) ((bar.className = "indet"), (bar.style.width = ""));
      else ((bar.className = ""), (bar.style.width = Math.round(j.progress * 100) + "%"));
      if (j.status === "running") return setTimeout(tick, 700);
      S.activeJob = null;
      hidePaste();
      panel.classList.add("hidden");
      if (j.status === "done") resolve(j.result);
      else reject(new Error(j.status === "cancelled" ? "Cancelled." : j.error || "Failed"));
    };
    tick();
  });
}

function hidePaste() {
  $("#paste").classList.add("hidden");
}
function showPaste(jobId, paste, label) {
  $("#paste-n").textContent = label + " \u00b7 step " + paste.n;
  $("#paste-hint").innerHTML = paste.fresh
    ? "Open a <b>new chat</b> in claude.ai, Gemini or ChatGPT, paste the prompt and send it."
    : "Paste the prompt into the <b>same chat</b> as the previous step and send it.";
  $("#paste-prompt").value = paste.prompt;
  $("#paste-size").textContent = Math.round(paste.chars / 1000) + "k characters";
  $("#paste-answer").value = "";
  $("#paste").classList.remove("hidden");
  $("#paste-copy").onclick = async () => {
    try {
      await navigator.clipboard.writeText(paste.prompt);
    } catch {
      const ta = $("#paste-prompt");
      ta.closest("details").open = true;
      ta.select();
      document.execCommand("copy");
    }
    toast("Prompt copied. Paste it into the AI chat.");
  };
  $$("[data-chat]").forEach((b) => (b.onclick = () => API.open_url(b.dataset.chat)));
  $("#paste-send").onclick = async () => {
    const text = $("#paste-answer").value.trim();
    if (!text) return toast("Paste the AI's answer first.", true);
    try {
      await call("submit_paste", jobId, text);
      hidePaste();
    } catch (e) {
      toast(e.message, true);
    }
  };
  $("#paste-cancel").onclick = () => {
    API.cancel(jobId);
    hidePaste();
  };
}

/* ------------------------------------------------------------------ navigation */
function show(view) {
  S.view = view;
  $$(".view").forEach((v) => v.classList.remove("show"));
  $("#view-" + view).classList.add("show");
  $$(".nav-link").forEach((a) => a.classList.toggle("active", a.dataset.view === view));
  $("#main").scrollTop = 0;
}

async function refreshRecent() {
  const r = await call("projects");
  S.boot.projects = r.projects;
  $("#recent").innerHTML =
    r.projects
      .slice(0, 14)
      .map(
        (p) =>
          `<div class="recent-item ${S.project && S.project.id === p.id ? "active" : ""}" data-id="${esc(p.id)}">${esc(p.title)}<small>${esc(p.template_name || "")} · ${esc(p.step)}</small></div>`,
      )
      .join("") || `<div class="muted" style="font-size:13px">No films yet.</div>`;
  $$(".recent-item").forEach((el) => (el.onclick = () => openProject(el.dataset.id)));
}

/* ------------------------------------------------------------------ quick film (one click, v1.2) */
const TONE_NAMES = {
  regret: "Regret",
  redemption: "Redemption",
  discipline: "Discipline",
  gratitude: "Gratitude",
  humility: "Humility",
  resilience: "Resilience",
};
const PALETTE_NAMES = {
  calm_white: "Calm white",
  warm_amber: "Warm amber",
  cold_blue: "Cold blue",
  humble_green: "Humble green",
  ego_red: "Ego red",
  gold_victory: "Gold victory",
  violet_mystery: "Violet mystery",
  grief_grey: "Grief grey",
  dawn_pink: "Dawn pink",
};
const Q = { form: { minutes: 3, format: "long_16x9", tone: "", palette: "auto", language: "en", theme: "" } };

function renderAuto() {
  const o = S.boot.auto;
  const s = S.boot.settings;
  const f = Q.form;
  const voices = o.voices[f.language] || o.voices.en;
  const voice = voices.some((v) => v[0] === s.voice) ? s.voice : voices[0][0];
  const sys = S.boot.system || {};
  const warn = [];
  if (sys.ffmpeg && !sys.ffmpeg_ok)
    warn.push(`The bundled video encoder (ffmpeg ${esc(sys.ffmpeg)}) looks too old. Reinstall the app.`);
  if (sys.free_gb !== null && sys.free_gb !== undefined && sys.free_gb < 2 * f.minutes)
    warn.push(`Only ${sys.free_gb} GB free on the projects drive; a ${f.minutes}-minute video needs ${2 * f.minutes} GB.`);
  const writer =
    s.auto_writer === "ai"
      ? `Story writer: your AI writer (${esc((s.writers[s.writer] || [s.writer])[0])}).`
      : "Story writer: built-in offline writer (free, no internet). Switch to your AI writer in Settings for unlimited new stories.";
  $("#view-auto").innerHTML = `
    <h1>Quick film</h1>
    <p class="sub">One click: an original motivational story, AI narration, glowing stick-figure animation, music, captions,
      the final question, thumbnails, subtitles and three Shorts teasers. Leave the theme empty and the studio picks one.</p>
    ${warn.map((w) => `<div class="notice bad">${w}</div>`).join("")}
    <div class="card">
      <label>Theme (optional)</label>
      <input type="text" id="q-theme" placeholder="e.g. a father who never missed a game" value="${esc(f.theme)}">
      <div class="grid g2" style="margin-top:6px">
        <div>
          <label>Length: <b id="q-min-l">${f.minutes} min</b></label>
          <input type="range" id="q-min" min="3" max="11" step="1" value="${f.minutes}" style="width:100%">
          <label>Format</label>
          <div class="chips" id="q-format">${o.formats
            .map(([k, v]) => `<span class="chip ${k === f.format ? "sel" : ""}" data-v="${k}">${esc(v)}</span>`)
            .join("")}</div>
          <label>Tone</label>
          <div class="chips" id="q-tone"><span class="chip ${!f.tone ? "sel" : ""}" data-v="">Auto</span>${o.tones
            .map((t) => `<span class="chip ${t === f.tone ? "sel" : ""}" data-v="${t}">${TONE_NAMES[t] || t}</span>`)
            .join("")}</div>
        </div>
        <div>
          <label>Language</label>
          <select id="q-lang">${o.languages.map(([k, v]) => `<option value="${k}" ${k === f.language ? "selected" : ""}>${esc(v)}</option>`).join("")}</select>
          <label>Voice</label>
          <div class="row"><select id="q-voice" style="flex:1">${voices
            .map(([k, v]) => `<option value="${k}" ${k === voice ? "selected" : ""}>${esc(v)}</option>`)
            .join("")}</select><button class="btn small" id="q-prev">${ic("play")}Preview</button></div>
          <audio id="q-audio" class="hidden"></audio>
          <label>Colours</label>
          <div class="chips" id="q-pal"><span class="chip ${f.palette === "auto" ? "sel" : ""}" data-v="auto">Auto (colour = emotion)</span>${o.palettes
            .map(
              (p) =>
                `<span class="chip ${p === f.palette ? "sel" : ""}" data-v="${p}"><i class="dot" style="background:${o.palette_colors[p]}"></i>${PALETTE_NAMES[p] || p}</span>`,
            )
            .join("")}</div>
        </div>
      </div>
      <p class="muted" style="font-size:13px">${writer}</p>
      <div class="row" style="margin-top:12px"><span class="spacer"></span>
        <button class="btn primary" id="q-go">${ic("wand-sparkles")}Generate video</button></div>
    </div>
    <h2>Your quick films</h2>
    <div class="grid g3" id="q-list">${
      (S.boot.auto_projects || [])
        .map(
          (p) => `<div class="card proj-card" data-id="${esc(p.id)}"><h3>${esc(p.title)}</h3>
            <div class="muted" style="font-size:13px">${p.minutes || "?"} min · ${esc((p.format || "").replace("long_16x9", "16:9").replace("vertical_9x16", "9:16"))}</div>
            <div style="margin-top:10px"><span class="pill ${p.finished ? "ok" : ""}">${p.finished ? "Ready" : `${p.stages_done.length}/8 stages`}</span></div></div>`,
        )
        .join("") || `<div class="muted">No quick films yet.</div>`
    }</div>`;
  const chipGroup = (id, key) =>
    $$(`#${id} .chip`).forEach(
      (c) =>
        (c.onclick = () => {
          Q.form[key] = c.dataset.v;
          $$(`#${id} .chip`).forEach((x) => x.classList.toggle("sel", x === c));
        }),
    );
  chipGroup("q-format", "format");
  chipGroup("q-tone", "tone");
  chipGroup("q-pal", "palette");
  $("#q-min").oninput = (e) => {
    Q.form.minutes = +e.target.value;
    $("#q-min-l").textContent = Q.form.minutes + " min";
  };
  $("#q-theme").oninput = (e) => (Q.form.theme = e.target.value);
  $("#q-lang").onchange = (e) => {
    Q.form.language = e.target.value;
    renderAuto();
  };
  $("#q-prev").onclick = async () => {
    const b = $("#q-prev");
    b.disabled = true;
    try {
      const r = await call("voice_preview", $("#q-voice").value, Q.form.language);
      const a = $("#q-audio");
      a.src = r.audio;
      a.play();
    } catch (e) {
      toast(e.message, true);
    } finally {
      b.disabled = false;
    }
  };
  $("#q-go").onclick = () => autoStart(API.auto_generate({ ...Q.form, theme: $("#q-theme").value, voice: $("#q-voice").value }));
  $$("#q-list .proj-card").forEach((el) => (el.onclick = () => openAuto(el.dataset.id)));
}

async function autoStart(startPromise) {
  const r = await startPromise;
  if (!r.ok) return toast(r.error, true);
  const job = r.job;
  S.activeJob = job;
  show("autoproj");
  let since = 0;
  const tick = async () => {
    let j;
    try {
      j = (await API.job(job, since)).job;
    } catch {
      return setTimeout(tick, 1500);
    }
    if (!j) return setTimeout(tick, 1000);
    since = j.log_count;
    renderProgress(j);
    if (j.status === "running") return setTimeout(tick, 800);
    S.activeJob = null;
    hidePaste();
    const pid = j.project_id;
    if (j.status === "done") {
      toast("Your video is ready.");
      return openAuto(pid);
    }
    toast(
      j.status === "cancelled" ? "Cancelled. Finished stages are kept: click Continue to resume." : j.error || "Failed",
      true,
    );
    openAuto(pid);
  };
  tick();
}

function renderProgress(j) {
  const st = (j.extra && j.extra.stages) || {};
  const rows = Object.entries(st)
    .map(([k, v]) => {
      const pct = Math.round((v.frac || 0) * 100);
      const icon = v.state.startsWith("done") ? ic("check") : v.state === "running" ? '<span class="spinner"></span>' : "";
      return `<tr class="${v.state === "running" ? "run" : ""}"><td style="width:28px">${icon}</td><td>${esc(v.label)}
        <div class="muted" style="font-size:12px">${esc(v.info || "")}</div></td>
        <td style="width:200px"><div class="bar"><div style="width:${pct}%"></div></div></td>
        <td style="width:60px;text-align:right">${pct}%</td><td style="width:60px;text-align:right">${v.t0 ? fmtTime(v.elapsed) : ""}</td></tr>`;
    })
    .join("");
  if (j.paste && S._paste !== j.paste.n) {
    S._paste = j.paste.n;
    showPaste(j.id, j.paste, "Story");
  } else if (!j.paste) hidePaste();
  if (!$("#p-table") || S._progressJob !== j.id) {
    S._progressJob = j.id;
    $("#view-autoproj").innerHTML = `
      <h1>Making your video</h1>
      <p class="sub" id="p-sub"></p>
      <div class="card"><table class="kv stages" id="p-table"></table>
        <div class="row" style="margin-top:12px"><button class="btn" id="p-log">${ic("file-text")}Open log</button><span class="spacer"></span>
        <button class="btn danger" id="p-cancel">${ic("x")}Cancel</button></div></div>
      <details class="card" style="margin-top:14px"><summary class="muted">Details</summary><pre class="log" id="p-logtext"></pre></details>`;
    $("#p-cancel").onclick = () => API.cancel(j.id);
    $("#p-log").onclick = () => API.open_logs();
  }
  $("#p-sub").textContent =
    `${j.stage || "Starting"} · ${fmtTime(j.elapsed)} elapsed · ${Math.round((j.progress || 0) * 100)}% overall. ` +
    "You can cancel at any time: finished stages are saved and the next run continues from there.";
  $("#p-table").innerHTML = rows;
  if (j.log.length) {
    const lg = $("#p-logtext");
    lg.textContent += j.log.join("\n") + "\n";
    lg.scrollTop = lg.scrollHeight;
  }
}

async function openAuto(pid) {
  let p;
  try {
    p = (await call("auto_project", pid)).project;
  } catch (e) {
    return toast(e.message, true);
  }
  S.auto = p;
  const st = p.story;
  const pk = p.package;
  const lint = p.lint_audio || p.lint;
  const vids = p.videos || [];
  const finished = !!p.result;
  const lintRows = lint
    ? lint.checks
        .map(
          (c) =>
            `<tr><td style="width:26px">${c.ok ? '<span class="ok">✓</span>' : '<span class="bad">✗</span>'}</td><td>${esc(c.name)}</td><td class="muted">${esc(c.detail)}</td></tr>`,
        )
        .join("")
    : "";
  const qs = st ? [st.question.text].concat(st.question.candidates || []).slice(0, 5) : [];
  const titles = (pk && pk.titles) || (st && st.titles) || [];
  $("#view-autoproj").innerHTML = `
    <div class="row"><h1 style="margin:0">${esc((st && st.title) || "Quick film")}</h1><span class="spacer"></span>
      ${finished ? "" : `<button class="btn primary" id="a-resume">${ic("refresh-cw")}Continue</button>`}
      <button class="btn" id="a-folder">${ic("folder-open")}Open folder</button>
      <button class="btn" id="a-export">${ic("download")}Export…</button>
      <button class="btn danger" id="a-del">${ic("trash-2")}</button></div>
    <p class="sub">${pk ? `${esc(pk.duration_text)} for a ${pk.target_minutes}-minute target · ${pk.words} words` : `${p.stages_done.length}/8 stages finished`}
      ${pk && pk.warnings && pk.warnings.length ? `<br><span class="bad">${pk.warnings.map(esc).join("<br>")}</span>` : ""}</p>
    ${
      vids.length
        ? `<div class="card"><video controls preload="metadata" style="width:100%;max-height:60vh;background:#000" src="${vids[0].url}"></video>
      <div class="row" style="margin-top:8px">${vids.map((v) => `<button class="btn small" data-file="${esc(v.name)}">${ic("play")}${esc(v.name)}</button>`).join("")}
      ${(p.shorts || []).map((v) => `<button class="btn small" data-file="shorts/${esc(v.name)}">${ic("smartphone")}${esc(v.name)}</button>`).join("")}</div></div>`
        : ""
    }
    <div class="grid g2" style="margin-top:14px">
      <div class="card"><h3>Retention check ${lint ? (lint.passed ? '<span class="pill ok">pass</span>' : '<span class="pill bad">warnings</span>') : ""}</h3>
        <table class="kv">${lintRows}</table></div>
      <div class="card"><h3>Final question</h3>${qs
        .map(
          (q, i) =>
            `<label class="radio"><input type="radio" name="a-q" value="${i}" ${i === 0 ? "checked" : ""}> ${esc(q)}</label>`,
        )
        .join("")}
        <h3 style="margin-top:14px">Title</h3>${titles
          .map(
            (t, i) =>
              `<label class="radio"><input type="radio" name="a-t" value="${i}" ${i === 0 ? "checked" : ""}> ${esc(t)}</label>`,
          )
          .join("")}</div>
    </div>
    ${
      pk
        ? `<div class="card" style="margin-top:14px"><h3>Upload kit</h3>
      <div class="row">${(p.thumbs || []).map((t) => (t ? `<img src="${t}" style="width:300px;border-radius:8px">` : "")).join("")}</div>
      <label>Description</label><textarea id="a-desc" class="small" readonly>${esc(pk.description)}</textarea>
      <label>Tags</label><input type="text" id="a-tags" readonly value="${esc(pk.tags.join(", "))}">
      <label>Pinned comment</label><input type="text" readonly value="${esc(pk.pinned_comment)}">
      <div class="row" style="margin-top:10px"><button class="btn small" id="a-ct">${ic("copy")}Copy title</button>
        <button class="btn small" id="a-cd">${ic("copy")}Copy description</button><button class="btn small" id="a-cg">${ic("copy")}Copy tags</button>
        <span class="spacer"></span><button class="btn small" id="a-csv">${ic("upload")}Import YouTube retention CSV</button></div></div>`
        : ""
    }
    ${
      st
        ? `<div class="card" style="margin-top:14px"><div class="row"><h3 style="margin:0">Story</h3><span class="spacer"></span>
      <button class="btn primary" id="a-save">${ic("pencil")}Save edits &amp; re-render</button></div>
      <p class="muted" style="font-size:13px">Edit any beat. Only what changed is voiced and rendered again; everything else is reused.</p>
      ${st.beats
        .map(
          (
            b,
          ) => `<div class="beat"><div class="muted" style="font-size:12px">${b.id}. ${esc(b.act)} · ${esc(b.emotion)} · ${esc(b.scene)}${b.open_loop ? " · open loop" : ""}</div>
          <textarea class="small" data-beat="${b.id}" rows="2">${esc(b.narration)}</textarea></div>`,
        )
        .join("")}</div>`
        : ""
    }`;
  const on = (id, fn) => {
    const el = $(id);
    if (el) el.onclick = fn;
  };
  on("#a-resume", () => autoStart(API.auto_resume(pid)));
  on("#a-folder", () => API.auto_open(pid, "output"));
  on("#a-export", async () => {
    try {
      const r = await call("auto_export", pid);
      if (r.path) toast("Exported to " + r.path);
    } catch (e) {
      toast(e.message, true);
    }
  });
  on("#a-del", async () => {
    if (!confirm("Delete this film and all its files?")) return;
    await call("auto_delete", pid);
    await goAuto();
  });
  $$("[data-file]").forEach((b) => (b.onclick = () => API.auto_open(pid, "file:" + b.dataset.file)));
  const copy = async (text, what) => {
    try {
      await navigator.clipboard.writeText(text);
      toast(what + " copied.");
    } catch {
      toast("Could not copy.", true);
    }
  };
  if (pk) {
    on("#a-ct", () => copy(titles[+($("input[name=a-t]:checked") || { value: 0 }).value] || pk.title, "Title"));
    on("#a-cd", () => copy(pk.description, "Description"));
    on("#a-cg", () => copy(pk.tags.join(", "), "Tags"));
    on("#a-csv", async () => {
      try {
        const r = await call("auto_import_analytics", pid);
        if (r.result)
          toast(
            r.result.drops.length
              ? `Found ${r.result.drops.length} drop-offs. Next stories will avoid them.`
              : "No sharp drop-offs found.",
          );
      } catch (e) {
        toast(e.message, true);
      }
    });
  }
  on("#a-save", async () => {
    const beats = {};
    $$("textarea[data-beat]").forEach((t) => {
      const b = st.beats.find((x) => String(x.id) === t.dataset.beat);
      if (b && t.value.trim() !== b.narration) beats[t.dataset.beat] = t.value;
    });
    const q = +($("input[name=a-q]:checked") || { value: 0 }).value;
    const t = +($("input[name=a-t]:checked") || { value: 0 }).value;
    try {
      const r = await call("auto_save", pid, { beats, question: q, title: t });
      if (!r.changed) return toast("Nothing changed.");
      autoStart(API.auto_resume(pid));
    } catch (e) {
      toast(e.message, true);
    }
  });
  show("autoproj");
}

async function goAuto() {
  try {
    const r = await call("auto_projects");
    S.boot.auto_projects = r.projects;
  } catch (e) {
    toast(e.message, true);
  }
  renderAuto();
  show("auto");
}

/* ------------------------------------------------------------------ home */
function renderHome() {
  const projects = S.boot.projects || [];
  $("#view-home").innerHTML = `
    <h1>Your films</h1>
    <p class="sub">Pick a template, choose a story, approve the outline and script, and the studio makes the whole film:
      voice, captions, animation, music, sound effects, thumbnails and the YouTube upload kit.</p>
    ${writerNotice()}
    <h2>Start a new film</h2>
    <div class="grid g2">${S.templates.map(tplCard).join("")}</div>
    <h2>Recent</h2>
    <div class="grid g3">${
      projects
        .map(
          (p) => `
      <div class="card proj-card" data-id="${esc(p.id)}"><h3>${esc(p.title)}</h3>
      <div class="muted" style="font-size:13px">${esc(p.template_name || "")}</div>
      <div style="margin-top:10px"><span class="pill">${esc(p.step)}</span></div></div>`,
        )
        .join("") || `<div class="muted">No films yet.</div>`
    }</div>`;
  $$(".proj-card").forEach((el) => (el.onclick = () => openProject(el.dataset.id)));
  $$(".tpl-start").forEach((b) => (b.onclick = () => newFilm(b.dataset.id)));
  const gs = $("#go-settings");
  if (gs)
    gs.onclick = (e) => {
      e.preventDefault();
      renderSettings();
      show("settings");
    };
}
function writerNotice() {
  const s = S.boot.settings;
  const go = '<a href="#" id="go-settings" style="color:var(--accent)">Settings</a>';
  if ((s.writer || "manual") === "manual")
    return (
      '<div class="notice">Free mode: each writing step gives you a prompt to paste into a free AI chat (claude.ai, Gemini or ChatGPT). ' +
      "For fully automatic writing, add a free Gemini key in " +
      go +
      ".</div>"
    );
  if (s.writer === "gemini" && !s.gemini_key_set)
    return '<div class="notice">Add your free Gemini key in ' + go + " before writing a story.</div>";
  if (s.writer === "claude" && !s.api_key_set)
    return '<div class="notice">Add your Claude API key in ' + go + " before writing a story.</div>";
  return "";
}
function tplCard(t) {
  const m = t.minutes || {};
  return `<div class="card tpl-card"><div class="row"><h3>${esc(t.name)}</h3><span class="spacer"></span>
    <span class="pill">${t.builtin ? "built-in" : "my template"}</span></div>
    <p class="muted">${esc(t.description)}</p>
    <div class="row"><span class="pill">${m.min ?? "?"}–${m.max ?? "?"} min</span>${t.vertical ? `<span class="pill">vertical</span>` : ""}
    <span class="spacer"></span><button class="btn primary small tpl-start" data-id="${esc(t.id)}">${ic("plus")}Use this template</button></div></div>`;
}

async function newFilm(tid) {
  try {
    const r = await call("new_project", tid);
    S.project = r.project;
    await refreshRecent();
    renderProject();
    show("project");
  } catch (e) {
    toast(e.message, true);
  }
}
async function openProject(id) {
  try {
    const r = await call("project", id);
    S.project = r.project;
    S.stepView = null;
    await refreshRecent();
    renderProject();
    show("project");
  } catch (e) {
    toast(e.message, true);
  }
}
async function reloadProject() {
  const r = await call("project", S.project.id);
  S.project = r.project;
}

/* ------------------------------------------------------------------ project wizard */
function stepIndex(k) {
  return STEPS.findIndex((s) => s[0] === k);
}
function renderProject() {
  const p = S.project;
  const cur = S.stepView || p.step;
  const reached = stepIndex(p.step);
  const v = $("#view-project");
  v.innerHTML = `
    <div class="row"><h1 contenteditable="true" id="ptitle" spellcheck="false">${esc(p.title)}</h1><span class="spacer"></span>
      <span class="pill" title="AI writer cost so far for this film">${(S.boot.settings.writer || "manual") === "claude" || p.cost > 0 ? "AI cost " + money(p.cost) : "AI writer: free"}</span>
      <button class="btn small ghost" id="open-folder">${ic("folder-open")}Open folder</button>
      <button class="btn small danger" id="del-proj">${ic("trash-2")}Delete</button></div>
    <div class="muted" style="margin-bottom:6px">${esc(p.template_name)}</div>
    <div class="stepper">${STEPS.map(([k, name], i) => `<div class="step ${k === cur ? "current" : i < reached || (i <= reached && k !== cur) ? "done" : i > reached ? "locked" : ""}" data-k="${k}">${name}</div>`).join("")}</div>
    <div id="step-body"></div>`;
  $$(".step").forEach(
    (el) =>
      (el.onclick = () => {
        if (stepIndex(el.dataset.k) <= reached) {
          S.stepView = el.dataset.k;
          renderProject();
        }
      }),
  );
  $("#open-folder").onclick = () => call("open", p.id, "project");
  $("#del-proj").onclick = async () => {
    if (!confirm(`Delete "${p.title}" and all its files?`)) return;
    await call("delete_project", p.id);
    S.project = null;
    await refreshRecent();
    await goHome();
  };
  $("#ptitle").onblur = async (e) => {
    const t = e.target.textContent.trim();
    if (t && t !== p.title) {
      const r = await call("choose", p.id, { title: t });
      S.project = r.project;
      refreshRecent();
    }
  };
  ({
    idea: stepIdea,
    color: stepColor,
    options: stepOptions,
    outline: () => stepText("outline"),
    script: () => stepText("script"),
    film: stepFilm,
    render: stepRender,
    publish: stepPublish,
  })[cur]($("#step-body"));
}
async function next(values) {
  const r = await call("choose", S.project.id, values);
  S.project = r.project;
  S.stepView = null;
  renderProject();
  refreshRecent();
}

function stepIdea(el) {
  const p = S.project;
  el.innerHTML = `
    <div class="row"><button class="btn primary" id="gen">${ic("sparkles")}${p.ideas.length ? "Get 10 new ideas" : "Get 10 story ideas"}</button>
      <span class="muted">or type your own idea below</span></div>
    <div class="grid g2" id="ideas" style="margin-top:16px">${p.ideas
      .map(
        (i, n) => `
      <div class="card idea ${p.idea && p.idea.startsWith(i.title) ? "sel" : ""}" data-n="${n}">
      <div class="cat">${esc(i.category)}</div><h3>${esc(i.title)}</h3><p>${esc(i.hook)}</p></div>`,
      )
      .join("")}</div>
    <label>Your own story idea (optional)</label>
    <textarea class="small" id="own" placeholder="e.g. A mother sells her wedding ring to pay for her son's exam fees...">${p.ideas.some((i) => p.idea.startsWith(i.title)) ? "" : esc(p.idea)}</textarea>
    <div class="row" style="margin-top:14px"><span class="spacer"></span><button class="btn primary" id="go">Continue</button></div>`;
  let chosen = p.idea;
  $("#gen").onclick = async () => {
    try {
      await runJob(API.ideas(p.id), "Finding story ideas");
      await reloadProject();
      renderProject();
    } catch (e) {
      toast(e.message, true);
    }
  };
  $$(".idea").forEach(
    (c) =>
      (c.onclick = () => {
        $$(".idea").forEach((x) => x.classList.remove("sel"));
        c.classList.add("sel");
        const i = p.ideas[+c.dataset.n];
        chosen = `${i.title} (${i.category}): ${i.hook}`;
        $("#own").value = "";
      }),
  );
  $("#go").onclick = () => {
    const own = $("#own").value.trim();
    const idea = own || chosen;
    if (!idea) return toast("Pick an idea or type your own.", true);
    next({ idea });
  };
}

function stepColor(el) {
  const p = S.project;
  el.innerHTML = `
    <h2 style="margin-top:0">What color would you like for the main character's heart glow?</h2>
    <p class="sub">Type any color name, e.g. Blue, Purple, Green, Gold, Orange, Pink, a hex code like #7DF9FF, or two colors like "red and purple".</p>
    <input type="text" id="col" value="${esc(p.color)}" placeholder="Gold">
    <div class="chips">${COLOR_CHIPS.map((c) => `<span class="chip">${c}</span>`).join("")}</div>
    <div class="swatches" id="sw"></div><div class="muted" id="colmsg" style="margin-top:8px"></div>
    <div class="row" style="margin-top:18px"><span class="spacer"></span><button class="btn primary" id="go">Continue</button></div>`;
  const preview = async () => {
    const r = await API.color_preview($("#col").value || "");
    $("#sw").innerHTML = r.ok ? r.hex.map((h) => `<div class="swatch" style="background:${h};color:${h}"></div>`).join("") : "";
    $("#colmsg").textContent = r.ok ? (r.hex.length > 1 ? "Two colors: inner glow + outer halo, gradient text." : "") : r.error;
  };
  $("#col").oninput = preview;
  $$(".chip").forEach(
    (c) =>
      (c.onclick = () => {
        $("#col").value = c.textContent;
        preview();
      }),
  );
  if (p.color) preview();
  $("#go").onclick = async () => {
    try {
      await next({ color: $("#col").value.trim() });
    } catch (e) {
      toast(e.message, true);
    }
  };
}

function stepOptions(el) {
  const p = S.project;
  const t = S.templates.find((x) => x.id === p.template) || { minutes: { min: 10, max: 15 } };
  const m = t.minutes || { min: 10, max: 15 };
  const endings = ["Hopeful", "Tragic", "Twist"];
  const step = m.max <= 3 ? 0.25 : 0.5;
  el.innerHTML = `
    <h2 style="margin-top:0">How long, which ending, which language?</h2>
    <label>Length: <b id="minv">${p.minutes}</b> minutes</label>
    <input type="range" id="min" min="${m.min}" max="${m.max}" step="${step}" value="${p.minutes}">
    <label>Ending</label>
    <div class="seg" id="end">${endings.map((e) => `<button class="${e === p.ending ? "on" : ""}">${e}</button>`).join("")}</div>
    <label>Narration language</label>
    <select id="lang"><option value="en">English (US)</option><option value="en-gb">English (UK)</option><option value="hi">Hindi</option></select>
    <label><input type="checkbox" id="vert" ${p.vertical ? "checked" : ""}> Vertical video (YouTube Shorts / TikTok)</label>
    <div class="row" style="margin-top:18px"><span class="spacer"></span><button class="btn primary" id="go">${ic("wand-sparkles")}Write the outline</button></div>`;
  $("#lang").value = p.language || "en";
  $("#min").oninput = (e) => ($("#minv").textContent = e.target.value);
  let ending = p.ending;
  $$("#end button").forEach(
    (b) =>
      (b.onclick = () => {
        $$("#end button").forEach((x) => x.classList.remove("on"));
        b.classList.add("on");
        ending = b.textContent;
      }),
  );
  $("#go").onclick = async () => {
    try {
      await call("choose", p.id, { minutes: +$("#min").value, ending, language: $("#lang").value, vertical: $("#vert").checked });
      await runJob(API.outline(p.id, ""), "Writing the outline");
      await reloadProject();
      S.stepView = "outline";
      renderProject();
    } catch (e) {
      toast(e.message, true);
      await reloadProject();
      renderProject();
    }
  };
}

function stepText(key) {
  const p = S.project,
    el = $("#step-body");
  const nice = key === "outline" ? "outline" : "script";
  const has = !!p[key];
  el.innerHTML = `
    ${has ? "" : `<div class="row"><button class="btn primary" id="gen">${ic("wand-sparkles")}Write the ${nice}</button></div>`}
    ${
      has
        ? `<p class="sub">Read it, edit it directly if you like, or ask for changes. Approve when it's right.</p>
    <textarea id="txt">${esc(p[key])}</textarea>
    <label>Ask for changes (optional)</label>
    <div class="row"><input type="text" id="fb" placeholder="${key === "outline" ? "e.g. change the names to American names, make chapter 3 more shocking" : "e.g. make the ending shorter, add a scene at the hospital"}" style="flex:1">
      <button class="btn" id="rew">${ic("refresh-cw")}Rewrite</button></div>
    <div class="row" style="margin-top:16px"><span class="muted">${key === "script" ? "~" + Math.round((p.script || "").split(/\s+/).length) + " words" : ""}</span><span class="spacer"></span>
      <button class="btn primary" id="ok">${ic("check")}Approve the ${nice}</button></div>`
        : ""
    }`;
  const gen = async (fb) => {
    try {
      await runJob(API[key](p.id, fb || ""), fb ? `Rewriting the ${nice}` : `Writing the ${nice}`);
      await reloadProject();
      S.stepView = key;
      renderProject();
    } catch (e) {
      toast(e.message, true);
    }
  };
  if (!has) {
    $("#gen").onclick = () => gen("");
    return;
  }
  $("#rew").onclick = async () => {
    const fb = $("#fb").value.trim();
    if (!fb) return toast("Type what to change first.", true);
    await call("save_text", p.id, key, $("#txt").value).catch(() => {}); // keep manual edits
    gen(fb);
  };
  $("#ok").onclick = async () => {
    try {
      const r = await call("approve", p.id, key, $("#txt").value);
      S.project = r.project;
      S.stepView = null;
      if (key === "outline") {
        await runJob(API.script(p.id, ""), "Writing the script");
        await reloadProject();
        S.stepView = "script";
      }
      renderProject();
    } catch (e) {
      toast(e.message, true);
      await reloadProject();
      renderProject();
    }
  };
}

function timingTable(t) {
  if (!t) return "";
  const diff = t.diff || 0;
  return `<div class="grid g3" style="margin-bottom:14px">
      <div class="card"><div class="muted">Length</div><div class="big-stat">${esc(t.total_text)}</div></div>
      <div class="card"><div class="muted">Target</div><div class="big-stat">${t.target_minutes ? fmtTime(t.target_minutes * 60) : "-"}</div></div>
      <div class="card"><div class="muted">Difference</div><div class="big-stat">${diff > 0 ? "+" : ""}${Math.round(diff)}s</div></div></div>
    <table><tr><th>Starts</th><th>Chapter</th><th>Seconds</th></tr>${t.chapters.map((c) => `<tr><td>${esc(c.start)}</td><td>${esc(c.title)}</td><td>${c.seconds}</td></tr>`).join("")}</table>`;
}
function changeBox(el, after) {
  el.insertAdjacentHTML(
    "beforeend",
    `
    <h2>Change something</h2><p class="sub">Describe any change in your own words. The studio updates the film plan and keeps the length on target.</p>
    <div class="row"><input type="text" id="chg" placeholder="e.g. make the hospital scene rainy at night, give Dad a deeper voice, rename Jake to Mike" style="flex:1">
    <button class="btn" id="chgbtn">${ic("pencil")}Apply change</button></div>`,
  );
  $("#chgbtn").onclick = async () => {
    const req = $("#chg").value.trim();
    if (!req) return toast("Type the change first.", true);
    try {
      await runJob(API.change(S.project.id, req), "Applying your change");
      await reloadProject();
      toast("Change applied. Render again to see it.");
      after && after();
    } catch (e) {
      toast(e.message, true);
    }
  };
}

function stepFilm(el) {
  const p = S.project;
  el.innerHTML = `
    <p class="sub">Claude plans every scene (where everyone stands, poses, camera, light, weather, sounds, thumbnails and YouTube text).
      Then the studio records the narration and tunes the timing to your target length.</p>
    <div class="row"><button class="btn primary" id="mk">${ic("film")}${p.has_timeline ? "Plan the film again from the script" : "Create the film plan"}</button>
      ${p.has_timeline ? `<button class="btn" id="nx">${ic("clapperboard")}Go to render</button>` : ""}</div>
    <div id="tim" style="margin-top:18px">${timingTable(p.timing)}</div>`;
  $("#mk").onclick = async () => {
    try {
      await runJob(API.make_film(p.id), "Planning the film");
      await reloadProject();
      S.stepView = null;
      renderProject();
    } catch (e) {
      toast(e.message, true);
    }
  };
  if (p.has_timeline) {
    $("#nx").onclick = () => {
      S.stepView = "render";
      renderProject();
    };
    changeBox(el, renderProject);
  }
}

async function stepRender(el) {
  const p = S.project;
  const vert = p.vertical;
  el.innerHTML = `
    <p class="sub">First make a fast <b>preview</b> (small size, full sound) and check it. Then make the <b>final</b> video.
      On a 4-core laptop an 11-minute film takes about 8–12 min for the preview and 20–35 min for the final.</p>
    <div class="row">
      <button class="btn" id="pv">${ic("play")}Make preview</button>
      <button class="btn primary" id="fn">${ic("clapperboard")}Make final ${vert ? "1080×1920" : "1920×1080"}</button>
      ${vert ? "" : `<button class="btn" id="vt">${ic("smartphone")}Also make vertical version</button>`}
      <span class="spacer"></span><button class="btn ghost" id="ov">${ic("external-link")}Open video</button></div>
    <div id="rout" style="margin-top:18px"></div>`;
  const go = async (mode, label) => {
    try {
      const res = await runJob(API.render(p.id, mode), label);
      await reloadProject();
      toast(res.failures.length ? "Finished with warnings — see the checks." : "Video ready!");
      S.stepView = mode === "final" || mode === "vertical" ? "publish" : "render";
      renderProject();
    } catch (e) {
      toast(e.message, true);
    }
  };
  $("#pv").onclick = () => go(vert ? "vertical_preview" : "preview", "Making the preview");
  $("#fn").onclick = () => go(vert ? "vertical" : "final", "Making the final video");
  if (!vert) $("#vt").onclick = () => go("vertical", "Making the vertical video");
  $("#ov").onclick = () => call("open", p.id, vert ? "vertical" : "story").catch((e) => toast(e.message, true));
  const o = await call("outputs", p.id).catch(() => null);
  if (o && (o.preview || o.qc)) {
    $("#rout").innerHTML = `
      ${o.qc ? `<h2>Quality checks</h2><ul class="checks">${o.qc.checks.map((c) => `<li><span class="pill ${c.ok ? "ok" : "bad"}">${c.ok ? "OK" : "FIX"}</span> ${esc(c.name.replace(/_/g, " "))}: <span class="muted">${esc(c.detail)}</span></li>`).join("")}</ul>` : ""}
      ${o.preview ? `<h2>Contact sheet (16 frames)</h2><img class="preview-img" src="${o.preview}">` : ""}`;
  }
  changeBox(el, renderProject);
}

async function stepPublish(el) {
  const p = S.project;
  const o = await call("outputs", p.id).catch((e) => {
    toast(e.message, true);
    return null;
  });
  if (!o) return;
  const m = o.meta || {};
  const box = (id, label, text) =>
    `<label>${label}</label><div class="copybox"><pre id="${id}">${esc(text || "")}</pre><button class="btn small" data-copy="${id}">${ic("copy")}Copy</button></div>`;
  el.innerHTML = `
    <div class="row"><button class="btn primary" id="ov">${ic("play")}Open the video</button><button class="btn" id="of">${ic("folder-open")}Open output folder</button>
      ${o.sheet ? `<button class="btn" id="sh">${ic("file-text")}Open Word upload sheet</button>` : ""}</div>
    <h2>Thumbnails for Test &amp; Compare</h2>
    <div class="thumbs">${(o.thumbs.length ? o.thumbs : [o.thumbnail])
      .filter(Boolean)
      .map((s, i) => `<div><img src="${s}"><div class="muted" style="margin-top:4px">${"ABC"[i]}</div></div>`)
      .join("")}</div>
    ${box("t-title", "Title", m.title)}${box("t-desc", "Description (with chapters)", m.description)}${box("t-tags", "Tags", m.tags)}
    <h2>Upload settings</h2>
    <table><tr><td>Made for kids</td><td>No, it's not made for kids</td></tr><tr><td>Age restriction</td><td>No</td></tr>
      <tr><td>AI use (altered or synthetic content)</td><td>No</td></tr><tr><td>Paid promotion</td><td>No</td></tr>
      <tr><td>Premiere</td><td>Leave unticked</td></tr>
      <tr><td>Best time (US viewers)</td><td>Friday or Sunday, 2:00 PM US Eastern (1:00 PM Mexico City, 12:00 AM Pakistan)</td></tr></table>`;
  $$("[data-copy]").forEach(
    (b) =>
      (b.onclick = () => {
        navigator.clipboard.writeText($("#" + b.dataset.copy).textContent);
        toast("Copied.");
      }),
  );
  $("#ov").onclick = () => call("open", p.id, p.files.story ? "story" : "vertical").catch((e) => toast(e.message, true));
  $("#of").onclick = () => call("open", p.id, "folder");
  if (o.sheet) $("#sh").onclick = () => call("open", p.id, "sheet");
  changeBox(el, renderProject);
}

/* ------------------------------------------------------------------ templates */
async function renderTemplates() {
  const r = await call("templates");
  S.templates = r.templates;
  $("#view-templates").innerHTML = `
    <div class="row"><h1>Templates</h1><span class="spacer"></span><button class="btn" id="imp">${ic("upload")}Import template (.zip)</button></div>
    <p class="sub">A template is a set of instructions for Claude: the story style, length range, rules, and how scenes are planned.
      Duplicate a template to make your own version and edit its prompts. Built-in templates update automatically with the app.</p>
    <div class="grid g2">${S.templates
      .map(
        (t) => `<div class="card tpl-card"><div class="row"><h3>${esc(t.name)}</h3><span class="spacer"></span>
      <span class="pill">${t.builtin ? "built-in" : "my template"}</span></div><p class="muted">${esc(t.description)}</p>
      <div class="row"><button class="btn small" data-edit="${esc(t.id)}">${ic("pencil")}${t.builtin ? "View" : "Edit"}</button>
      <button class="btn small" data-dup="${esc(t.id)}">${ic("copy")}Duplicate</button><button class="btn small" data-exp="${esc(t.id)}">${ic("file-down")}Export</button>
      ${t.builtin ? "" : `<button class="btn small danger" data-del="${esc(t.id)}">${ic("trash-2")}Delete</button>`}</div></div>`,
      )
      .join("")}</div>
    <div id="tpl-edit"></div>`;
  $("#imp").onclick = async () => {
    try {
      const x = await call("import_template");
      if (!x.cancelled) {
        toast(`Imported "${x.imported.name}".`);
        renderTemplates();
      }
    } catch (e) {
      toast(e.message, true);
    }
  };
  $$("[data-dup]").forEach(
    (b) =>
      (b.onclick = async () => {
        const name = prompt("Name for your new template:", "My story template");
        if (!name) return;
        try {
          const x = await call("duplicate_template", b.dataset.dup, name);
          toast("Template created.");
          await renderTemplates();
          editTemplate(x.id);
        } catch (e) {
          toast(e.message, true);
        }
      }),
  );
  $$("[data-exp]").forEach(
    (b) =>
      (b.onclick = async () => {
        try {
          const x = await call("export_template", b.dataset.exp);
          if (!x.cancelled) toast("Saved " + x.path);
        } catch (e) {
          toast(e.message, true);
        }
      }),
  );
  $$("[data-del]").forEach(
    (b) =>
      (b.onclick = async () => {
        if (!confirm("Delete this template?")) return;
        try {
          await call("delete_template", b.dataset.del);
          renderTemplates();
        } catch (e) {
          toast(e.message, true);
        }
      }),
  );
  $$("[data-edit]").forEach((b) => (b.onclick = () => editTemplate(b.dataset.edit)));
}
async function editTemplate(tid) {
  const r = await call("template_detail", tid);
  const t = r.template;
  const keys = ["template.json", "system", "ideas", "outline", "script", "timeline", "change", "resize"];
  const val = (k) => (k === "template.json" ? JSON.stringify(t.meta, null, 2) : t.prompts[k]);
  $("#tpl-edit").innerHTML = `<h2>${esc(t.meta.name)} ${t.builtin ? '<span class="pill">read-only</span>' : ""}</h2>
    <p class="sub">Placeholders like {{IDEA}}, {{COLOR}}, {{MINUTES}}, {{ENDING}}, {{LANGUAGE}}, {{OUTLINE}}, {{SCRIPT}}, {{WORDS}}, {{CHANNEL}} are filled in automatically.</p>
    <div class="row">${keys.map((k) => `<span class="chip" data-k="${k}">${k}</span>`).join("")}<span class="spacer"></span>
    <button class="btn small ghost" id="tf">Open folder</button></div>
    <textarea id="tpltxt" style="margin-top:10px" ${t.builtin ? "readonly" : ""}></textarea>
    ${t.builtin ? "" : `<div class="row" style="margin-top:10px"><span class="spacer"></span><button class="btn primary" id="tsave">Save</button></div>`}`;
  let cur = "system";
  const load = (k) => {
    cur = k;
    $("#tpltxt").value = val(k);
    $$("#tpl-edit .chip").forEach((c) => (c.style.borderColor = c.dataset.k === k ? "var(--accent)" : ""));
  };
  $$("#tpl-edit .chip").forEach((c) => (c.onclick = () => load(c.dataset.k)));
  load(cur);
  $("#tf").onclick = () => call("open_template_folder", tid);
  if (!t.builtin)
    $("#tsave").onclick = async () => {
      try {
        await call("save_template_prompt", tid, cur, $("#tpltxt").value);
        toast("Saved.");
        const x = await call("template_detail", tid);
        Object.assign(t, x.template);
      } catch (e) {
        toast(e.message, true);
      }
    };
  $("#tpl-edit").scrollIntoView({ behavior: "smooth" });
}

/* ------------------------------------------------------------------ settings */
function renderSettings() {
  const s = S.boot.settings;
  const w = s.writer || "manual";
  $("#view-settings").innerHTML = `
    <h1>Settings</h1>
    <div class="card">
      <h3>AI writer</h3>
      <p class="muted" style="margin-top:0">The AI writer creates the story ideas, outline, script and scene plan. Voice, animation, music,
        sound and rendering are always free on this computer.</p>
      <div class="grid g3" id="writers">${Object.entries(s.writers)
        .map(
          ([k, v]) =>
            `<div class="card idea writer ${k === w ? "sel" : ""}" data-w="${k}"><h3>${esc(v[0])}</h3><p>${esc(v[1])}</p></div>`,
        )
        .join("")}</div>
      <div id="w-manual" class="wbox">
        <p class="muted">Each writing step shows a prompt. Click <b>Copy</b>, paste it into a free AI chat, copy its whole answer and paste it back
          into the app. Use one chat per step; a new film plan takes about 8–12 pastes. Works with:</p>
        <div class="row"><button class="btn small" data-url="https://claude.ai/new">${ic("external-link")}claude.ai</button>
          <button class="btn small" data-url="https://gemini.google.com/app">${ic("external-link")}Gemini</button>
          <button class="btn small" data-url="https://chatgpt.com/">${ic("external-link")}ChatGPT</button></div>
      </div>
      <div id="w-gemini" class="wbox">
        <p class="muted">Get a free key at Google AI Studio (sign in with Google, then <b>Create API key</b>) and paste it here.
          Free keys have daily limits; on the free tier Google may use what you send to improve its products.
          ${s.gemini_key_set ? `Current key: <b>${esc(s.gemini_key_hint)}</b>` : "No key set yet."}</p>
        <div class="row"><button class="btn small" data-url="https://aistudio.google.com/apikey">${ic("external-link")}Get a free key</button></div>
        <div class="row" style="margin-top:10px"><input type="password" id="gkey" placeholder="AIza..." style="flex:1">
          ${s.gemini_key_set ? `<button class="btn small danger" id="gclr">Remove</button>` : ""}</div>
        <label>Gemini model</label><div class="row"><select id="gmodel" style="flex:1"><option>${esc(s.gemini_model)}</option></select>
          <button class="btn small" id="gref">${ic("refresh-cw")}Refresh list</button></div>
      </div>
      <div id="w-claude" class="wbox">
        <p class="muted">Paid per use on your Anthropic account (console.anthropic.com, API Keys). Best quality.
          ${s.api_key_set ? `Current key: <b>${esc(s.api_key_hint)}</b>` : "No key set yet."}</p>
        <div class="row"><input type="password" id="key" placeholder="sk-ant-..." style="flex:1">
          ${s.api_key_set ? `<button class="btn small danger" id="clr">Remove</button>` : ""}</div>
        <label>Model</label><select id="model">${Object.entries(s.models)
          .map(([k, v]) => `<option value="${k}">${esc(v)}</option>`)
          .join("")}</select>
        <label>Writing depth</label><select id="effort"><option value="medium">Medium (faster, cheaper)</option><option value="high">High (recommended)</option><option value="xhigh">Extra high</option></select>
      </div>
      <div class="row" style="margin-top:14px"><span class="spacer"></span><button class="btn" id="test">${ic("key-round")}Save &amp; test</button></div>
    </div>
    <div class="card" style="margin-top:14px">
      <h3>Studio</h3>
      <label>Channel name (used in prompts)</label><input type="text" id="chan" value="${esc(s.channel_name)}">
      <label>Films folder</label><div class="row"><input type="text" id="pdir" value="${esc(s.projects_dir)}" style="flex:1"><button class="btn" id="pick">Choose…</button></div>
      <label>Render processes (0 = automatic; 3 is best for 8 GB RAM)</label><input type="number" id="workers" min="0" max="16" value="${s.workers || 0}">
      <label><input type="checkbox" id="au" ${s.auto_update ? "checked" : ""}> Check for updates when the app starts</label>
      <div class="row" style="margin-top:14px"><button class="btn" id="chk">${ic("refresh-cw")}Check for updates now</button><button class="btn ghost" id="logs">Open log folder</button><span class="spacer"></span><button class="btn primary" id="save">Save settings</button></div>
    </div>
    <div class="card" style="margin-top:14px">
      <h3>Quick film</h3>
      <label>Story writer</label>
      <select id="aw"><option value="offline">Built-in offline writer (free, no internet, original stories)</option>
        <option value="ai">My AI writer (chosen above): unlimited new stories, any theme or language</option></select>
      <label>Narration voice engine</label>
      <select id="vp"><option value="kokoro">Offline neural voices (Kokoro, free, works without internet)</option>
        <option value="elevenlabs">ElevenLabs (paid, your key; offline voices as backup)</option></select>
      <label><input type="checkbox" id="edge" ${s.edge_fallback ? "checked" : ""}> Use the free online voice (edge-tts) as a backup.
        <span class="muted">Unofficial service: it may stop working, and its commercial terms are unclear.</span></label>
      <label>ElevenLabs key ${s.elevenlabs_key_set ? "<span class='pill ok'>set</span>" : ""}</label>
      <div class="row"><input type="password" id="ekey" placeholder="xi-..." style="flex:1">
        ${s.elevenlabs_key_set ? `<button class="btn small danger" id="eclr">Remove</button>` : ""}</div>
      <label>ElevenLabs voice ID</label><input type="text" id="evoice" value="${esc(s.elevenlabs_voice || "")}">
      <label>Watermark (small text in the corner, optional)</label><input type="text" id="wm" maxlength="40" value="${esc(s.watermark || "")}">
      <label><input type="checkbox" id="gpu" ${s.gpu_encode !== false ? "checked" : ""}> Use the graphics card for video encoding when it can (NVIDIA, Intel, AMD)</label>
      <label><input type="checkbox" id="rep" ${s.allow_repeat ? "checked" : ""}> Allow a story the app already made (normally blocked, so every video is different)</label>
      <p class="muted" style="font-size:13px">Keys are encrypted with your Windows account (DPAPI) and never written to logs.</p>
    </div>`;
  $("#aw").value = s.auto_writer || "offline";
  $("#vp").value = s.voice_provider || "kokoro";
  const eclr = $("#eclr");
  if (eclr)
    eclr.onclick = async () => {
      S.boot.settings = (await call("save_settings", { clear_elevenlabs_key: true })).settings;
      renderSettings();
    };
  $("#model").value = s.model;
  $("#effort").value = s.effort;
  let writer = w;
  const showWriter = () => {
    $$(".wbox").forEach((b) => b.classList.toggle("hidden", b.id !== "w-" + writer));
    $$(".writer").forEach((c) => c.classList.toggle("sel", c.dataset.w === writer));
    $("#test").classList.toggle("hidden", writer === "manual");
  };
  $$(".writer").forEach((c) => (c.onclick = () => ((writer = c.dataset.w), showWriter())));
  showWriter();
  $$("[data-url]").forEach((b) => (b.onclick = () => API.open_url(b.dataset.url)));
  $("#gref").onclick = async () => {
    try {
      const k = $("#gkey").value.trim();
      if (k) S.boot.settings = (await call("save_settings", { gemini_key: k, writer })).settings;
      const r = await call("gemini_models");
      $("#gmodel").innerHTML = r.models.map((m) => `<option>${esc(m)}</option>`).join("");
      if (r.models.includes(s.gemini_model)) $("#gmodel").value = s.gemini_model;
      toast(`${r.models.length} models found.`);
    } catch (e) {
      toast(e.message, true);
    }
  };
  const gclr = $("#gclr");
  if (gclr)
    gclr.onclick = async () => {
      S.boot.settings = (await call("save_settings", { clear_gemini_key: true })).settings;
      renderSettings();
    };
  const values = () => ({
    writer,
    gemini_key: $("#gkey").value,
    gemini_model: $("#gmodel").value,
    model: $("#model").value,
    effort: $("#effort").value,
    channel_name: $("#chan").value,
    projects_dir: $("#pdir").value,
    workers: +$("#workers").value || 0,
    auto_update: $("#au").checked,
    api_key: $("#key").value,
    auto_writer: $("#aw").value,
    voice_provider: $("#vp").value,
    edge_fallback: $("#edge").checked,
    elevenlabs_key: $("#ekey").value,
    elevenlabs_voice: $("#evoice").value,
    watermark: $("#wm").value,
    gpu_encode: $("#gpu").checked,
    allow_repeat: $("#rep").checked,
  });
  $("#save").onclick = async () => {
    try {
      const r = await call("save_settings", values());
      S.boot.settings = r.settings;
      toast("Saved.");
      renderSettings();
      refreshRecent();
    } catch (e) {
      toast(e.message, true);
    }
  };
  $("#test").onclick = async () => {
    try {
      const r = await call("save_settings", values());
      S.boot.settings = r.settings;
      await runJob(API.test_key(), "Testing the AI writer");
      toast("It works.");
      renderSettings();
    } catch (e) {
      toast(e.message, true);
    }
  };
  const clr = $("#clr");
  if (clr)
    clr.onclick = async () => {
      const r = await call("save_settings", { clear_key: true });
      S.boot.settings = r.settings;
      renderSettings();
    };
  $("#pick").onclick = async () => {
    const r = await call("pick_folder");
    if (r.path) $("#pdir").value = r.path;
  };
  $("#chk").onclick = () => checkUpdate(true);
  $("#logs").onclick = () => call("open_logs");
}

/* ------------------------------------------------------------------ updates + setup */
async function checkUpdate(verbose) {
  try {
    const u = (await call("check_update")).update;
    const box = $("#update-box");
    if (u.available) {
      box.classList.remove("hidden");
      box.innerHTML = `<b>Update ${esc(u.latest)} available</b><div class="muted" style="margin:4px 0 8px">You have ${esc(u.current)}. Your films, templates and settings are kept.</div><button class="btn primary small wide" id="upd">${ic("rocket")}Install update</button>`;
      $("#upd").onclick = async () => {
        try {
          await runJob(API.install_update(), "Downloading the update");
          toast("The installer is running. The app will restart.");
        } catch (e) {
          toast(e.message, true);
        }
      };
    } else if (verbose) toast(u.reason ? `No update (${u.reason}).` : `You have the latest version (${u.current}).`);
  } catch (e) {
    if (verbose) toast(e.message, true);
  }
}
function renderSetup() {
  $("#view-setup").innerHTML = `<h1>Welcome to Story Film Studio</h1>
    <p class="sub">One-time setup: download the offline narration voices (about 350 MB). After this, voice, animation, music and sound all run on this computer.</p>
    <button class="btn primary" id="dl">${ic("download")}Download voices</button>`;
  $("#dl").onclick = async () => {
    try {
      await runJob(API.install_voice(), "Downloading voices");
      S.boot.voice_ready = true;
      toast("Voices installed.");
      await goHome();
    } catch (e) {
      toast(e.message, true);
    }
  };
}
async function goHome() {
  const b = await call("bootstrap");
  S.boot = b;
  S.templates = b.templates;
  if (!b.voice_ready) {
    renderSetup();
    return show("setup");
  }
  renderHome();
  show("home");
}

/* ------------------------------------------------------------------ start */
async function start() {
  API = window.pywebview.api;
  try {
    const b = await call("bootstrap");
    S.boot = b;
    S.templates = b.templates;
    $("#version").textContent = "Version " + b.version;
    await refreshRecent();
    if (!b.voice_ready) {
      renderSetup();
      show("setup");
    } else {
      renderAuto();
      show("auto");
    }
    if (b.settings.auto_update) checkUpdate(false);
  } catch (e) {
    toast(e.message, true);
  }
  $("#btn-new").innerHTML = ic("plus") + "New film";
  const navIcons = { auto: "wand-sparkles", home: "film", templates: "layout-template", settings: "settings" };
  $$(".nav-link").forEach((l) => (l.innerHTML = ic(navIcons[l.dataset.view]) + l.textContent));
  $("#btn-new").onclick = () => {
    renderHome();
    show("home");
  };
  $$(".nav-link").forEach(
    (a) =>
      (a.onclick = async (e) => {
        e.preventDefault();
        const v = a.dataset.view;
        if (v === "auto") await goAuto();
        else if (v === "home") await goHome();
        else if (v === "templates") {
          await renderTemplates();
          show("templates");
        } else if (v === "settings") {
          renderSettings();
          show("settings");
        }
      }),
  );
  $("#act-cancel").onclick = () => S.activeJob && API.cancel(S.activeJob);
  $("#act-toggle").onclick = () => $("#act-body").classList.toggle("hidden");
}
if (window.pywebview && window.pywebview.api) start();
else window.addEventListener("pywebviewready", start);
