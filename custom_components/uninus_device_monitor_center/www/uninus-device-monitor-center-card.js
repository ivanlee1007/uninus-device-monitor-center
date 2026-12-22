const CARD_VERSION = "0.8.19";
const SNAPSHOT_COMMAND = "uninus_device_monitor_center/snapshot";
const DISPLAY_MODE_GRID = "grid";
const DISPLAY_MODE_WALL = "wall";
// Known display modes; anything else falls back to the default (docs/03 §4).
const KNOWN_DISPLAY_MODES = [DISPLAY_MODE_GRID, DISPLAY_MODE_WALL];
const DEFAULT_DISPLAY_MODE = DISPLAY_MODE_GRID;
const FETCH_DEBOUNCE_MS = 250;
const NARROW_WIDTH = 560;
// M4 arrange mode: the order persists through the integration service
// (docs/02 §8) — the card never writes backend state directly. Display mode
// lives in card config and is persisted by the Lovelace-native Save.
const SERVICE_DOMAIN = "uninus_device_monitor_center";
const SERVICE_SET_DISPLAY_ORDER = "set_display_order";
const SERVICE_TEST_ALERT_RULE = "test_alert_rule";
// M8: the in-card settings surface writes through these management services
// (backend-validated; the card never writes entry state directly).
const SERVICE_ADD_DEVICE = "add_device";
const SERVICE_UPDATE_DEVICE = "update_device";
const SERVICE_REMOVE_DEVICE = "remove_device";
const SERVICE_SAVE_SEVERITY_RULES = "save_severity_rules";
const SERVICE_SAVE_ALERT_RULES = "save_alert_rules";
const SERVICE_SAVE_GROUPS = "save_groups";
const SERVICE_EXPORT_AUDIT = "export_audit";
const SETTINGS_TABS = ["devices", "severity", "alerts", "groups", "audit"];

// Card copy (M7 i18n: zh-Hant primary + en mirror; key parity is asserted
// by the card contract tests).
const UI_TEXT = {
  zh: {
    grid: "卡片網格",
    wall: "熱力磚牆",
    toGrid: "切換為卡片網格",
    toWall: "切換為熱力磚牆",
    arrange: "排列模式",
    arrangeDone: "完成排列",
    devices: "裝置",
    labels: "子標籤",
    handle: "⠿",
    kpiAlerts: "告警中",
    alertSection: "綁定告警規則(此等級)",
    noAlerts: "此等級目前無綁定告警規則",
    noActiveAlerts: "此等級目前無生效中的告警動作",
    testAlert: "測試呼叫",
    groupAll: "全部",
    clearFilters: "清除篩選",
    auditSection: "最近稽核",
    noAuditRows: "無最近稽核記錄",
    viewAudit: "查看完整稽核歷史 →",
    unavailable: "無法使用",
    unknown: "未知",
    kpiDevices: "監控裝置",
    kpiLabels: "子標籤",
    kpiEntities: "監控 entity",
    kpiInvalid: "隔離記錄",
    drawerLevel: "等級",
    drawerDisplay: "顯示",
    drawerAttribute: "屬性",
    drawerValue: "值",
    drawerUpdated: "更新",
    subLabel: "子標籤",
    noSubLabels: "尚無子標籤",
    close: "關閉",
    deviceSection: "裝置",
    manufacturer: "製造商",
    model: "型號",
    repEntity: "代表 entity",
    unreadable: "無法讀取",
    retry: "重新載入",
    openSettings: "開啟整合設定",
    feedError: "監控資料無法讀取：",
    unknownError: "未知錯誤",
    loading: "載入監控資料…",
    noCenters: "尚未設定監控中心。請先新增 integration 設定項目。",
    noDevicesFor: "「{title}」尚未新增監視裝置。",
    centerFallback: "監控中心",
    noCentersLoaded: "尚未載入監控中心。",
    noMatches: "沒有符合篩選的裝置。",
    cardTitle: "UNiNUS 設備監控中心",
    centersAria: "監控中心",
    settingsAria: "整合設定",
    filterPlaceholder: "篩選裝置…",
    filterAria: "篩選裝置",
    openSettings: "設定功能",
    // M8 in-card settings surface
    setAria: "設定功能",
    setDialogTitle: "UNiNUS 設備監控中心 — 設定功能",
    setHint: "每台監視裝置 = 一個 config subentry。子卡由卡片自動渲染,無需手動新增 Lovelace 卡片。",
    saving: "儲存中…",
    edit: "編輯",
    editDevice: "編輯設備",
    delete: "刪除",
    noRows: "尚無資料",
    setTab_devices: "📱 裝置與子卡",
    setTab_severity: "🎨 全域嚴重等級規則",
    setTab_alerts: "🔔 告警規則",
    setTab_groups: "🏷️ 群組標籤",
    setTab_audit: "📋 稽核記錄",
    addDevice: "＋ 新增裝置",
    addTitle: "新增裝置",
    editTitle: "編輯裝置",
    fDeviceName: "裝置名稱",
    fDevice: "HA 裝置",
    fRepEntity: "代表 Entity",
    fRepMode: "代表顯示方式",
    fAttribute: "屬性",
    fLabels: "子標籤",
    labelsNote: "每列一筆:entity + 顯示方式 + 屬性 + 等級規則",
    fAddLabel: "＋ 新增子標籤",
    fGroup: "群組",
    noGroup: "無群組",
    fSave: "儲存",
    fCancel: "取消",
    selectDeviceFirst: "請先選擇裝置",
    selectRepEntity: "請選擇代表 Entity",
    devicesDesc: "新增/編輯/刪除監視裝置;子卡由 master card 自動渲染。顯示模式存於卡片 config。",
    colDevice: "裝置",
    colGroup: "群組",
    colRepEntity: "代表 Entity",
    colLabels: "子標籤",
    colStatus: "狀態",
    colActions: "操作",
    confirmRemoveDevice: "確定刪除這台裝置?稽核歷史會保留舊 id。",
    requireFields: "必填:裝置名稱、HA 裝置、代表 Entity",
    modeState: "狀態",
    modeAttribute: "屬性",
    modeNameOnly: "僅名稱",
    sevInherit: "沿用型別規則",
    sevNormal: "正常",
    sevInfo: "資訊",
    sevWarning: "警告",
    sevCritical: "嚴重",
    sevOffline: "離線",
    addRule: "＋ 新增規則",
    editRule: "編輯規則",
    fRuleKind: "Entity 種類",
    fRuleCondition: "條件值",
    fRuleThresholdOp: "數值門檻",
    fRuleThresholdValue: "門檻值",
    fRuleSeverity: "嚴重等級",
    fRuleColor: "顏色",
    kindDomain: "domain",
    kindDeviceClass: "device_class",
    kindEntityId: "entity_id",
    thresholdNone: "— 無門檻",
    up: "↑",
    down: "↓",
    severityDesc: "規則由上而下匹配、取先命中者;顏色全域一致;unavailable 一律視為 offline。",
    colIndex: "#",
    colKind: "Entity 種類",
    colCondition: "條件",
    colSeverity: "等級",
    colColor: "顏色",
    requireCondition: "必填:條件值",
    requireThresholdValue: "必填:門檻值數值",
    addAlert: "＋ 新增告警規則",
    editAlert: "編輯告警規則",
    fAlertSeverity: "觸發等級",
    fAlertService: "Service",
    filterDevice: "篩選名稱或 ID…",
    filterService: "篩選服務…",
    noMatch: "無相符項目",
    fAlertTarget: "Target entities(逗號分隔)",
    fAlertData: "Data(JSON)",
    fAlertCooldown: "冷卻(秒)",
    fAlertEnabled: "啟用",
    on: "啟用中",
    off: "已停用",
    enable: "啟用",
    disable: "停用",
    alertsDesc: "後端 24/7 評估(不依賴卡片開啟);service 經 picker 選擇、target/data 後端驗證;automation 僅可觸發。",
    colService: "Service",
    colTarget: "Target",
    colEnabled: "狀態",
    requireService: "必填:Service",
    invalidDataJson: "Data 必須是 JSON 物件",
    addGroup: "＋ 新增群組",
    addGroupTitle: "新增群組",
    renameGroup: "重命名群組",
    rename: "重命名",
    deleteGroup: "刪除群組",
    fGroupName: "群組名稱",
    groupsDesc: "群組定義共用於兩種顯示模式;成員歸屬在裝置表單設定;刪除群組使其成員變為無群組。",
    colGroupName: "群組名稱",
    colGroupId: "id",
    colMembers: "成員",
    requireGroupName: "必填:群組名稱",
    exportCsv: "⬇ 匯出 CSV",
    allDevices: "全部裝置",
    allSeverities: "全部等級",
    auditDesc: "後端對每個監視 entity 的狀態變化產生稽核記錄;保存於 integration Store;可匯出 CSV。",
    colTime: "時間",
    colEntity: "Entity",
    colChange: "變化",
    colLevel: "等級",
    colAction: "連動動作",
    noAuditRowsSet: "無稽核記錄",
  },
  en: {
    grid: "Card grid",
    wall: "Heat wall",
    toGrid: "Switch to card grid",
    toWall: "Switch to heat wall",
    arrange: "Arrange mode",
    arrangeDone: "Done arranging",
    devices: "devices",
    labels: "labels",
    handle: "⠿",
    kpiAlerts: "active alerts",
    alertSection: "Alert rules (this level)",
    noAlerts: "No alert rules are bound to this level",
    noActiveAlerts: "No active alert actions for this level",
    testAlert: "Test call",
    groupAll: "All",
    clearFilters: "Clear filters",
    auditSection: "Recent audit",
    noAuditRows: "No recent audit rows",
    viewAudit: "View full audit history →",
    unavailable: "Unavailable",
    unknown: "Unknown",
    kpiDevices: "devices",
    kpiLabels: "labels",
    kpiEntities: "entities",
    kpiInvalid: "quarantined",
    drawerLevel: "Level",
    drawerDisplay: "Display",
    drawerAttribute: "Attribute",
    drawerValue: "Value",
    drawerUpdated: "Updated",
    subLabel: "Sub-label",
    noSubLabels: "No sub-labels",
    close: "Close",
    deviceSection: "Device",
    manufacturer: "Manufacturer",
    model: "Model",
    repEntity: "Representative entity",
    unreadable: "Unreadable",
    retry: "Retry",
    openSettings: "Open integration settings",
    feedError: "Monitoring data unreadable: ",
    unknownError: "unknown error",
    loading: "Loading monitoring data…",
    noCenters: "No monitoring center configured yet. Add an integration entry first.",
    noDevicesFor: "\"{title}\" has no monitored devices yet.",
    centerFallback: "monitoring center",
    noCentersLoaded: "No monitoring center loaded.",
    noMatches: "No devices match the filters.",
    cardTitle: "UNiNUS Device Monitoring Center",
    centersAria: "Monitoring centers",
    settingsAria: "Integration settings",
    filterPlaceholder: "Filter devices…",
    filterAria: "Filter devices",
    openSettings: "Settings",
    // M8 in-card settings surface
    setAria: "Settings",
    setDialogTitle: "UNiNUS Device Monitoring Center — Settings",
    setHint: "Each monitored device = one config subentry. Sub-cards render automatically from the master card.",
    saving: "Saving…",
    edit: "Edit",
    editDevice: "Edit device",
    delete: "Delete",
    noRows: "No rows",
    setTab_devices: "📱 Devices & sub-cards",
    setTab_severity: "🎨 Global severity rules",
    setTab_alerts: "🔔 Alert rules",
    setTab_groups: "🏷️ Group labels",
    setTab_audit: "📋 Audit log",
    addDevice: "＋ Add device",
    addTitle: "Add device",
    editTitle: "Edit device",
    fDeviceName: "Device name",
    fDevice: "HA device",
    fRepEntity: "Representative entity",
    fRepMode: "Display mode",
    fAttribute: "Attribute",
    fLabels: "Sub-labels",
    labelsNote: "One row each: entity + display mode + attribute + severity rule",
    fAddLabel: "＋ Add sub-label",
    fGroup: "Group",
    noGroup: "No group",
    fSave: "Save",
    fCancel: "Cancel",
    selectDeviceFirst: "Select a device first",
    selectRepEntity: "Select an entity",
    devicesDesc: "Add/edit/remove monitored devices; sub-cards render automatically. Display mode lives in card config.",
    colDevice: "Device",
    colGroup: "Group",
    colRepEntity: "Rep. entity",
    colLabels: "Labels",
    colStatus: "Status",
    colActions: "Actions",
    confirmRemoveDevice: "Remove this device? Audit history keeps the old id.",
    requireFields: "Required: device name, HA device, representative entity",
    modeState: "state",
    modeAttribute: "attribute",
    modeNameOnly: "name only",
    sevInherit: "inherit kind rules",
    sevNormal: "normal",
    sevInfo: "info",
    sevWarning: "warning",
    sevCritical: "critical",
    sevOffline: "offline",
    addRule: "＋ Add rule",
    editRule: "Edit rule",
    fRuleKind: "Entity kind",
    fRuleCondition: "Condition value",
    fRuleThresholdOp: "Numeric threshold",
    fRuleThresholdValue: "Threshold value",
    fRuleSeverity: "Severity",
    fRuleColor: "Color",
    kindDomain: "domain",
    kindDeviceClass: "device_class",
    kindEntityId: "entity_id",
    thresholdNone: "— none",
    up: "↑",
    down: "↓",
    severityDesc: "Rules match top-down, first hit wins; colors are global; unavailable is always offline.",
    colIndex: "#",
    colKind: "Entity kind",
    colCondition: "Condition",
    colSeverity: "Severity",
    colColor: "Color",
    requireCondition: "Required: condition value",
    requireThresholdValue: "Required: numeric threshold",
    addAlert: "＋ Add alert rule",
    editAlert: "Edit alert rule",
    fAlertSeverity: "Trigger level",
    fAlertService: "Service",
    filterDevice: "Filter by name or id…",
    filterService: "Filter by service…",
    noMatch: "No matches",
    fAlertTarget: "Target entities (comma-separated)",
    fAlertData: "Data (JSON)",
    fAlertCooldown: "Cooldown (s)",
    fAlertEnabled: "Enabled",
    on: "enabled",
    off: "disabled",
    enable: "Enable",
    disable: "Disable",
    alertsDesc: "Evaluated backend-side 24/7 (independent of the card); services via picker, target/data backend-validated; automations are trigger-only.",
    colService: "Service",
    colTarget: "Target",
    colEnabled: "State",
    requireService: "Required: service",
    invalidDataJson: "Data must be a JSON object",
    addGroup: "＋ Add group",
    addGroupTitle: "Add group",
    renameGroup: "Rename group",
    rename: "Rename",
    deleteGroup: "Delete group",
    fGroupName: "Group name",
    groupsDesc: "Group definitions are shared by both display modes; membership is set on the device form; deleting a group unassigns its members.",
    colGroupName: "Group name",
    colGroupId: "id",
    colMembers: "Members",
    requireGroupName: "Required: group name",
    exportCsv: "⬇ Export CSV",
    allDevices: "All devices",
    allSeverities: "All levels",
    auditDesc: "The backend records every monitored entity's state changes; stored in the integration store; exportable as CSV.",
    colTime: "Time",
    colEntity: "Entity",
    colChange: "Change",
    colLevel: "Level",
    colAction: "Action",
    noAuditRowsSet: "No audit rows",
  },
};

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
// Proposal E device glyphs: the proposal drew every device with a category
// emoji (water drop / flask / sun / monitor / trap), so a domain->emoji map is
// the faithful adaptation — the rep entity's domain picks the glyph and the
// head drops the old availability dot (status stays on the top edge, level
// chip, and rep-value colour, exactly as proposal E does).
const DEVICE_DOMAIN_ICON = {
  switch: "🔌",
  sensor: "🌡️",
  binary_sensor: "🔆",
  climate: "❄️",
  light: "💡",
  fan: "🌀",
  cover: "🪟",
  camera: "📷",
  water_heater: "🚿",
  humidifier: "💧",
  input_number: "🔢",
  input_boolean: "🔘",
  weather: "🌤️",
  default: "📟",
};
function deviceIconGlyph(entityId) {
  const eid = typeof entityId === "string" ? entityId : "";
  const dot = eid.indexOf(".");
  const domain = dot > 0 ? eid.slice(0, dot) : "";
  return DEVICE_DOMAIN_ICON[domain] || DEVICE_DOMAIN_ICON.default;
}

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

function slotDisplay(slot, lang) {
  const text = UI_TEXT[lang] || UI_TEXT.zh;
  if (!slot || typeof slot !== "object") return { text: "—", cls: "missing" };
  if (!slot.available) return { text: text.unavailable, cls: "unavailable" };
  if (slot.mode === "name_only") {
    return { text: slot.entity_name || slot.entity_id || "—", cls: "name" };
  }
  if (slot.value === null || slot.value === undefined) {
    return slot.mode === "attribute"
      ? { text: "—", cls: "missing" }
      : { text: text.unknown, cls: "unknown" };
  }
  // Units belong to the entity state (docs/02 §3/§4: 值 + 單位); attribute
  // values and name-only slots never carry one.
  const withUnit =
    slot.mode === "state" && typeof slot.unit === "string" && slot.unit
      ? ` ${slot.unit}`
      : "";
  return { text: String(slot.value) + withUnit, cls: "value" };
}

// Proposal E dev-card helpers: a short mode tag (狀態 / 屬性:xxx / 僅名稱) and
// a compact "updated" timestamp for the card footer.
function modeTag(slot, lang) {
  const text = UI_TEXT[lang] || UI_TEXT.zh;
  if (!slot || typeof slot !== "object") return "";
  if (slot.mode === "name_only") return text.modeNameOnly;
  if (slot.mode === "attribute") {
    return slot.attribute ? `${text.modeAttribute}:${slot.attribute}` : text.modeAttribute;
  }
  return text.modeState;
}

function formatUpdated(iso) {
  if (!iso || typeof iso !== "string") return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n) => String(n).padStart(2, "0");
  const time = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  const now = new Date();
  if (d.toDateString() === now.toDateString()) return time;
  return `${d.getMonth() + 1}/${d.getDate()} ${time}`;
}

const STYLES = `
:host { display: block; }
.shell { color: var(--primary-text-color, #1c1c1e); font-size: 14px; }
.head { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.head-text { flex: 1 1 auto; min-width: 0; }
.title { font-size: 17px; font-weight: 600; margin: 0; overflow-wrap: anywhere; }
.head .sub { font-size: 12px; color: var(--secondary-text-color, #697077); }
.kpi-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
.kpi { display: inline-flex; align-items: baseline; gap: 5px; padding: 3px 12px;
  border: 1px solid var(--divider-color, rgba(0,0,0,.12)); border-radius: 16px;
  font-size: .85em; color: var(--secondary-text-color, #555);
  background: var(--card-background-color, #fff); }
.kpi b { font-size: 1.15em; color: var(--primary-text-color, #1c1c1e); }
.kpi-invalid b { color: var(--warning-color, #e68a00); }
.icon-btn { flex: 0 0 auto; width: 32px; height: 32px; border-radius: 50%;
  border: 1px solid var(--divider-color, rgba(0,0,0,.12)); cursor: pointer;
  background: var(--secondary-background-color, #f1f3f6); color: var(--secondary-text-color, #555); font-size: 15px; }
.icon-btn:hover { background: var(--secondary-background-color, rgba(0,0,0,.05)); }
/* Proposal E toolbar: labeled toggle pills (display mode / arrange) beside the gear. */
.tgl { display: inline-flex; align-items: center; gap: 5px; font: inherit; font-size: 12px;
  padding: 5px 10px; cursor: pointer; white-space: nowrap;
  border: 1px solid var(--divider-color, rgba(0,0,0,.12)); border-radius: 8px;
  background: var(--secondary-background-color, rgba(0,0,0,.03));
  color: var(--primary-text-color, #1c1c1e); }
.tgl:hover { border-color: var(--primary-color, #03a9f4); }
.tgl.active { background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff);
  border-color: transparent; }
.filters { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin: 12px 0; }
.filters input { flex: 0 0 170px; width: 170px; min-width: 0; padding: 6px 10px;
  border: 1px solid var(--divider-color, rgba(0,0,0,.12)); border-radius: 8px;
  background: var(--secondary-background-color, #f7f9fb); color: var(--primary-text-color, #1c1c1e); font-size: 12px; }
.filters select { flex: 0 1 auto; min-width: 0; padding: 6px 10px;
  border: 1px solid var(--divider-color, rgba(0,0,0,.12)); border-radius: 8px;
  background: var(--card-background-color, #fff); color: var(--primary-text-color, #1c1c1e); }
.grid { display: grid; gap: 12px; grid-template-columns: repeat(auto-fill, minmax(255px, 1fr)); }
.shell[data-width="narrow"] .grid { grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); }
.device-card { display: flex; flex-direction: column; gap: 6px; text-align: left;
  padding: 12px 14px; border: 1px solid var(--divider-color, rgba(0,0,0,.12));
  border-radius: 10px; cursor: pointer; min-width: 0;
  background: var(--card-background-color, #fff);
  color: var(--primary-text-color, #1c1c1e); font: inherit;
  box-shadow: 0 1px 2px rgba(0,0,0,.06); transition: transform .1s, box-shadow .1s; }
/* Proposal A: the device card is flat — no hover lift; severity is carried by
   the top edge, level chip and rep-value colour (matches the original). */
/* M3: the sub-card top edge carries the severity level color (docs/02 §6);
   the old availability border-left is superseded by the offline level. */
.sev-chip { display: inline-flex; align-items: center; padding: 2px 9px;
  border-radius: 10px; border: 1px solid var(--divider-color, rgba(0,0,0,.12));
  font-size: 11px; font-weight: 600; white-space: nowrap; color: var(--secondary-text-color, #555); }
.kpi-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; flex: 0 0 auto; }
.chip .dot, .kv .dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; flex: 0 0 auto; }
/* M4: heat-tile wall (docs/02 §4) — theme variables only, no fixed dark. */
.wall { display: grid; gap: 10px; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); }
.shell[data-width="narrow"] .wall { grid-template-columns: repeat(auto-fill, minmax(120px, 1fr)); }
.tile { position: relative; display: flex; flex-direction: column; gap: 4px; text-align: left;
  padding: 10px 10px 10px 16px; border: 1px solid var(--divider-color, rgba(0,0,0,.12));
  border-radius: 10px; cursor: pointer; min-width: 0;
  background: var(--card-background-color, #fff);
  color: var(--primary-text-color, #1c1c1e); font: inherit;
  box-shadow: 0 1px 2px rgba(0,0,0,.06); transition: transform .1s, box-shadow .1s; }
.tile:hover { border-color: var(--primary-color, #03a9f4);
  transform: translateY(-2px); box-shadow: 0 3px 10px rgba(0,0,0,.12); }
.tile-bar { position: absolute; left: 0; top: 0; bottom: 0; width: 4px;
  border-radius: 10px 0 0 10px; }
.tile-head { display: flex; align-items: center; gap: 6px; min-width: 0; }
.tile-name { flex: 1 1 auto; min-width: 0; font-weight: 600; overflow-wrap: anywhere; }
.tile-value { font-size: 1.35em; font-weight: 600; overflow-wrap: anywhere; }
.tile-meta { font-size: .78em; color: var(--secondary-text-color, #616161); overflow-wrap: anywhere; }
/* offline tiles: diagonal hatch, legible in light AND dark themes */
.tile-offline { background-image: repeating-linear-gradient(45deg,
  color-mix(in srgb, var(--sev-offline, #78909c) 14%, transparent) 0 8px,
  transparent 8px 16px); }
/* M4 arrange mode (docs/02 §8): dashed items + drag handle; the drawer is
   suppressed while arranging (docs/02 §5). */
.arrange .device-card, .arrange .tile { border-style: dashed; cursor: grab; }
.arrange .device-card:active, .arrange .tile:active { cursor: grabbing; }
.drag-handle { display: none; color: var(--secondary-text-color, #616161); }
.arrange .drag-handle { display: inline; }
.dragging { opacity: .45; }
.head-tools { display: flex; gap: 6px; align-items: center; flex: 0 0 auto; margin-left: auto; }
.icon-btn.active { background: var(--primary-color, #03a9f4);
  color: var(--text-primary-color, #fff); border-color: transparent; }
.count-line { font-size: .8em; color: var(--secondary-text-color, #616161); margin-top: 2px; }
/* M5: alert surfaces (docs/02 §2 🔔 KPI chip, §5.4 drawer section) */
.alert-empty { color: var(--secondary-text-color, #616161); font-size: .9em; margin: 4px 0; }
.alert-test { font: inherit; font-size: .85em; padding: 1px 8px; margin-left: 6px;
  border: 1px solid var(--divider-color, rgba(0,0,0,.12)); border-radius: 8px;
  background: transparent; color: var(--primary-color, #03a9f4); cursor: pointer; }
.kpi-alert b { color: var(--warning-color, #e68a00); }
/* M6: group filter chips + drawer audit section (docs/02 §1/§6) */
.group-chip { font: inherit; font-size: 12px; padding: 4px 12px;
  border: 1px solid var(--divider-color, rgba(0,0,0,.12)); border-radius: 16px;
  background: var(--secondary-background-color, #f1f3f6); color: var(--primary-text-color, #1c1c1e); cursor: pointer; }
.group-chip.active { background: var(--primary-color, #03a9f4);
  color: var(--text-primary-color, #fff); border-color: transparent; }
.group-chip.clear { color: var(--error-color, #db4437); }
/* M7: KPI level/alert chips are clickable filters (docs/02 §2) */
.kpi-chip { cursor: pointer; font: inherit; }
.kpi-chip.active { outline: 2px solid var(--primary-color, #03a9f4); outline-offset: 1px; }
.audit-more { font: inherit; font-size: .85em; margin-top: 6px; padding: 0;
  border: 0; background: transparent; color: var(--primary-color, #03a9f4); cursor: pointer; }
.card-head { display: flex; align-items: center; gap: 6px; min-width: 0; }
.dot { flex: 0 0 auto; width: 9px; height: 9px; border-radius: 50%; }
.dot-ok { background: var(--success-color, #43a047); }
.dot-bad { background: var(--error-color, #db4437); }
.card-name { font-weight: 600; overflow-wrap: anywhere; }
.card-device, .card-entity { font-size: .8em; color: var(--secondary-text-color, #616161);
  overflow-wrap: anywhere; }
/* Proposal E dev-card: head (name + group·entity capsule) + big rep value/unit
   + rep-entity line + label list rows (dot/name/value/mode tag) + footer. */
.dev-head { display: flex; align-items: center; gap: 8px; min-width: 0; }
.dev-icon { font-size: 20px; line-height: 1; flex: 0 0 auto; }
.dev-headtext { display: flex; flex-direction: column; gap: 1px; min-width: 0; flex: 1 1 auto; }
.dev-name { font-weight: 600; font-size: 14px; line-height: 1.2; overflow-wrap: anywhere; }
.dev-group { font-size: 11px; color: var(--secondary-text-color, #616161); min-width: 0;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.group-tag { font-family: var(--code-font-family, monospace); font-size: .95em; }
.dev-head .sev-chip { margin-left: auto; flex: 0 0 auto; }
.dev-rep { display: flex; align-items: baseline; gap: 8px; margin: 6px 0 2px; min-width: 0; }
.rep-value { font-size: 26px; font-weight: 700; line-height: 1; overflow-wrap: anywhere; min-width: 0; }
.rep-value.unavailable { color: var(--error-color, #db4437); font-size: 1em; }
.rep-value.missing, .rep-value.unknown { color: var(--secondary-text-color, #616161); font-size: 1em; }
.rep-unit { font-size: 13px; font-weight: 500; color: var(--secondary-text-color, #616161); }
.rep-entity { font-size: 11px; color: var(--secondary-text-color, #616161); overflow-wrap: anywhere; }
.dev-labels { display: flex; flex-direction: column; gap: 3px; margin-top: 8px; min-width: 0;
  border-top: 1px dashed var(--divider-color, rgba(0,0,0,.12)); padding-top: 8px; }
.dev-label { display: flex; align-items: center; gap: 7px; font-size: 12px; min-width: 0; }
.l-name { color: var(--primary-text-color, #1c1c1e); white-space: nowrap; overflow: hidden;
  text-overflow: ellipsis; max-width: 46%; min-width: 0; }
.l-val { margin-left: auto; font-weight: 600; white-space: nowrap; color: var(--primary-text-color, #1c1c1e);
  min-width: 0; overflow: hidden; text-overflow: ellipsis; }
.l-val.unavailable { color: var(--error-color, #db4437); }
.l-val.missing, .l-val.unknown { color: var(--secondary-text-color, #616161); font-weight: 400; }
.l-mode { font-size: 10px; color: var(--secondary-text-color, #616161); flex: 0 0 auto;
  border: 1px solid var(--divider-color, rgba(0,0,0,.12)); border-radius: 6px;
  padding: 0 5px; white-space: nowrap; }
.dev-foot { display: flex; gap: 10px; align-items: center; margin-top: 8px; font-size: 11px;
  color: var(--secondary-text-color, #616161); min-width: 0;
  border-top: 1px solid var(--divider-color, rgba(0,0,0,.12)); padding-top: 6px; }
.foot-alert { color: var(--warning-color, #e68a00); font-weight: 600; white-space: nowrap; }
.foot-count { margin-left: auto; white-space: nowrap; }
/* Proposal E kpi-strip: tinted container + pill chips + vertical separators */
.kpi-row { background: var(--secondary-background-color, rgba(0,0,0,.03));
  border: 1px solid var(--divider-color, rgba(0,0,0,.12)); border-radius: 10px; padding: 8px 10px; }
.kpi-sep { width: 1px; height: 20px; margin: 0 2px; flex: 0 0 auto; align-self: center;
  background: var(--divider-color, rgba(0,0,0,.12)); }
.kpi-total b { color: var(--primary-color, #03a9f4); }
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
/* -- M8: in-card settings overlay (docs/02 §9 front-end surface) ---------- */
.set-mask { position: fixed; inset: 0; background: rgba(0,0,0,.45); z-index: 1000; }
.set-panel { position: fixed; z-index: 1001; top: 50%; left: 50%;
  transform: translate(-50%,-50%); width: min(1080px, calc(100vw - 32px));
  max-height: calc(100vh - 40px); display: flex; flex-direction: column;
  background: var(--card-background-color, #fff); color: var(--primary-text-color, #1c1c1e);
  border-radius: 12px; overflow: hidden; box-shadow: 0 8px 40px rgba(0,0,0,.35); }
.set-head { display: flex; align-items: center; gap: 8px; padding: 12px 16px;
  border-bottom: 1px solid var(--divider-color, rgba(0,0,0,.12)); }
.set-title { flex: 1 1 auto; font-weight: 700; font-size: 1.05em; overflow-wrap: anywhere; }
.set-err { margin: 8px 16px 0; padding: 8px 12px; border-radius: 8px; font-size: .9em;
  background: color-mix(in srgb, var(--error-color, #db4437) 12%, transparent);
  color: var(--error-color, #db4437); border: 1px solid color-mix(in srgb, var(--error-color, #db4437) 40%, transparent); }
.set-busy { padding: 6px 16px 0; font-size: .85em; color: var(--secondary-text-color, #616161); }
.set-body { flex: 1 1 auto; display: flex; min-height: 0; overflow: hidden; }
.set-navcol { flex: 0 0 212px; display: flex; flex-direction: column; gap: 2px;
  padding: 10px 8px; border-right: 1px solid var(--divider-color, rgba(0,0,0,.12));
  overflow-y: auto; background: var(--secondary-background-color, rgba(0,0,0,.03)); }
.set-nav { text-align: left; padding: 9px 12px; border: 0; border-radius: 8px; cursor: pointer;
  background: transparent; color: var(--primary-text-color, #1c1c1e); font: inherit; font-size: .92em; }
.set-nav:hover { background: rgba(0,0,0,.06); }
.set-nav.active { background: var(--primary-color, #03a9f4); color: #fff; font-weight: 600; }
.set-hint { margin-top: auto; padding: 10px 12px; font-size: .78em; line-height: 1.5;
  color: var(--secondary-text-color, #616161); border-top: 1px solid var(--divider-color, rgba(0,0,0,.12)); }
.set-content { flex: 1 1 auto; padding: 14px 18px; overflow: auto; min-width: 0; }
.set-h3 { margin: 0 0 4px; font-size: 1.05em; }
.set-desc { margin: 0 0 12px; font-size: .85em; line-height: 1.5; color: var(--secondary-text-color, #616161); }
.set-toolbar { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin: 10px 0; }
.set-toolbar .set-select { width: auto; min-width: 140px; }
.set-table { width: 100%; border-collapse: collapse; font-size: .9em; }
.set-table th { text-align: left; padding: 7px 8px; font-size: .82em; font-weight: 600;
  color: var(--secondary-text-color, #616161); border-bottom: 1px solid var(--divider-color, rgba(0,0,0,.12)); white-space: nowrap; }
.set-table td { padding: 7px 8px; border-bottom: 1px solid var(--divider-color, rgba(0,0,0,.06)); vertical-align: middle; white-space: nowrap; }
.set-table td.set-wrap { white-space: normal; overflow-wrap: anywhere; }
.set-table tr:hover td { background: rgba(0,0,0,.03); }
.set-empty { text-align: center; color: var(--secondary-text-color, #616161); padding: 16px; }
.set-strong { font-weight: 600; }
.set-mono { font-family: var(--code-font-family, monospace); font-size: .92em; }
.set-trunc { max-width: 220px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.set-actions { white-space: nowrap; }
.set-actions .pill-btn { margin: 0 4px 2px 0; }
.set-dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; }
.set-sevchip { display: inline-block; padding: 1px 8px; border-radius: 10px; font-size: .82em; color: #fff; white-space: nowrap; }
.set-swatch { display: inline-block; width: 14px; height: 14px; border-radius: 3px; vertical-align: middle;
  border: 1px solid var(--divider-color, rgba(0,0,0,.2)); }
.set-on { color: var(--success-color, #43a047); }
.set-on.off { color: var(--secondary-text-color, #9e9e9e); }
.set-dot[data-sev="normal"], .set-sevchip[data-sev="normal"] { background: var(--sev-normal, #43a047); }
.set-dot[data-sev="info"], .set-sevchip[data-sev="info"] { background: var(--sev-info, #1e88e5); }
.set-dot[data-sev="warning"], .set-sevchip[data-sev="warning"] { background: var(--sev-warning, #fb8c00); }
.set-dot[data-sev="critical"], .set-sevchip[data-sev="critical"] { background: var(--sev-critical, #e53935); }
.set-dot[data-sev="offline"], .set-sevchip[data-sev="offline"] { background: var(--sev-offline, #78909c); }
.set-form { margin-top: 14px; padding: 14px 16px; border-radius: 10px;
  border: 1px solid var(--divider-color, rgba(0,0,0,.12));
  background: var(--secondary-background-color, rgba(0,0,0,.02)); }
.set-form h4 { margin: 0 0 10px; font-size: .98em; }
.set-field { margin-bottom: 10px; display: flex; flex-direction: column; gap: 4px; }
.set-field > label { font-size: .84em; color: var(--secondary-text-color, #616161); }
.set-field.set-check > label { display: flex; align-items: center; gap: 6px; }
.set-input, .set-select { padding: 7px 9px; border-radius: 8px; font-size: .9em; width: 100%;
  border: 1px solid var(--divider-color, rgba(0,0,0,.2)); font-family: inherit;
  background: var(--card-background-color, #fff); color: var(--primary-text-color, #1c1c1e); }
.set-note { font-size: .78em; color: var(--secondary-text-color, #616161); }
.set-labelrows { display: flex; flex-direction: column; gap: 6px; margin: 6px 0; }
.set-labelrow { display: flex; gap: 6px; align-items: center; }
.set-labelrow .set-select, .set-labelrow .set-input { flex: 1 1 auto; min-width: 0; width: auto; }
.set-colorrow { display: flex; gap: 6px; align-items: center; }
.set-colorrow .set-input { flex: 1 1 auto; min-width: 0; }
.set-colorpick { width: 44px; height: 34px; padding: 2px; flex: 0 0 auto; cursor: pointer; border: 1px solid var(--divider-color, rgba(0,0,0,.2)); border-radius: 8px; background: none; }
.set-filterrow { display: flex; gap: 6px; align-items: center; margin-bottom: 4px; }
.set-filterrow .set-filter { flex: 1 1 auto; min-width: 0; }
.set-filtercount { flex: 0 0 auto; font-size: .8em; opacity: .65; font-variant-numeric: tabular-nums; }
.set-formactions { display: flex; gap: 8px; justify-content: flex-end; margin-top: 12px; }
.pill-btn { padding: 6px 12px; border-radius: 8px; font: inherit; font-size: .86em; cursor: pointer;
  border: 1px solid var(--divider-color, rgba(0,0,0,.2));
  background: var(--card-background-color, #fff); color: var(--primary-text-color, #1c1c1e); }
.pill-btn:hover { background: rgba(0,0,0,.06); }
.pill-btn.primary { background: var(--primary-color, #03a9f4); border-color: transparent; color: #fff; }
.pill-btn.primary:hover { filter: brightness(1.08); }
.pill-btn.danger { color: var(--error-color, #db4437); border-color: color-mix(in srgb, var(--error-color, #db4437) 50%, transparent); }
.pill-btn.danger:hover { background: color-mix(in srgb, var(--error-color, #db4437) 10%, transparent); }
.pill-btn:disabled { opacity: .45; cursor: default; }
@media (max-width: 720px) {
  .set-body { flex-direction: column; }
  .set-navcol { flex: 0 0 auto; flex-direction: row; flex-wrap: wrap; border-right: 0;
    border-bottom: 1px solid var(--divider-color, rgba(0,0,0,.12)); }
  .set-hint { display: none; }
}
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
    this._groupFilter = "";
    this._sevFilter = null;
    this._alertFilter = false;
    this._centerId = null;
    this._drawerSubentryId = null;
    this._resizeObserver = null;
    // M4 arrange mode: _order is the GLOBAL subentry-id order while dragging
    // (filter shows a subset; drags reorder the global list, docs/02 §8).
    this._arrange = false;
    this._order = null;
    this._dragId = null;
    // M8 in-card settings surface (docs/02 §9): the ⚙ opens an overlay that
    // mirrors the proposal's settings page. Read channel = snapshot
    // (centers[].devices + centers[].settings); write channel = the mgmt
    // services. Forms live in component state so typing never re-renders.
    this._settingsOpen = false;
    this._settingsTab = "devices";
    this._settingsError = null;
    this._settingsBusy = false;
    this._deviceForm = null;
    this._ruleForm = null;
    this._alertForm = null;
    this._groupForm = null;
    // Device/service picker filters (in-place option rebuild; never re-render).
    this._deviceFilter = "";
    this._serviceFilter = "";
    this._auditFilter = { device: "", severity: "" };
  }

  static getStubConfig() {
    return { display_mode: DEFAULT_DISPLAY_MODE };
  }

  static getConfigElement() {
    return document.createElement("uninus-device-monitor-center-card-editor");
  }

  getCardSize() {
    return 6;
  }

  setConfig(config) {
    const raw = config && typeof config === "object" ? config : {};
    const mode = KNOWN_DISPLAY_MODES.includes(raw.display_mode)
      ? raw.display_mode
      : DEFAULT_DISPLAY_MODE;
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
    // M7: zh-Hant is the primary locale — before hass attaches (first
    // paint) or without a language preference, render zh; explicit
    // non-zh languages follow EN.
    if (typeof language !== "string") return "zh";
    return language.toLowerCase().startsWith("zh") ? "zh" : "en";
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
    // While the settings overlay is open, a background refresh must NOT rebuild
    // the DOM: innerHTML would destroy the overlay's interactive state — an open
    // <select> dropdown, the current focus, or in-progress typing. The snapshot
    // still updates below; the next user-driven render (tab switch, save, close)
    // shows fresh data. (docs/02 §9 — the overlay is a modal editing surface.)
    if (!this._settingsOpen) this._render();
    try {
      const snapshot = await this._hass.callWS(message);
      if (epoch !== this._epoch) return; // a newer request superseded this one
      this._snapshot = snapshot && typeof snapshot === "object" ? snapshot : null;
      this._feedError = null;
      this._syncOrderWithSnapshot(this._selectedCenter(this._centers()));
    } catch (err) {
      if (epoch !== this._epoch) return;
      this._feedError = String((err && (err.message || err)) || err);
    } finally {
      if (epoch === this._epoch) {
        this._fetching = false;
        if (!this._settingsOpen) this._render();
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
    const group = this._groupFilter;
    const sev = this._sevFilter;
    const alertOnly = this._alertFilter;
    return center.devices.filter((device) => {
      if (!device || typeof device !== "object") return false;
      // M6: group chips narrow the list first (docs/02 §1/§2); the search
      // then applies on top. Both feed the KPI baseline (see _kpiHtml).
      // The filter holds a group ID (stable identity, names can collide).
      if (group) {
        const groupId =
          device.group && typeof device.group === "object" ? device.group.id : "";
        if (groupId !== group) return false;
      }
      // M7: level/alert chips filter the LIST only — the KPI baseline is
      // deliberately untouched (docs/02 §2: 計數不受等級/告警篩選影響).
      if (sev) {
        const level =
          device.severity && typeof device.severity === "object"
            ? device.severity.level
            : null;
        if (level !== sev) return false;
      }
      if (alertOnly) {
        const active =
          device.alerts && typeof device.alerts === "object"
            ? Number(device.alerts.active || 0)
            : 0;
        if (active <= 0) return false;
      }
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

  _groupList(center) {
    if (!center || !Array.isArray(center.devices)) return [];
    const groups = [];
    for (const device of center.devices) {
      const group =
        device && device.group && typeof device.group === "object" ? device.group : null;
      const id = group && typeof group.id === "string" ? group.id : "";
      const name = group && typeof group.name === "string" ? group.name : "";
      if (id && name && !groups.some((entry) => entry.id === id)) {
        groups.push({id, name});
      }
    }
    return groups;
  }

  _groupChipsHtml(center) {
    const groups = this._groupList(center);
    const text = UI_TEXT[this._lang()] || UI_TEXT.zh;
    const chip = (value, label, extra) =>
      `<button type="button" class="group-chip${extra ? " " + extra : ""}${
        this._groupFilter === value && value ? " active" : ""
      }" data-group="${escapeHtml(value)}">${escapeHtml(label)}</button>`;
    let html = "";
    if (groups.length) {
      // Chips filter by group ID (names can collide; ids are the stable
      // identity — docs/03 §2.1).
      html += chip("", text.groupAll, this._groupFilter ? "" : " active");
      for (const group of groups) html += chip(group.id, group.name);
    }
    // M7: the clear button covers every filter dimension (search, group,
    // level, alerts) — docs/02 §2 「篩選生效時出現 ✕ 清除篩選」.
    if (
      this._filter.trim() ||
      this._groupFilter ||
      this._sevFilter ||
      this._alertFilter
    ) {
      html += `<button type="button" class="group-chip clear" id="clear-filters">✕ ${escapeHtml(text.clearFilters)}</button>`;
    }
    return html;
  }

  // M6: docs/02 §2 — the KPI baseline is the group+search-filtered list
  // (quarantined records stay a separate bucket). With no filter active the
  // recomputation equals the backend counts by construction.
  _recountDevices(devices) {
    const entityIds = new Set();
    const severity = {};
    let labels = 0;
    let alerts = 0;
    for (const device of devices) {
      if (!device || typeof device !== "object") continue;
      const deviceLabels = Array.isArray(device.labels) ? device.labels : [];
      labels += deviceLabels.length;
      const rep = device.rep && typeof device.rep === "object" ? device.rep : null;
      if (rep && rep.entity_id) entityIds.add(rep.entity_id);
      for (const label of deviceLabels) {
        if (label && label.entity_id) entityIds.add(label.entity_id);
      }
      const level =
        device.severity && typeof device.severity === "object"
          ? device.severity.level
          : null;
      if (level) severity[level] = (severity[level] || 0) + 1;
      alerts +=
        device.alerts && typeof device.alerts === "object"
          ? Number(device.alerts.active || 0)
          : 0;
    }
    return { devices: devices.length, labels, entities: entityIds.size, severity, alerts };
  }

  _kpiHtml(center) {
    const counts =
      center && center.counts && typeof center.counts === "object" ? center.counts : {};
    // M6: filtered baseline — recompute from the visible list whenever a
    // group/search filter is active; otherwise trust the backend counts.
    const filtered = Boolean(this._filter.trim() || this._groupFilter);
    const shown = filtered
      ? this._recountDevices(this._visibleDevices(center))
      : counts;
    const alertCount = Number(shown.alerts || 0);
    const text = UI_TEXT[this._lang()] || UI_TEXT.zh;
    // Proposal E kpi-strip: 總裝置 | separator | per-level counts | separator |
    // 🔔 active alerts. Only non-zero levels show (fixed order); the level and
    // alert chips are buttons — clicking toggles that filter (docs/02 §2). The
    // count BASELINE stays group+search only (counts ignore level/alert filters).
    const severity =
      shown.severity && typeof shown.severity === "object" ? shown.severity : null;
    const names = SEVERITY_NAMES[this._lang()] || SEVERITY_NAMES.en;
    let severityChips = "";
    if (severity) {
      for (const level of SEVERITY_ORDER) {
        const count = Number(severity[level] || 0);
        if (count > 0) {
          severityChips +=
            `<button type="button" class="kpi kpi-chip${this._sevFilter === level ? " active" : ""}" data-sev="${escapeHtml(level)}">` +
            `<span class="kpi-dot" style="background:${SEVERITY_DEFAULT_COLORS[level]}"></span>` +
            `<b>${escapeHtml(count)}</b> ${escapeHtml(names[level])}</button>`;
        }
      }
    }
    const totalChip =
      `<span class="kpi kpi-total"><b>${escapeHtml(Number(shown.devices || 0))}</b> ${escapeHtml(text.kpiDevices)}</span>`;
    const alertChip =
      alertCount > 0
        ? `<button type="button" class="kpi kpi-chip kpi-alert${this._alertFilter ? " active" : ""}" data-alerts="1">🔔 <b>${escapeHtml(alertCount)}</b> ${escapeHtml(text.kpiAlerts)}</button>`
        : "";
    return (
      '<div class="kpi-row" id="kpi-row">' +
      totalChip +
      (severityChips
        ? '<span class="kpi-sep" aria-hidden="true"></span>' + severityChips
        : "") +
      (alertChip ? '<span class="kpi-sep" aria-hidden="true"></span>' + alertChip : "") +
      "</div>"
    );
  }

  _deviceCardHtml(device) {
    const lang = this._lang();
    const text = UI_TEXT[lang] || UI_TEXT.zh;
    const available = Boolean(device.rep && device.rep.available);
    const sev = severityView(device.severity, lang);
    // Proposal E dev-card: severity lands on the top edge + level chip + rep
    // value color + label dots (docs/02 §6 套用地點). Payload colors pass
    // safeColor; without severity the M2 availability dot is the fallback.
    const edgeStyle = sev.color ? ` style="border-top: 3px solid ${sev.color}"` : "";
    const dragAttrs = this._arrange ? ' draggable="true"' : "";
    const handle = this._arrange
      ? `<span class="drag-handle" aria-hidden="true">${text.handle}</span>`
      : "";
    const devIcon = `<span class="dev-icon" aria-hidden="true">${deviceIconGlyph(device.rep && device.rep.entity_id)}</span>`;
    const sevChip = sev.level
      ? `<span class="sev-chip"${sev.color ? ` style="background:${sev.color};border-color:${sev.color};color:#fff"` : ""}>${escapeHtml(sev.name)}</span>`
      : "";
    const name = device.name || device.device_id || "Device";
    const repSlot = device.rep && typeof device.rep === "object" ? device.rep : null;
    const repView = slotDisplay(repSlot, lang);
    // Split the representative reading into value + unit so the unit renders
    // smaller than the value (proposal E dev-rep / rep-value / rep-unit).
    let bigText = repView.text;
    let unitText = "";
    if (
      repSlot &&
      repSlot.available &&
      repSlot.mode !== "name_only" &&
      repSlot.value !== null &&
      repSlot.value !== undefined
    ) {
      bigText = String(repSlot.value);
      unitText =
        repSlot.mode === "state" && typeof repSlot.unit === "string" ? repSlot.unit : "";
    }
    const valueStyle = sev.color ? ` style="color:${sev.color}"` : "";
    const groupName = (device.group && device.group.name) || "";
    const repEntity = (repSlot && repSlot.entity_id) || "";
    const groupLine = groupName
      ? `${escapeHtml(groupName)} · <span class="group-tag">${escapeHtml(repEntity)}</span>`
      : repEntity
        ? `<span class="group-tag">${escapeHtml(repEntity)}</span>`
        : "";
    const repEntityLine = [
      (repSlot && (repSlot.entity_name || repSlot.entity_id)) || "",
      modeTag(repSlot, lang),
    ]
      .filter(Boolean)
      .join(" · ");
    const labels = Array.isArray(device.labels) ? device.labels : [];
    const labelRows = labels
      .map((label) => {
        const display = slotDisplay(label, lang);
        const labelSev = severityView(label.severity, lang);
        const dot = labelSev.color
          ? `<span class="dot" style="background:${labelSev.color}" aria-hidden="true"></span>`
          : "";
        // name_only already shows its name in l-name — don't repeat it as value.
        let lVal = display.text;
        if (label && label.mode === "name_only" && label.available) lVal = "";
        return (
          `<span class="dev-label">` +
          dot +
          `<span class="l-name" title="${escapeHtml(label.entity_id || "")}">${escapeHtml(label.entity_name || label.entity_id)}</span>` +
          `<span class="l-val ${display.cls}">${escapeHtml(lVal)}</span>` +
          `<span class="l-mode">${escapeHtml(modeTag(label, lang))}</span>` +
          "</span>"
        );
      })
      .join("");
    // Footer: updated time + active alerts + label count (proposal E dev-foot).
    const updated = formatUpdated(repSlot && repSlot.last_changed);
    const alertCount =
      device.alerts && typeof device.alerts === "object"
        ? Number(device.alerts.active || 0)
        : 0;
    const footUpdated = updated
      ? `<span>${escapeHtml(text.drawerUpdated)} ${escapeHtml(updated)}</span>`
      : "";
    const footAlert =
      alertCount > 0
        ? `<span class="foot-alert">🔔 ${escapeHtml(alertCount)} ${escapeHtml(text.kpiAlerts)}</span>`
        : "";
    const footCount = `<span class="foot-count">${labels.length} ${escapeHtml(text.labels)}</span>`;
    return (
      `<button type="button" class="device-card${available ? "" : " is-unavailable"}"` +
      edgeStyle +
      dragAttrs +
      ` data-subentry-id="${escapeHtml(device.subentry_id)}"` +
      ` data-device-id="${escapeHtml(device.device_id)}"` +
      ` aria-label="${escapeHtml(name)}">` +
      '<span class="dev-head">' +
      handle +
      devIcon +
      '<span class="dev-headtext">' +
      `<span class="dev-name">${escapeHtml(name)}</span>` +
      (groupLine ? `<span class="dev-group">${groupLine}</span>` : "") +
      "</span>" +
      sevChip +
      "</span>" +
      `<span class="dev-rep"><span class="rep-value ${repView.cls}"${valueStyle}>${escapeHtml(bigText)}</span>` +
      (unitText ? `<span class="rep-unit">${escapeHtml(unitText)}</span>` : "") +
      "</span>" +
      (repEntityLine ? `<span class="rep-entity">${escapeHtml(repEntityLine)}</span>` : "") +
      (labelRows ? `<span class="dev-labels">${labelRows}</span>` : "") +
      `<span class="dev-foot">${footUpdated}${footAlert}${footCount}</span>` +
      "</button>"
    );
  }

  // M4 heat-tile wall (docs/02 §4): left 4px level bar + name + state dot,
  // rep value (level color) + unit, meta row (rep entity + N labels). No
  // label chips here by design — the drawer carries the full list. Offline
  // tiles get the diagonal hatch (CSS .tile-offline).
  _tileHtml(device) {
    const lang = this._lang();
    const text = UI_TEXT[lang] || UI_TEXT.zh;
    const sev = severityView(device.severity, lang);
    const rep = device.rep && typeof device.rep === "object" ? device.rep : null;
    const display = slotDisplay(rep, this._lang());
    const available = Boolean(rep && rep.available);
    const offline = sev.level === "offline";
    const labels = Array.isArray(device.labels) ? device.labels : [];
    const name = device.name || device.device_id || "Device";
    const dragAttrs = this._arrange ? ' draggable="true"' : "";
    const handle = this._arrange
      ? `<span class="drag-handle" aria-hidden="true">${text.handle}</span>`
      : "";
    // Every color below is hex-gated (safeColor inside severityView) or a
    // literal constant — the CSS injection gate applies here too.
    const barStyle = sev.color ? ` style="background:${sev.color}"` : "";
    const valueStyle = sev.color ? ` style="color:${sev.color}"` : "";
    const dotColor = sev.color || (available ? "#43a047" : "#db4437");
    const entityLabel = rep ? rep.entity_name || rep.entity_id || "—" : "—";
    return (
      `<button type="button" class="tile${offline ? " tile-offline" : ""}${available ? "" : " is-unavailable"}"` +
      dragAttrs +
      ` data-subentry-id="${escapeHtml(device.subentry_id)}"` +
      ` data-device-id="${escapeHtml(device.device_id)}"` +
      ` aria-label="${escapeHtml(name)}">` +
      `<span class="tile-bar"${barStyle} aria-hidden="true"></span>` +
      '<span class="tile-head">' +
      handle +
      `<span class="dev-icon" aria-hidden="true">${deviceIconGlyph(rep && rep.entity_id)}</span>` +
      `<span class="tile-name">${escapeHtml(name)}</span>` +
      `<span class="dot" style="background:${dotColor}" aria-hidden="true"></span>` +
      "</span>" +
      `<span class="tile-value ${display.cls}"${valueStyle}>${escapeHtml(display.text)}</span>` +
      `<span class="tile-meta">${escapeHtml(entityLabel)} · ${escapeHtml(labels.length)} ${escapeHtml(text.labels)}</span>` +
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
    const lang = this._lang();
    const text = UI_TEXT[lang] || UI_TEXT.zh;
    const display = slotDisplay(slot, lang);
    const sev = severityView(slot.severity, lang);
    const sevRow = sev.level
      ? `<div class="kv"><dt>${escapeHtml(text.drawerLevel)}</dt><dd><span class="dot" style="background:${sev.color}"></span> ${escapeHtml(sev.name)}</dd></div>`
      : "";
    return (
      this._kvRow("entity", slot.entity_name || slot.entity_id) +
      this._kvRow("entity_id", slot.entity_id) +
      this._kvRow(
        text.drawerDisplay,
        slot.mode === "attribute"
          ? `${text.drawerAttribute} ${slot.attribute || "—"}`
          : slot.mode
      ) +
      sevRow +
      this._kvRow(text.drawerValue, display.text) +
      this._kvRow(text.drawerUpdated, slot.last_changed || "—")
    );
  }

  _drawerHtml(center, devices) {
    if (!this._drawerSubentryId) return "";
    const device = devices.find(
      (item) => item && item.subentry_id === this._drawerSubentryId
    );
    if (!device) return "";
    const name = device.name || device.device_id || "Device";
    const lang = this._lang();
    const drawerSev = severityView(device.severity, lang);
    const text = UI_TEXT[lang] || UI_TEXT.zh;
    const labels = Array.isArray(device.labels) ? device.labels : [];
    // M5: alert rules bound to this device's current level (docs/02 §5.4);
    // M6 seam: recent audit rows join here (drawer is the single detail
    // surface for both). Results come from the snapshot verbatim — the card
    // never re-derives which rules match.
    const alerts = device.alerts && typeof device.alerts === "object" ? device.alerts : null;
    const alertRules = alerts && Array.isArray(alerts.rules) ? alerts.rules : [];
    const activeAlerts = alerts ? Number(alerts.active || 0) : 0;
    let alertSection;
    if (!alertRules.length) {
      alertSection =
        `<div class="drawer-section"><h4>${escapeHtml(text.alertSection)}</h4>` +
        `<p class="alert-empty">${escapeHtml(text.noAlerts)}</p></div>`;
    } else if (activeAlerts === 0) {
      alertSection =
        `<div class="drawer-section"><h4>${escapeHtml(text.alertSection)}</h4>` +
        `<p class="alert-empty">${escapeHtml(text.noActiveAlerts)}</p></div>`;
    } else {
      const severityNames = SEVERITY_NAMES[lang] || SEVERITY_NAMES.en;
      const rows = alertRules
        .map((rule) => {
          if (!rule || typeof rule !== "object") return "";
          const icon = rule.enabled ? "🔔" : "🔕";
          const level = severityNames[rule.severity] || rule.severity || "";
          const target = rule.target_summary
            ? ` → ${escapeHtml(rule.target_summary)}`
            : "";
          // Test calls go through the integration service (real
          // ServiceRegistry, cooldown bypassed) — the card never calls
          // arbitrary services itself.
          const testBtn = rule.id
            ? ` <button type="button" class="alert-test" data-rule-id="${escapeHtml(rule.id)}" aria-label="${escapeHtml(text.testAlert)}">${escapeHtml(text.testAlert)}</button>`
            : "";
          return (
            `<div class="kv"><dt>${icon} ${escapeHtml(level)}</dt>` +
            `<dd>${escapeHtml(rule.service || "")}${target}${testBtn}</dd></div>`
          );
        })
        .join("");
      alertSection =
        `<div class="drawer-section"><h4>${escapeHtml(text.alertSection)}</h4>${rows}</div>`;
    }
    // M6: recent audit rows — the same ledger as the audit tab and the CSV
    // export (docs/02 §6). The backend ships the bounded subset (newest
    // first); the card never re-derives it.
    const auditRows =
      device.audit && Array.isArray(device.audit.rows) ? device.audit.rows : [];
    const auditNames = SEVERITY_NAMES[this._lang()] || SEVERITY_NAMES.en;
    let auditSection;
    if (!auditRows.length) {
      auditSection =
        `<div class="drawer-section"><h4>${escapeHtml(text.auditSection)}</h4>` +
        `<p class="alert-empty">${escapeHtml(text.noAuditRows)}</p></div>`;
    } else {
      const auditRowHtml = auditRows
        .map((row) => {
          if (!row || typeof row !== "object") return "";
          const stamp = String(row.ts || "").slice(5, 16).replace("T", " ");
          const levelKey = typeof row.severity === "string" ? row.severity : "";
          const level = auditNames[levelKey] || levelKey;
          const levelChip = levelKey
            ? `<span class="sev-chip" style="background:${SEVERITY_DEFAULT_COLORS[levelKey] || "#78909c"}">${escapeHtml(level)}</span>`
            : "";
          const action = row.action ? `｜${escapeHtml(row.action)}` : "";
          return (
            `<div class="kv"><dt>${escapeHtml(stamp)}</dt>` +
            `<dd>${escapeHtml(row.entity_id || "")} ${escapeHtml(row.old_value || "—")}→${escapeHtml(row.new_value || "—")} ` +
            `${levelChip}${action}</dd></div>`
          );
        })
        .join("");
      auditSection =
        `<div class="drawer-section"><h4>${escapeHtml(text.auditSection)}</h4>${auditRowHtml}` +
        `<button type="button" class="audit-more" id="audit-more">${escapeHtml(text.viewAudit)}</button></div>`;
    }
    const labelBlocks = labels.length
      ? labels
          .map(
            (label, index) =>
              `<div class="drawer-section"><h4>${escapeHtml(text.subLabel)} ${index + 1}</h4>${this._slotRows(label)}</div>`
          )
          .join("")
      : `<div class="drawer-section"><h4>${escapeHtml(text.subLabel)}</h4><p class="card-device">${escapeHtml(text.noSubLabels)}</p></div>`;
    return (
      '<div class="drawer-backdrop" id="drawer-backdrop"></div>' +
      `<aside class="drawer" id="drawer" role="dialog" aria-modal="true" aria-label="${escapeHtml(name)}">` +
      "<header>" +
      `<h3>${deviceIconGlyph(device.rep && device.rep.entity_id)} ${escapeHtml(name)}</h3>` +
      (drawerSev.level
        ? `<span class="sev-chip">${escapeHtml(drawerSev.name)}</span>`
        : "") +
      `<button type="button" class="pill-btn drawer-edit" id="drawer-edit-device" data-subentry-id="${escapeHtml(this._drawerSubentryId)}">${escapeHtml(text.editDevice)}</button>` +
      `<button type="button" class="icon-btn" id="drawer-close" aria-label="${escapeHtml(text.close)}">✕</button>` +
      "</header>" +
      '<div class="drawer-body">' +
      `<div class="drawer-section"><h4>${escapeHtml(text.deviceSection)}</h4>` +
      this._kvRow(text.deviceSection, device.device_name) +
      this._kvRow(text.manufacturer, device.manufacturer) +
      this._kvRow(text.model, device.model) +
      this._kvRow("device_id", device.device_id) +
      "</div>" +
      `<div class="drawer-section"><h4>${escapeHtml(text.repEntity)}</h4>` +
      (device.rep
        ? this._slotRows(device.rep)
        : `<p class="card-device">${escapeHtml(text.unreadable)}</p>`) +
      "</div>" +
      labelBlocks +
      alertSection +
      auditSection +
      "</div></aside>"
    );
  }

  _stateHtml(kind, center) {
    const text = UI_TEXT[this._lang()] || UI_TEXT.zh;
    const buttons = {
      error: `<button type="button" id="retry-feed">${escapeHtml(text.retry)}</button>`,
      settings: `<button type="button" id="state-open-settings">${escapeHtml(text.openSettings)}</button>`,
    };
    const messages = {
      error: `${text.feedError}${this._feedError || text.unknownError}`,
      loading: text.loading,
      noCenters: text.noCenters,
      noDevices: center
        ? text.noDevicesFor.replace("{title}", center.title || text.centerFallback)
        : text.noCentersLoaded,
      noMatches: text.noMatches,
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
    const allDevices = center && Array.isArray(center.devices) ? center.devices : [];
    const devices = this._visibleDevices(center);
    const ordered = this._arrange ? this._orderedForArrange(devices) : devices;
    const text = UI_TEXT[this._lang()] || UI_TEXT.zh;

    let content;
    if (this._feedError) content = this._stateHtml("error");
    else if (!this._snapshot) content = this._stateHtml("loading");
    else if (!centers.length) content = this._stateHtml("noCenters");
    else if (center && !allDevices.length) content = this._stateHtml("noDevices", center);
    else if (!devices.length) content = this._stateHtml("noMatches");
    else {
      const containerClass =
        (mode === DISPLAY_MODE_WALL ? "wall" : "grid") +
        (this._arrange ? " arrange" : "");
      content =
        `<div class="${containerClass}" id="device-grid" role="list">` +
        ordered
          .map((device) =>
            mode === DISPLAY_MODE_WALL
              ? this._tileHtml(device)
              : this._deviceCardHtml(device)
          )
          .join("") +
        "</div>";
    }

    const title =
      (this._config && this._config.title) ||
      (center && center.title) ||
      text.cardTitle;
    const centerSelect =
      centers.length > 1
        ? `<select id="center-select" aria-label="${escapeHtml(text.centersAria)}">` +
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

    // M4 toolbar (docs/02 §1): display-mode toggle + arrange toggle beside
    // the settings button; the count line shows 目前/總數 + current mode.
    const modeLabel = mode === DISPLAY_MODE_WALL ? text.wall : text.grid;
    const toggleLabel = mode === DISPLAY_MODE_WALL ? text.toGrid : text.toWall;
    const arrangeLabel = this._arrange ? text.arrangeDone : text.arrange;
    const countText = `${devices.length}/${allDevices.length} ${text.devices} · ${modeLabel}`;
    const modeTarget = mode === DISPLAY_MODE_WALL ? text.grid : text.wall;
    const modeButton = centers.length
      ? `<button type="button" class="tgl" id="toggle-mode" aria-label="${escapeHtml(toggleLabel)}" title="${escapeHtml(toggleLabel)}">${mode === DISPLAY_MODE_WALL ? "🃏" : "🔲"} ${escapeHtml(modeTarget)}</button>`
      : "";
    const arrangeButton = centers.length
      ? `<button type="button" class="tgl${this._arrange ? " active" : ""}" id="toggle-arrange" aria-label="${escapeHtml(arrangeLabel)}" aria-pressed="${this._arrange ? "true" : "false"}" title="${escapeHtml(arrangeLabel)}">✥ ${escapeHtml(arrangeLabel)}</button>`
      : "";

    const html =
      `<div class="shell${this._arrange ? " arrange" : ""}" data-mode="${escapeHtml(mode)}">` +
      '<div class="head">' +
      `<h2 class="title">🏥 ${escapeHtml(title)}</h2>` +
      (center ? `<span class="sub">${escapeHtml(countText)}</span>` : "") +
      '<div class="head-tools">' +
      modeButton +
      arrangeButton +
      `<button type="button" class="icon-btn" id="open-settings" aria-label="${escapeHtml(text.settingsAria)}">⚙️</button>` +
      "</div></div>" +
      (center ? this._kpiHtml(center) : "") +
      (centers.length ? `<div class="filters">${this._groupChipsHtml(center)}<input id="filter-input" type="search" placeholder="${escapeHtml(text.filterPlaceholder)}" aria-label="${escapeHtml(text.filterAria)}">${centerSelect}</div>` : "") +
      content +
      this._drawerHtml(center, devices) +
      this._settingsHtml(center) +
      "</div>";

    // Focus preservation: re-rendering rebuilds the whole shadow DOM, which
    // would drop focus from a settings-overlay form control the user is using
    // (e.g. right after picking a <select> option, or when a background
    // snapshot refresh lands mid-edit). Capture a stable identity before the
    // rebuild and restore focus (and caret) to the matching element after.
    let focusSel = null;
    let caretStart = null;
    let caretEnd = null;
    const active = root.activeElement;
    if (active && typeof active.getAttribute === "function") {
      const field = active.getAttribute("data-setfield");
      const labelfield = active.getAttribute("data-setlabelfield");
      const audit = active.getAttribute("data-setaudit");
      if (field) focusSel = `[data-setfield="${field}"]`;
      else if (labelfield) {
        const row =
          typeof active.closest === "function"
            ? active.closest("[data-label-index]")
            : null;
        if (row) {
          focusSel = `[data-label-index="${row.dataset.labelIndex}"] [data-setlabelfield="${labelfield}"]`;
        }
      } else if (audit) focusSel = `[data-setaudit="${audit}"]`;
      if (focusSel && typeof active.selectionStart === "number") {
        caretStart = active.selectionStart;
        caretEnd = active.selectionEnd;
      }
    }

    // Drawer scroll preservation: the rebuild recreates .drawer-body (a fresh
    // element starts at scrollTop 0), so a background snapshot refresh landing
    // mid-read would yank the open drawer back to the top. Capture the offset
    // before the rebuild and restore it after — same capture/restore shape as
    // the focus preservation above.
    const drawerBody = root.querySelector(".drawer-body");
    const drawerScrollTop = drawerBody ? drawerBody.scrollTop : 0;

    root.innerHTML = `<style>${STYLES}</style>${html}`;
    this._wire(root);
    this._applyWidthProfile();

    if (focusSel) {
      const el = root.querySelector(focusSel);
      if (el && typeof el.focus === "function") {
        el.focus();
        if (caretStart !== null && typeof el.setSelectionRange === "function") {
          try {
            el.setSelectionRange(caretStart, caretEnd);
          } catch (e) {
            /* input type without selection support — ignore */
          }
        }
      }
    }

    // Restore the drawer's scroll offset (captured before the rebuild) so a
    // background refresh no longer snaps an open drawer back to the top.
    if (drawerScrollTop > 0) {
      const body = root.querySelector(".drawer-body");
      if (body) body.scrollTop = drawerScrollTop;
    }
  }

  _wire(root) {
    root.querySelectorAll(".device-card, .tile").forEach((button) => {
      button.addEventListener("click", () => {
        if (this._arrange) return; // 排列模式下不觸發抽屜 (docs/02 §5)
        this._drawerSubentryId = button.dataset.subentryId;
        this._render();
      });
    });
    const toggleMode = root.querySelector("#toggle-mode");
    if (toggleMode) toggleMode.addEventListener("click", () => this._toggleMode());
    const toggleArrange = root.querySelector("#toggle-arrange");
    if (toggleArrange) toggleArrange.addEventListener("click", () => this._toggleArrange());
    root.querySelectorAll(".alert-test").forEach((button) => {
      button.addEventListener("click", async () => {
        const ruleId = button.dataset.ruleId;
        const center = this._selectedCenter(this._centers());
        if (
          !ruleId ||
          !center ||
          !this._hass ||
          typeof this._hass.callService !== "function"
        ) {
          return;
        }
        try {
          await this._hass.callService(SERVICE_DOMAIN, SERVICE_TEST_ALERT_RULE, {
            entry_id: center.entry_id,
            rule_id: ruleId,
          });
        } catch (err) {
          console.error("uninus-device-monitor-center: test_alert_rule failed", err);
        }
      });
    });
    // M6: group filter chips + clear (docs/02 §1/§2).
    root.querySelectorAll(".group-chip").forEach((chipButton) => {
      chipButton.addEventListener("click", () => {
        if (chipButton.id === "clear-filters") {
          this._filter = "";
          this._groupFilter = "";
          this._sevFilter = null;
          this._alertFilter = false;
        } else {
          const value = chipButton.dataset.group || "";
          this._groupFilter = this._groupFilter === value ? "" : value;
        }
        this._drawerSubentryId = null;
        this._render();
      });
    });
    // M7: KPI level/alert chips filter the list (docs/02 §2 — toggle; the
    // KPI baseline itself is untouched by level/alert filters).
    root.querySelectorAll(".kpi-chip").forEach((chipButton) => {
      chipButton.addEventListener("click", () => {
        if (chipButton.dataset.sev) {
          this._sevFilter =
            this._sevFilter === chipButton.dataset.sev
              ? null
              : chipButton.dataset.sev;
        } else if (chipButton.dataset.alerts) {
          this._alertFilter = !this._alertFilter;
        }
        this._drawerSubentryId = null;
        this._render();
      });
    });
    // M8: the drawer's "view full audit history" opens the in-card settings
    // overlay on the audit tab (no backend navigation).
    const auditMore = root.querySelector("#audit-more");
    if (auditMore) {
      auditMore.addEventListener("click", () => {
        this._settingsTab = "audit";
        this._openSettings();
      });
    }
    const container = root.querySelector("#device-grid");
    if (container && this._arrange) this._bindArrangeDnd(container);
    const close = root.querySelector("#drawer-close");
    if (close) close.addEventListener("click", () => this._closeDrawer());
    const editDeviceBtn = root.querySelector("#drawer-edit-device");
    if (editDeviceBtn) {
      editDeviceBtn.addEventListener("click", () => this._openDeviceEditor(editDeviceBtn.dataset.subentryId));
    }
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
    this._wireSettings(root);
  }

  _closeDrawer() {
    this._drawerSubentryId = null;
    this._render();
  }

  _openSettings() {
    this._settingsOpen = true;
    this._settingsError = null;
    this._render();
  }

  // Drawer -> settings jump: open the device editor for one device (same form
  // and save path as the settings table's edit action). Unknown ids no-op.
  _openDeviceEditor(subentryId) {
    const center = this._selectedCenter(this._centers());
    const device = ((center && center.devices) || []).find(
      (item) => item.subentry_id === subentryId
    );
    if (!device) return;
    const rep = device.rep || {};
    this._settingsTab = "devices";
    this._deviceForm = {
      subentry_id: device.subentry_id,
      name: device.name || "",
      device_id: device.device_id || "",
      rep_entity: rep.entity_id || "",
      rep_mode: rep.mode || "state",
      rep_attribute: rep.attribute || "",
      labels: (device.labels || []).map((label) => ({
        entity_id: label.entity_id || "",
        mode: label.mode || "state",
        attribute: label.attribute || "",
        // The snapshot's severity is the COMPUTED object, never the configured
        // string — only carry real strings so saves can't silently reset it.
        severity: typeof label.severity === "string" ? label.severity : "",
      })),
      group_id: device.group_id || "",
    };
    this._deviceFilter = "";
    this._settingsError = null;
    this._openSettings();
  }

  _closeSettings() {
    this._settingsOpen = false;
    this._deviceForm = null;
    this._ruleForm = null;
    this._alertForm = null;
    this._groupForm = null;
    this._settingsError = null;
    this._render();
  }

  // -- M8 settings: registry helpers (defensive across hass shapes) --------

  _registryDevices() {
    const devices = this._hass && this._hass.devices;
    if (Array.isArray(devices)) return devices;
    if (devices && typeof devices === "object") return Object.values(devices);
    return [];
  }

  _registryEntities() {
    const entities = this._hass && this._hass.entities;
    if (Array.isArray(entities)) return entities;
    if (entities && typeof entities === "object") return Object.values(entities);
    return [];
  }

  _entitiesForDevice(deviceId) {
    if (!deviceId) return [];
    return this._registryEntities().filter(
      (entity) => entity && entity.device_id === deviceId && entity.entity_id
    );
  }

  // Option builders for the filterable pickers (device + alert service).
  // They return the full <option> markup plus shown/total counts so the
  // form HTML and the in-place filter rebuild share one source of truth.
  // The currently selected entry is pinned on top when the filter hides it,
  // so filtering never silently loses the user's choice.
  _deviceOptionHtml(selectedId, filter) {
    const needle = String(filter || "").trim().toLowerCase();
    const all = this._registryDevices();
    const idOf = (device) => String((device && (device.device_id || device.id)) || "");
    const matches = all.filter((device) => {
      if (!needle) return true;
      return [device.name_by_user, device.name, idOf(device)].some(
        (part) => part && String(part).toLowerCase().includes(needle)
      );
    });
    const selected = String(selectedId || "");
    const visible = !!selected && matches.some((device) => idOf(device) === selected);
    let tags = `<option value="">—</option>`;
    if (selected && !visible) {
      const pinned = all.find((device) => idOf(device) === selected);
      if (pinned) {
        tags += `<option value="${escapeHtml(idOf(pinned))}" selected>${escapeHtml(this._deviceLabel(pinned))}</option>`;
      }
    }
    tags += matches
      .map((device) => {
        const id = idOf(device);
        return `<option value="${escapeHtml(id)}"${id === selected ? " selected" : ""}>${escapeHtml(this._deviceLabel(device))}</option>`;
      })
      .join("");
    if (!matches.length) {
      tags += `<option value="" disabled>${escapeHtml(this._settingsText().noMatch)}</option>`;
    }
    return { tags, shown: matches.length, total: all.length };
  }

  _serviceOptionHtml(selectedName, filter) {
    const needle = String(filter || "").trim().toLowerCase();
    const all = this._alertServiceOptions();
    const matches = needle ? all.filter((name) => String(name).toLowerCase().includes(needle)) : all;
    const selected = String(selectedName || "");
    let tags = `<option value="">—</option>`;
    if (selected && !matches.includes(selected)) {
      tags += `<option value="${escapeHtml(selected)}" selected>${escapeHtml(selected)}</option>`;
    }
    tags += matches
      .map((name) => `<option value="${escapeHtml(name)}"${name === selected ? " selected" : ""}>${escapeHtml(name)}</option>`)
      .join("");
    if (!matches.length) {
      tags += `<option value="" disabled>${escapeHtml(this._settingsText().noMatch)}</option>`;
    }
    return { tags, shown: matches.length, total: all.length };
  }

  // Rebuild one filterable <select> in place (no re-render → focus survives)
  // and refresh the "shown/total" counter next to its filter input.
  _applyPickerFilter(which) {
    const root = this.shadowRoot;
    if (!root) return;
    const input = root.querySelector(`[data-setfilter="${which}"]`);
    const select = root.querySelector(
      which === "device" ? '[data-setfield="device_id"]' : '[data-setfield="service"]'
    );
    if (!select) return;
    const active = this._activeForm();
    const selected =
      which === "device"
        ? active && active.kind === "device"
          ? active.form.device_id
          : ""
        : active && active.kind === "alert"
          ? active.form.service
          : "";
    const value = input ? input.value : "";
    const built =
      which === "device"
        ? this._deviceOptionHtml(selected, value)
        : this._serviceOptionHtml(selected, value);
    if (which === "device") this._deviceFilter = value;
    else this._serviceFilter = value;
    select.innerHTML = built.tags;
    const row = input && input.closest ? input.closest(".set-filterrow") : null;
    const count = row && row.querySelector(".set-filtercount");
    if (count) count.textContent = built.shown + "/" + built.total;
  }

  _deviceLabel(device) {
    if (!device) return "";
    return device.name_by_user || device.name || device.device_id || "";
  }

  _entityLabel(entity) {
    if (!entity) return "";
    return entity.name || entity.original_name || entity.entity_id || "";
  }

  _settingsSeverityLabels(text) {
    return {
      normal: text.sevNormal,
      info: text.sevInfo,
      warning: text.sevWarning,
      critical: text.sevCritical,
      offline: text.sevOffline,
    };
  }

  async _settingsCall(service, data) {
    const center = this._selectedCenter(this._centers());
    if (
      !center ||
      !this._hass ||
      typeof this._hass.callService !== "function" ||
      this._settingsBusy
    ) {
      return;
    }
    this._settingsBusy = true;
    this._settingsError = null;
    this._render();
    try {
      await this._hass.callService(SERVICE_DOMAIN, service, {
        entry_id: center.entry_id,
        ...data,
      });
      await this._fetch();
    } catch (err) {
      this._settingsError = String((err && (err.message || err)) || err);
    } finally {
      this._settingsBusy = false;
      this._render();
    }
  }

  // -- M8 settings: overlay shell ------------------------------------------

  _settingsHtml(center) {
    if (!this._settingsOpen) return "";
    const text = UI_TEXT[this._lang()] || UI_TEXT.zh;
    const error = this._settingsError
      ? `<div class="set-err" role="alert">${escapeHtml(this._settingsError)}</div>`
      : "";
    const nav = SETTINGS_TABS.map((tab) => {
      const active = tab === this._settingsTab;
      const label = text[`setTab_${tab}`] || tab;
      return (
        `<button type="button" class="set-nav${active ? " active" : ""}" ` +
        `data-settab="${escapeHtml(tab)}" aria-pressed="${active ? "true" : "false"}">` +
        `${escapeHtml(label)}</button>`
      );
    }).join("");
    let body;
    if (this._settingsTab === "devices") body = this._settingsDevicesHtml(center, text);
    else if (this._settingsTab === "severity") body = this._settingsSeverityHtml(center, text);
    else if (this._settingsTab === "alerts") body = this._settingsAlertsHtml(center, text);
    else if (this._settingsTab === "groups") body = this._settingsGroupsHtml(center, text);
    else body = this._settingsAuditHtml(center, text);
    const busy = this._settingsBusy
      ? `<div class="set-busy">${escapeHtml(text.saving)}</div>`
      : "";
    return (
      `<div class="set-mask" id="set-mask"></div>` +
      `<div class="set-panel" role="dialog" aria-modal="true" aria-label="${escapeHtml(text.setAria)}">` +
      `<div class="set-head"><div class="set-title">${escapeHtml(text.setDialogTitle)}</div>` +
      `<button type="button" class="icon-btn" id="set-close" aria-label="${escapeHtml(text.close)}">✕</button>` +
      `</div>${error}` +
      `<div class="set-body">` +
      `<nav class="set-navcol" aria-label="${escapeHtml(text.setAria)}">${nav}` +
      `<div class="set-hint">${escapeHtml(text.setHint)}</div></nav>` +
      `<div class="set-content">${busy}${body}</div>` +
      `</div></div>`
    );
  }

  _settingsTable(headers, rows, text) {
    const head = headers.map((h) => `<th>${escapeHtml(h)}</th>`).join("");
    const body = rows.length
      ? rows.join("")
      : `<tr><td class="set-empty" colspan="${headers.length}">${escapeHtml(text.noRows || "")}</td></tr>`;
    return `<table class="set-table"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
  }

  // -- M8 settings: devices tab --------------------------------------------

  _settingsDevicesHtml(center, text) {
    const devices = center && Array.isArray(center.devices) ? center.devices : [];
    const sev = this._settingsSeverityLabels(text);
    const rows = devices.map((device) => {
      const level = device.severity || "normal";
      const rep = device.rep && device.rep.entity_id ? device.rep.entity_id : "—";
      const group = (device.group && device.group.name) || text.noGroup;
      const labelCount = Array.isArray(device.labels) ? device.labels.length : 0;
      return (
        `<tr data-subentry-id="${escapeHtml(device.subentry_id)}">` +
        `<td><span class="set-dot" data-sev="${escapeHtml(level)}" title="${escapeHtml(sev[level] || level)}"></span></td>` +
        `<td class="set-strong">${escapeHtml(device.name || device.subentry_id)}</td>` +
        `<td>${escapeHtml(group)}</td>` +
        `<td class="set-mono set-wrap" title="${escapeHtml(rep)}">${escapeHtml(rep)}</td>` +
        `<td>${labelCount}</td>` +
        `<td><span class="set-sevchip" data-sev="${escapeHtml(level)}">${escapeHtml(sev[level] || level)}</span></td>` +
        `<td class="set-actions">` +
        `<button type="button" class="pill-btn" data-setaction="edit-device" data-subentry-id="${escapeHtml(device.subentry_id)}">${escapeHtml(text.edit)}</button>` +
        `<button type="button" class="pill-btn danger" data-setaction="remove-device" data-subentry-id="${escapeHtml(device.subentry_id)}">${escapeHtml(text.delete)}</button>` +
        `</td></tr>`
      );
    });
    const addBtn =
      `<div class="set-toolbar"><button type="button" class="pill-btn primary" ` +
      `data-setaction="add-device">${escapeHtml(text.addDevice)}</button></div>`;
    const form = this._deviceForm
      ? this._settingsDeviceFormHtml(this._deviceForm, center, text)
      : "";
    return (
      `<h3 class="set-h3">${escapeHtml(text.setTab_devices.replace(/^\S+\s/, ""))}</h3>` +
      `<div class="set-desc">${escapeHtml(text.devicesDesc)}</div>` +
      this._settingsTable(
        ["", text.colDevice, text.colGroup, text.colRepEntity, text.colLabels, text.colStatus, text.colActions],
        rows,
        text
      ) +
      addBtn +
      form
    );
  }

  _settingsDeviceFormHtml(form, center, text) {
    const groups = (center && center.settings && center.settings.groups) || {};
    const groupOptions = Object.entries(groups)
      .map(([gid, group]) => {
        const name = (group && group.name) || gid;
        return `<option value="${escapeHtml(gid)}"${form.group_id === gid ? " selected" : ""}>${escapeHtml(name)}</option>`;
      })
      .join("");
    const devOptions = this._deviceOptionHtml(form.device_id, this._deviceFilter);
    const entities = this._entitiesForDevice(form.device_id);
    const entityOptions = entities
      .map((entity) => {
        const id = entity.entity_id;
        return `<option value="${escapeHtml(id)}"${form.rep_entity === id ? " selected" : ""}>${escapeHtml(this._entityLabel(entity))} — ${escapeHtml(id)}</option>`;
      })
      .join("");
    const labelRows = (form.labels || [])
      .map((label, index) => this._settingsLabelRowHtml(label, index, entities, text))
      .join("");
    const modeOptions = ["state", "attribute", "name_only"]
      .map((mode) => {
        const labels = { state: text.modeState, attribute: text.modeAttribute, name_only: text.modeNameOnly };
        return `<option value="${mode}"${form.rep_mode === mode ? " selected" : ""}>${escapeHtml(labels[mode])}</option>`;
      })
      .join("");
    const attrField =
      form.rep_mode === "attribute"
        ? `<div class="set-field"><label>${escapeHtml(text.fAttribute)}</label><input type="text" class="set-input" data-setfield="rep_attribute" value="${escapeHtml(form.rep_attribute || "")}"></div>`
        : "";
    return (
      `<div class="set-form">` +
      `<h4>${escapeHtml(form.subentry_id ? text.editTitle : text.addTitle)}</h4>` +
      `<div class="set-field"><label>${escapeHtml(text.fDeviceName)}</label><input type="text" class="set-input" data-setfield="name" value="${escapeHtml(form.name || "")}"></div>` +
      `<div class="set-field"><label>${escapeHtml(text.fDevice)}</label>` +
      `<div class="set-filterrow"><input type="text" class="set-input set-filter" data-setfilter="device" value="${escapeHtml(this._deviceFilter || "")}" placeholder="${escapeHtml(text.filterDevice)}" autocomplete="off"><span class="set-filtercount">${devOptions.shown}/${devOptions.total}</span></div>` +
      `<select class="set-select" data-setfield="device_id" data-setrerender="1">${devOptions.tags}</select></div>` +
      `<div class="set-field"><label>${escapeHtml(text.fRepEntity)}</label><select class="set-select" data-setfield="rep_entity"><option value="">${escapeHtml(form.device_id ? text.selectRepEntity : text.selectDeviceFirst)}</option>${entityOptions}</select></div>` +
      `<div class="set-field"><label>${escapeHtml(text.fRepMode)}</label><select class="set-select" data-setfield="rep_mode" data-setrerender="1">${modeOptions}</select></div>` +
      attrField +
      `<div class="set-field"><label>${escapeHtml(text.fLabels)}</label><span class="set-note">${escapeHtml(text.labelsNote)}</span>` +
      `<div class="set-labelrows">${labelRows}</div>` +
      `<button type="button" class="pill-btn" data-setaction="add-label">${escapeHtml(text.fAddLabel)}</button></div>` +
      `<div class="set-field"><label>${escapeHtml(text.fGroup)}</label><select class="set-select" data-setfield="group_id"><option value=""${!form.group_id ? " selected" : ""}>${escapeHtml(text.noGroup)}</option>${groupOptions}</select></div>` +
      `<div class="set-formactions">` +
      `<button type="button" class="pill-btn" data-setaction="cancel-device">${escapeHtml(text.fCancel)}</button>` +
      `<button type="button" class="pill-btn primary" data-setaction="save-device">${escapeHtml(text.fSave)}</button>` +
      `</div></div>`
    );
  }

  _settingsLabelRowHtml(label, index, entities, text) {
    const entityOptions = entities
      .map((entity) => {
        const id = entity.entity_id;
        return `<option value="${escapeHtml(id)}"${label.entity_id === id ? " selected" : ""}>${escapeHtml(this._entityLabel(entity))} — ${escapeHtml(id)}</option>`;
      })
      .join("");
    const modeOptions = ["state", "attribute", "name_only"]
      .map((mode) => {
        const labels = { state: text.modeState, attribute: text.modeAttribute, name_only: text.modeNameOnly };
        return `<option value="${mode}"${(label.mode || "state") === mode ? " selected" : ""}>${escapeHtml(labels[mode])}</option>`;
      })
      .join("");
    const sevOptions = ["", "normal", "info", "warning", "critical"]
      .map((value) => {
        const labels = { "": text.sevInherit, normal: text.sevNormal, info: text.sevInfo, warning: text.sevWarning, critical: text.sevCritical };
        return `<option value="${value}"${(label.severity || "") === value ? " selected" : ""}>${escapeHtml(labels[value])}</option>`;
      })
      .join("");
    return (
      `<div class="set-labelrow" data-label-index="${index}">` +
      `<select class="set-select" data-setlabelfield="entity_id">${entityOptions}</select>` +
      `<select class="set-select" data-setlabelfield="mode">${modeOptions}</select>` +
      `<input type="text" class="set-input" data-setlabelfield="attribute" value="${escapeHtml(label.attribute || "")}" placeholder="${escapeHtml(text.fAttribute)}">` +
      `<select class="set-select" data-setlabelfield="severity">${sevOptions}</select>` +
      `<button type="button" class="pill-btn danger" data-setaction="remove-label" data-label-index="${index}">✕</button>` +
      `</div>`
    );
  }

  // -- M8 settings: severity rules tab -------------------------------------

  _settingsSeverityHtml(center, text) {
    const settings = (center && center.settings) || {};
    const rules = Array.isArray(settings.severity_rules) ? settings.severity_rules : [];
    const sev = this._settingsSeverityLabels(text);
    const kindLabels = { domain: text.kindDomain, device_class: text.kindDeviceClass, entity_id: text.kindEntityId };
    const rows = rules.map((rule, index) => {
      const condition = (rule && rule.condition) || {};
      const kind = kindLabels[condition.type] || condition.type || "?";
      const value = condition.value || "?";
      const threshold = (rule && rule.threshold) || {};
      const gate = threshold.op ? ` ${threshold.op} ${threshold.value}` : "";
      const level = rule.severity || "?";
      return (
        `<tr>` +
        `<td>${index + 1}</td>` +
        `<td>${escapeHtml(kind)}</td>` +
        `<td class="set-mono">${escapeHtml(value + gate)}</td>` +
        `<td><span class="set-sevchip" data-sev="${escapeHtml(level)}">${escapeHtml(sev[level] || level)}</span></td>` +
        `<td><span class="set-swatch" style="background:${escapeHtml(rule.color || "#888")}"></span> <span class="set-mono">${escapeHtml(rule.color || "")}</span></td>` +
        `<td class="set-actions">` +
        `<button type="button" class="pill-btn" data-setaction="rule-up" data-rule-index="${index}"${index === 0 ? " disabled" : ""}>${escapeHtml(text.up)}</button>` +
        `<button type="button" class="pill-btn" data-setaction="rule-down" data-rule-index="${index}"${index === rules.length - 1 ? " disabled" : ""}>${escapeHtml(text.down)}</button>` +
        `<button type="button" class="pill-btn" data-setaction="edit-rule" data-rule-index="${index}">${escapeHtml(text.edit)}</button>` +
        `<button type="button" class="pill-btn danger" data-setaction="delete-rule" data-rule-index="${index}">${escapeHtml(text.delete)}</button>` +
        `</td></tr>`
      );
    });
    const toolbar =
      `<div class="set-toolbar"><button type="button" class="pill-btn primary" data-setaction="add-rule">${escapeHtml(text.addRule)}</button></div>`;
    const form = this._ruleForm
      ? this._settingsRuleFormHtml(this._ruleForm, text)
      : "";
    return (
      `<h3 class="set-h3">${escapeHtml(text.setTab_severity.replace(/^\S+\s/, ""))}</h3>` +
      `<div class="set-desc">${escapeHtml(text.severityDesc)}</div>` +
      this._settingsTable([text.colIndex, text.colKind, text.colCondition, text.colSeverity, text.colColor, text.colActions], rows, text) +
      toolbar + form
    );
  }

  // Kind-aware suggestions for the condition-value field. Built from live
  // states so the dropdown follows the selected Entity kind; free typing stays
  // allowed and the backend validator remains the authority on what is valid.
  _ruleConditionOptions(kind) {
    const hass = this._hass || {};
    const states = hass.states && typeof hass.states === "object" ? hass.states : null;
    const registry = Array.isArray(hass.entities) ? hass.entities : [];
    const ids = states
      ? Object.keys(states)
      : registry.map((item) => item && item.entity_id).filter(Boolean);
    if (kind === "domain") {
      return [...new Set(ids.map((id) => String(id).split(".")[0]))].sort();
    }
    if (kind === "device_class") {
      const out = new Set();
      if (states) {
        for (const id of ids) {
          const attrs = states[id] && states[id].attributes;
          const dc = attrs && attrs.device_class;
          if (dc) out.add(String(dc));
        }
      }
      return [...out].sort();
    }
    // entity_id: entities already wired into registered devices (rep + labels)
    // first — those are the ones a rule can hit today — then everything else.
    const monitored = new Set();
    const center = this._settingsCenter();
    for (const device of (center && center.devices) || []) {
      const rep = device.rep || {};
      if (rep.entity_id) monitored.add(rep.entity_id);
      for (const label of device.labels || []) {
        if (label && label.entity_id) monitored.add(label.entity_id);
      }
    }
    const head = [...monitored].sort();
    const rest = ids.filter((id) => !monitored.has(id)).sort();
    return head.concat(rest);
  }

  _settingsRuleFormHtml(form, text) {
    const kindOptions = ["domain", "device_class", "entity_id"]
      .map((kind) => {
        const labels = { domain: text.kindDomain, device_class: text.kindDeviceClass, entity_id: text.kindEntityId };
        return `<option value="${kind}"${form.condition_type === kind ? " selected" : ""}>${escapeHtml(labels[kind])}</option>`;
      })
      .join("");
    const sevOptions = ["normal", "info", "warning", "critical"]
      .map((level) => {
        const labels = { normal: text.sevNormal, info: text.sevInfo, warning: text.sevWarning, critical: text.sevCritical };
        return `<option value="${level}"${form.severity === level ? " selected" : ""}>${escapeHtml(labels[level])}</option>`;
      })
      .join("");
    const opOptions = ["", "<", "<=", ">", ">="]
      .map((op) => {
        const label = op === "" ? text.thresholdNone : op;
        return `<option value="${op}"${(form.threshold_op || "") === op ? " selected" : ""}>${escapeHtml(label)}</option>`;
      })
      .join("");
    const colorValue = /^#[0-9a-fA-F]{6}$/.test(form.color || "") ? form.color : "#c62828";
    const condListId = "udmc-rule-cond-values";
    const condOptionTags = this._ruleConditionOptions(form.condition_type || "domain")
      .map((value) => `<option value="${escapeHtml(value)}"></option>`)
      .join("");
    return (
      `<div class="set-form">` +
      `<h4>${escapeHtml(form.index == null ? text.addRule : text.editRule)}</h4>` +
      `<div class="set-field"><label>${escapeHtml(text.fRuleKind)}</label><select class="set-select" data-setfield="condition_type">${kindOptions}</select></div>` +
      `<div class="set-field"><label>${escapeHtml(text.fRuleCondition)}</label><input type="text" class="set-input" data-setfield="condition_value" list="${condListId}" value="${escapeHtml(form.condition_value || "")}" placeholder="sensor / battery / sensor.p130"><datalist id="${condListId}">${condOptionTags}</datalist></div>` +
      `<div class="set-field"><label>${escapeHtml(text.fRuleThresholdOp)}</label><select class="set-select" data-setfield="threshold_op">${opOptions}</select></div>` +
      `<div class="set-field"><label>${escapeHtml(text.fRuleThresholdValue)}</label><input type="text" class="set-input" data-setfield="threshold_value" value="${escapeHtml(form.threshold_value == null ? "" : String(form.threshold_value))}" placeholder="-80"></div>` +
      `<div class="set-field"><label>${escapeHtml(text.fRuleSeverity)}</label><select class="set-select" data-setfield="severity">${sevOptions}</select></div>` +
      `<div class="set-field"><label>${escapeHtml(text.fRuleColor)}</label><div class="set-colorrow"><input type="color" class="set-colorpick" data-colorpick="color" value="${colorValue}" aria-label="${escapeHtml(text.fRuleColor)}"><input type="text" class="set-input" data-setfield="color" value="${escapeHtml(form.color || "#c62828")}" placeholder="#c62828"></div></div>` +
      `<div class="set-formactions">` +
      `<button type="button" class="pill-btn" data-setaction="cancel-rule">${escapeHtml(text.fCancel)}</button>` +
      `<button type="button" class="pill-btn primary" data-setaction="save-rule">${escapeHtml(text.fSave)}</button>` +
      `</div></div>`
    );
  }

  // -- M8 settings: alert rules tab ----------------------------------------

  _alertServiceOptions() {
    const services = this._hass && this._hass.services;
    if (!services || typeof services !== "object") return [];
    const out = [];
    for (const domain of Object.keys(services)) {
      // Real frontend shape (verified on HA 2026.12): services[domain] is a
      // flat map of service name -> call schema. The old nested `.services`
      // read always returned undefined and left the dropdown empty.
      const bucket = services[domain];
      if (!bucket || typeof bucket !== "object") continue;
      for (const name of Object.keys(bucket)) out.push(`${domain}.${name}`);
    }
    return out.sort();
  }

  _settingsAlertsHtml(center, text) {
    const settings = (center && center.settings) || {};
    const rules = Array.isArray(settings.alert_rules) ? settings.alert_rules : [];
    const sev = this._settingsSeverityLabels(text);
    const rows = rules.map((rule, index) => {
      const target = (rule && rule.target) || {};
      const entities = Array.isArray(target.entity_id) ? target.entity_id.join(", ") : "—";
      const level = rule.severity || "?";
      return (
        `<tr>` +
        `<td><span class="set-sevchip" data-sev="${escapeHtml(level)}">${escapeHtml(sev[level] || level)}</span></td>` +
        `<td class="set-mono">${escapeHtml(rule.service || "?")}</td>` +
        `<td class="set-mono set-trunc" title="${escapeHtml(entities)}">${escapeHtml(entities)}</td>` +
        `<td><span class="set-on${rule.enabled ? "" : " off"}">${rule.enabled ? text.on : text.off}</span></td>` +
        `<td class="set-actions">` +
        `<button type="button" class="pill-btn" data-setaction="test-alert" data-rule-index="${index}">${escapeHtml(text.testAlert)}</button>` +
        `<button type="button" class="pill-btn" data-setaction="toggle-alert" data-rule-index="${index}">${rule.enabled ? text.disable : text.enable}</button>` +
        `<button type="button" class="pill-btn" data-setaction="edit-alert" data-rule-index="${index}">${escapeHtml(text.edit)}</button>` +
        `<button type="button" class="pill-btn danger" data-setaction="delete-alert" data-rule-index="${index}">${escapeHtml(text.delete)}</button>` +
        `</td></tr>`
      );
    });
    const toolbar =
      `<div class="set-toolbar"><button type="button" class="pill-btn primary" data-setaction="add-alert">${escapeHtml(text.addAlert)}</button></div>`;
    const form = this._alertForm
      ? this._settingsAlertFormHtml(this._alertForm, text)
      : "";
    return (
      `<h3 class="set-h3">${escapeHtml(text.setTab_alerts.replace(/^\S+\s/, ""))}</h3>` +
      `<div class="set-desc">${escapeHtml(text.alertsDesc)}</div>` +
      this._settingsTable([text.colSeverity, text.colService, text.colTarget, text.colEnabled, text.colActions], rows, text) +
      toolbar + form
    );
  }

  _settingsAlertFormHtml(form, text) {
    const sevOptions = SEVERITY_ORDER.map((level) => {
      const labels = { normal: text.sevNormal, info: text.sevInfo, warning: text.sevWarning, critical: text.sevCritical, offline: text.sevOffline };
      return `<option value="${level}"${form.severity === level ? " selected" : ""}>${escapeHtml(labels[level])}</option>`;
    }).join("");
    const svcOptions = this._serviceOptionHtml(form.service, this._serviceFilter);
    return (
      `<div class="set-form">` +
      `<h4>${escapeHtml(form.index == null ? text.addAlert : text.editAlert)}</h4>` +
      `<div class="set-field"><label>${escapeHtml(text.fAlertSeverity)}</label><select class="set-select" data-setfield="severity">${sevOptions}</select></div>` +
      `<div class="set-field"><label>${escapeHtml(text.fAlertService)}</label>` +
      `<div class="set-filterrow"><input type="text" class="set-input set-filter" data-setfilter="service" value="${escapeHtml(this._serviceFilter || "")}" placeholder="${escapeHtml(text.filterService)}" autocomplete="off"><span class="set-filtercount">${svcOptions.shown}/${svcOptions.total}</span></div>` +
      `<select class="set-select" data-setfield="service">${svcOptions.tags}</select></div>` +
      `<div class="set-field"><label>${escapeHtml(text.fAlertTarget)}</label><input type="text" class="set-input" data-setfield="entity_ids" value="${escapeHtml(form.entity_ids || "")}" placeholder="notify.mobile_app, script.x"></div>` +
      `<div class="set-field"><label>${escapeHtml(text.fAlertData)}</label><textarea class="set-input" rows="3" data-setfield="data">${escapeHtml(form.data || "")}</textarea></div>` +
      `<div class="set-field"><label>${escapeHtml(text.fAlertCooldown)}</label><input type="number" class="set-input" min="0" data-setfield="cooldown_seconds" value="${escapeHtml(String(form.cooldown_seconds != null ? form.cooldown_seconds : 1800))}"></div>` +
      `<div class="set-field set-check"><label><input type="checkbox" data-setfield="enabled"${form.enabled ? " checked" : ""}> ${escapeHtml(text.fAlertEnabled)}</label></div>` +
      `<div class="set-formactions">` +
      `<button type="button" class="pill-btn" data-setaction="cancel-alert">${escapeHtml(text.fCancel)}</button>` +
      `<button type="button" class="pill-btn primary" data-setaction="save-alert">${escapeHtml(text.fSave)}</button>` +
      `</div></div>`
    );
  }

  // -- M8 settings: groups tab ---------------------------------------------

  _settingsGroupsHtml(center, text) {
    const settings = (center && center.settings) || {};
    const groups = (settings && settings.groups) || {};
    const devices = center && Array.isArray(center.devices) ? center.devices : [];
    const counts = {};
    for (const device of devices) {
      const gid = device.group_id;
      if (gid) counts[gid] = (counts[gid] || 0) + 1;
    }
    const rows = Object.entries(groups).map(([gid, group]) => {
      const name = (group && group.name) || gid;
      return (
        `<tr>` +
        `<td class="set-strong">${escapeHtml(name)}</td>` +
        `<td class="set-mono">${escapeHtml(gid)}</td>` +
        `<td>${counts[gid] || 0}</td>` +
        `<td class="set-actions">` +
        `<button type="button" class="pill-btn" data-setaction="rename-group" data-group-id="${escapeHtml(gid)}">${escapeHtml(text.rename)}</button>` +
        `<button type="button" class="pill-btn danger" data-setaction="delete-group" data-group-id="${escapeHtml(gid)}">${escapeHtml(text.deleteGroup)}</button>` +
        `</td></tr>`
      );
    });
    const toolbar =
      `<div class="set-toolbar"><button type="button" class="pill-btn primary" data-setaction="add-group">${escapeHtml(text.addGroup)}</button></div>`;
    const form = this._groupForm
      ? this._settingsGroupFormHtml(this._groupForm, text)
      : "";
    return (
      `<h3 class="set-h3">${escapeHtml(text.setTab_groups.replace(/^\S+\s/, ""))}</h3>` +
      `<div class="set-desc">${escapeHtml(text.groupsDesc)}</div>` +
      this._settingsTable([text.colGroupName, text.colGroupId, text.colMembers, text.colActions], rows, text) +
      toolbar + form
    );
  }

  _settingsGroupFormHtml(form, text) {
    return (
      `<div class="set-form">` +
      `<h4>${escapeHtml(form.group_id ? text.renameGroup : text.addGroupTitle)}</h4>` +
      `<div class="set-field"><label>${escapeHtml(text.fGroupName)}</label><input type="text" class="set-input" data-setfield="name" value="${escapeHtml(form.name || "")}"></div>` +
      `<div class="set-formactions">` +
      `<button type="button" class="pill-btn" data-setaction="cancel-group">${escapeHtml(text.fCancel)}</button>` +
      `<button type="button" class="pill-btn primary" data-setaction="save-group">${escapeHtml(text.fSave)}</button>` +
      `</div></div>`
    );
  }

  // -- M8 settings: audit tab ----------------------------------------------

  _settingsAuditHtml(center, text) {
    const devices = center && Array.isArray(center.devices) ? center.devices : [];
    const sev = this._settingsSeverityLabels(text);
    const nameById = {};
    for (const device of devices) nameById[device.subentry_id] = device.name || device.subentry_id;
    const filter = this._auditFilter || { device: "", severity: "" };
    let rows = [];
    for (const device of devices) {
      const audit = device.audit || {};
      for (const row of audit.rows || []) {
        if (filter.device && row.device_id !== filter.device) continue;
        if (filter.severity && row.severity !== filter.severity) continue;
        rows.push({ row, deviceName: nameById[row.device_id] || row.device_id || "?" });
      }
    }
    rows.sort((a, b) => String(b.row.ts || "").localeCompare(String(a.row.ts || "")));
    const tableRows = rows.slice(0, 100).map(({ row, deviceName }) => {
      const level = row.severity || "?";
      const change = `${row.old_value == null || row.old_value === "" ? "—" : row.old_value} → ${row.new_value == null || row.new_value === "" ? "—" : row.new_value}`;
      return (
        `<tr>` +
        `<td class="set-mono">${escapeHtml(String(row.ts || "").slice(5, 16))}</td>` +
        `<td>${escapeHtml(deviceName)}</td>` +
        `<td class="set-mono set-wrap">${escapeHtml(row.entity_id || "?")}</td>` +
        `<td class="set-mono set-wrap">${escapeHtml(change)}</td>` +
        `<td><span class="set-sevchip" data-sev="${escapeHtml(level)}">${escapeHtml(sev[level] || level)}</span></td>` +
        `<td class="set-mono">${escapeHtml(row.action || row.source || "—")}</td>` +
        `</tr>`
      );
    });
    const deviceOptions = devices
      .map((device) => `<option value="${escapeHtml(device.subentry_id)}"${filter.device === device.subentry_id ? " selected" : ""}>${escapeHtml(device.name || device.subentry_id)}</option>`)
      .join("");
    const sevOptions = SEVERITY_ORDER
      .map((level) => `<option value="${level}"${filter.severity === level ? " selected" : ""}>${escapeHtml(sev[level] || level)}</option>`)
      .join("");
    const filters =
      `<div class="set-toolbar">` +
      `<select class="set-select" data-setaudit="device"><option value="">${escapeHtml(text.allDevices)}</option>${deviceOptions}</select>` +
      `<select class="set-select" data-setaudit="severity"><option value="">${escapeHtml(text.allSeverities)}</option>${sevOptions}</select>` +
      `<button type="button" class="pill-btn" data-setaction="export-audit">${escapeHtml(text.exportCsv)}</button>` +
      `</div>`;
    return (
      `<h3 class="set-h3">${escapeHtml(text.setTab_audit.replace(/^\S+\s/, ""))}</h3>` +
      `<div class="set-desc">${escapeHtml(text.auditDesc)}</div>` +
      filters +
      this._settingsTable([text.colTime, text.colDevice, text.colEntity, text.colChange, text.colLevel, text.colAction], tableRows, { noRows: text.noAuditRowsSet })
    );
  }

  // -- M8 settings: wiring + actions ---------------------------------------

  _activeForm() {
    if (this._settingsTab === "devices" && this._deviceForm) {
      return { kind: "device", form: this._deviceForm };
    }
    if (this._settingsTab === "severity" && this._ruleForm) {
      return { kind: "rule", form: this._ruleForm };
    }
    if (this._settingsTab === "alerts" && this._alertForm) {
      return { kind: "alert", form: this._alertForm };
    }
    if (this._settingsTab === "groups" && this._groupForm) {
      return { kind: "group", form: this._groupForm };
    }
    return null;
  }

  _settingsCenter() {
    return this._selectedCenter(this._centers());
  }

  _settingsText() {
    return UI_TEXT[this._lang()] || UI_TEXT.zh;
  }

  _settingsFail(message) {
    this._settingsError = message;
    this._render();
  }

  // Clear a shown validation error as soon as the user edits a form field, so a
  // stale "必填…" message doesn't linger while they fill the form back in (e.g.
  // they hit 儲存 while 代表 Entity was still empty, then picked one). Lightweight:
  // drops the error node directly instead of a full re-render, so focus and
  // in-progress typing are untouched.
  _clearSettingsError() {
    if (this._settingsError === null || this._settingsError === undefined) return;
    this._settingsError = null;
    const root = this.shadowRoot;
    if (root) {
      const errEl = root.querySelector(".set-err");
      if (errEl) errEl.remove();
    }
  }

  _newId(prefix) {
    const c = typeof globalThis !== "undefined" && globalThis.crypto;
    let rand;
    if (c && typeof c.randomUUID === "function") {
      rand = c.randomUUID().replace(/-/g, "");
    } else {
      rand = Math.random().toString(36).slice(2) + Date.now().toString(36);
    }
    rand = String(rand).replace(/[^a-z0-9]/g, "").slice(0, 12);
    return `${prefix}${rand}`;
  }

  _wireSettings(root) {
    const close = root.querySelector("#set-close");
    if (close) close.addEventListener("click", () => this._closeSettings());
    const mask = root.querySelector("#set-mask");
    if (mask) mask.addEventListener("click", () => this._closeSettings());
    root.querySelectorAll("[data-settab]").forEach((button) => {
      button.addEventListener("click", () => {
        this._settingsTab = button.dataset.settab;
        this._settingsError = null;
        this._render();
      });
    });
    // Form-field sync targets the CURRENT tab's form only; plain typing never
    // re-renders (focus survival), structural changes do.
    root.querySelectorAll("[data-setfield]").forEach((el) => {
      const isCheck = el.type === "checkbox";
      const isSelect = el.tagName === "SELECT";
      el.addEventListener(isCheck || isSelect ? "change" : "input", () => {
        this._clearSettingsError();
        const active = this._activeForm();
        if (!active) return;
        const field = el.dataset.setfield;
        active.form[field] = isCheck ? el.checked : el.value;
        if (field === "color") {
          const pick = root.querySelector('[data-colorpick="color"]');
          if (pick && /^#[0-9a-fA-F]{6}$/.test(el.value)) pick.value = el.value;
        }
        if (active.kind === "device" && (field === "device_id" || field === "rep_mode")) {
          if (field === "device_id") {
            active.form.rep_entity = "";
            active.form.labels = [];
          }
          this._render();
        }
        if (active.kind === "rule" && field === "condition_type") {
          // The value's meaning is kind-specific: drop the stale one and let the
          // re-render rebuild the suggestion list for the new kind.
          active.form.condition_value = "";
          this._render();
        }
      });
    });
    root.querySelectorAll("[data-setfilter]").forEach((el) => {
      el.addEventListener("input", () => this._applyPickerFilter(el.dataset.setfilter));
    });
    root.querySelectorAll("[data-colorpick]").forEach((el) => {
      el.addEventListener("input", () => {
        this._clearSettingsError();
        const active = this._activeForm();
        if (!active) return;
        active.form[el.dataset.colorpick] = el.value;
        const row = el.closest(".set-field");
        const hex = row && row.querySelector('[data-setfield="color"]');
        if (hex) hex.value = el.value;
      });
    });
    root.querySelectorAll("[data-setlabelfield]").forEach((el) => {
      const row = el.closest("[data-label-index]");
      const index = row ? Number(row.dataset.labelIndex) : -1;
      el.addEventListener(el.tagName === "SELECT" ? "change" : "input", () => {
        this._clearSettingsError();
        if (!this._deviceForm || index < 0) return;
        const label = this._deviceForm.labels[index];
        if (label) label[el.dataset.setlabelfield] = el.value;
      });
    });
    root.querySelectorAll("[data-setaudit]").forEach((el) => {
      el.addEventListener("change", () => {
        this._auditFilter[el.dataset.setaudit] = el.value;
        this._render();
      });
    });
    root.querySelectorAll("[data-setaction]").forEach((el) => {
      el.addEventListener("click", () => this._settingsAction(el.dataset.setaction, el));
    });
  }

  _settingsAction(action, el) {
    const text = this._settingsText();
    const center = this._settingsCenter();
    const settings = (center && center.settings) || {};
    if (action === "add-device") {
      this._deviceForm = {
        subentry_id: null, name: "", device_id: "", rep_entity: "",
        rep_mode: "state", rep_attribute: "", labels: [], group_id: "",
      };
      this._deviceFilter = "";
      this._settingsError = null;
      this._render();
      return;
    }
    if (action === "edit-device") {
      const devices = (center && center.devices) || [];
      const device = devices.find((item) => item.subentry_id === el.dataset.subentryId);
      if (!device) return;
      const rep = device.rep || {};
      this._deviceForm = {
        subentry_id: device.subentry_id,
        name: device.name || "",
        device_id: device.device_id || "",
        rep_entity: rep.entity_id || "",
        rep_mode: rep.mode || "state",
        rep_attribute: rep.attribute || "",
        labels: (device.labels || []).map((label) => ({
          entity_id: label.entity_id || "",
          mode: label.mode || "state",
          attribute: label.attribute || "",
          // Computed severity objects must never reach the form (see
          // _openDeviceEditor); only configured strings survive.
          severity: typeof label.severity === "string" ? label.severity : "",
        })),
        group_id: device.group_id || "",
      };
      this._deviceFilter = "";
      this._settingsError = null;
      this._render();
      return;
    }
    if (action === "cancel-device") {
      this._deviceForm = null;
      this._render();
      return;
    }
    if (action === "add-label") {
      if (this._deviceForm) {
        this._deviceForm.labels.push({ entity_id: "", mode: "state", attribute: "", severity: "" });
        this._render();
      }
      return;
    }
    if (action === "remove-label") {
      const index = Number(el.dataset.labelIndex);
      if (this._deviceForm && index >= 0) {
        this._deviceForm.labels.splice(index, 1);
        this._render();
      }
      return;
    }
    if (action === "save-device") {
      void this._saveDevice(text);
      return;
    }
    if (action === "remove-device") {
      const subentryId = el.dataset.subentryId;
      if (subentryId && typeof window !== "undefined" && window.confirm(text.confirmRemoveDevice)) {
        void this._settingsCall(SERVICE_REMOVE_DEVICE, { subentry_id: subentryId });
      }
      return;
    }
    if (action === "add-rule") {
      this._ruleForm = { index: null, condition_type: "domain", condition_value: "", threshold_op: "", threshold_value: "", severity: "warning", color: "#ff9800" };
      this._settingsError = null;
      this._render();
      return;
    }
    if (action === "edit-rule") {
      const rule = (settings.severity_rules || [])[Number(el.dataset.ruleIndex)];
      if (!rule) return;
      const condition = rule.condition || {};
      const threshold = rule.threshold || {};
      this._ruleForm = {
        index: Number(el.dataset.ruleIndex),
        condition_type: condition.type || "domain",
        condition_value: condition.value || "",
        threshold_op: threshold.op || "",
        threshold_value: threshold.value == null ? "" : threshold.value,
        severity: rule.severity || "warning",
        color: rule.color || "#ff9800",
      };
      this._render();
      return;
    }
    if (action === "cancel-rule") {
      this._ruleForm = null;
      this._render();
      return;
    }
    if (action === "save-rule") {
      void this._saveRule(text, settings);
      return;
    }
    if (action === "delete-rule") {
      const index = Number(el.dataset.ruleIndex);
      void this._mutateRules(settings, "severity_rules", (rules) => rules.splice(index, 1), SERVICE_SAVE_SEVERITY_RULES);
      return;
    }
    if (action === "rule-up" || action === "rule-down") {
      const delta = action === "rule-up" ? -1 : 1;
      const index = Number(el.dataset.ruleIndex);
      void this._mutateRules(settings, "severity_rules", (rules) => {
        const target = index + delta;
        if (target < 0 || target >= rules.length) return;
        const [rule] = rules.splice(index, 1);
        rules.splice(target, 0, rule);
      }, SERVICE_SAVE_SEVERITY_RULES);
      return;
    }
    if (action === "add-alert") {
      this._alertForm = { index: null, severity: "warning", service: "", entity_ids: "", data: "", cooldown_seconds: 1800, enabled: true };
      this._serviceFilter = "";
      this._settingsError = null;
      this._render();
      return;
    }
    if (action === "edit-alert") {
      const rule = (settings.alert_rules || [])[Number(el.dataset.ruleIndex)];
      if (!rule) return;
      const target = rule.target || {};
      this._alertForm = {
        index: Number(el.dataset.ruleIndex),
        severity: rule.severity || "warning",
        service: rule.service || "",
        entity_ids: Array.isArray(target.entity_id) ? target.entity_id.join(", ") : "",
        data: rule.data && Object.keys(rule.data).length ? JSON.stringify(rule.data, null, 2) : "",
        cooldown_seconds: rule.cooldown_seconds != null ? rule.cooldown_seconds : 1800,
        enabled: rule.enabled !== false,
      };
      this._serviceFilter = "";
      this._render();
      return;
    }
    if (action === "cancel-alert") {
      this._alertForm = null;
      this._render();
      return;
    }
    if (action === "save-alert") {
      void this._saveAlert(text, settings);
      return;
    }
    if (action === "delete-alert") {
      const index = Number(el.dataset.ruleIndex);
      void this._mutateRules(settings, "alert_rules", (rules) => rules.splice(index, 1), SERVICE_SAVE_ALERT_RULES);
      return;
    }
    if (action === "toggle-alert") {
      const index = Number(el.dataset.ruleIndex);
      void this._mutateRules(settings, "alert_rules", (rules) => {
        const rule = rules[index];
        if (rule) rule.enabled = !(rule.enabled !== false);
      }, SERVICE_SAVE_ALERT_RULES);
      return;
    }
    if (action === "test-alert") {
      const rule = (settings.alert_rules || [])[Number(el.dataset.ruleIndex)];
      if (rule && rule.id) void this._settingsCall(SERVICE_TEST_ALERT_RULE, { rule_id: rule.id });
      return;
    }
    if (action === "add-group") {
      this._groupForm = { group_id: null, name: "" };
      this._settingsError = null;
      this._render();
      return;
    }
    if (action === "rename-group") {
      const gid = el.dataset.groupId;
      const group = (settings.groups || {})[gid] || {};
      this._groupForm = { group_id: gid, name: group.name || "" };
      this._render();
      return;
    }
    if (action === "cancel-group") {
      this._groupForm = null;
      this._render();
      return;
    }
    if (action === "save-group") {
      void this._saveGroup(text, settings);
      return;
    }
    if (action === "delete-group") {
      const gid = el.dataset.groupId;
      void this._mutateGroups(settings, (groups) => delete groups[gid]);
      return;
    }
    if (action === "export-audit") {
      const data = {};
      if (this._auditFilter.device) data.device_id = this._auditFilter.device;
      if (this._auditFilter.severity) data.severity = this._auditFilter.severity;
      void this._settingsCall(SERVICE_EXPORT_AUDIT, data);
      return;
    }
  }

  async _saveDevice(text) {
    const form = this._deviceForm;
    if (!form) return;
    if (!form.name || !form.device_id || !form.rep_entity) {
      this._settingsFail(text.requireFields);
      return;
    }
    const labels = (form.labels || [])
      .filter((label) => label.entity_id)
      .map((label) => {
        const out = { entity_id: label.entity_id, mode: label.mode || "state" };
        if (label.attribute) out.attribute = label.attribute;
        if (label.severity) out.severity = label.severity;
        return out;
      });
    const payload = {
      name: form.name,
      rep_entity: form.rep_entity,
      rep_mode: form.rep_mode,
      rep_attribute: form.rep_attribute || "",
      labels,
      group_id: form.group_id || "",
    };
    const subentryId = form.subentry_id;
    this._deviceForm = null;
    if (subentryId) {
      // update_device: device_id is immutable and is deliberately NOT part of
      // the service schema; HA rejects unknown keys ("not a valid option at
      // 'device_id'"), so only the add path may carry a device_id.
      payload.subentry_id = subentryId;
      await this._settingsCall(SERVICE_UPDATE_DEVICE, payload);
    } else {
      payload.device_id = form.device_id;
      await this._settingsCall(SERVICE_ADD_DEVICE, payload);
    }
  }

  async _saveRule(text, settings) {
    const form = this._ruleForm;
    if (!form) return;
    if (!form.condition_value) {
      this._settingsFail(text.requireCondition);
      return;
    }
    const rule = {
      condition: { type: form.condition_type, value: form.condition_value },
      severity: form.severity,
      color: form.color,
    };
    if (form.threshold_op) {
      const raw = String(form.threshold_value == null ? "" : form.threshold_value).trim();
      const num = Number(raw);
      if (raw === "" || !Number.isFinite(num)) {
        this._settingsFail(text.requireThresholdValue);
        return;
      }
      rule.threshold = { op: form.threshold_op, value: num };
    }
    const rules = (settings.severity_rules || []).map((item) => ({ ...item }));
    if (form.index == null) rules.push(rule);
    else rules[form.index] = rule;
    this._ruleForm = null;
    await this._settingsCall(SERVICE_SAVE_SEVERITY_RULES, { rules });
  }

  _mutateRules(settings, key, mutate, service) {
    const rules = (settings[key] || []).map((item) => ({ ...item }));
    mutate(rules);
    return this._settingsCall(service, { rules });
  }

  async _saveAlert(text, settings) {
    const form = this._alertForm;
    if (!form) return;
    if (!form.service) {
      this._settingsFail(text.requireService);
      return;
    }
    let data = {};
    if (form.data && form.data.trim()) {
      try {
        data = JSON.parse(form.data);
      } catch (err) {
        this._settingsFail(text.invalidDataJson);
        return;
      }
      if (!data || typeof data !== "object" || Array.isArray(data)) {
        this._settingsFail(text.invalidDataJson);
        return;
      }
    }
    const entityIds = String(form.entity_ids || "")
      .split(",")
      .map((part) => part.trim())
      .filter(Boolean);
    const rules = (settings.alert_rules || []).map((item) => ({ ...item }));
    const index = form.index;
    const existing = index != null ? rules[index] : null;
    const id = (existing && existing.id) || this._newId("r");
    const rule = {
      id,
      severity: form.severity,
      service: form.service,
      target: entityIds.length ? { entity_id: entityIds } : {},
      data,
      cooldown_seconds: Number(form.cooldown_seconds) || 0,
      enabled: form.enabled !== false,
    };
    if (index == null) rules.push(rule);
    else rules[index] = rule;
    this._alertForm = null;
    await this._settingsCall(SERVICE_SAVE_ALERT_RULES, { rules });
  }

  async _saveGroup(text, settings) {
    const form = this._groupForm;
    if (!form) return;
    const name = String(form.name || "").trim();
    if (!name) {
      this._settingsFail(text.requireGroupName);
      return;
    }
    const groups = {};
    for (const [gid, group] of Object.entries(settings.groups || {})) {
      groups[gid] = { ...(group || {}) };
    }
    const gid = form.group_id || this._newId("g");
    groups[gid] = { name };
    this._groupForm = null;
    await this._settingsCall(SERVICE_SAVE_GROUPS, { groups });
  }

  _mutateGroups(settings, mutate) {
    const groups = {};
    for (const [gid, group] of Object.entries(settings.groups || {})) {
      groups[gid] = { ...(group || {}) };
    }
    mutate(groups);
    return this._settingsCall(SERVICE_SAVE_GROUPS, { groups });
  }

  // -- M4: display mode + arrange mode (docs/02 §1/§8) ----------------------

  _toggleMode() {
    const current = (this._config && this._config.display_mode) || DEFAULT_DISPLAY_MODE;
    const next = current === DISPLAY_MODE_WALL ? DISPLAY_MODE_GRID : DISPLAY_MODE_WALL;
    this._config = { ...(this._config || {}), display_mode: next };
    // Display mode lives in card config; the Lovelace-native Save persists
    // it. The toggle is the fast session switch and also emits
    // config-changed so any listening surface can pick the value up.
    this.dispatchEvent(
      new CustomEvent("config-changed", {
        bubbles: true,
        composed: true,
        detail: { config: { ...this._config } },
      })
    );
    this._render();
  }

  _toggleArrange() {
    if (this._arrange) {
      const order = Array.isArray(this._order) ? this._order.slice() : null;
      this._arrange = false;
      this._dragId = null;
      this._drawerSubentryId = null;
      this._order = null;
      this._render();
      if (order) void this._persistOrder(order);
      return;
    }
    const center = this._selectedCenter(this._centers());
    this._order = this._globalOrder(center);
    this._drawerSubentryId = null;
    this._arrange = true;
    this._render();
  }

  _globalOrder(center) {
    const devices = center && Array.isArray(center.devices) ? center.devices : [];
    return devices
      .map((device) => device && device.subentry_id)
      .filter((id) => typeof id === "string" && id);
  }

  // Keep the local (global) order in sync with fresh snapshot data while
  // arranging: known ids keep their relative position, new devices append,
  // removed devices drop out. Outside arrange mode the backend order (the
  // snapshot's own device order) rules and no local order is kept.
  _syncOrderWithSnapshot(center) {
    const ids = this._globalOrder(center);
    if (!this._arrange) {
      this._order = null;
      return;
    }
    if (!Array.isArray(this._order)) {
      this._order = ids;
      return;
    }
    const kept = this._order.filter((id) => ids.includes(id));
    const added = ids.filter((id) => !kept.includes(id));
    this._order = kept.concat(added);
  }

  _orderedForArrange(devices) {
    if (!Array.isArray(this._order)) return devices;
    const rank = new Map(this._order.map((id, index) => [id, index]));
    return devices.slice().sort((a, b) => {
      const ra = rank.has(a.subentry_id) ? rank.get(a.subentry_id) : Number.MAX_SAFE_INTEGER;
      const rb = rank.has(b.subentry_id) ? rank.get(b.subentry_id) : Number.MAX_SAFE_INTEGER;
      return ra - rb;
    });
  }

  async _persistOrder(order) {
    const center = this._selectedCenter(this._centers());
    if (
      !center ||
      !Array.isArray(order) ||
      !this._hass ||
      typeof this._hass.callService !== "function"
    ) {
      return;
    }
    try {
      await this._hass.callService(SERVICE_DOMAIN, SERVICE_SET_DISPLAY_ORDER, {
        entry_id: center.entry_id,
        subentry_ids: order.slice(),
      });
    } catch (err) {
      console.error(
        "uninus-device-monitor-center: set_display_order failed",
        err
      );
    }
  }

  // Native HTML5 drag & drop. The dragged node moves in the DOM directly
  // (a full re-render mid-drag would destroy the drag image and cancel the
  // gesture); _order mirrors every move so dragend can re-render canonically.
  // Under a filter the visible subset drags, but _order stays the GLOBAL
  // order (docs/02 §8: 群組篩選下拖曳 = 全域順序調整).
  _bindArrangeDnd(container) {
    container.addEventListener("dragstart", (event) => {
      const item = event.target.closest("[data-subentry-id]");
      if (!item || !this._arrange) return;
      this._dragId = item.dataset.subentryId;
      item.classList.add("dragging");
      if (event.dataTransfer) {
        event.dataTransfer.effectAllowed = "move";
        try {
          event.dataTransfer.setData("text/plain", this._dragId);
        } catch (err) {
          /* restricted dataTransfer in some harnesses: harmless */
        }
      }
    });
    container.addEventListener("dragover", (event) => {
      if (!this._arrange || !this._dragId) return;
      const target = event.target.closest("[data-subentry-id]");
      if (!target || target.dataset.subentryId === this._dragId) return;
      event.preventDefault();
      const rect = target.getBoundingClientRect();
      // Diagonal-midpoint heuristic: pointer past the target's centre drops
      // after it, otherwise before (grid rows are horizontal-first).
      const after =
        (event.clientX - rect.left) / Math.max(rect.width, 1) +
          (event.clientY - rect.top) / Math.max(rect.height, 1) >
        1;
      const dragged = container.querySelector(
        `[data-subentry-id="${this._dragId}"]`
      );
      if (dragged) {
        container.insertBefore(dragged, after ? target.nextSibling : target);
      }
      this._moveInOrder(this._dragId, target.dataset.subentryId, after);
    });
    container.addEventListener("drop", (event) => event.preventDefault());
    container.addEventListener("dragend", () => {
      if (!this._arrange) return;
      this._dragId = null;
      this._render();
    });
  }

  _moveInOrder(dragId, targetId, after) {
    if (!Array.isArray(this._order)) return;
    if (!this._order.includes(dragId)) return; // defensive: dragged id must be known
    const order = this._order.filter((id) => id !== dragId);
    const index = order.indexOf(targetId);
    if (index < 0) return;
    order.splice(after ? index + 1 : index, 0, dragId);
    this._order = order;
  }
}

class UninusDeviceMonitorCenterCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._centers = [];
    this._centersLoaded = false;
  }

  setConfig(config) {
    const raw = config && typeof config === "object" ? config : {};
    this._config = {
      title: typeof raw.title === "string" ? raw.title : "",
      entry_id: typeof raw.entry_id === "string" ? raw.entry_id : "",
      display_mode: KNOWN_DISPLAY_MODES.includes(raw.display_mode) ? raw.display_mode : DEFAULT_DISPLAY_MODE,
    };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
    this._loadCenters();
  }

  async _loadCenters() {
    if (!this._hass || typeof this._hass.callWS !== "function") return;
    try {
      const snapshot = await this._hass.callWS({ type: SNAPSHOT_COMMAND });
      this._centers = Array.isArray(snapshot?.centers) ? snapshot.centers.filter((c) => c && c.entry_id) : [];
    } catch {
      this._centers = [];
    }
    this._centersLoaded = true;
    this._render();
  }

  _dispatch() {
    this.dispatchEvent(new CustomEvent("config-changed", {
      detail: {
        config: {
          type: "custom:uninus-device-monitor-center-card",
          title: this._config.title || undefined,
          entry_id: this._config.entry_id || undefined,
          display_mode: this._config.display_mode,
        },
      },
      bubbles: true, composed: true,
    }));
  }

  _render() {
    if (!this.shadowRoot) return;
    const esc = (v) => String(v ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
    const en = String(this._hass?.language || "").toLowerCase().startsWith("en");
    const modeLabels = en ? { grid: "Card grid", wall: "Heat wall" } : { grid: "卡片網格", wall: "熱力磚牆" };
    const centerOptions = this._centers
      .map((c) => `<option value="${esc(c.entry_id)}" ${c.entry_id === this._config.entry_id ? "selected" : ""}>${esc(c.title || c.entry_id)}</option>`)
      .join("");
    this.shadowRoot.innerHTML = `
      <style>
        :host { display: block; }
        .row { display: flex; flex-direction: column; gap: 4px; margin-bottom: 12px; }
        label { font-weight: 500; }
        input, select { padding: 8px; border: 1px solid var(--divider-color); border-radius: 8px;
          background: var(--card-background-color); color: var(--primary-text-color); }
        .hint { color: var(--secondary-text-color); font-size: 13px; }
      </style>
      <div class="row"><label>${en ? "Title" : "標題"}</label><input id="title" value="${esc(this._config.title)}"></div>
      <div class="row"><label>${en ? "Display mode" : "顯示模式"}</label>
        <select id="display_mode">${KNOWN_DISPLAY_MODES.map((m) => `<option value="${m}" ${m === this._config.display_mode ? "selected" : ""}>${modeLabels[m]}</option>`).join("")}</select></div>
      <div class="row"><label>${en ? "Center" : "監控中心"}</label>
        <select id="entry_id"><option value="">${en ? "Automatic (first center)" : "自動（第一個中心）"}</option>${centerOptions}</select>
        ${!this._centersLoaded ? `<span class="hint">${en ? "Loading centers…" : "讀取中心清單中…"}</span>` : ""}</div>`;
    this.shadowRoot.querySelector("#title")?.addEventListener("input", (e) => { this._config.title = e.target.value; this._dispatch(); });
    this.shadowRoot.querySelector("#display_mode")?.addEventListener("change", (e) => { this._config.display_mode = e.target.value; this._dispatch(); });
    this.shadowRoot.querySelector("#entry_id")?.addEventListener("change", (e) => { this._config.entry_id = e.target.value; this._dispatch(); });
  }
}

customElements.define(
  "uninus-device-monitor-center-card",
  UninusDeviceMonitorCenterCard
);
customElements.define(
  "uninus-device-monitor-center-card-editor",
  UninusDeviceMonitorCenterCardEditor
);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "uninus-device-monitor-center-card",
  name: "UNiNUS Device Monitoring Center",
  description: "監控中心裝置健康儀表板 / Device health dashboard (proposal E)",
});