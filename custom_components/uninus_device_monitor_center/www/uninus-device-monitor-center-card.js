const CARD_VERSION = "0.3.0";
const SNAPSHOT_COMMAND = "uninus_device_monitor_center/snapshot";
const DISPLAY_MODE_GRID = "grid";
// "tiles" (heat-tile wall) lands in M4; until then it falls back to grid.
// Unknown display_mode values also fall back to the default (docs/03 §4).
const DEFAULT_DISPLAY_MODE = DISPLAY_MODE_GRID;
const SETTINGS_PATH = "/config/integrations";
const FETCH_DEBOUNCE_MS = 250;
const NARROW_WIDTH = 560;

// M3 severity model (docs/02 §6). Level names are i18n'd here; the rest of
// the card copy stays zh-Hant until the M7 i18n pass. Colors in the payload
// come from the user's global rules; the palette below is the canonical
// per-level fallback (KPI chips and invalid/absent payload colors).
const SEVERITY_ORDER = ["normal", "info", "warning", "critical", "offline"];
const SEVERITY_DEFAULT_COLORS = {
  normal: "#2e7d32",
  info: "#0288d1",
  warning: "#ef6c00",
  critical: "#c62828",
  offline: "#78909c",
};
const SEVERITY_NAMES = {
  zh: { normal: "正常", info: "資訊", warning: "警告", critical: "嚴重", offline: "離線" },
  en: { normal: "Normal", info: "Info", warning: "Warning", critical: "Critical", offline: "Offline" },
};
const COLOR_RE = /^#[0-9a-fA-F]{6}$/;

// Only a validated hex literal ever reaches an inline style — the CSS
// injection gate for every backend-provided color.
function safeColor(color) {
  return typeof color === "string" && COLOR_RE.test(color) ? color : null;
}

function severityView(severity, lang) {
  const raw = severity && typeof severity === "object" ? severity.level : null;
  const level = typeof raw === "string" && SEVERITY_ORDER.includes(raw) ? raw : null;
  const names = SEVERITY_NAMES[lang] || SEVERITY_NAMES.en;
  return {
    level,
    name: level ? names[level] : "",
    color: level ? safeColor(severity.color) || SEVERITY_DEFAULT_COLORS[level] : null,
  };
}

const ESCAPE_MAP = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
};

function escapeHtml(value) {
  return String(value === null || value === undefined ? "" : value).replace(
    /[&<>"']/g,
    (ch) => ESCAPE_MAP[ch]
  );
}

function slotDisplay(slot) {
  if (!slot || typeof slot !== "object") return { text: "—", cls: "missing" };
  if (!slot.available) return { text: "無法使用", cls: "unavailable" };
  if (slot.mode === "name_only") {
    return { text: slot.entity_name || slot.entity_id || "—", cls: "name" };
  }
  if (slot.value === null || slot.value === undefined) {
    return slot.mode === "attribute"
      ? { text: "—", cls: "missing" }
      : { text: "未知", cls: "unknown" };
  }
  return { text: String(slot.value), cls: "value" };
}

const STYLES = `
:host { display: block; }
.shell { color: var(--primary-text-color, #1c1c1e); }
.head { display: flex; align-items: flex-start; gap: 8px; flex-wrap: wrap; }
.head-text { flex: 1 1 auto; min-width: 0; }
.title { font-size: 1.25em; font-weight: 600; margin: 0; overflow-wrap: anywhere; }
.kpi-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
.kpi { display: inline-flex; align-items: baseline; gap: 4px; padding: 2px 10px;
  border: 1px solid var(--divider-color, rgba(0,0,0,.12)); border-radius: 999px;
  font-size: .85em; color: var(--secondary-text-color, #555); }
.kpi b { font-size: 1.15em; color: var(--primary-text-color, #1c1c1e); }
.kpi-invalid b { color: var(--warning-color, #e68a00); }
.icon-btn { flex: 0 0 auto; width: 36px; height: 36px; border-radius: 50%;
  border: 1px solid var(--divider-color, rgba(0,0,0,.12)); cursor: pointer;
  background: transparent; color: var(--secondary-text-color, #555); font-size: 1em; }
.icon-btn:hover { background: var(--secondary-background-color, rgba(0,0,0,.05)); }
.filters { display: flex; gap: 8px; flex-wrap: wrap; margin: 12px 0; }
.filters input, .filters select { flex: 1 1 160px; min-width: 0; padding: 6px 10px;
  border: 1px solid var(--divider-color, rgba(0,0,0,.12)); border-radius: 8px;
  background: var(--card-background-color, #fff); color: var(--primary-text-color, #1c1c1e); }
.grid { display: grid; gap: 12px; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); }
.shell[data-width="narrow"] .grid { grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); }
.device-card { display: flex; flex-direction: column; gap: 6px; text-align: left;
  padding: 12px; border: 1px solid var(--divider-color, rgba(0,0,0,.12));
  border-radius: 10px; cursor: pointer; min-width: 0;
  background: var(--secondary-background-color, rgba(0,0,0,.02));
  color: var(--primary-text-color, #1c1c1e); font: inherit; }
.device-card:hover { border-color: var(--primary-color, #03a9f4); }
/* M3: the sub-card top edge carries the severity level color (docs/02 §6);
   the old availability border-left is superseded by the offline level. */
.sev-chip { display: inline-flex; align-items: center; padding: 0 8px;
  border-radius: 999px; border: 1px solid var(--divider-color, rgba(0,0,0,.12));
  font-size: .72em; white-space: nowrap; color: var(--secondary-text-color, #555); }
.kpi-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; flex: 0 0 auto; }
.chip .dot, .kv .dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; flex: 0 0 auto; }
.card-head { display: flex; align-items: center; gap: 6px; min-width: 0; }
.dot { flex: 0 0 auto; width: 9px; height: 9px; border-radius: 50%; }
.dot-ok { background: var(--success-color, #43a047); }
.dot-bad { background: var(--error-color, #db4437); }
.card-name { font-weight: 600; overflow-wrap: anywhere; }
.card-device, .card-entity { font-size: .8em; color: var(--secondary-text-color, #616161);
  overflow-wrap: anywhere; }
.card-value { font-size: 1.35em; font-weight: 600; overflow-wrap: anywhere; }
.card-value.unavailable { color: var(--error-color, #db4437); font-size: 1em; }
.card-value.missing, .card-value.unknown { color: var(--secondary-text-color, #616161); font-size: 1em; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; min-width: 0; }
.chip { display: inline-flex; gap: 4px; align-items: baseline; max-width: 100%;
  min-width: 0; padding: 1px 8px; border-radius: 999px; font-size: .78em;
  border: 1px solid var(--divider-color, rgba(0,0,0,.12));
  color: var(--secondary-text-color, #555); }
.chip-name { overflow-wrap: anywhere; min-width: 0; }
.chip-value { color: var(--primary-text-color, #1c1c1e); font-weight: 600;
  overflow-wrap: anywhere; min-width: 0; }
.chip.unavailable .chip-value { color: var(--error-color, #db4437); }
.state { padding: 24px 8px; text-align: center; color: var(--secondary-text-color, #616161); }
.state button { margin-top: 10px; padding: 6px 14px; border-radius: 8px; cursor: pointer;
  border: 1px solid var(--divider-color, rgba(0,0,0,.12));
  background: transparent; color: var(--primary-text-color, #1c1c1e); }
.drawer-backdrop { position: fixed; inset: 0; background: rgba(0,0,0,.32); z-index: 999; }
.drawer { position: fixed; top: 0; right: 0; bottom: 0; width: min(430px, 94vw);
  z-index: 1000; display: flex; flex-direction: column;
  background: var(--card-background-color, #fff); color: var(--primary-text-color, #1c1c1e);
  box-shadow: -2px 0 12px rgba(0,0,0,.25); }
.drawer header { display: flex; align-items: center; gap: 8px;
  padding: 12px 16px; border-bottom: 1px solid var(--divider-color, rgba(0,0,0,.12)); }
.drawer header h3 { flex: 1 1 auto; margin: 0; font-size: 1.05em; overflow-wrap: anywhere; }
.drawer-body { flex: 1 1 auto; overflow-y: auto; padding: 12px 16px; }
.drawer-section { margin-bottom: 16px; }
.drawer-section h4 { margin: 0 0 6px; font-size: .85em; color: var(--secondary-text-color, #616161);
  text-transform: uppercase; letter-spacing: .04em; }
.kv { display: flex; gap: 8px; padding: 4px 0; font-size: .9em; border-bottom: 1px dashed var(--divider-color, rgba(0,0,0,.08)); }
.kv dt { flex: 0 0 88px; color: var(--secondary-text-color, #616161); margin: 0; }
.kv dd { flex: 1 1 auto; margin: 0; overflow-wrap: anywhere; }
`;

class UninusDeviceMonitorCenterCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = null;
    this._hass = null;
    this._snapshot = null;
    this._feedError = null;
    this._fetching = false;
    this._epoch = 0;
    this._pendingTimer = null;
    this._filter = "";
    this._centerId = null;
    this._drawerSubentryId = null;
    this._resizeObserver = null;
  }

  setConfig(config) {
    const raw = config && typeof config === "object" ? config : {};
    const mode =
      raw.display_mode === DISPLAY_MODE_GRID ? DISPLAY_MODE_GRID : DEFAULT_DISPLAY_MODE;
    this._config = {
      title: typeof raw.title === "string" && raw.title.trim() ? raw.title.trim() : null,
      entry_id:
        typeof raw.entry_id === "string" && raw.entry_id.trim() ? raw.entry_id.trim() : null,
      display_mode: mode,
    };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._scheduleFetch();
  }

  connectedCallback() {
    this._attachResizeObserver();
    if (this._hass) this._scheduleFetch();
  }

  disconnectedCallback() {
    if (this._resizeObserver) {
      this._resizeObserver.disconnect();
      this._resizeObserver = null;
    }
    if (this._pendingTimer) {
      clearTimeout(this._pendingTimer);
      this._pendingTimer = null;
    }
  }

  _attachResizeObserver() {
    if (typeof ResizeObserver === "undefined" || this._resizeObserver) return;
    this._resizeObserver = new ResizeObserver(() => this._applyWidthProfile());
    this._resizeObserver.observe(this);
  }

  _lang() {
    const language = this._hass && this._hass.language;
    return typeof language === "string" && language.toLowerCase().startsWith("zh")
      ? "zh"
      : "en";
  }

  _applyWidthProfile() {
    const shell = this.shadowRoot && this.shadowRoot.querySelector(".shell");
    if (!shell) return;
    const width = this.clientWidth || 0;
    shell.dataset.width = width > 0 && width < NARROW_WIDTH ? "narrow" : "wide";
  }

  _scheduleFetch() {
    if (this._pendingTimer) clearTimeout(this._pendingTimer);
    this._pendingTimer = setTimeout(() => {
      this._pendingTimer = null;
      this._fetch();
    }, FETCH_DEBOUNCE_MS);
  }

  async _fetch() {
    if (!this._hass || typeof this._hass.callWS !== "function") return;
    const epoch = ++this._epoch;
    const message = { type: SNAPSHOT_COMMAND };
    if (this._config && this._config.entry_id) message.entry_id = this._config.entry_id;
    this._fetching = true;
    this._render();
    try {
      const snapshot = await this._hass.callWS(message);
      if (epoch !== this._epoch) return; // a newer request superseded this one
      this._snapshot = snapshot && typeof snapshot === "object" ? snapshot : null;
      this._feedError = null;
    } catch (err) {
      if (epoch !== this._epoch) return;
      this._feedError = String((err && (err.message || err)) || err);
    } finally {
      if (epoch === this._epoch) {
        this._fetching = false;
        this._render();
      }
    }
  }

  _centers() {
    const snap = this._snapshot;
    if (!snap || !Array.isArray(snap.centers)) return [];
    return snap.centers.filter((center) => center && typeof center === "object");
  }

  _selectedCenter(centers) {
    if (!centers.length) return null;
    const wanted =
      (this._config && this._config.entry_id) || this._centerId || null;
    if (wanted) {
      const hit = centers.find((center) => center.entry_id === wanted);
      if (hit) return hit;
    }
    return centers[0];
  }

  _visibleDevices(center) {
    if (!center || !Array.isArray(center.devices)) return [];
    const needle = this._filter.trim().toLowerCase();
    return center.devices.filter((device) => {
      if (!device || typeof device !== "object") return false;
      if (!needle) return true;
      const rep = device.rep && typeof device.rep === "object" ? device.rep : {};
      const labels = Array.isArray(device.labels) ? device.labels : [];
      const haystack = [
        device.name,
        device.device_name,
        device.device_id,
        rep.entity_id,
        rep.entity_name,
        ...labels.flatMap((label) => [label.entity_id, label.entity_name]),
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      return haystack.includes(needle);
    });
  }

  _kpiHtml(center) {
    const counts =
      center && center.counts && typeof center.counts === "object" ? center.counts : {};
    const chip = (label, value, extra) =>
      `<span class="kpi${extra ? " " + extra : ""}"><b>${escapeHtml(value)}</b> ${escapeHtml(label)}</span>`;
    const invalid = Number(counts.invalid || 0);
    // M3: per-level device counts (docs/02 §2/§6 — KPI counts use the same
    // canonical palette; only non-zero levels are shown, fixed order).
    const severity =
      counts.severity && typeof counts.severity === "object" ? counts.severity : null;
    const names = SEVERITY_NAMES[this._lang()] || SEVERITY_NAMES.en;
    let severityChips = "";
    if (severity) {
      for (const level of SEVERITY_ORDER) {
        const count = Number(severity[level] || 0);
        if (count > 0) {
          severityChips +=
            `<span class="kpi"><span class="kpi-dot" style="background:${SEVERITY_DEFAULT_COLORS[level]}"></span>` +
            `<b>${escapeHtml(count)}</b> ${escapeHtml(names[level])}</span>`;
        }
      }
    }
    return (
      '<div class="kpi-row" id="kpi-row">' +
      chip("監控裝置", Number(counts.devices || 0)) +
      chip("子標籤", Number(counts.labels || 0)) +
      chip("監控 entity", Number(counts.entities || 0)) +
      (invalid > 0 ? chip("隔離記錄", invalid, "kpi-invalid") : "") +
      severityChips +
      "</div>"
    );
  }

  _deviceCardHtml(device) {
    const rep = slotDisplay(device.rep);
    const available = Boolean(device.rep && device.rep.available);
    const lang = this._lang();
    const sev = severityView(device.severity, lang);
    // Severity lands on the sub-card top edge + level chip + rep value and
    // the label dots (docs/02 §6 套用地點). Payload colors pass safeColor;
    // without severity the M2 availability dot is the fallback.
    const edgeStyle = sev.color ? ` style="border-top: 3px solid ${sev.color}"` : "";
    const headDot = sev.color
      ? `<span class="dot" style="background:${sev.color}" aria-hidden="true"></span>`
      : `<span class="dot ${available ? "dot-ok" : "dot-bad"}" aria-hidden="true"></span>`;
    const sevChip = sev.level
      ? `<span class="sev-chip">${escapeHtml(sev.name)}</span>`
      : "";
    const valueStyle = sev.color ? ` style="color:${sev.color}"` : "";
    const labels = Array.isArray(device.labels) ? device.labels : [];
    const chips = labels
      .map((label) => {
        const display = slotDisplay(label);
        const labelSev = severityView(label.severity, lang);
        const dot = labelSev.color
          ? `<span class="dot" style="background:${labelSev.color}" aria-hidden="true"></span>`
          : "";
        return (
          `<span class="chip ${display.cls}">` +
          dot +
          `<span class="chip-name">${escapeHtml(label.entity_name || label.entity_id)}</span>` +
          `<span class="chip-value">${escapeHtml(display.text)}</span>` +
          "</span>"
        );
      })
      .join("");
    const name = device.name || device.device_id || "Device";
    return (
      `<button type="button" class="device-card${available ? "" : " is-unavailable"}"` +
      edgeStyle +
      ` data-subentry-id="${escapeHtml(device.subentry_id)}"` +
      ` data-device-id="${escapeHtml(device.device_id)}"` +
      ` aria-label="${escapeHtml(name)}">` +
      '<span class="card-head">' +
      headDot +
      `<span class="card-name">${escapeHtml(name)}</span>` +
      sevChip +
      "</span>" +
      (device.device_name
        ? `<span class="card-device">${escapeHtml(device.device_name)}</span>`
        : "") +
      `<span class="card-value ${rep.cls}"${valueStyle}>${escapeHtml(rep.text)}</span>` +
      (chips ? `<span class="chips">${chips}</span>` : "") +
      "</button>"
    );
  }

  _kvRow(label, value) {
    if (value === null || value === undefined || value === "") return "";
    return (
      `<div class="kv"><dt>${escapeHtml(label)}</dt><dd>${escapeHtml(value)}</dd></div>`
    );
  }

  _slotRows(slot) {
    if (!slot || typeof slot !== "object") return "";
    const display = slotDisplay(slot);
    const sev = severityView(slot.severity, this._lang());
    const sevRow = sev.level
      ? `<div class="kv"><dt>等級</dt><dd><span class="dot" style="background:${sev.color}"></span> ${escapeHtml(sev.name)}</dd></div>`
      : "";
    return (
      this._kvRow("entity", slot.entity_name || slot.entity_id) +
      this._kvRow("entity_id", slot.entity_id) +
      this._kvRow("顯示", slot.mode === "attribute" ? `屬性 ${slot.attribute || "—"}` : slot.mode) +
      sevRow +
      this._kvRow("值", display.text) +
      this._kvRow("更新", slot.last_changed || "—")
    );
  }

  _drawerHtml(center, devices) {
    if (!this._drawerSubentryId) return "";
    const device = devices.find(
      (item) => item && item.subentry_id === this._drawerSubentryId
    );
    if (!device) return "";
    const name = device.name || device.device_id || "Device";
    const drawerSev = severityView(device.severity, this._lang());
    const labels = Array.isArray(device.labels) ? device.labels : [];
    // M5 seam: bound alert rules render here; M6 seam: recent audit rows
    // (drawer is the single detail surface for both, docs/02 §6).
    const labelBlocks = labels.length
      ? labels
          .map(
            (label, index) =>
              `<div class="drawer-section"><h4>子標籤 ${index + 1}</h4>${this._slotRows(label)}</div>`
          )
          .join("")
      : '<div class="drawer-section"><h4>子標籤</h4><p class="card-device">尚無子標籤</p></div>';
    return (
      '<div class="drawer-backdrop" id="drawer-backdrop"></div>' +
      `<aside class="drawer" id="drawer" role="dialog" aria-modal="true" aria-label="${escapeHtml(name)}">` +
      "<header>" +
      `<h3>${escapeHtml(name)}</h3>` +
      (drawerSev.level
        ? `<span class="sev-chip">${escapeHtml(drawerSev.name)}</span>`
        : "") +
      '<button type="button" class="icon-btn" id="drawer-close" aria-label="關閉">✕</button>' +
      "</header>" +
      '<div class="drawer-body">' +
      '<div class="drawer-section"><h4>裝置</h4>' +
      this._kvRow("裝置", device.device_name) +
      this._kvRow("製造商", device.manufacturer) +
      this._kvRow("型號", device.model) +
      this._kvRow("device_id", device.device_id) +
      "</div>" +
      '<div class="drawer-section"><h4>代表 entity</h4>' +
      (device.rep ? this._slotRows(device.rep) : '<p class="card-device">無法讀取</p>') +
      "</div>" +
      labelBlocks +
      "</div></aside>"
    );
  }

  _stateHtml(kind, center) {
    const buttons = {
      error:
        '<button type="button" id="retry-feed">重新載入</button>',
      settings:
        '<button type="button" id="state-open-settings">開啟整合設定</button>',
    };
    const messages = {
      error: `監控資料無法讀取：${this._feedError || "未知錯誤"}`,
      loading: "載入監控資料…",
      noCenters: "尚未設定監控中心。請先新增 integration 設定項目。",
      noDevices: center
        ? `「${center.title || "監控中心"}」尚未新增監視裝置。`
        : "尚未載入監控中心。",
      noMatches: "沒有符合篩選的裝置。",
    };
    const button =
      kind === "error" ? buttons.error : kind === "loading" ? "" : buttons.settings;
    return `<div class="state" id="state-${kind}"><p>${escapeHtml(messages[kind])}</p>${button}</div>`;
  }

  _render() {
    const root = this.shadowRoot;
    if (!root) return;
    // innerHTML is used deliberately (the established card pattern for
    // shadow-DOM rendering + the node contract harness). Every interpolated
    // value passes through escapeHtml(), and data attributes are escaped
    // too; tests/card.test.cjs proves raw markup from the feed never
    // reaches the DOM unescaped (XSS gate).
    const mode = (this._config && this._config.display_mode) || DEFAULT_DISPLAY_MODE;
    const centers = this._centers();
    const center = this._selectedCenter(centers);
    const devices = this._visibleDevices(center);

    let content;
    if (this._feedError) content = this._stateHtml("error");
    else if (!this._snapshot) content = this._stateHtml("loading");
    else if (!centers.length) content = this._stateHtml("noCenters");
    else if (center && !(center.devices || []).length) content = this._stateHtml("noDevices", center);
    else if (!devices.length) content = this._stateHtml("noMatches");
    else {
      content =
        `<div class="grid" id="device-grid" role="list">` +
        devices.map((device) => this._deviceCardHtml(device)).join("") +
        "</div>";
    }

    const title =
      (this._config && this._config.title) ||
      (center && center.title) ||
      "UNiNUS 設備監控中心";
    const centerSelect =
      centers.length > 1
        ? `<select id="center-select" aria-label="監控中心">` +
          centers
            .map(
              (item) =>
                `<option value="${escapeHtml(item.entry_id)}"${
                  center && item.entry_id === center.entry_id ? " selected" : ""
                }>${escapeHtml(item.title || item.entry_id)}</option>`
            )
            .join("") +
          "</select>"
        : "";

    const html =
      `<div class="shell" data-mode="${escapeHtml(mode)}">` +
      '<div class="head"><div class="head-text">' +
      `<h2 class="title">${escapeHtml(title)}</h2>` +
      (center ? this._kpiHtml(center) : "") +
      "</div>" +
      '<button type="button" class="icon-btn" id="open-settings" aria-label="整合設定">⚙</button>' +
      "</div>" +
      (centers.length ? `<div class="filters"><input id="filter-input" type="search" placeholder="篩選裝置…" aria-label="篩選裝置">${centerSelect}</div>` : "") +
      content +
      this._drawerHtml(center, devices) +
      "</div>";

    root.innerHTML = `<style>${STYLES}</style>${html}`;
    this._wire(root);
    this._applyWidthProfile();
  }

  _wire(root) {
    root.querySelectorAll(".device-card").forEach((button) => {
      button.addEventListener("click", () => {
        this._drawerSubentryId = button.dataset.subentryId;
        this._render();
      });
    });
    const close = root.querySelector("#drawer-close");
    if (close) close.addEventListener("click", () => this._closeDrawer());
    const backdrop = root.querySelector("#drawer-backdrop");
    if (backdrop) backdrop.addEventListener("click", () => this._closeDrawer());
    root.querySelectorAll("#open-settings").forEach((button) => {
      button.addEventListener("click", () => this._openSettings());
    });
    root.querySelectorAll("#state-open-settings").forEach((button) => {
      button.addEventListener("click", () => this._openSettings());
    });
    const retry = root.querySelector("#retry-feed");
    if (retry) {
      retry.addEventListener("click", () => {
        this._feedError = null;
        this._fetch();
      });
    }
    const filter = root.querySelector("#filter-input");
    if (filter) {
      filter.value = this._filter;
      filter.addEventListener("input", (event) => {
        this._filter = event.target.value;
        this._render();
        const next = this.shadowRoot.querySelector("#filter-input");
        if (next) {
          next.focus();
          const position = next.value.length;
          try {
            next.setSelectionRange(position, position);
          } catch (err) {
            /* non-text input types: caret restoration not required */
          }
        }
      });
    }
    const centerSelect = root.querySelector("#center-select");
    if (centerSelect) {
      centerSelect.addEventListener("change", (event) => {
        this._centerId = event.target.value;
        this._drawerSubentryId = null;
        this._render();
      });
    }
  }

  _closeDrawer() {
    this._drawerSubentryId = null;
    this._render();
  }

  _openSettings() {
    if (typeof window !== "undefined" && window.location && window.location.assign) {
      window.location.assign(SETTINGS_PATH);
    }
  }
}

customElements.define(
  "uninus-device-monitor-center-card",
  UninusDeviceMonitorCenterCard
);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "uninus-device-monitor-center-card",
  name: "UNiNUS Device Monitoring Center",
  description: "監控中心裝置健康儀表板（方案 E）",
  preview: false,
});