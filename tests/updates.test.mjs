// updates.js: the banner of a newer release on both pages, and its «Actualizar ahora». Each node is dumped as one line
// (show in page.mjs), so a class, an attribute or a text that changes shows up as a failing line.

import assert from "node:assert/strict";
import { test } from "vitest";
import {
  answering,
  load,
  payload,
  reply,
  settle,
  show,
  showAll,
  teamFixes,
  teamPage,
  teamPayload,
  UP_TO_DATE,
} from "./page.mjs";

const OFFER = {
  available: true,
  current: "1.1.0",
  latest: "1.2.0",
  url: "https://github.com/r/releases/tag/v1.2.0",
  local: true,
  how: "auto",
};
const PLUGIN_NOTE = [
  "p",
  '  "Las skills de Claude Code se actualizan con "',
  '  code "claude plugin update odoo@odoo-wrapper"',
  '  "."',
];
const upgradeNote = (lead) => [
  "p",
  `  "${lead}"`,
  '  "Para instalarla, ejecuta "',
  '  code "uv tool upgrade odoo-wrapper"',
  '  " en una terminal del ordenador: el dashboard se reinicia solo."',
];

test("the update banner hides without an update and offers the right way to install when there is one", () => {
  const page = teamPage();
  const banner = page.document.getElementById("updateBanner");
  const showUpdate = page.run("showUpdate");

  showUpdate({ ...OFFER, available: false });
  assert.deepEqual([banner.classList.contains("hidden"), banner.children.length], [true, 0]);

  assert.equal(showUpdate(OFFER), OFFER);
  assert.equal(banner.classList.contains("hidden"), false);
  assert.deepEqual(show(banner.children[0]), [
    "p",
    '  strong "Hay una versión nueva, la 1.2.0"',
    '  " (tienes la 1.1.0). "',
    '  a href=https://github.com/r/releases/tag/v1.2.0 target=_blank rel=noopener "Novedades"',
    '  "."',
  ]);
  assert.deepEqual(show(banner.children[1]), [
    "div.update-actions",
    '  button.btn.primary.small type=button "Actualizar ahora"',
    "  span role=status",
  ]);

  showUpdate({ ...OFFER, how: "git" });
  assert.deepEqual(show(banner.children[1]), ["p", '  "Es la instalación de desarrollo: tráela con git."']);
  assert.deepEqual(show(banner.children[2]), PLUGIN_NOTE);

  showUpdate({ ...OFFER, how: "none" });
  assert.deepEqual(show(banner.children[1]), upgradeNote("No encuentro uv en este ordenador. "));
  assert.deepEqual(show(banner.children[2]), PLUGIN_NOTE);

  showUpdate({ ...OFFER, local: false });
  assert.deepEqual(show(banner.children[1]), upgradeNote(""));

  showUpdate({ ...OFFER, how: "bundle" });
  assert.deepEqual(show(banner.children[1]).slice(0, 2), [
    "div.update-actions",
    '  button.btn.primary.small type=button "Actualizar ahora"',
  ]);

  showUpdate({ ...OFFER, how: "bundle", local: false });
  assert.deepEqual(show(banner.children[1]), [
    "p",
    '  "Para instalarla, pulsa «Actualizar ahora» en el panel del ordenador."',
  ]);
  assert.deepEqual(show(banner.children[2]), PLUGIN_NOTE);
});

function updating(route) {
  const timers = [],
    cleared = [];
  let restarting = false;
  const page = teamPage({
    fetchImpl: answering((url, opts) => (restarting ? route(url, opts) : undefined)),
    globals: {
      setTimeout: (fn, ms) => {
        if (ms === 2000) {
          fn();
          return 0;
        }
        timers.push([fn, ms]);
        return timers.length;
      },
      clearTimeout: (id) => cleared.push(id),
    },
  });
  return { page, timers, cleared, start: () => (restarting = true) };
}

function installer(page) {
  page.run("showUpdate")(OFFER);
  const [button, note] = page.document.getElementById("updateBanner").children[1].children;
  return { button, note };
}

test("«Actualizar ahora» asks twice, installs, waits for the new version and reloads", async () => {
  let release;
  const gate = new Promise((resolve) => {
    release = resolve;
  });
  let gets = 0;
  const { page, timers, cleared, start } = updating(async (url, opts) => {
    if (url !== "/api/update") return undefined;
    if (opts) {
      await gate;
      return reply({ skills: "" });
    }
    gets += 1;
    if (gets === 1) throw new Error("sin red");
    if (gets === 2) return reply({ current: "1.1.0" });
    if (gets === 3) return reply({ error: "ocupado" }, 503);
    return reply({ current: "1.2.0" });
  });
  await settle();
  start();
  const { button, note } = installer(page);
  assert.equal(note.textContent, "");
  await button.listeners.click[0]();
  assert.equal(button.textContent, "¿Instalar la 1.2.0?");
  assert.deepEqual(
    timers.map(([, ms]) => ms),
    [4000],
  );
  timers[0][0]();
  assert.equal(button.textContent, "Actualizar ahora");
  await button.listeners.click[0]();
  const done = button.listeners.click[0]();
  assert.deepEqual(cleared, [2]);
  assert.deepEqual(
    [button.disabled, button.textContent, note.textContent],
    [true, "Instalando…", "Puede tardar un minuto."],
  );
  const banner = page.document.getElementById("updateBanner");
  page.run("showUpdate")({ ...OFFER, available: false });
  assert.equal(banner.classList.contains("hidden"), false);
  release();
  await done;
  assert.equal(gets, 4);
  assert.equal(note.textContent, "Instalada: reiniciando el panel…");
  assert.equal(page.calls.reload, 1);
  assert.deepEqual(page.calls.warnings, ["[odoo] waiting for the restarted dashboard failed: Error: sin red"]);
});

test("«Actualizar ahora» says when the skills were not updated", async () => {
  const { page, start } = updating(async (url, opts) => {
    if (url !== "/api/update") return undefined;
    return opts ? reply({ skills: "no encuentro claude" }) : reply({ current: "1.2.0" });
  });
  await settle();
  start();
  const { button, note } = installer(page);
  await button.listeners.click[0]();
  await button.listeners.click[0]();
  assert.deepEqual([button.textContent, button.disabled, page.calls.reload], ["Instalada", true, 0]);
  assert.deepEqual(showAll(note.children), [
    '"La 1.2.0 ya funciona, pero las skills de Claude Code no se han actualizado (no encuentro claude). Ejecuta "',
    'code "claude plugin update odoo@odoo-wrapper"',
    '" y recarga esta página."',
  ]);
});

test("«Actualizar ahora» gives up after ninety polls and becomes usable again", async () => {
  let gets = 0;
  const { page, start } = updating(async (url, opts) => {
    if (url !== "/api/update") return undefined;
    if (opts) return reply({ skills: "" });
    gets += 1;
    return reply({ current: "1.1.0" });
  });
  await settle();
  start();
  const { button, note } = installer(page);
  await button.listeners.click[0]();
  await button.listeners.click[0]();
  assert.equal(gets, 90);
  assert.equal(
    note.textContent,
    "No se pudo actualizar: el panel no ha vuelto en tres minutos: mira ~/.odoo_dashboard/dashboard.log",
  );
  assert.deepEqual([button.disabled, button.textContent], [false, "Actualizar ahora"]);
});

test("a failed update check leaves a trace in the console", async () => {
  const page = teamPage({
    fetchImpl: answering((url) => {
      if (url === "/api/update") throw new Error("sin red");
    }),
  });
  await settle();
  assert.deepEqual(page.calls.warnings, ["[odoo] the update check failed: Error: sin red"]);
});

test("a newer version shows the banner on both pages, and «Actualizaciones» checks now and says the answer", async () => {
  const newer = {
    available: true,
    current: "1.0.0",
    latest: "1.1.0",
    url: "https://github.com/r/releases/tag/v1.1.0",
    error: "",
  };
  let answer = newer;
  const urls = [];
  const fetchImpl = async (url) => {
    urls.push(url);
    if (url.startsWith("/api/update")) {
      if (answer instanceof Error) throw answer;
      const body = answer;
      return { ok: !body.refused, status: body.refused ? 401 : 200, json: async () => body };
    }
    return { ok: true, status: 200, json: async () => (url.includes("fixes") ? teamFixes() : teamPayload()) };
  };
  for (const [entry, path] of [
    ["app.js", "/"],
    ["team.js", "/gestion"],
  ]) {
    const page = load({ entry, path, fetchImpl });
    await settle();
    const banner = page.document.getElementById("updateBanner");
    assert.equal(banner.classList.contains("hidden"), false, entry);
    assert.deepEqual(
      banner.children.map((c) => c.tagName),
      ["P", "P", "P"],
    );
    assert.deepEqual(
      banner.querySelectorAll("code").map((c) => c.textContent),
      ["uv tool upgrade odoo-wrapper", "claude plugin update odoo@odoo-wrapper"],
    );
    assert.equal(banner.children[0].children[0].textContent, "Hay una versión nueva, la 1.1.0");
    assert.equal(banner.children[0].children[1], " (tienes la 1.0.0). ");
    const notes = banner.querySelectorAll("a")[0];
    assert.deepEqual(
      [notes.textContent, notes.href, notes.target, notes.rel],
      ["Novedades", newer.url, "_blank", "noopener"],
    );
    assert.ok(
      page.calls.timers.some(([, ms]) => ms === 3600000),
      entry,
    );
  }

  const page = load({ fetchImpl });
  await settle();
  const doc = page.document,
    banner = doc.getElementById("updateBanner"),
    note = doc.getElementById("settingsNote");
  const poll = page.calls.timers.find(([, ms]) => ms === 3600000)[0];
  answer = { refused: true, error: "no autorizado" };
  await poll();
  await settle();
  assert.equal(banner.classList.contains("hidden"), false);
  answer = new Error("sin red");
  await poll();
  await settle();
  assert.equal(banner.classList.contains("hidden"), false);

  page.run("openSettings()");
  const check = doc
    .getElementById("settingsDialog")
    .querySelectorAll(".btn")
    .find((b) => b.textContent === "Buscar ahora");
  const cases = [
    [UP_TO_DATE, "Tienes la última versión, la 1.1.0.", true],
    [newer, "Hay una versión nueva: el aviso de arriba dice cómo instalarla.", false],
    [
      { ...UP_TO_DATE, latest: null, url: null, error: "No se pudo consultar GitHub: HTTP Error 403" },
      "No se pudo consultar GitHub: HTTP Error 403",
      true,
    ],
    [new Error("sin red"), "No se pudo buscar actualizaciones: sin red", true],
  ];
  for (const [next, text, hidden] of cases) {
    answer = next;
    await check.listeners.click[0]();
    assert.deepEqual([note.textContent, banner.classList.contains("hidden"), check.disabled], [text, hidden, false]);
  }
  assert.equal(urls.filter((u) => u === "/api/update?fresh").length, 4);
});

test("on the machine itself «Actualizar ahora» installs after a second click, waits for the restart and reloads", async () => {
  const newer = {
    available: true,
    current: "1.0.0",
    latest: "1.1.0",
    url: "https://github.com/r/releases/tag/v1.1.0",
    error: "",
    local: true,
    how: "auto",
  };
  const state = { answer: newer, install: { ok: true, status: 200, body: { ok: true } }, down: false };
  const posts = [];
  const page = load({
    fetchImpl: async (url, opts) => {
      if (url === "/api/update" && opts?.method === "POST") {
        posts.push(url);
        const { ok, status, body } = state.install;
        return { ok, status, json: async () => body };
      }
      if (url.startsWith("/api/update")) {
        if (state.down) throw new Error("reiniciando");
        return { ok: true, status: 200, json: async () => state.answer };
      }
      return { ok: true, status: 200, json: async () => payload([]) };
    },
  });
  await settle();
  const doc = page.document,
    banner = doc.getElementById("updateBanner");
  const button = () => banner.querySelectorAll("button")[0];
  const note = () => banner.querySelectorAll("span")[0];
  const waits = () => (page.calls.timeouts || []).filter(([, ms]) => ms === 2000);
  const drive = async (steps = 3) => {
    for (let done = 0; done < steps; done++) {
      await settle();
      const pending = waits().splice(0);
      page.calls.timeouts = (page.calls.timeouts || []).filter(([, ms]) => ms !== 2000);
      if (!pending.length) return;
      for (const [fn] of pending) fn();
    }
  };
  assert.equal(
    banner.querySelectorAll("code").some((c) => c.textContent === "uv tool upgrade odoo-wrapper"),
    false,
  );
  assert.deepEqual(
    banner.children.map((c) => c.className || c.tagName),
    ["P", "update-actions"],
  );
  assert.equal(banner.querySelectorAll("code").length, 0);
  assert.deepEqual(banner.children.at(-1).children, [button(), note()]);
  assert.equal(button().textContent, "Actualizar ahora");

  button().listeners.click[0]();
  assert.equal(button().textContent, "¿Instalar la 1.1.0?");
  page.calls.timeouts.find(([, ms]) => ms === 4000)[0]();
  assert.equal(button().textContent, "Actualizar ahora");
  assert.equal(posts.length, 0);

  state.install = { ok: false, status: 502, body: { error: "uv no pudo instalarla: boom" } };
  button().listeners.click[0]();
  await button().listeners.click[0]();
  assert.deepEqual(
    [note().textContent, button().disabled, button().textContent],
    ["No se pudo actualizar: uv no pudo instalarla: boom", false, "Actualizar ahora"],
  );

  state.install = { ok: true, status: 200, body: { ok: true } };
  state.down = true;
  button().listeners.click[0]();
  const installing = button().listeners.click[0]();
  await settle();
  assert.deepEqual(
    [button().disabled, button().textContent, note().textContent],
    [true, "Instalando…", "Instalada: reiniciando el panel…"],
  );
  const kept = button();
  page.run("showUpdate({ available: false })");
  assert.equal(banner.classList.contains("hidden"), false);
  await drive();
  state.down = false;
  await drive();
  assert.equal(page.calls.reload, 0);
  state.answer = { ...newer, current: "1.1.0", available: false };
  await drive();
  await installing;
  assert.equal(page.calls.reload, 1);
  assert.equal(button(), kept);

  state.answer = newer;
  const stuck = load({
    fetchImpl: async (url, opts) => ({
      ok: true,
      status: 200,
      json: async () => (opts?.method === "POST" ? { ok: true } : url.startsWith("/api/update") ? newer : payload([])),
    }),
  });
  await settle();
  const stuckBanner = stuck.document.getElementById("updateBanner");
  const stuckButton = stuckBanner.querySelectorAll("button")[0];
  stuckButton.listeners.click[0]();
  const pending = stuckButton.listeners.click[0]();
  for (let i = 0; i < 100; i++) {
    await settle();
    const timers = (stuck.calls.timeouts || []).filter(([, ms]) => ms === 2000);
    stuck.calls.timeouts = [];
    for (const [fn] of timers) fn();
  }
  await pending;
  assert.match(stuckBanner.querySelectorAll("span")[0].textContent, /el panel no ha vuelto en tres minutos/);
  assert.equal(stuck.calls.reload, 0);

  let restartedYet = false;
  const partial = load({
    fetchImpl: async (url, opts) => ({
      ok: true,
      status: 200,
      json: async () =>
        opts?.method === "POST"
          ? { ok: true, skills: "marketplace not found" }
          : url.startsWith("/api/update")
            ? restartedYet
              ? { ...newer, current: "1.2.0" }
              : { ...newer, latest: "1.2.0" }
            : payload([]),
    }),
  });
  await settle();
  const partialBanner = partial.document.getElementById("updateBanner");
  const partialButton = partialBanner.querySelectorAll("button")[0];
  partialButton.listeners.click[0]();
  const partialRun = partialButton.listeners.click[0]();
  await settle();
  restartedYet = true;
  for (const [fn] of partial.calls.timeouts.filter(([, ms]) => ms === 2000)) fn();
  await partialRun;
  const said = partialBanner.querySelectorAll("span")[0];
  assert.deepEqual([partial.calls.reload, partialButton.textContent, partialButton.disabled], [0, "Instalada", true]);
  assert.equal(
    said.children[0],
    "La 1.2.0 ya funciona, pero las skills de Claude Code no se han actualizado " + "(marketplace not found). Ejecuta ",
  );
  assert.equal(said.children[1].textContent, "claude plugin update odoo@odoo-wrapper");

  const texts = (how) => {
    const other = load({
      fetchImpl: async (url) => ({
        ok: true,
        status: 200,
        json: async () => (url.startsWith("/api/update") ? { ...newer, how } : payload([])),
      }),
    });
    return settle().then(() =>
      other.document
        .getElementById("updateBanner")
        .children.map((p) => p.children.filter((c) => typeof c === "string").join("")),
    );
  };
  assert.equal((await texts("git"))[1], "Es la instalación de desarrollo: tráela con git.");
  assert.match((await texts("manual"))[1], /^No encuentro uv en este ordenador\. Para instalarla, ejecuta/);
});
