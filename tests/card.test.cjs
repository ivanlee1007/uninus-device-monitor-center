"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const { installHarness } = require("./card-harness.cjs");

const settle = (ms = 320) => new Promise((resolve) => setTimeout(resolve, ms));

function makeDevice(index, over = {}) {
  return {
    subentry_id: `sub-${index}`,
    name: `水桶 ${index}`,
    device_id: `dev-${index}`,
    device_name: `UM-R2001A_${index}`,
    manufacturer: "UNiNUS",
    model: "R2",
    rep: {
      entity_id: `sensor.a${index}`,
      entity_name: `感測器 ${index}`,
      mode: "state",
      attribute: null,
      value: "on",
      available: true,
      last_changed: "2026-12-14T08:00:00+08:00",
    },
    labels: [
      {
        entity_id: `sensor.b${index}`,
        entity_name: `標籤 ${index}`,
        mode: "attribute",
        attribute: "battery",
        value: 88,
        available: true,
        last_changed: "2026-12-14T08:05:00+08:00",
      },
    ],
    ...over,
  };
}

function makeSnapshot(devices, entryId = "entry-1", title = "中心 A") {
  const counts = {
    devices: devices.length,
    labels: devices.reduce((total, device) => total + (device.labels || []).length, 0),
    entities: devices.reduce((total, device) => {
      const ids = [device.rep && device.rep.entity_id, ...(device.labels || []).map((label) => label.entity_id)];
      return total + new Set(ids.filter(Boolean)).size;
    }, 0),
    invalid: 0,
  };
  return {
    schema_version: 1,
    generated_at: "2026-12-14T08:30:00+08:00",
    centers: [{ entry_id: entryId, title, counts, devices }],
    totals: { ...counts },
  };
}

function makeHass(source) {
  const calls = [];
  const serviceCalls = [];
  return {
    calls,
    serviceCalls,
    // M7: zh-Hant is the primary locale; tests asserting EN copy override it.
    language: "zh-TW",
    callWS(message) {
      calls.push(message);
      if (typeof source === "function") return source(message, calls.length);
      if (source instanceof Error) return Promise.reject(source);
      return Promise.resolve(source);
    },
    callService(domain, service, data) {
      serviceCalls.push({ domain, service, data });
      return Promise.resolve();
    },
  };
}

function newCard(config = {}) {
  const { Card } = installHarness();
  const card = new Card();
  card.setConfig(config);
  return card;
}

function shell(card) {
  return card.shadowRoot.querySelector(".shell");
}

test("setConfig defaults render grid mode with fallback title", () => {
  const card = newCard({});
  assert.equal(shell(card).dataset.mode, "grid");
  assert.match(card.shadowRoot.innerHTML, /UNiNUS 設備監控中心/);
});

test("unknown or future display modes fall back to grid (tiles lands in M4)", () => {
  assert.equal(shell(newCard({ display_mode: "tiles" })).dataset.mode, "grid");
  assert.equal(shell(newCard({ display_mode: "bogus" })).dataset.mode, "grid");
  assert.equal(shell(newCard({ display_mode: "grid" })).dataset.mode, "grid");
});

test("hass triggers debounced snapshot fetch and renders KPI + device cards", async () => {
  const card = newCard({});
  const snapshot = makeSnapshot([makeDevice(1), makeDevice(2), makeDevice(3)]);
  const hass = makeHass(snapshot);
  card.hass = hass;
  assert.equal(hass.calls.length, 0, "fetch must be debounced, not immediate");
  await settle();
  assert.equal(hass.calls.length, 1);
  assert.equal(hass.calls[0].type, "uninus_device_monitor_center/snapshot");
  const html = card.shadowRoot.innerHTML;
  assert.match(html, /<b>3<\/b> 監控裝置/);
  assert.match(html, /kpi-total/);
  assert.equal(card.shadowRoot.querySelectorAll(".device-card").length, 3);
  assert.match(html, /水桶 1/);
  assert.match(html, /sensor\.a1/);
  assert.match(html, /標籤 1/); // label row name
  assert.match(html, />88</); // label row value
});

test("entry_id config narrows the feed request", async () => {
  const card = newCard({ entry_id: "entry-9" });
  const hass = makeHass(makeSnapshot([makeDevice(1)]));
  card.hass = hass;
  await settle();
  assert.equal(hass.calls[0].entry_id, "entry-9");
});

test("device card click opens the drawer with rep + labels; close hides it", async () => {
  const card = newCard({});
  card.hass = makeHass(makeSnapshot([makeDevice(1)]));
  await settle();
  const [button] = card.shadowRoot.querySelectorAll(".device-card");
  assert.equal(button.dataset.subentryId, "sub-1");
  button.click();
  let html = card.shadowRoot.innerHTML;
  assert.match(html, /id="drawer"/);
  assert.match(html, /id="drawer-close"/);
  assert.match(html, /id="drawer-backdrop"/);
  assert.match(html, /sensor\.a1/); // representative entity in drawer
  assert.match(html, /標籤 1/); // label detail in drawer
  assert.match(html, /2026-12-14T08:05:00\+08:00/); // label timestamp
  card.shadowRoot.querySelector("#drawer-close").click();
  html = card.shadowRoot.innerHTML;
  assert.doesNotMatch(html, /id="drawer"/);
});

test("filter input narrows device cards and restores focus + caret", async () => {
  const card = newCard({});
  card.hass = makeHass(makeSnapshot([makeDevice(1), makeDevice(2, { name: "水冷 B" })]));
  await settle();
  const filter = card.shadowRoot.querySelector("#filter-input");
  assert.ok(filter);
  filter.value = "水冷";
  filter.fire("input");
  const visible = card.shadowRoot.querySelectorAll(".device-card");
  assert.equal(visible.length, 1);
  assert.match(card.shadowRoot.innerHTML, /水冷 B/);
  const next = card.shadowRoot.querySelector("#filter-input");
  assert.equal(global.document.activeElement, next, "focus must survive re-render");
  assert.deepEqual(next.caret, { start: 2, end: 2 }, "caret restored to end");
  assert.equal(next.value, "水冷");
});

test("adversarial feed values are escaped, never injected as markup", async () => {
  const card = newCard({});
  const evil = makeDevice(1, {
    name: '<img src=x onerror="window.__xss=1">',
    device_name: '"><script>window.__xss=2</script>',
  });
  evil.rep.entity_name = "<b onmouseover=alert(1)>x</b>";
  card.hass = makeHass(makeSnapshot([evil]));
  await settle();
  const html = card.shadowRoot.innerHTML;
  assert.doesNotMatch(html, /<img src=x/i, "raw img tag leaked into markup");
  assert.doesNotMatch(html, /<script/i, "raw script tag leaked into markup");
  assert.doesNotMatch(html, /onerror="window\.__xss/i, "raw event handler leaked");
  assert.match(html, /&lt;img src=x/, "escaped text must be present");
  assert.equal(global.window.__xss, undefined);
});

test("feed errors render a retry state and retry refetches", async () => {
  let fail = true;
  const card = newCard({});
  const hass = makeHass((message, count) => {
    if (fail) return Promise.reject(new Error("WS 連線中斷"));
    return Promise.resolve(makeSnapshot([makeDevice(4)]));
  });
  card.hass = hass;
  await settle();
  assert.match(card.shadowRoot.innerHTML, /監控資料無法讀取/);
  const retry = card.shadowRoot.querySelector("#retry-feed");
  assert.ok(retry, "retry button must exist");
  fail = false;
  retry.click();
  await settle();
  assert.equal(card.shadowRoot.querySelectorAll(".device-card").length, 1);
  assert.match(card.shadowRoot.innerHTML, /水桶 4/);
});

test("empty states render guidance and the settings button opens the overlay", async () => {
  const { assigned } = installHarness();
  // No centers at all → onboarding guidance.
  const card = newCard({});
  card.hass = makeHass({
    schema_version: 1,
    generated_at: "2026-12-14T08:30:00+08:00",
    centers: [],
    totals: { devices: 0, labels: 0, entities: 0, invalid: 0 },
  });
  await settle();
  let html = card.shadowRoot.innerHTML;
  assert.match(html, /id="state-noCenters"/);
  assert.match(html, /尚未設定監控中心/);
  let buttons = card.shadowRoot.querySelectorAll("#open-settings");
  assert.ok(buttons.length >= 1);
  buttons[0].click();
  // M8: ⚙ opens the in-card settings overlay; it no longer navigates away.
  html = card.shadowRoot.innerHTML;
  assert.match(html, /class="set-panel"/, "overlay panel renders");
  assert.match(html, /id="set-mask"/, "overlay mask renders");
  assert.equal(assigned.length, 0, "⚙ does not navigate to the backend");
  assert.equal((html.match(/data-settab="/g) || []).length, 5, "five settings tabs");
  assert.match(html, /data-setaction="add-device"/, "add-device button renders");

  // Center exists but has no devices → add-device guidance (settings stays reachable).
  const other = newCard({});
  other.hass = makeHass(makeSnapshot([], "entry-0"));
  await settle();
  html = other.shadowRoot.innerHTML;
  assert.match(html, /id="state-noDevices"/);
  assert.match(html, /尚未新增監視裝置/);
  const stateButtons = other.shadowRoot.querySelectorAll("#state-open-settings");
  assert.equal(stateButtons.length, 1, "prominent state settings button");
  assert.ok(other.shadowRoot.querySelectorAll("#open-settings").length >= 1, "head settings button");
  stateButtons[0].click();
  assert.match(other.shadowRoot.innerHTML, /class="set-panel"/, "state button opens the overlay too");
});

test("settings overlay renders device rows and every tab's shell", async () => {
  const card = newCard({});
  card.hass = makeHass(makeSnapshot([makeDevice(1), makeDevice(2)], "entry-1"));
  await settle();
  card._openSettings();
  const html = card.shadowRoot.innerHTML;
  assert.match(html, /class="set-panel"/);
  // Devices tab lists the snapshot devices (settings table rows).
  assert.match(html, /data-subentry-id="sub-1"/);
  assert.match(html, /水桶 1/);
  assert.match(html, /data-setaction="edit-device"/);
  assert.match(html, /data-setaction="remove-device"/);
  // All five tab buttons render with their i18n labels.
  for (const tab of ["devices", "severity", "alerts", "groups", "audit"]) {
    assert.match(html, new RegExp(`data-settab="${tab}"`), `tab ${tab}`);
  }
  assert.match(html, /設定功能|Settings/);
});

test("fifty devices all render as sub-cards", async () => {
  const card = newCard({});
  const devices = Array.from({ length: 50 }, (_, index) => makeDevice(index + 1));
  card.hass = makeHass(makeSnapshot(devices));
  await settle();
  assert.equal(card.shadowRoot.querySelectorAll(".device-card").length, 50);
  assert.match(card.shadowRoot.innerHTML, /<b>50<\/b> 監控裝置/);
});

test("stale snapshot responses are discarded by the epoch guard", async () => {
  const card = newCard({});
  let releaseStale;
  const stalePromise = new Promise((resolve) => { releaseStale = resolve; });
  const staleSnapshot = makeSnapshot([makeDevice(9, { name: "STALE-A" })], "entry-stale");
  const freshSnapshot = makeSnapshot([makeDevice(8, { name: "FRESH-B" })], "entry-fresh");
  const hass = makeHass((message, count) =>
    count === 1 ? stalePromise : Promise.resolve(freshSnapshot)
  );
  card.hass = hass;
  await settle(); // first fetch starts and stays pending
  assert.equal(hass.calls.length, 1);
  card.hass = hass; // second fetch supersedes the first
  await settle();
  assert.equal(hass.calls.length, 2);
  assert.match(card.shadowRoot.innerHTML, /FRESH-B/);
  releaseStale(staleSnapshot); // the old response lands late
  await settle(50);
  assert.match(card.shadowRoot.innerHTML, /FRESH-B/, "stale render must not replace fresh");
  assert.doesNotMatch(card.shadowRoot.innerHTML, /STALE-A/);
});

test("center selector switches the projected center", async () => {
  const card = newCard({});
  const first = makeSnapshot([makeDevice(1)], "entry-1", "中心一");
  const second = makeSnapshot([makeDevice(2, { name: "第二中心裝置" })], "entry-2", "中心二");
  const both = {
    schema_version: 1,
    generated_at: "2026-12-14T08:30:00+08:00",
    centers: [first.centers[0], second.centers[0]],
    totals: { devices: 2, labels: 2, entities: 4, invalid: 0 },
  };
  card.hass = makeHass(both);
  await settle();
  assert.match(card.shadowRoot.innerHTML, /水桶 1/);
  const select = card.shadowRoot.querySelector("#center-select");
  assert.ok(select, "selector must exist with multiple centers");
  select.value = "entry-2";
  select.fire("change");
  await settle(50);
  assert.match(card.shadowRoot.innerHTML, /第二中心裝置/);
  assert.doesNotMatch(card.shadowRoot.innerHTML, /水桶 1</);
});

// -- M3: severity rendering (docs/02 §6 套用地點) ---------------------------

function severityFixture(level, color) {
  return {level, color, reason: "rule_matched#0"};
}

test("severity lands on sub-card edge, level chip, rep value, label dot, KPI and drawer", async () => {
  const card = newCard({});
  const device = makeDevice(1, {severity: severityFixture("warning", "#ef6c00")});
  device.rep.severity = severityFixture("warning", "#ef6c00");
  device.labels[0].severity = {level: "info", color: "#0288d1", reason: "label_custom"};
  const snapshot = makeSnapshot([device]);
  snapshot.centers[0].counts.severity = {normal: 0, info: 0, warning: 1, critical: 0, offline: 0};
  snapshot.totals.severity = snapshot.centers[0].counts.severity;
  card.hass = makeHass(snapshot);
  await settle();
  let html = card.shadowRoot.innerHTML;
  // sub-card top edge carries the rule color; the head carries the device glyph + level chip (proposal E)
  assert.match(html, /border-top: 3px solid #ef6c00/);
  assert.match(html, /class="dev-icon"/);  // head device glyph replaces the old availability dot (proposal E)
  // level chip uses the i18n name (fixture hass has no language → en)
  assert.match(html, /sev-chip[^>]*>警告</);
  // rep value colored
  assert.match(html, /rep-value value" style="color:#ef6c00/);
  // label chip dot uses the label's own severity color
  assert.match(html, /class="dot" style="background:#0288d1"/);
  // KPI severity breakdown chip (non-zero levels only)
  assert.match(html, /<b>1<\/b> 警告/);
  assert.doesNotMatch(html, /<b>0<\/b> 正常/);
  // drawer: header chip + rep severity row
  card.shadowRoot.querySelector(".device-card").click();
  html = card.shadowRoot.innerHTML;
  assert.match(html, /<h3>[^<]*水桶 1<\/h3><span class="sev-chip">警告<\/span>/);  // drawer h3 prefixes the device glyph
  assert.match(html, /<dt>等級<\/dt><dd><span class="dot" style="background:#ef6c00"><\/span> 警告<\/dd>/);
});

test("invalid payload colors fall back to the canonical palette, never raw", async () => {
  const card = newCard({});
  const evil = 'red" style="background:url(evil)';
  const device = makeDevice(1, {severity: severityFixture("warning", evil)});
  device.rep.severity = severityFixture("warning", evil);
  card.hass = makeHass(makeSnapshot([device]));
  await settle();
  const html = card.shadowRoot.innerHTML;
  assert.doesNotMatch(html, /url\(evil/, "raw color must never reach markup");
  assert.doesNotMatch(html, /background:url/, "raw color must never reach markup");
  // canonical palette fallback for the level
  assert.match(html, /border-top: 3px solid #ef6c00/);
  assert.equal(global.window.__xss, undefined);
});

test("unknown severity levels render neutral (availability fallback)", async () => {
  const card = newCard({});
  const device = makeDevice(1, {severity: {level: "bogus", color: "#ffffff", reason: "x"}});
  device.rep.severity = {level: "bogus", color: "#ffffff", reason: "x"};
  card.hass = makeHass(makeSnapshot([device]));
  await settle();
  const html = card.shadowRoot.innerHTML;
  assert.doesNotMatch(html, /border-top: 3px solid/);
  assert.doesNotMatch(html, /class="sev-chip"/);  // CSS text alone must not count
  assert.match(html, /dot-ok|dot-bad/, "M2 availability dot fallback stays");
});

test("severity names follow the hass language", async () => {
  const { Card } = installHarness();
  const card = new Card();
  card.setConfig({});
  const device = makeDevice(1, {severity: severityFixture("critical", "#c62828")});
  device.rep.severity = severityFixture("critical", "#c62828");
  const snapshot = makeSnapshot([device]);
  snapshot.centers[0].counts.severity = {normal: 0, info: 0, warning: 0, critical: 1, offline: 0};
  const hass = {calls: [], language: "zh-TW", callWS: async () => snapshot};
  card.hass = hass;
  await settle();
  assert.match(card.shadowRoot.innerHTML, /sev-chip[^>]*>嚴重</);
  assert.match(card.shadowRoot.innerHTML, /<b>1<\/b> 嚴重/);
  const hassEn = {calls: [], language: "en", callWS: async () => snapshot};
  const card2 = new Card();
  card2.setConfig({});
  card2.hass = hassEn;
  await settle();
  assert.match(card2.shadowRoot.innerHTML, /sev-chip[^>]*>Critical</);
});

// -- M4: heat-tile wall + arrange mode (docs/02 §1/§4/§8) --------------------

test("wall mode renders tiles with severity bar, value color, meta and offline hatch", async () => {
  const card = newCard({ display_mode: "wall" });
  const device = makeDevice(1, { severity: severityFixture("offline", "#78909c") });
  device.rep.severity = severityFixture("offline", "#78909c");
  const hass = makeHass(makeSnapshot([device]));
  hass.language = "zh-TW";
  card.hass = hass;
  await settle();
  const html = card.shadowRoot.innerHTML;
  assert.match(html, /data-mode="wall"/);
  assert.match(html, /class="wall"/);
  assert.match(html, /class="tile tile-offline/);
  assert.match(html, /tile-bar" style="background:#78909c"/);
  assert.match(html, /tile-meta">感測器 1 · 1 子標籤</);
  assert.match(html, /1\/1 裝置 · 熱力磚牆/);
  // wall mode carries no label chips by design (drawer carries the list)
  assert.doesNotMatch(html, /class="chip /);
});

test("mode toggle switches grid⇄wall and emits config-changed", async () => {
  const card = newCard({});
  const hass = makeHass(makeSnapshot([makeDevice(1)]));
  hass.language = "zh-TW";
  card.hass = hass;
  await settle();
  assert.match(card.shadowRoot.innerHTML, /class="grid"/);
  let lastDetail = null;
  card.addEventListener("config-changed", (event) => {
    lastDetail = event.detail;
  });
  card.shadowRoot.querySelector("#toggle-mode").click();
  await settle();
  assert.match(card.shadowRoot.innerHTML, /class="wall"/);
  assert.equal(lastDetail && lastDetail.config.display_mode, "wall");
  card.shadowRoot.querySelector("#toggle-mode").click();
  await settle();
  assert.match(card.shadowRoot.innerHTML, /class="grid"/);
  assert.equal(lastDetail.config.display_mode, "grid");
});

test("arrange mode: handles + draggable, drawer suppressed, finish persists global order", async () => {
  const card = newCard({});
  const hass = makeHass(makeSnapshot([makeDevice(1), makeDevice(2)]));
  hass.language = "zh-TW";
  card.hass = hass;
  await settle();
  card.shadowRoot.querySelector("#toggle-arrange").click();
  await settle();
  let html = card.shadowRoot.innerHTML;
  assert.match(html, /class="shell arrange"/);
  assert.match(html, /class="grid arrange"/);
  assert.match(html, /draggable="true"/);
  assert.match(html, /drag-handle/);
  assert.match(html, /完成排列/);
  // clicking a device while arranging must NOT open the drawer (docs/02 §5)
  card.shadowRoot.querySelector(".device-card").click();
  await settle();
  assert.doesNotMatch(card.shadowRoot.innerHTML, /id="drawer"/);
  // finishing persists the GLOBAL order through the integration service
  card.shadowRoot.querySelector("#toggle-arrange").click();
  await settle();
  assert.equal(hass.serviceCalls.length, 1);
  assert.equal(hass.serviceCalls[0].domain, "uninus_device_monitor_center");
  assert.equal(hass.serviceCalls[0].service, "set_display_order");
  assert.deepEqual(hass.serviceCalls[0].data, {
    entry_id: "entry-1",
    subentry_ids: ["sub-1", "sub-2"],
  });
  html = card.shadowRoot.innerHTML;
  assert.doesNotMatch(html, /class="shell arrange"/);
  assert.doesNotMatch(html, /draggable="true"/);
});

test("_moveInOrder keeps the global order under filtered drags", () => {
  const card = newCard({});
  card._arrange = true;
  card._order = ["sub-1", "sub-2", "sub-3", "sub-4"];
  card._moveInOrder("sub-4", "sub-1", false);
  assert.deepEqual(card._order, ["sub-4", "sub-1", "sub-2", "sub-3"]);
  card._moveInOrder("sub-4", "sub-2", true);
  assert.deepEqual(card._order, ["sub-1", "sub-2", "sub-4", "sub-3"]);
  card._moveInOrder("unknown", "sub-1", true);
  assert.deepEqual(card._order, ["sub-1", "sub-2", "sub-4", "sub-3"]); // no-op guard
});

test("snapshot sync keeps arrange order: kept positions, new ids append, mode-off clears", () => {
  const card = newCard({});
  card._arrange = true;
  card._order = ["sub-2", "sub-1"];
  card._syncOrderWithSnapshot({
    devices: [{ subentry_id: "sub-1" }, { subentry_id: "sub-3" }, { subentry_id: "sub-2" }],
  });
  assert.deepEqual(card._order, ["sub-2", "sub-1", "sub-3"]);
  card._arrange = false;
  card._syncOrderWithSnapshot({ devices: [{ subentry_id: "sub-1" }] });
  assert.equal(card._order, null);
});

test("state values render with their unit; attribute-mode values never do", async () => {
  const card = newCard({});
  const snapshot = makeSnapshot([makeDevice(1)]);
  snapshot.centers[0].devices[0].rep.unit = "%";
  snapshot.centers[0].devices[0].labels[0].unit = "V"; // attribute mode → ignored
  card.hass = makeHass(snapshot);
  await settle();
  const html = card.shadowRoot.innerHTML;
  assert.match(html, /rep-value value"[^>]*>on</);
  assert.match(html, /rep-unit">%</);
  assert.doesNotMatch(html, />88 V</);
  assert.match(html, /l-val[^>]*>88</);
});

// -- M5: alert surfaces (docs/02 §2 🔔 KPI chip, §5.4 drawer section) --------

test("KPI shows the 🔔 active-alert chip only when counts.alerts > 0", async () => {
  const card = newCard({});
  const snapshot = makeSnapshot([makeDevice(1)]);
  const hass = makeHass(snapshot);
  hass.language = "zh-TW";
  card.hass = hass;
  await settle();
  // CSS text alone must not count — assert the rendered chip element
  // (the data-alerts attribute exists only on the alert chip button).
  assert.doesNotMatch(card.shadowRoot.innerHTML, /data-alerts=/);
  snapshot.centers[0].counts.alerts = 2;
  snapshot.totals.alerts = 2;
  card.hass = hass; // reassign → refetch → the mutated snapshot re-renders
  await settle();
  // M7: the chip is a filter button — data-alerts sits between class and >
  assert.match(card.shadowRoot.innerHTML, /kpi-alert"[^>]*>🔔 <b>2<\/b> 告警中/);
});

test("drawer alert section lists matched rules and test-calls via the service", async () => {
  const card = newCard({});
  const device = makeDevice(1);
  device.alerts = {
    active: 1,
    rules: [
      {id: "rule-1", severity: "offline", service: "notify.persist",
       target_summary: "entity_id:sensor.a", enabled: true},
      {id: "rule-2", severity: "offline", service: "notify.off",
       target_summary: "", enabled: false},
    ],
  };
  const hass = makeHass(makeSnapshot([device]));
  hass.language = "zh-TW";
  card.hass = hass;
  await settle();
  card.shadowRoot.querySelector(".device-card").click();
  await settle();
  const html = card.shadowRoot.innerHTML;
  assert.match(html, /綁定告警規則\(此等級\)/);
  assert.match(html, /🔔 離線<\/dt><dd>notify\.persist → entity_id:sensor\.a/);
  assert.match(html, /🔕 離線<\/dt><dd>notify\.off/);
  const button = card.shadowRoot.querySelector(".alert-test");
  assert.ok(button, "test button must render for rule rows");
  button.click();
  await settle();
  assert.equal(hass.serviceCalls.length, 1);
  assert.deepEqual(hass.serviceCalls[0], {
    domain: "uninus_device_monitor_center",
    service: "test_alert_rule",
    data: {entry_id: "entry-1", rule_id: "rule-1"},
  });
});

test("drawer alert section: all-disabled and no-rules messages (§5.4)", async () => {
  const card = newCard({});
  const device = makeDevice(1);
  device.alerts = {
    active: 0,
    rules: [
      {id: "r", severity: "warning", service: "s", target_summary: "", enabled: false},
    ],
  };
  const hass = makeHass(makeSnapshot([device]));
  hass.language = "zh-TW";
  card.hass = hass;
  await settle();
  card.shadowRoot.querySelector(".device-card").click();
  await settle();
  assert.match(card.shadowRoot.innerHTML, /此等級目前無生效中的告警動作/);

  const card2 = newCard({});
  const hass2 = makeHass(makeSnapshot([makeDevice(2)])); // no alerts key at all
  hass2.language = "zh-TW";
  card2.hass = hass2;
  await settle();
  card2.shadowRoot.querySelector(".device-card").click();
  await settle();
  assert.match(card2.shadowRoot.innerHTML, /此等級目前無綁定告警規則/);
});

// -- M6: group chips + KPI baseline + drawer audit (docs/02 §1/§2/§6) --------

test("group chips filter the device list and rebase the KPI counts", async () => {
  const card = newCard({});
  const d1 = makeDevice(1);
  d1.group = {id: "g1", name: "A 區"};
  const d2 = makeDevice(2);
  d2.group = {id: "g2", name: "B 區"};
  const hass = makeHass(makeSnapshot([d1, d2]));
  hass.language = "zh-TW";
  card.hass = hass;
  await settle();
  let html = card.shadowRoot.innerHTML;
  assert.match(html, /data-group="g1"[^>]*>A 區/);
  assert.match(html, /data-group="g2"[^>]*>B 區/);
  // click B 區 → only d2 visible; the KPI baseline recomputes to 1 device
  const chipB = [...card.shadowRoot.querySelectorAll(".group-chip")]
    .find((chip) => chip.dataset.group === "g2");
  assert.ok(chipB, "group chip must render");
  chipB.click();
  await settle();
  html = card.shadowRoot.innerHTML;
  assert.equal(card.shadowRoot.querySelectorAll(".device-card").length, 1);
  assert.match(html, /<b>1<\/b> 監控裝置/);
  assert.match(html, /清除篩選/);
  // clear resets both dimensions
  card.shadowRoot.querySelector("#clear-filters").click();
  await settle();
  assert.equal(card.shadowRoot.querySelectorAll(".device-card").length, 2);
  assert.doesNotMatch(card.shadowRoot.innerHTML, /清除篩選/);
});

test("drawer recent-audit section renders rows, empty state and history link", async () => {
  const card = newCard({});
  const device = makeDevice(1);
  device.audit = {rows: [
    {ts: "2026-12-14T12:34:00+00:00", entity_id: "sensor.a",
     old_value: "on", new_value: "off", severity: "warning",
     action: "notify.persist", source: "tick"},
  ]};
  const hass = makeHass(makeSnapshot([device]));
  hass.language = "zh-TW";
  card.hass = hass;
  await settle();
  card.shadowRoot.querySelector(".device-card").click();
  await settle();
  const html = card.shadowRoot.innerHTML;
  assert.match(html, /最近稽核/);
  assert.match(html, /sensor\.a on→off/);
  assert.match(html, /sev-chip[^>]*>警告/);
  assert.match(html, /notify\.persist/);
  assert.match(html, /查看完整稽核歷史 →/);

  // a device without rows shows the empty message
  const card2 = newCard({});
  const hass2 = makeHass(makeSnapshot([makeDevice(2)]));
  hass2.language = "zh-TW";
  card2.hass = hass2;
  await settle();
  card2.shadowRoot.querySelector(".device-card").click();
  await settle();
  assert.match(card2.shadowRoot.innerHTML, /無最近稽核記錄/);
});

// -- M7: i18n parity + EN rendering + KPI chip filters ------------------------

test("UI_TEXT zh/en key parity holds", () => {
  const fs = require("node:fs");
  const path = require("node:path");
  const source = fs.readFileSync(
    path.join(__dirname, "..", "custom_components", "uninus_device_monitor_center",
      "www", "uninus-device-monitor-center-card.js"),
    "utf8"
  );
  const match = source.match(/const UI_TEXT = (\{[\s\S]*?\n\});/);
  assert.ok(match, "UI_TEXT block must be extractable");
  // Static object literal (test-only eval of trusted repo content).
  const uiText = eval(`(${match[1]})`);
  const zhKeys = Object.keys(uiText.zh).sort();
  const enKeys = Object.keys(uiText.en).sort();
  assert.deepEqual(enKeys, zhKeys, "zh/en UI_TEXT keys must match exactly");
  for (const key of zhKeys) {
    assert.ok(String(uiText.zh[key]).length > 0, `zh.${key} must not be empty`);
    assert.ok(String(uiText.en[key]).length > 0, `en.${key} must not be empty`);
  }
});

test("EN locale renders English copy (title, KPI, drawer)", async () => {
  const card = newCard({});
  const device = makeDevice(1);
  device.severity = {level: "warning", color: "#ef6c00", reasons: []};
  const hass = makeHass(makeSnapshot([device]));
  hass.language = "en";
  card.hass = hass;
  await settle();
  // The fixture center title outranks the fallback; the i18n check is the
  // KPI copy + drawer labels (EN locale must render English strings).
  let html = card.shadowRoot.innerHTML;
  assert.match(html, /<b>1<\/b> devices/);
  card.shadowRoot.querySelector(".device-card").click();
  await settle();
  html = card.shadowRoot.innerHTML;
  // Display/Value are unconditional drawer rows (Level needs a slot
  // severity, which this fixture's rep does not carry).
  assert.match(html, />Display</);
  assert.match(html, />Value</);
  assert.match(html, /Recent audit/);
});

test("KPI level chip toggles the list filter without moving the KPI baseline", async () => {
  const card = newCard({});
  const d1 = makeDevice(1);
  d1.severity = {level: "offline", color: "#78909c", reasons: []};
  const d2 = makeDevice(2);
  d2.severity = {level: "normal", color: "#2e7d32", reasons: []};
  const snapshot = makeSnapshot([d1, d2]);
  snapshot.centers[0].counts.severity = {offline: 1, normal: 1};
  const hass = makeHass(snapshot);
  card.hass = hass;
  await settle();
  // offline chip renders as a button
  const chipOffline = [...card.shadowRoot.querySelectorAll(".kpi-chip")]
    .find((chip) => chip.dataset.sev === "offline");
  assert.ok(chipOffline, "offline severity chip must render");
  chipOffline.click();
  await settle();
  // list narrows to the offline device…
  assert.equal(card.shadowRoot.querySelectorAll(".device-card").length, 1);
  // …while the KPI baseline stays at the backend count (docs/02 §2)
  assert.match(card.shadowRoot.innerHTML, /<b>2<\/b> 監控裝置/);
  // clear button appears and resets everything
  card.shadowRoot.querySelector("#clear-filters").click();
  await settle();
  assert.equal(card.shadowRoot.querySelectorAll(".device-card").length, 2);
  assert.doesNotMatch(card.shadowRoot.innerHTML, /清除篩選/);
});

test("KPI alert chip shows only devices with active alerts", async () => {
  const card = newCard({});
  const d1 = makeDevice(1);
  d1.alerts = {active: 2, rules: [{id: "r1", enabled: true}]};
  const d2 = makeDevice(2);
  const snapshot = makeSnapshot([d1, d2]);
  snapshot.centers[0].counts.alerts = 2;
  const hass = makeHass(snapshot);
  card.hass = hass;
  await settle();
  const chipAlerts = [...card.shadowRoot.querySelectorAll(".kpi-chip")]
    .find((chip) => chip.dataset.alerts);
  assert.ok(chipAlerts, "alert chip must render");
  chipAlerts.click();
  await settle();
  assert.equal(card.shadowRoot.querySelectorAll(".device-card").length, 1);
  assert.match(card.shadowRoot.innerHTML, /kpi-chip kpi-alert active/);
  const chipAlerts2 = [...card.shadowRoot.querySelectorAll(".kpi-chip")]
    .find((chip) => chip.dataset.alerts);
  chipAlerts2.click();
  await settle();
  assert.equal(card.shadowRoot.querySelectorAll(".device-card").length, 2);
});

test("resize observer drives the narrow/wide width profile from card dimensions", () => {
  const card = newCard({});
  card.connectedCallback();
  const observer = global.lastResizeObserver;
  assert.ok(observer, "ResizeObserver must be attached");
  card.clientWidth = 400;
  observer.callback([{ target: card }]);
  assert.equal(shell(card).dataset.width, "narrow");
  card.clientWidth = 1200;
  observer.callback([{ target: card }]);
  assert.equal(shell(card).dataset.width, "wide");
  card.disconnectedCallback();
  assert.equal(observer.disconnected, true);
});


test("alert service options build from the real flat hass.services shape (regression)", () => {
  // Real HA frontend shape (verified on HA 2026.12): services[domain] is a
  // flat map of service name -> schema. The old nested `.services` read
  // returned undefined and left the alert-form service dropdown empty.
  const card = newCard({});
  card._hass = {
    services: {
      notify: { mobile_app_iphone: {}, line_notification: {}, notify: {} },
      script: { notify_all: {} },
      homeassistant: { restart: {} },
    },
  };
  const opts = card._alertServiceOptions();
  assert.ok(opts.includes("notify.mobile_app_iphone"), opts.join(","));
  assert.ok(opts.includes("notify.line_notification"));
  assert.ok(opts.includes("script.notify_all"));
  assert.ok(opts.includes("homeassistant.restart"));
  assert.deepEqual(opts, [...opts].sort());
});

test("alert service options tolerate missing or malformed services", () => {
  const card = newCard({});
  card._hass = undefined;
  assert.deepEqual(card._alertServiceOptions(), []);
  card._hass = { services: { notify: null, script: 42, homeassistant: { restart: {} } } };
  assert.deepEqual(card._alertServiceOptions(), ["homeassistant.restart"]);
});


test("drawer edit button jumps to the device editor for that device", async () => {
  const card = newCard({});
  card.hass = makeHass(makeSnapshot([makeDevice(1), makeDevice(2)]));
  await settle();
  card._drawerSubentryId = "sub-2";
  card._render();
  const btn = card.shadowRoot.querySelector("#drawer-edit-device");
  assert.ok(btn, "drawer edit button renders");
  assert.equal(btn.dataset.subentryId, "sub-2");
  card._openDeviceEditor("sub-2");
  assert.equal(card._settingsOpen, true, "settings overlay opens");
  assert.equal(card._settingsTab, "devices");
  assert.ok(card._deviceForm, "device form populated");
  assert.equal(card._deviceForm.subentry_id, "sub-2");
  assert.equal(card._deviceForm.name, "水桶 2");
  assert.equal(card._deviceForm.device_id, "dev-2");
  assert.equal(card._deviceForm.rep_entity, "sensor.a2");
  // unknown id: no-op, must not clobber the open form
  card._openDeviceEditor("sub-999");
  assert.equal(card._deviceForm.subentry_id, "sub-2");
});

test("device editor never leaks computed severity objects into the form", async () => {
  const dev = makeDevice(1, {
    labels: [{ entity_id: "sensor.b1", mode: "state", severity: { level: "warning", color: "#123456" } }],
  });
  const card = newCard({});
  card.hass = makeHass(makeSnapshot([dev]));
  await settle();
  card._openDeviceEditor("sub-1");
  assert.equal(card._deviceForm.labels.length, 1);
  assert.equal(card._deviceForm.labels[0].severity, "", "computed object must map to follow-rules");
  // same guard on the settings-table edit path
  card._settingsAction("edit-device", { dataset: { subentryId: "sub-1" } });
  assert.equal(card._deviceForm.labels[0].severity, "");
});
