"""Constants for the UNiNUS Device Monitoring Center integration."""

from __future__ import annotations

DOMAIN = "uninus_device_monitor_center"
SUBENTRY_TYPE_DEVICE = "device"

# Version contract: manifest.json version == pyproject version == CARD_VERSION
# == the card JS ``CARD_VERSION`` constant (tests/test_version_contract.py).
CARD_VERSION = "0.5.1"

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
SEVERITY_CONDITION_TYPES = ("domain", "device_class")
MAX_CONDITION_VALUE_LENGTH = 64
COLOR_PATTERN = r"#[0-9a-fA-F]{6}"

# Entry options key holding the ordered global rule list (docs/03 §2.1).
CONF_SEVERITY_RULES = "severity_rules"
# Canonical rule keys.
RULE_CONDITION_KEY = "condition"
RULE_CONDITION_TYPE_KEY = "type"
RULE_CONDITION_VALUE_KEY = "value"
RULE_SEVERITY_KEY = "severity"
RULE_COLOR_KEY = "color"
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