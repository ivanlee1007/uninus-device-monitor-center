"""Constants for the UNiNUS Device Monitoring Center integration."""

from __future__ import annotations

DOMAIN = "uninus_device_monitor_center"
SUBENTRY_TYPE_DEVICE = "device"

DEFAULT_CENTER_NAME = "UNiNUS Device Monitoring Center"
DEFAULT_DEVICE_TITLE_FALLBACK = "Device"
MAX_NAME_LENGTH = 120
MAX_DEVICE_ID_LENGTH = 64
SCHEMA_VERSION = 1
SUMMARY_UNIQUE_SUFFIX = "summary"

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