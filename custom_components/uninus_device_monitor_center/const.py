"""Constants for the UNiNUS Device Monitoring Center integration."""

from __future__ import annotations

DOMAIN = "uninus_device_monitor_center"
SUBENTRY_TYPE_DEVICE = "device"

# Version contract: manifest.json version == pyproject version == CARD_VERSION
# == the card JS ``CARD_VERSION`` constant (tests/test_version_contract.py).
CARD_VERSION = "0.8.17"

DEFAULT_CENTER_NAME = "UNiNUS Device Monitoring Center"
DEFAULT_DEVICE_TITLE_FALLBACK = "Device"
MAX_NAME_LENGTH = 120
MAX_DEVICE_ID_LENGTH = 64
SCHEMA_VERSION = 1
SUMMARY_UNIQUE_SUFFIX = "summary"

# Snapshot WebSocket feed (docs/03 §3.4): bounded scalars only.
WS_TYPE_SNAPSHOT = f"{DOMAIN}/snapshot"
SNAPSHOT_VALUE_MAX_CHARS = 200
SNAPSHOT_TEXT_MAX_CHARS = 160

# Representative entity / label display modes (docs/02 §7).
DISPLAY_MODES = ("state", "attribute", "name_only")

# Device subentry payload keys (canonical record keys).
CONF_NAME = "name"
CONF_DEVICE_ID = "device_id"
CONF_REP_ENTITY = "rep_entity"
CONF_REP_MODE = "rep_mode"
CONF_REP_ATTRIBUTE = "rep_attribute"
CONF_LABELS = "labels"

LABEL_ENTITY_KEY = "entity_id"
LABEL_MODE_KEY = "mode"
LABEL_ATTRIBUTE_KEY = "attribute"

# Label-management step form keys (distinct from canonical record keys).
CONF_LABEL_ACTION = "label_action"
CONF_LABEL_ENTITY = "label_entity"
CONF_LABEL_MODE = "label_mode"
CONF_LABEL_ATTRIBUTE = "label_attribute"

# Label step dropdown navigation values.
ACTION_ADD_LABEL = "__add__"
ACTION_DONE = "__done__"
ACTION_EDIT_PREFIX = "edit:"
ACTION_DELETE_PREFIX = "del:"

# -- M3: global severity model (docs/02 §6, docs/03 §2.1/§3.1) --------------

# Ordered levels; rank drives device aggregation (worst wins, offline worst).
SEVERITY_LEVELS = ("normal", "info", "warning", "critical", "offline")
SEVERITY_RANK = {"normal": 0, "info": 1, "warning": 2, "critical": 3, "offline": 4}
DEFAULT_SEVERITY_COLORS = {
    "normal": "#2e7d32",
    "info": "#0288d1",
    "warning": "#ef6c00",
    "critical": "#c62828",
    "offline": "#78909c",
}
# User-selectable severity levels (labels' custom choice AND rule targets);
# offline is system-owned (unavailable/missing is always offline).
USER_SEVERITY_CHOICES = ("normal", "info", "warning", "critical")
SEVERITY_CONDITION_TYPES = ("domain", "device_class", "entity_id")
MAX_CONDITION_VALUE_LENGTH = 64
# Numeric threshold (optional per severity rule): comparison operators.
THRESHOLD_OPS = ("<", "<=", ">", ">=")
COLOR_PATTERN = r"#[0-9a-fA-F]{6}"

# Entry options key holding the ordered global rule list (docs/03 §2.1).
CONF_SEVERITY_RULES = "severity_rules"
# Canonical rule keys.
RULE_CONDITION_KEY = "condition"
RULE_CONDITION_TYPE_KEY = "type"
RULE_CONDITION_VALUE_KEY = "value"
RULE_SEVERITY_KEY = "severity"
RULE_COLOR_KEY = "color"
RULE_THRESHOLD_KEY = "threshold"
THRESHOLD_OP_KEY = "op"
THRESHOLD_VALUE_KEY = "value"
# Label record key for the custom severity (None = follow type rules).
LABEL_SEVERITY_KEY = "severity"
CONF_LABEL_SEVERITY = "label_severity"
CONF_OPTIONS_TAB = "options_tab"

# Options-flow menu tabs (docs/02 §9; only severity is live in M3).
OPTIONS_TAB_DEVICES = "devices"
OPTIONS_TAB_SEVERITY = "severity"
OPTIONS_TAB_ALERTS = "alerts"
OPTIONS_TAB_GROUPS = "groups"
OPTIONS_TAB_AUDIT = "audit"

# Options-flow form/action keys (severity rules tab).
CONF_OPTIONS_ACTION = "options_action"
CONF_RULE_ACTION = "rule_action"
CONF_RULE_CONDITION_TYPE = "rule_condition_type"
CONF_RULE_CONDITION_VALUE = "rule_condition_value"
CONF_RULE_SEVERITY = "rule_severity"
CONF_RULE_COLOR = "rule_color"
CONF_RULE_THRESHOLD_OP = "rule_threshold_op"
CONF_RULE_THRESHOLD_VALUE = "rule_threshold_value"
ACTION_ADD_RULE = "__add_rule__"
ACTION_MOVE_UP_PREFIX = "up:"
ACTION_MOVE_DOWN_PREFIX = "down:"

# Severity reason codes — health.py is the SINGLE source; the snapshot
# builder projects its results verbatim (no front/back-end rule drift).
REASON_STATE_MISSING = "state_missing"
REASON_STATE_UNAVAILABLE = "state_unavailable"
REASON_STATE_UNKNOWN = "state_unknown"
REASON_NO_RULE = "no_rule"
REASON_RULE_MATCHED = "rule_matched"
REASON_LABEL_CUSTOM = "label_custom"

# -- M4: arrange mode + display order persistence (docs/02 §8) ---------------

# Entry options key: ordered list of device subentry ids (written exclusively
# through the set_display_order service — the card never writes backend state).
CONF_DISPLAY_ORDER = "display_order"
SERVICE_SET_DISPLAY_ORDER = "set_display_order"
CONF_SERVICE_ENTRY_ID = "entry_id"
CONF_SERVICE_SUBENTRY_IDS = "subentry_ids"

# -- M5: alert rules + backend dispatch (docs/01 硬限制 B, docs/03 §3.2) ------

# Entry options key holding the alert rule list (ordered, "contain the key").
CONF_ALERT_RULES = "alert_rules"
# Canonical alert rule keys.
ALERT_RULE_ID_KEY = "id"
ALERT_RULE_SEVERITY_KEY = "severity"
ALERT_RULE_SERVICE_KEY = "service"
ALERT_RULE_TARGET_KEY = "target"
ALERT_RULE_DATA_KEY = "data"
ALERT_RULE_COOLDOWN_KEY = "cooldown_seconds"
ALERT_RULE_ENABLED_KEY = "enabled"
# Alert trigger levels include offline (a "device went down" notification is
# the primary monitoring use case); severity rules/labels keep excluding it.
ALERT_TRIGGER_LEVELS = ("normal", "info", "warning", "critical", "offline")
# Options-flow form/action keys (alerts tab).
CONF_ALERT_ACTION = "alert_action"
CONF_ALERT_SEVERITY = "alert_severity"
CONF_ALERT_SERVICE = "alert_service"
CONF_ALERT_ENTITY_ID = "alert_entity_id"
CONF_ALERT_DEVICE_ID = "alert_device_id"
CONF_ALERT_AREA_ID = "alert_area_id"
CONF_ALERT_LABEL_ID = "alert_label_id"
CONF_ALERT_DATA = "alert_data"
CONF_ALERT_COOLDOWN = "alert_cooldown"
CONF_ALERT_ENABLED = "alert_enabled"
ACTION_ADD_ALERT = "__add_alert__"
ACTION_ALERT_TOGGLE_PREFIX = "toggle:"
ACTION_ALERT_TEST_PREFIX = "test:"
# test_alert_rule service (docs/03 §3.2: 測試呼叫走真實 ServiceRegistry).
SERVICE_TEST_ALERT_RULE = "test_alert_rule"
CONF_SERVICE_RULE_ID = "rule_id"

# -- M6: audit ledger + groups + CSV export (docs/02 §9.3 p4/p5, docs/03 §2.1/§3.3)

# Entry options keys ("contain the key" semantics like the other option lists).
CONF_GROUPS = "groups"  # {id: {name}} — membership lives on subentries (group_id)
CONF_AUDIT_RETENTION_DAYS = "audit_retention_days"
DEFAULT_AUDIT_RETENTION_DAYS = 90
MIN_AUDIT_RETENTION_DAYS = 1
MAX_AUDIT_RETENTION_DAYS = 3650

# Group model (docs/03 §2.1): id → {name}; members via subentry.group_id.
MAX_GROUPS = 50
GROUP_NAME_MAX_CHARS = 120
GROUP_ID_PATTERN = r"[a-z0-9_-]{1,64}"
GROUP_NAME_KEY = "name"

# Device subentry payload key: group membership. Missing/None = no group;
# a dangling id (group deleted later) projects as "no group", never bricks.
CONF_GROUP_ID = "group_id"

# Audit record canonical keys (docs/03 §3.3: 時間、entity、舊→新值、等級、
# 連動動作、觸發來源).
AUDIT_TS_KEY = "ts"
AUDIT_ENTITY_KEY = "entity_id"
AUDIT_DEVICE_KEY = "device_id"  # subentry id (stable identity)
AUDIT_OLD_KEY = "old_value"
AUDIT_NEW_KEY = "new_value"
AUDIT_SEVERITY_KEY = "severity"
AUDIT_ACTION_KEY = "action"
AUDIT_SOURCE_KEY = "source"
AUDIT_SOURCES = ("state_event", "tick", "test", "manual")
MAX_AUDIT_VALUE_CHARS = 200
MAX_AUDIT_ENTITY_CHARS = 128
MAX_AUDIT_ACTION_CHARS = 200
MAX_AUDIT_RECORDS = 5000  # ring-buffer cap; compaction trims to the newest
MAX_AUDIT_EXPORT_RECORDS = 5000
AUDIT_CSV_COLUMNS = (
    AUDIT_TS_KEY,
    AUDIT_DEVICE_KEY,
    AUDIT_ENTITY_KEY,
    AUDIT_OLD_KEY,
    AUDIT_NEW_KEY,
    AUDIT_SEVERITY_KEY,
    AUDIT_ACTION_KEY,
    AUDIT_SOURCE_KEY,
)
# Drawer projection bound (docs/02 §6: 最近稽核 — same source as the tab).
AUDIT_DRAWER_ROWS = 5
# Audit tab list bound (docs/02 §9.3 p5 table).
AUDIT_TAB_ROWS = 30

# Options-flow form/action keys (groups + audit tabs).
CONF_GROUP_ACTION = "group_action"
CONF_GROUP_NAME = "group_name"
CONF_AUDIT_ACTION = "audit_action"
CONF_AUDIT_DEVICE = "audit_device"
CONF_AUDIT_SEVERITY = "audit_severity"
CONF_AUDIT_DAYS = "audit_days"
CONF_AUDIT_RETENTION = "audit_retention"
ACTION_ADD_GROUP = "__add_group__"
ACTION_AUDIT_FILTER = "__audit_filter__"
ACTION_AUDIT_CLEAR = "__audit_clear__"
ACTION_AUDIT_EXPORT = "__audit_export__"
NO_GROUP_VALUE = "__no_group__"

# Options-flow devices tab: read-only overview + detail. Device management
# (add/edit/remove) is native on the integration page's subentry UI — an
# options flow cannot create or delete subentries.
CONF_DEVICE_ACTION = "device_action"
ACTION_DEVICE_PREFIX = "device:"

# -- M8: front-end settings management services (in-card settings surface) ----
# The card's ⚙ opens an in-Lovelace settings page; every write goes through
# one of these services so validation stays backend-side (the card never
# writes entry state directly — docs/02 §8 principle). Device CRUD maps onto
# the subentry APIs (async_add/update/remove_subentry), whose update
# listeners reload the runtime projection automatically.
SERVICE_ADD_DEVICE = "add_device"
SERVICE_UPDATE_DEVICE = "update_device"
SERVICE_REMOVE_DEVICE = "remove_device"
SERVICE_SAVE_SEVERITY_RULES = "save_severity_rules"
SERVICE_SAVE_ALERT_RULES = "save_alert_rules"
SERVICE_SAVE_GROUPS = "save_groups"

CONF_SERVICE_SUBENTRY_ID = "subentry_id"
CONF_SERVICE_RULES = "rules"
CONF_SERVICE_GROUPS = "groups"

# export_audit service (docs/03 §3.3: export_audit service → CSV).
SERVICE_EXPORT_AUDIT = "export_audit"
CONF_SERVICE_SEVERITY = "severity"
CONF_SERVICE_DAYS = "days"

# -- Service registry contract ------------------------------------------------
# Single source of truth for the domain's services: services.py registers
# exactly these (each has_service-guarded), and __init__.async_unload_entry
# removes exactly these when the LAST entry goes away — zero-residue
# uninstall, which the install-chain gate asserts by enumerating the whole
# domain service dict. A service added to services.py but missed here leaks
# on uninstall; the lifecycle test's whole-dict assertion catches that drift
# (a named-list assertion is exactly how the six M8 services once leaked).
ALL_SERVICES = (
    SERVICE_SET_DISPLAY_ORDER,
    SERVICE_TEST_ALERT_RULE,
    SERVICE_EXPORT_AUDIT,
    SERVICE_ADD_DEVICE,
    SERVICE_UPDATE_DEVICE,
    SERVICE_REMOVE_DEVICE,
    SERVICE_SAVE_SEVERITY_RULES,
    SERVICE_SAVE_ALERT_RULES,
    SERVICE_SAVE_GROUPS,
)