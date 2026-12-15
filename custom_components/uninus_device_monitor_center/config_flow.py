"""Config flows: monitoring center entries and device subentries.

Device subentries carry the stable identity (``subentry_id``); the label
list is unbounded and managed through native form steps (dropdown
navigation), per docs/02 §9.1 and the config-flow authoring rules.
All form fields are selector instances (REST-serializable on HA 2026.12).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from typing import Any
from uuid import uuid4

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigSubentryFlow,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import selector

from .alert_rules import validate_alert_rule, validate_alert_rules
from .const import (
    ACTION_ADD_ALERT,
    ACTION_ADD_GROUP,
    ACTION_ADD_LABEL,
    ACTION_ADD_RULE,
    ACTION_ALERT_TEST_PREFIX,
    ACTION_ALERT_TOGGLE_PREFIX,
    ACTION_AUDIT_CLEAR,
    ACTION_AUDIT_EXPORT,
    ACTION_AUDIT_FILTER,
    ACTION_DELETE_PREFIX,
    ACTION_DEVICE_PREFIX,
    ACTION_DONE,
    ACTION_EDIT_PREFIX,
    ACTION_MOVE_DOWN_PREFIX,
    ACTION_MOVE_UP_PREFIX,
    ALERT_RULE_COOLDOWN_KEY,
    ALERT_RULE_DATA_KEY,
    ALERT_RULE_ENABLED_KEY,
    ALERT_RULE_ID_KEY,
    ALERT_RULE_SERVICE_KEY,
    ALERT_RULE_SEVERITY_KEY,
    ALERT_RULE_TARGET_KEY,
    ALERT_TRIGGER_LEVELS,
    AUDIT_ACTION_KEY,
    AUDIT_ENTITY_KEY,
    AUDIT_NEW_KEY,
    AUDIT_OLD_KEY,
    AUDIT_SEVERITY_KEY,
    AUDIT_SOURCE_KEY,
    AUDIT_TAB_ROWS,
    AUDIT_TS_KEY,
    CONF_ALERT_ACTION,
    CONF_ALERT_AREA_ID,
    CONF_ALERT_COOLDOWN,
    CONF_ALERT_DATA,
    CONF_ALERT_DEVICE_ID,
    CONF_ALERT_ENABLED,
    CONF_ALERT_ENTITY_ID,
    CONF_ALERT_LABEL_ID,
    CONF_ALERT_RULES,
    CONF_ALERT_SERVICE,
    CONF_ALERT_SEVERITY,
    CONF_AUDIT_ACTION,
    CONF_AUDIT_DAYS,
    CONF_AUDIT_DEVICE,
    CONF_AUDIT_RETENTION,
    CONF_AUDIT_RETENTION_DAYS,
    CONF_AUDIT_SEVERITY,
    CONF_DEVICE_ACTION,
    CONF_DEVICE_ID,
    CONF_GROUP_ACTION,
    CONF_GROUP_ID,
    CONF_GROUP_NAME,
    CONF_GROUPS,
    CONF_LABEL_ACTION,
    CONF_LABEL_ATTRIBUTE,
    CONF_LABEL_ENTITY,
    CONF_LABEL_MODE,
    CONF_LABEL_SEVERITY,
    CONF_LABELS,
    CONF_NAME,
    CONF_OPTIONS_TAB,
    CONF_REP_ATTRIBUTE,
    CONF_REP_ENTITY,
    CONF_REP_MODE,
    CONF_RULE_ACTION,
    CONF_RULE_COLOR,
    CONF_RULE_CONDITION_TYPE,
    CONF_RULE_CONDITION_VALUE,
    CONF_RULE_SEVERITY,
    CONF_RULE_THRESHOLD_OP,
    CONF_RULE_THRESHOLD_VALUE,
    CONF_SERVICE_DAYS,
    CONF_SERVICE_ENTRY_ID,
    CONF_SERVICE_SEVERITY,
    CONF_SEVERITY_RULES,
    DEFAULT_AUDIT_RETENTION_DAYS,
    DEFAULT_CENTER_NAME,
    DEFAULT_DEVICE_TITLE_FALLBACK,
    DISPLAY_MODES,
    DOMAIN,
    GROUP_NAME_MAX_CHARS,
    LABEL_ATTRIBUTE_KEY,
    LABEL_ENTITY_KEY,
    LABEL_MODE_KEY,
    LABEL_SEVERITY_KEY,
    MAX_AUDIT_RETENTION_DAYS,
    MAX_GROUPS,
    NO_GROUP_VALUE,
    OPTIONS_TAB_ALERTS,
    OPTIONS_TAB_AUDIT,
    OPTIONS_TAB_DEVICES,
    OPTIONS_TAB_GROUPS,
    OPTIONS_TAB_SEVERITY,
    RULE_COLOR_KEY,
    RULE_CONDITION_KEY,
    RULE_CONDITION_TYPE_KEY,
    RULE_CONDITION_VALUE_KEY,
    RULE_SEVERITY_KEY,
    RULE_THRESHOLD_KEY,
    SCHEMA_VERSION,
    SERVICE_EXPORT_AUDIT,
    SEVERITY_CONDITION_TYPES,
    SEVERITY_LEVELS,
    SUBENTRY_TYPE_DEVICE,
    THRESHOLD_OP_KEY,
    THRESHOLD_OPS,
    THRESHOLD_VALUE_KEY,
    USER_SEVERITY_CHOICES,
)
from .groups import group_name_for, validate_groups
from .records import RecordError, clean_text, validate_core_payload, validate_label_payload
from .severity_rules import validate_severity_rule, validate_severity_rules

_LOGGER = logging.getLogger(__name__)

# Canonical record keys -> label-step form fields.
_LABEL_FIELD_MAP = {
    LABEL_ENTITY_KEY: CONF_LABEL_ENTITY,
    LABEL_MODE_KEY: CONF_LABEL_MODE,
    LABEL_ATTRIBUTE_KEY: CONF_LABEL_ATTRIBUTE,
    LABEL_SEVERITY_KEY: CONF_LABEL_SEVERITY,
}

# Canonical rule keys -> rule-step form fields.
_RULE_FIELD_MAP = {
    RULE_CONDITION_TYPE_KEY: CONF_RULE_CONDITION_TYPE,
    RULE_CONDITION_VALUE_KEY: CONF_RULE_CONDITION_VALUE,
    RULE_THRESHOLD_KEY: CONF_RULE_THRESHOLD_OP,
    RULE_SEVERITY_KEY: CONF_RULE_SEVERITY,
    RULE_COLOR_KEY: CONF_RULE_COLOR,
}

# Canonical alert-rule keys -> alert-step form fields.
_ALERT_FIELD_MAP = {
    ALERT_RULE_SEVERITY_KEY: CONF_ALERT_SEVERITY,
    ALERT_RULE_SERVICE_KEY: CONF_ALERT_SERVICE,
    ALERT_RULE_DATA_KEY: CONF_ALERT_DATA,
    ALERT_RULE_COOLDOWN_KEY: CONF_ALERT_COOLDOWN,
    ALERT_RULE_ENABLED_KEY: CONF_ALERT_ENABLED,
    ALERT_RULE_ID_KEY: "base",
    ALERT_RULE_TARGET_KEY: "base",
}


def parse_action_index(action: str, prefix: str) -> int | None:
    """Parse ``<prefix><index>`` dropdown actions; None when malformed."""
    try:
        return int(action[len(prefix):])
    except ValueError:
        return None

# Dynamic dropdown copy; entity rows themselves are language-neutral.
_FLOW_TEXT = {
    "en": {
        "add_label": "＋ Add label",
        "delete": "Delete",
        "done": "✔ Done and save",
        "no_group": "No group",
    },
    "zh": {
        "add_label": "＋ 新增子標籤",
        "delete": "刪除",
        "done": "✔ 完成並儲存",
        "no_group": "不歸屬群組",
    },
}

_MODE_LABELS = {
    "en": {
        "state": "state (value)",
        "attribute": "attribute",
        "name_only": "name only",
    },
    "zh": {
        "state": "狀態(state)",
        "attribute": "屬性(attribute)",
        "name_only": "僅名稱",
    },
}

# M3 options flow: five-tab menu copy (docs/02 §9) + severity/rule labels.
_OPTIONS_TEXT = {
    "en": {
        "devices": "📱 Devices & sub-cards",
        "severity": "🎨 Global severity rules",
        "alerts": "🔔 Alert rules",
        "groups": "🏷️ Group labels",
        "audit": "📋 Audit log",
        "back_to_tabs": "← Back to tabs",
        "devices_manage_hint": (
            "Add / edit / remove monitored devices on the integration page "
            "(Settings → Devices & services → UNiNUS Device Monitoring Center)"
        ),
        "devices_empty": "No monitored devices yet — add one on the integration page",
        "no_group": "No group",
        "sublabels": "sub-labels",
        "mode_state": "state",
        "mode_attribute": "attribute",
        "mode_name_only": "name only",
        "severity_inherit": "inherit kind rules",
        "device_back": "← Back to device list",
        "add_rule": "＋ Add rule",
        "done": "✔ Done and save",
        "delete": "Delete",
        "up": "↑ Move up",
        "down": "↓ Move down",
        "add_alert": "＋ Add alert rule",
        "test": "🔔 Test call",
        "add_group": "＋ Add group",
        "members": "members",
        "audit_filter": "⚙ Filter",
        "audit_export": "📤 Export CSV",
        "audit_clear": "✕ Clear filters",
        "no_audit_rows": "(no audit rows)",
        "all_devices": "All devices",
        "all_levels": "All levels",
        "export_failed": "Export failed",
        "export_done": "📤 Exported {count} rows → {name}",
    },
    "zh": {
        "devices": "📱 裝置與子卡",
        "severity": "🎨 全域嚴重等級規則",
        "alerts": "🔔 告警規則",
        "groups": "🏷️ 群組標籤",
        "audit": "📋 稽核記錄",
        "back_to_tabs": "← 返回分頁",
        "devices_manage_hint": (
            "新增/編輯/刪除監視裝置:至整合頁面"
            "(設定 → 設備與服務 → UNiNUS 設備監控中心)"
        ),
        "devices_empty": "尚無監視裝置 — 至整合頁面新增",
        "no_group": "無群組",
        "sublabels": "子標籤",
        "mode_state": "狀態",
        "mode_attribute": "屬性",
        "mode_name_only": "僅名稱",
        "severity_inherit": "沿用型別規則",
        "device_back": "← 返回裝置清單",
        "add_rule": "＋ 新增規則",
        "done": "✔ 完成並儲存",
        "delete": "刪除",
        "up": "↑ 上移",
        "down": "↓ 下移",
        "add_alert": "＋ 新增告警規則",
        "test": "🔔 測試呼叫",
        "add_group": "＋ 新增群組",
        "members": "成員",
        "audit_filter": "⚙ 篩選",
        "audit_export": "📤 匯出 CSV",
        "audit_clear": "✕ 清除篩選",
        "no_audit_rows": "(無稽核記錄)",
        "all_devices": "全部裝置",
        "all_levels": "全部等級",
        "export_failed": "匯出失敗",
        "export_done": "📤 已匯出 {count} 筆 → {name}",
    },
}

_SEVERITY_LABELS = {
    "en": {
        "normal": "normal",
        "info": "info",
        "warning": "warning",
        "critical": "critical",
        "offline": "offline",
        "inherit": "Follow type rules",
    },
    "zh": {
        "normal": "正常",
        "info": "資訊",
        "warning": "警告",
        "critical": "嚴重",
        "offline": "離線",
        "inherit": "沿用型別規則",
    },
}

_CONDITION_TYPE_LABELS = {
    "en": {
        "domain": "domain",
        "device_class": "device_class",
        "entity_id": "entity_id",
    },
    "zh": {
        "domain": "domain(領域)",
        "device_class": "device_class(裝置類別)",
        "entity_id": "entity_id(實體)",
    },
}


def _severity_options(language: str, with_inherit: bool = False) -> list[dict[str, str]]:
    labels = _SEVERITY_LABELS[language]
    options = (
        [{"value": "", "label": labels["inherit"]}] if with_inherit else []
    )
    return options + [
        {"value": level, "label": labels[level]} for level in USER_SEVERITY_CHOICES
    ]


def _condition_type_options(language: str) -> list[dict[str, str]]:
    labels = _CONDITION_TYPE_LABELS[language]
    return [
        {"value": cond_type, "label": labels[cond_type]}
        for cond_type in SEVERITY_CONDITION_TYPES
    ]


_THRESHOLD_NONE_LABEL = {"en": "(no threshold)", "zh": "(無門檻)"}


def _threshold_op_options(language: str) -> list[dict[str, str]]:
    """Numeric-threshold operator picker; '' means no threshold."""
    return [{"value": "", "label": _THRESHOLD_NONE_LABEL[language]}] + [
        {"value": op, "label": op} for op in THRESHOLD_OPS
    ]


def _fmt_threshold_value(value: Any) -> str:
    """Format a stored threshold float for a text field suggested_value."""
    if value is None:
        return ""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return str(int(number)) if number.is_integer() else repr(number)


def _alert_severity_options(language: str) -> list[dict[str, str]]:
    """Alert trigger levels include offline (device-down notifications)."""
    labels = _SEVERITY_LABELS[language]
    return [
        {"value": level, "label": labels[level]} for level in ALERT_TRIGGER_LEVELS
    ]


def _language(hass: HomeAssistant | None) -> str:
    language = getattr(getattr(hass, "config", None), "language", None) or "en"
    return "zh" if str(language).lower().startswith("zh") else "en"


def _mode_options(language: str) -> list[dict[str, str]]:
    labels = _MODE_LABELS[language]
    return [{"value": mode, "label": labels[mode]} for mode in DISPLAY_MODES]


def _core_schema(
    values: dict[str, Any],
    language: str,
    group_options: list[dict[str, str]] | None = None,
) -> vol.Schema:
    """Device core form; ``values`` prefills the reconfigure path."""
    return vol.Schema(
        {
            vol.Optional(CONF_NAME, default=values.get(CONF_NAME) or ""): selector.TextSelector(
                selector.TextSelectorConfig()
            ),
            vol.Required(
                CONF_DEVICE_ID, default=values.get(CONF_DEVICE_ID) or ""
            ): selector.DeviceSelector(selector.DeviceSelectorConfig()),
            vol.Required(
                CONF_REP_ENTITY, default=values.get(CONF_REP_ENTITY) or ""
            ): selector.EntitySelector(selector.EntitySelectorConfig()),
            vol.Required(
                CONF_REP_MODE, default=values.get(CONF_REP_MODE) or "state"
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(options=_mode_options(language))
            ),
            vol.Optional(
                CONF_REP_ATTRIBUTE,
                description={"suggested_value": values.get(CONF_REP_ATTRIBUTE)},
            ): selector.TextSelector(selector.TextSelectorConfig()),
            vol.Required(
                CONF_GROUP_ID,
                default=values.get(CONF_GROUP_ID) or NO_GROUP_VALUE,
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=group_options
                    or [{"value": NO_GROUP_VALUE, "label": NO_GROUP_VALUE}]
                )
            ),
        }
    )


def _group_option_list(
    groups: Any, stored: str | None, no_group_label: str
) -> list[dict[str, str]]:
    """Group picker choices: no-group sentinel + every defined group.

    A stored id whose group was deleted stays visible (labelled) so the
    reconfigure form can round-trip; membership projections treat it as
    "no group" (docs/03 §2.1 dangling tolerance).
    """
    choices: list[dict[str, str]] = [
        {"value": NO_GROUP_VALUE, "label": no_group_label}
    ]
    if isinstance(groups, dict):
        for gid, group in groups.items():
            if not isinstance(gid, str) or not isinstance(group, dict):
                continue
            name = group.get("name")
            choices.append(
                {"value": gid, "label": name if isinstance(name, str) and name else gid}
            )
    if stored and stored not in {choice["value"] for choice in choices}:
        choices.insert(1, {"value": stored, "label": f"{stored}(已刪除的群組)"})
    return choices


def _label_schema(defaults: dict[str, Any], language: str) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_LABEL_ENTITY, default=defaults.get(LABEL_ENTITY_KEY) or ""
            ): selector.EntitySelector(selector.EntitySelectorConfig()),
            vol.Required(
                CONF_LABEL_MODE, default=defaults.get(LABEL_MODE_KEY) or "state"
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(options=_mode_options(language))
            ),
            vol.Optional(
                CONF_LABEL_ATTRIBUTE,
                description={"suggested_value": defaults.get(LABEL_ATTRIBUTE_KEY)},
            ): selector.TextSelector(selector.TextSelectorConfig()),
            vol.Optional(
                CONF_LABEL_SEVERITY,
                default=defaults.get(LABEL_SEVERITY_KEY) or "",
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=_severity_options(language, with_inherit=True)
                )
            ),
        }
    )


class CenterConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a monitoring center config entry (multiple centers allowed)."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        """Ask for the center name."""
        if user_input is not None:
            name = clean_text(user_input.get(CONF_NAME)) or DEFAULT_CENTER_NAME
            return self.async_create_entry(
                title=name, data={"schema_version": SCHEMA_VERSION}
            )
        schema = vol.Schema(
            {
                vol.Optional(CONF_NAME): selector.TextSelector(
                    selector.TextSelectorConfig()
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    @classmethod
    @callback
    def async_get_supported_subentry_types(cls, config_entry):
        return {SUBENTRY_TYPE_DEVICE: DeviceSubentryFlow}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Native five-tab options menu (docs/02 §9)."""
        return CenterOptionsFlow()


class DeviceSubentryFlow(ConfigSubentryFlow):
    """Add/reconfigure one monitored device, with unbounded label management.

    Steps: ``user``/``reconfigure`` (core form) -> ``labels`` (dropdown
    navigation over the label list) -> ``label`` (one label form) and back.
    The add path finishes with ``async_create_entry`` (consumed by
    ``ConfigSubentryFlowManager.async_finish_flow``); the reconfigure path
    finishes with ``async_update_and_abort``.
    """

    def __init__(self) -> None:
        self._core: dict[str, Any] | None = None
        self._labels: list[dict[str, Any]] = []
        self._reconfigure_subentry = None
        self._edit_index: int | None = None

    # -- helpers ---------------------------------------------------------

    @property
    def _text(self) -> dict[str, str]:
        return _FLOW_TEXT[_language(self.hass)]

    def _existing_device_ids(self) -> set[str]:
        """Device ids already monitored by other subentries of this entry."""
        skip = (
            self._reconfigure_subentry.subentry_id
            if self._reconfigure_subentry is not None
            else None
        )
        found: set[str] = set()
        for subentry in self._get_entry().subentries.values():
            if subentry.subentry_type != SUBENTRY_TYPE_DEVICE:
                continue
            if subentry.subentry_id == skip:
                continue
            device_id = subentry.data.get(CONF_DEVICE_ID)
            if isinstance(device_id, str) and device_id:
                found.add(device_id)
        return found

    def _check_entity(
        self, errors: dict[str, str], field: str, entity_id: str, device_id: str
    ) -> None:
        entity = er.async_get(self.hass).async_get(entity_id)
        if entity is None:
            errors[field] = "entity_not_found"
        elif entity.device_id != device_id:
            errors[field] = "entity_not_in_device"

    def _check_core(self, core: dict[str, Any]) -> dict[str, str]:
        errors: dict[str, str] = {}
        device_id = core[CONF_DEVICE_ID]
        if dr.async_get(self.hass).async_get(device_id) is None:
            errors[CONF_DEVICE_ID] = "device_not_found"
        elif device_id in self._existing_device_ids():
            errors[CONF_DEVICE_ID] = "device_already_monitored"
        if CONF_DEVICE_ID not in errors:
            self._check_entity(
                errors, CONF_REP_ENTITY, core[CONF_REP_ENTITY], device_id
            )
        return errors

    def _resolve_title(self, core: dict[str, Any]) -> str:
        name = core.get(CONF_NAME)
        if name:
            return name
        device_id = core.get(CONF_DEVICE_ID)
        device = (
            dr.async_get(self.hass).async_get(device_id) if device_id else None
        )
        if device is not None:
            return device.name_by_user or device.name or DEFAULT_DEVICE_TITLE_FALLBACK
        return DEFAULT_DEVICE_TITLE_FALLBACK

    @staticmethod
    def _parse_index(action: str, prefix: str) -> int | None:
        return parse_action_index(action, prefix)

    @staticmethod
    def _label_row(index: int, label: dict[str, Any]) -> str:
        return (
            f"{index + 1}. {label.get(LABEL_ENTITY_KEY, '?')}"
            f"｜{label.get(LABEL_MODE_KEY, 'state')}"
            f"｜{label.get(LABEL_ATTRIBUTE_KEY) or '—'}"
        )

    # -- steps -----------------------------------------------------------

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        return await self._async_core_step("user", user_input)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None):
        if self._reconfigure_subentry is None:
            self._reconfigure_subentry = self._get_reconfigure_subentry()
            stored = dict(self._reconfigure_subentry.data)
            labels = stored.get(CONF_LABELS)
            if isinstance(labels, list):
                self._labels = [dict(item) for item in labels if isinstance(item, dict)]
            return await self._async_core_step(
                "reconfigure", user_input, defaults=stored
            )
        return await self._async_core_step(
            "reconfigure", user_input, defaults=dict(self._reconfigure_subentry.data)
        )

    def _entry_groups(self) -> dict[str, Any]:
        """Group definitions from entry options; corrupt → no groups."""
        try:
            return validate_groups(self._get_entry().options.get(CONF_GROUPS))
        except RecordError:
            return {}

    async def _async_core_step(
        self,
        step_id: str,
        user_input: dict[str, Any] | None = None,
        defaults: dict[str, Any] | None = None,
    ):
        errors: dict[str, str] = {}
        if user_input is not None:
            payload = dict(user_input)
            if payload.get(CONF_GROUP_ID) == NO_GROUP_VALUE:
                payload[CONF_GROUP_ID] = None
            try:
                core = validate_core_payload(payload)
            except RecordError as err:
                errors[err.field] = err.reason
            if not errors:
                errors.update(self._check_core(core))
            if not errors:
                self._core = core
                return await self.async_step_labels()
        stored_defaults = defaults or {}
        schema = _core_schema(
            stored_defaults,
            _language(self.hass),
            _group_option_list(
                self._entry_groups(),
                stored_defaults.get(CONF_GROUP_ID),
                self._text["no_group"],
            ),
        )
        return self.async_show_form(step_id=step_id, data_schema=schema, errors=errors)

    async def async_step_labels(self, user_input: dict[str, Any] | None = None):
        """Native dropdown navigation over the unbounded label list."""
        if user_input is not None:
            action = user_input.get(CONF_LABEL_ACTION) or ""
            if action == ACTION_ADD_LABEL:
                self._edit_index = None
                return await self.async_step_label()
            if action.startswith(ACTION_EDIT_PREFIX):
                index = self._parse_index(action, ACTION_EDIT_PREFIX)
                if index is not None and 0 <= index < len(self._labels):
                    self._edit_index = index
                    return await self.async_step_label()
                return await self.async_step_labels()
            if action.startswith(ACTION_DELETE_PREFIX):
                index = self._parse_index(action, ACTION_DELETE_PREFIX)
                if index is not None and 0 <= index < len(self._labels):
                    self._labels.pop(index)
                return await self.async_step_labels()
            if action == ACTION_DONE:
                return await self._async_finish()
            return await self.async_step_labels()
        options: list[dict[str, str]] = [
            {"value": ACTION_ADD_LABEL, "label": self._text["add_label"]}
        ]
        for index, label in enumerate(self._labels):
            row = self._label_row(index, label)
            options.append({"value": f"{ACTION_EDIT_PREFIX}{index}", "label": row})
            options.append(
                {
                    "value": f"{ACTION_DELETE_PREFIX}{index}",
                    "label": f"🗑 {self._text['delete']}｜{row}",
                }
            )
        options.append({"value": ACTION_DONE, "label": self._text["done"]})
        schema = vol.Schema(
            {
                vol.Required(CONF_LABEL_ACTION): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options)
                ),
            }
        )
        return self.async_show_form(step_id="labels", data_schema=schema)

    async def async_step_label(self, user_input: dict[str, Any] | None = None):
        """Add or edit one label; entity must belong to the device."""
        errors: dict[str, str] = {}
        defaults: dict[str, Any] = {}
        if self._edit_index is not None and self._edit_index < len(self._labels):
            defaults = self._labels[self._edit_index]
        if user_input is not None:
            raw = {
                LABEL_ENTITY_KEY: user_input.get(CONF_LABEL_ENTITY),
                LABEL_MODE_KEY: user_input.get(CONF_LABEL_MODE) or "state",
                LABEL_ATTRIBUTE_KEY: user_input.get(CONF_LABEL_ATTRIBUTE),
                LABEL_SEVERITY_KEY: user_input.get(CONF_LABEL_SEVERITY) or None,
            }
            try:
                label = validate_label_payload(raw)
            except RecordError as err:
                errors[_LABEL_FIELD_MAP.get(err.field, "base")] = err.reason
            else:
                if self._core is not None:
                    entity_errors: dict[str, str] = {}
                    self._check_entity(
                        entity_errors,
                        CONF_LABEL_ENTITY,
                        label[LABEL_ENTITY_KEY],
                        self._core[CONF_DEVICE_ID],
                    )
                    errors.update(entity_errors)
                duplicate = any(
                    index != self._edit_index
                    and item.get(LABEL_ENTITY_KEY) == label[LABEL_ENTITY_KEY]
                    for index, item in enumerate(self._labels)
                )
                if duplicate:
                    errors[CONF_LABEL_ENTITY] = "duplicate_label_entity"
                if not errors:
                    if (
                        self._edit_index is not None
                        and self._edit_index < len(self._labels)
                    ):
                        self._labels[self._edit_index] = label
                    else:
                        self._labels.append(label)
                    return await self.async_step_labels()
        schema = _label_schema(defaults, _language(self.hass))
        return self.async_show_form(step_id="label", data_schema=schema, errors=errors)

    async def _async_finish(self):
        if self._core is None:  # pragma: no cover - unreachable via the UI
            return await self.async_step_user()
        data = {**self._core, CONF_LABELS: [dict(label) for label in self._labels]}
        title = self._resolve_title(self._core)
        if self._reconfigure_subentry is not None:
            return self.async_update_and_abort(
                self._get_entry(),
                self._reconfigure_subentry,
                title=title,
                data=data,
            )
        return self.async_create_entry(
            title=title, data=data, unique_id=uuid4().hex
        )


class CenterOptionsFlow(OptionsFlow):
    """Native five-tab options menu (docs/02 §9).

    All five tabs are live. The devices tab is a read-only overview: device
    management (add/edit/remove) is native on the integration page's subentry
    UI — an options flow cannot create or delete subentries, so the tab lists
    the current devices and points there. Rules live in the entry options
    under ``severity_rules`` (ordered list, first hit wins). Saving MERGES
    into the existing options so keys written by other tabs are never dropped
    (docs/03 §2.1 "options contain the key"). Cancelling writes nothing
    (native abort).
    """

    def __init__(self) -> None:
        self._rules: list[dict[str, Any]] | None = None
        self._alerts: list[dict[str, Any]] | None = None
        self._edit_index: int | None = None
        self._device_index: int | None = None
        # M6: groups tab + audit tab session state.
        self._groups: dict[str, Any] | None = None
        self._edit_group_id: str | None = None
        self._audit_filter: dict[str, Any] = {
            "device_id": None,
            "severity": None,
            "days": None,
        }
        self._audit_retention: int | None = None
        self._audit_last_export: str | None = None

    @property
    def _text(self) -> dict[str, str]:
        return _OPTIONS_TEXT[_language(self.hass)]

    def _current_rules(self) -> list[dict[str, Any]]:
        """Rules currently held by this flow (loaded once from options)."""
        if self._rules is None:
            try:
                self._rules = validate_severity_rules(
                    self.config_entry.options.get(CONF_SEVERITY_RULES)
                )
            except RecordError:
                # Corrupt stored rules must not brick the options UI; the
                # runtime already fell back to no rules for the snapshot feed.
                self._rules = []
        return self._rules

    # -- menu + devices tab -------------------------------------------------

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        """Menu of the five settings tabs (docs/02 §9)."""
        if user_input is not None:
            tab = user_input.get(CONF_OPTIONS_TAB)
            if tab == OPTIONS_TAB_SEVERITY:
                return await self.async_step_rules()
            if tab == OPTIONS_TAB_ALERTS:
                return await self.async_step_alerts()
            if tab == OPTIONS_TAB_GROUPS:
                return await self.async_step_groups()
            if tab == OPTIONS_TAB_AUDIT:
                return await self.async_step_audit()
            if tab == OPTIONS_TAB_DEVICES:
                return await self.async_step_devices()
            return await self.async_step_init()
        labels = self._text
        options = [
            {"value": OPTIONS_TAB_DEVICES, "label": labels["devices"]},
            {"value": OPTIONS_TAB_SEVERITY, "label": labels["severity"]},
            {"value": OPTIONS_TAB_ALERTS, "label": labels["alerts"]},
            {"value": OPTIONS_TAB_GROUPS, "label": labels["groups"]},
            {"value": OPTIONS_TAB_AUDIT, "label": labels["audit"]},
        ]
        schema = vol.Schema(
            {
                vol.Required(CONF_OPTIONS_TAB): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options)
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)

    def _device_records(self) -> list[dict[str, Any]]:
        """Read-only view of the entry's device subentries (display only)."""
        records: list[dict[str, Any]] = []
        for subentry in self.config_entry.subentries.values():
            data = subentry.data if isinstance(subentry.data, Mapping) else {}
            labels = data.get(CONF_LABELS)
            records.append(
                {
                    "title": subentry.title or str(data.get(CONF_NAME) or ""),
                    "rep_entity": str(data.get(CONF_REP_ENTITY) or ""),
                    "rep_mode": str(data.get(CONF_REP_MODE) or ""),
                    "rep_attribute": str(data.get(CONF_REP_ATTRIBUTE) or ""),
                    "group_id": data.get(CONF_GROUP_ID),
                    "labels": (
                        [item for item in labels if isinstance(item, Mapping)]
                        if isinstance(labels, list)
                        else []
                    ),
                }
            )
        return records

    async def async_step_devices(self, user_input: dict[str, Any] | None = None):
        """Device overview; add/edit/remove is native on the integration page.

        An options flow cannot create or delete subentries, so this tab is a
        read-only list plus guidance to the integration page's subentry UI
        (docs/02 §9.1 as adapted in M7).
        """
        records = self._device_records()
        if user_input is not None:
            action = user_input.get(CONF_DEVICE_ACTION) or ""
            if action.startswith(ACTION_DEVICE_PREFIX):
                index = parse_action_index(action, ACTION_DEVICE_PREFIX)
                if index is not None and 0 <= index < len(records):
                    self._device_index = index
                    return await self.async_step_device_detail()
                return await self.async_step_devices()
            return await self.async_step_init()
        text = self._text
        first = text["devices_manage_hint"] if records else text["devices_empty"]
        options: list[dict[str, str]] = [
            {"value": ACTION_DONE, "label": f"ℹ {first}｜{text['back_to_tabs']}"},
        ]
        groups = self._current_groups()
        for index, record in enumerate(records):
            group_name = group_name_for(groups, record["group_id"]) or text["no_group"]
            options.append(
                {
                    "value": f"{ACTION_DEVICE_PREFIX}{index}",
                    "label": (
                        f"📱 {record['title']}｜{group_name}"
                        f"｜{record['rep_entity']}"
                        f"｜{len(record['labels'])} {text['sublabels']}"
                    ),
                }
            )
        schema = vol.Schema(
            {
                vol.Required(CONF_DEVICE_ACTION): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options)
                ),
            }
        )
        return self.async_show_form(step_id="devices", data_schema=schema)

    async def async_step_device_detail(
        self, user_input: dict[str, Any] | None = None
    ):
        """Read-only detail of one device; any choice returns to the list."""
        records = self._device_records()
        index = self._device_index
        if index is None or not 0 <= index < len(records):
            return await self.async_step_devices()
        if user_input is not None:
            return await self.async_step_devices()
        record = records[index]
        text = self._text
        groups = self._current_groups()
        mode_labels = {
            "state": text["mode_state"],
            "attribute": text["mode_attribute"],
            "name_only": text["mode_name_only"],
        }
        options: list[dict[str, str]] = []

        def add(row: str) -> None:
            options.append({"value": f"__detail__:{len(options)}", "label": row})

        group_name = group_name_for(groups, record["group_id"]) or text["no_group"]
        add(f"📱 {record['title']}｜{group_name}")
        rep_mode = mode_labels.get(record["rep_mode"], record["rep_mode"])
        rep = f"📟 {record['rep_entity']}｜{rep_mode}"
        if record["rep_mode"] == "attribute" and record["rep_attribute"]:
            rep = f"{rep}｜{record['rep_attribute']}"
        add(rep)
        sev_labels = _SEVERITY_LABELS[_language(self.hass)]
        for position, label in enumerate(record["labels"], start=1):
            entity = str(label.get(LABEL_ENTITY_KEY) or "")
            mode = str(label.get(LABEL_MODE_KEY) or "")
            attribute = str(label.get(LABEL_ATTRIBUTE_KEY) or "")
            severity = label.get(LABEL_SEVERITY_KEY)
            severity_text = (
                text["severity_inherit"]
                if not severity
                else sev_labels.get(str(severity), str(severity))
            )
            label_mode = mode_labels.get(mode, mode)
            row = f"🏷 {text['sublabels']} {position}｜{entity}｜{label_mode}"
            if mode == "attribute" and attribute:
                row = f"{row}｜{attribute}"
            add(f"{row}｜{severity_text}")
        add(text["device_back"])
        schema = vol.Schema(
            {
                vol.Required(CONF_DEVICE_ACTION): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options)
                ),
            }
        )
        return self.async_show_form(step_id="device_detail", data_schema=schema)

    # -- severity rules tab ------------------------------------------------

    async def async_step_rules(self, user_input: dict[str, Any] | None = None):
        """Ordered rule list with dropdown navigation (first hit wins)."""
        rules = self._current_rules()
        if user_input is not None:
            action = user_input.get(CONF_RULE_ACTION) or ""
            if action == ACTION_ADD_RULE:
                self._edit_index = None
                return await self.async_step_rule()
            if action.startswith(ACTION_EDIT_PREFIX):
                index = parse_action_index(action, ACTION_EDIT_PREFIX)
                if index is not None and 0 <= index < len(rules):
                    self._edit_index = index
                    return await self.async_step_rule()
                return await self.async_step_rules()
            if action.startswith(ACTION_DELETE_PREFIX):
                index = parse_action_index(action, ACTION_DELETE_PREFIX)
                if index is not None and 0 <= index < len(rules):
                    rules.pop(index)
                return await self.async_step_rules()
            if action.startswith(ACTION_MOVE_UP_PREFIX):
                index = parse_action_index(action, ACTION_MOVE_UP_PREFIX)
                if index is not None and 0 < index < len(rules):
                    rules[index - 1], rules[index] = rules[index], rules[index - 1]
                return await self.async_step_rules()
            if action.startswith(ACTION_MOVE_DOWN_PREFIX):
                index = parse_action_index(action, ACTION_MOVE_DOWN_PREFIX)
                if index is not None and 0 <= index < len(rules) - 1:
                    rules[index + 1], rules[index] = rules[index], rules[index + 1]
                return await self.async_step_rules()
            if action == ACTION_DONE:
                return self._finish_rules()
            return await self.async_step_rules()
        options: list[dict[str, str]] = [
            {"value": ACTION_ADD_RULE, "label": self._text["add_rule"]}
        ]
        for index, rule in enumerate(rules):
            row = self._rule_row(index, rule)
            options.append(
                {"value": f"{ACTION_EDIT_PREFIX}{index}", "label": f"✎ {row}"}
            )
            options.append(
                {
                    "value": f"{ACTION_DELETE_PREFIX}{index}",
                    "label": f"🗑 {self._text['delete']}｜{row}",
                }
            )
            options.append(
                {
                    "value": f"{ACTION_MOVE_UP_PREFIX}{index}",
                    "label": f"{self._text['up']} #{index + 1}",
                }
            )
            options.append(
                {
                    "value": f"{ACTION_MOVE_DOWN_PREFIX}{index}",
                    "label": f"{self._text['down']} #{index + 1}",
                }
            )
        options.append({"value": ACTION_DONE, "label": self._text["done"]})
        schema = vol.Schema(
            {
                vol.Required(CONF_RULE_ACTION): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options)
                ),
            }
        )
        return self.async_show_form(step_id="rules", data_schema=schema)

    async def async_step_rule(self, user_input: dict[str, Any] | None = None):
        """Add or edit one rule; values flow through the shared validator."""
        errors: dict[str, str] = {}
        rules = self._current_rules()
        defaults: dict[str, Any] = {}
        if self._edit_index is not None and self._edit_index < len(rules):
            defaults = rules[self._edit_index]
        default_condition = defaults.get(RULE_CONDITION_KEY)
        if not isinstance(default_condition, dict):
            default_condition = {}
        default_threshold = defaults.get(RULE_THRESHOLD_KEY)
        if not isinstance(default_threshold, dict):
            default_threshold = {}
        if user_input is not None:
            raw = {
                RULE_CONDITION_KEY: {
                    RULE_CONDITION_TYPE_KEY: user_input.get(CONF_RULE_CONDITION_TYPE),
                    RULE_CONDITION_VALUE_KEY: user_input.get(CONF_RULE_CONDITION_VALUE),
                },
                RULE_SEVERITY_KEY: user_input.get(CONF_RULE_SEVERITY),
                RULE_COLOR_KEY: user_input.get(CONF_RULE_COLOR),
            }
            threshold_op = clean_text(user_input.get(CONF_RULE_THRESHOLD_OP))
            if threshold_op:
                raw[RULE_THRESHOLD_KEY] = {
                    THRESHOLD_OP_KEY: threshold_op,
                    THRESHOLD_VALUE_KEY: user_input.get(CONF_RULE_THRESHOLD_VALUE),
                }
            try:
                rule = validate_severity_rule(raw)
            except RecordError as err:
                errors[_RULE_FIELD_MAP.get(err.field, "base")] = err.reason
            else:
                if self._edit_index is not None and self._edit_index < len(rules):
                    rules[self._edit_index] = rule
                else:
                    rules.append(rule)
                return await self.async_step_rules()
        language = _language(self.hass)
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_RULE_CONDITION_TYPE,
                    default=default_condition.get("type") or "domain",
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=_condition_type_options(language)
                    )
                ),
                vol.Required(
                    CONF_RULE_CONDITION_VALUE,
                    description={"suggested_value": default_condition.get("value") or ""},
                ): selector.TextSelector(selector.TextSelectorConfig()),
                vol.Required(
                    CONF_RULE_THRESHOLD_OP,
                    default=default_threshold.get(THRESHOLD_OP_KEY) or "",
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=_threshold_op_options(language)
                    )
                ),
                vol.Required(
                    CONF_RULE_THRESHOLD_VALUE,
                    description={
                        "suggested_value": _fmt_threshold_value(
                            default_threshold.get(THRESHOLD_VALUE_KEY)
                        )
                    },
                ): selector.TextSelector(selector.TextSelectorConfig()),
                vol.Required(
                    CONF_RULE_SEVERITY,
                    default=defaults.get(RULE_SEVERITY_KEY) or "normal",
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=_severity_options(language)
                    )
                ),
                vol.Required(
                    CONF_RULE_COLOR,
                    description={"suggested_value": defaults.get(RULE_COLOR_KEY) or "#2e7d32"},
                ): selector.TextSelector(selector.TextSelectorConfig()),
            }
        )
        return self.async_show_form(step_id="rule", data_schema=schema, errors=errors)

    def _rule_row(self, index: int, rule: dict[str, Any]) -> str:
        condition = rule.get(RULE_CONDITION_KEY)
        condition = condition if isinstance(condition, dict) else {}
        threshold = rule.get(RULE_THRESHOLD_KEY)
        threshold = threshold if isinstance(threshold, dict) else {}
        op = threshold.get(THRESHOLD_OP_KEY)
        gate = f" {op} {threshold.get(THRESHOLD_VALUE_KEY)}" if op else ""
        return (
            f"#{index + 1} {condition.get(RULE_CONDITION_TYPE_KEY, '?')}:"
            f"{condition.get(RULE_CONDITION_VALUE_KEY, '?')}{gate}"
            f" → {rule.get(RULE_SEVERITY_KEY, '?')} {rule.get(RULE_COLOR_KEY, '')}"
        )

    def _finish_rules(self):
        options = {
            **self.config_entry.options,
            CONF_SEVERITY_RULES: self._current_rules(),
        }
        return self.async_create_entry(title="", data=options)

    # -- alert rules tab (M5, docs/02 §9.3) -----------------------------------

    def _current_alerts(self) -> list[dict[str, Any]]:
        """Alert rules currently held by this flow (loaded once from options)."""
        if self._alerts is None:
            try:
                self._alerts = validate_alert_rules(
                    self.config_entry.options.get(CONF_ALERT_RULES)
                )
            except RecordError:
                # Corrupt stored rules must not brick the options UI; the
                # runtime already fell back to no rules for the engine.
                self._alerts = []
        return self._alerts

    def _service_options(self, stored: str | None = None) -> list[dict[str, str]]:
        """Registered services are the picker allowlist (docs/01 硬限制 B)."""
        services = self.hass.services.async_services()
        names = sorted(
            f"{domain}.{name}" for domain, items in services.items() for name in items
        )
        options = [{"value": name, "label": name} for name in names]
        if stored and stored not in names:
            # Editing a rule whose service vanished (integration removed):
            # keep the stored value visible so the form can round-trip. The
            # dispatch re-validates registration and skips unregistered calls.
            options.insert(0, {"value": stored, "label": f"{stored}(未註冊)"})
        return options

    @staticmethod
    def _alert_row(index: int, rule: dict[str, Any]) -> str:
        target = rule.get(ALERT_RULE_TARGET_KEY)
        target = target if isinstance(target, dict) else {}
        summary = (
            ", ".join(
                f"{field}:{len(items)}" for field, items in target.items() if items
            )
            or "—"
        )
        icon = "🔔" if rule.get(ALERT_RULE_ENABLED_KEY) else "🔕"
        return (
            f"#{index + 1} {icon} {rule.get(ALERT_RULE_SEVERITY_KEY, '?')}"
            f" {rule.get(ALERT_RULE_SERVICE_KEY, '?')} → {summary}"
        )

    async def async_step_alerts(self, user_input: dict[str, Any] | None = None):
        """Alert rule list with dropdown navigation (level-bound triggers)."""
        rules = self._current_alerts()
        if user_input is not None:
            action = user_input.get(CONF_ALERT_ACTION) or ""
            if action == ACTION_ADD_ALERT:
                self._edit_index = None
                return await self.async_step_alert()
            if action.startswith(ACTION_EDIT_PREFIX):
                index = parse_action_index(action, ACTION_EDIT_PREFIX)
                if index is not None and 0 <= index < len(rules):
                    self._edit_index = index
                    return await self.async_step_alert()
                return await self.async_step_alerts()
            if action.startswith(ACTION_DELETE_PREFIX):
                index = parse_action_index(action, ACTION_DELETE_PREFIX)
                if index is not None and 0 <= index < len(rules):
                    rules.pop(index)
                return await self.async_step_alerts()
            if action.startswith(ACTION_ALERT_TOGGLE_PREFIX):
                index = parse_action_index(action, ACTION_ALERT_TOGGLE_PREFIX)
                if index is not None and 0 <= index < len(rules):
                    rule = dict(rules[index])
                    rule[ALERT_RULE_ENABLED_KEY] = not rule.get(
                        ALERT_RULE_ENABLED_KEY, True
                    )
                    rules[index] = rule
                return await self.async_step_alerts()
            if action.startswith(ACTION_ALERT_TEST_PREFIX):
                index = parse_action_index(action, ACTION_ALERT_TEST_PREFIX)
                if index is not None and 0 <= index < len(rules):
                    await self._test_alert(rules[index])
                return await self.async_step_alerts()
            if action == ACTION_DONE:
                return self._finish_alerts()
            return await self.async_step_alerts()
        options: list[dict[str, str]] = [
            {"value": ACTION_ADD_ALERT, "label": self._text["add_alert"]}
        ]
        for index, rule in enumerate(rules):
            row = self._alert_row(index, rule)
            options.append(
                {"value": f"{ACTION_EDIT_PREFIX}{index}", "label": f"✎ {row}"}
            )
            options.append(
                {
                    "value": f"{ACTION_DELETE_PREFIX}{index}",
                    "label": f"🗑 {self._text['delete']}｜{row}",
                }
            )
            toggle_icon = "🔕" if rule.get(ALERT_RULE_ENABLED_KEY) else "🔔"
            options.append(
                {
                    "value": f"{ACTION_ALERT_TOGGLE_PREFIX}{index}",
                    "label": f"{toggle_icon} 切換啟用｜{row}",
                }
            )
            options.append(
                {
                    "value": f"{ACTION_ALERT_TEST_PREFIX}{index}",
                    "label": f"{self._text['test']}｜{row}",
                }
            )
        options.append({"value": ACTION_DONE, "label": self._text["done"]})
        schema = vol.Schema(
            {
                vol.Required(CONF_ALERT_ACTION): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options)
                ),
            }
        )
        return self.async_show_form(step_id="alerts", data_schema=schema)

    async def async_step_alert(self, user_input: dict[str, Any] | None = None):
        """Add or edit one alert rule; values flow through the shared model."""
        errors: dict[str, str] = {}
        rules = self._current_alerts()
        defaults: dict[str, Any] = {}
        if self._edit_index is not None and self._edit_index < len(rules):
            defaults = rules[self._edit_index]
        if user_input is not None:
            target: dict[str, list[str]] = {}
            for field, key in (
                (CONF_ALERT_ENTITY_ID, "entity_id"),
                (CONF_ALERT_DEVICE_ID, "device_id"),
                (CONF_ALERT_AREA_ID, "area_id"),
                (CONF_ALERT_LABEL_ID, "label_id"),
            ):
                value = user_input.get(field)
                if isinstance(value, str):
                    value = [value]
                if isinstance(value, (list, tuple)):
                    items = [str(item).strip() for item in value if str(item).strip()]
                    if items:
                        target[key] = items
            data: Any = {}
            data_raw = user_input.get(CONF_ALERT_DATA)
            if isinstance(data_raw, str) and data_raw.strip():
                try:
                    parsed = json.loads(data_raw)
                except ValueError:
                    parsed = None
                if isinstance(parsed, dict):
                    data = parsed
                else:
                    errors[CONF_ALERT_DATA] = "invalid_data"
            cooldown: Any = None
            if not errors:
                try:
                    cooldown = int(user_input.get(CONF_ALERT_COOLDOWN))
                except (TypeError, ValueError):
                    errors[CONF_ALERT_COOLDOWN] = "invalid_cooldown"
            if not errors:
                raw = {
                    ALERT_RULE_ID_KEY: defaults.get(ALERT_RULE_ID_KEY) or uuid4().hex,
                    ALERT_RULE_SEVERITY_KEY: user_input.get(CONF_ALERT_SEVERITY),
                    ALERT_RULE_SERVICE_KEY: user_input.get(CONF_ALERT_SERVICE),
                    ALERT_RULE_TARGET_KEY: target,
                    ALERT_RULE_DATA_KEY: data,
                    ALERT_RULE_COOLDOWN_KEY: cooldown,
                    ALERT_RULE_ENABLED_KEY: bool(user_input.get(CONF_ALERT_ENABLED)),
                }
                try:
                    rule = validate_alert_rule(raw)
                except RecordError as err:
                    errors[_ALERT_FIELD_MAP.get(err.field, "base")] = err.reason
                else:
                    if (
                        self._edit_index is not None
                        and self._edit_index < len(rules)
                    ):
                        rules[self._edit_index] = rule
                    else:
                        rules.append(rule)
                    return await self.async_step_alerts()
        language = _language(self.hass)
        stored_target = defaults.get(ALERT_RULE_TARGET_KEY)
        stored_target = stored_target if isinstance(stored_target, dict) else {}
        stored_data = defaults.get(ALERT_RULE_DATA_KEY)
        data_text = (
            json.dumps(stored_data, ensure_ascii=False)
            if isinstance(stored_data, dict) and stored_data
            else ""
        )
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_ALERT_SEVERITY,
                    default=defaults.get(ALERT_RULE_SEVERITY_KEY) or "warning",
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=_alert_severity_options(language)
                    )
                ),
                vol.Required(
                    CONF_ALERT_SERVICE,
                    default=defaults.get(ALERT_RULE_SERVICE_KEY) or "",
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=self._service_options(
                            defaults.get(ALERT_RULE_SERVICE_KEY)
                        )
                    )
                ),
                vol.Optional(
                    CONF_ALERT_ENTITY_ID,
                    default=list(stored_target.get("entity_id") or []),
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(multiple=True)
                ),
                vol.Optional(
                    CONF_ALERT_DEVICE_ID,
                    default=list(stored_target.get("device_id") or []),
                ): selector.DeviceSelector(
                    selector.DeviceSelectorConfig(multiple=True)
                ),
                vol.Optional(
                    CONF_ALERT_AREA_ID,
                    default=list(stored_target.get("area_id") or []),
                ): selector.AreaSelector(
                    selector.AreaSelectorConfig(multiple=True)
                ),
                vol.Optional(
                    CONF_ALERT_LABEL_ID,
                    default=list(stored_target.get("label_id") or []),
                ): selector.LabelSelector(
                    selector.LabelSelectorConfig(multiple=True)
                ),
                vol.Optional(
                    CONF_ALERT_DATA,
                    description={"suggested_value": data_text},
                ): selector.TextSelector(selector.TextSelectorConfig()),
                vol.Required(
                    CONF_ALERT_COOLDOWN,
                    default=defaults.get(ALERT_RULE_COOLDOWN_KEY, 1800),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        mode="box", min=0, max=604800, step=1,
                        unit_of_measurement="s",
                    )
                ),
                vol.Required(
                    CONF_ALERT_ENABLED,
                    default=bool(defaults.get(ALERT_RULE_ENABLED_KEY, True)),
                ): selector.BooleanSelector(
                    selector.BooleanSelectorConfig()
                ),
            }
        )
        return self.async_show_form(step_id="alert", data_schema=schema, errors=errors)

    async def _test_alert(self, rule: dict[str, Any]) -> None:
        """One real ServiceRegistry call, bypassing cooldown (docs/03 §3.2)."""
        runtime = self.hass.data.get(DOMAIN, {}).get(self.config_entry.entry_id)
        engine = getattr(runtime, "alert_engine", None) if runtime is not None else None
        rule_id = rule.get(ALERT_RULE_ID_KEY)
        if engine is None:
            _LOGGER.error(
                "test alert: monitoring center %s is not loaded",
                self.config_entry.entry_id,
            )
            return
        try:
            await engine.test_rule(str(rule_id))
        except Exception as err:  # noqa: BLE001 - surfaced via logs + effect
            _LOGGER.error("test alert rule %s failed: %s", rule_id, err)

    def _finish_alerts(self):
        options = {
            **self.config_entry.options,
            CONF_ALERT_RULES: self._current_alerts(),
        }
        return self.async_create_entry(title="", data=options)

    # -- groups tab (M6, docs/02 §9.3 p4) --------------------------------------

    def _current_groups(self) -> dict[str, Any]:
        """Group definitions held by this flow (loaded once from options)."""
        if self._groups is None:
            try:
                self._groups = validate_groups(
                    self.config_entry.options.get(CONF_GROUPS)
                )
            except RecordError:
                # Corrupt definitions must not brick the options UI; the
                # runtime already fell back to no groups.
                self._groups = {}
        return self._groups

    def _group_member_count(self, group_id: str) -> int:
        count = 0
        for subentry in self.config_entry.subentries.values():
            if subentry.subentry_type != SUBENTRY_TYPE_DEVICE:
                continue
            if subentry.data.get(CONF_GROUP_ID) == group_id:
                count += 1
        return count

    async def async_step_groups(self, user_input: dict[str, Any] | None = None):
        """Group list with dropdown navigation; membership lives on subentries."""
        groups = self._current_groups()
        items = list(groups.items())
        if user_input is not None:
            action = user_input.get(CONF_GROUP_ACTION) or ""
            if action == ACTION_ADD_GROUP:
                self._edit_group_id = None
                return await self.async_step_group()
            if action.startswith(ACTION_EDIT_PREFIX):
                index = parse_action_index(action, ACTION_EDIT_PREFIX)
                if index is not None and 0 <= index < len(items):
                    self._edit_group_id = items[index][0]
                    return await self.async_step_group()
                return await self.async_step_groups()
            if action.startswith(ACTION_DELETE_PREFIX):
                index = parse_action_index(action, ACTION_DELETE_PREFIX)
                if index is not None and 0 <= index < len(items):
                    # Members keep a dangling group_id — projections treat
                    # it as "no group" (docs/03 §2.1 dangling tolerance).
                    groups.pop(items[index][0], None)
                return await self.async_step_groups()
            if action == ACTION_DONE:
                return self._finish_groups()
            return await self.async_step_groups()
        options: list[dict[str, str]] = [
            {"value": ACTION_ADD_GROUP, "label": self._text["add_group"]}
        ]
        for index, (group_id, group) in enumerate(items):
            members = self._group_member_count(group_id)
            row = (
                f"🏷 {group.get('name') or group_id}"
                f"（{members} {self._text['members']}）"
            )
            options.append(
                {"value": f"{ACTION_EDIT_PREFIX}{index}", "label": f"✎ {row}"}
            )
            options.append(
                {
                    "value": f"{ACTION_DELETE_PREFIX}{index}",
                    "label": f"🗑 {self._text['delete']}｜{row}",
                }
            )
        options.append({"value": ACTION_DONE, "label": self._text["done"]})
        schema = vol.Schema(
            {
                vol.Required(CONF_GROUP_ACTION): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options)
                ),
            }
        )
        return self.async_show_form(step_id="groups", data_schema=schema)

    async def async_step_group(self, user_input: dict[str, Any] | None = None):
        """Add or rename one group; ids are generated, never name-derived."""
        errors: dict[str, str] = {}
        groups = self._current_groups()
        editing = self._edit_group_id is not None and self._edit_group_id in groups
        default_name = (
            str(groups[self._edit_group_id].get("name") or "") if editing else ""
        )
        if user_input is not None:
            name = (user_input.get(CONF_GROUP_NAME) or "").strip()
            if (
                not name
                or len(name) > GROUP_NAME_MAX_CHARS
                or (not editing and len(groups) >= MAX_GROUPS)
            ):
                errors[CONF_GROUP_NAME] = "invalid_groups"
            else:
                if editing:
                    # Renaming keeps the id stable (membership references it).
                    groups[self._edit_group_id] = {"name": name}
                else:
                    groups[uuid4().hex] = {"name": name}
                return await self.async_step_groups()
        schema = vol.Schema(
            {
                vol.Required(CONF_GROUP_NAME, default=default_name): (
                    selector.TextSelector(selector.TextSelectorConfig())
                ),
            }
        )
        return self.async_show_form(step_id="group", data_schema=schema, errors=errors)

    def _finish_groups(self):
        options = {**self.config_entry.options, CONF_GROUPS: self._current_groups()}
        return self.async_create_entry(title="", data=options)

    # -- audit tab (M6, docs/02 §9.3 p5) ----------------------------------------

    def _audit_runtime(self) -> Any:
        return self.hass.data.get(DOMAIN, {}).get(self.config_entry.entry_id)

    def _audit_rows(self) -> list[dict[str, Any]]:
        runtime = self._audit_runtime()
        ring = getattr(runtime, "audit_ring", None) if runtime is not None else None
        if ring is None:
            return []
        audit_filter = self._audit_filter
        rows = ring.query(
            device_id=audit_filter.get("device_id"),
            severity=audit_filter.get("severity"),
            days=audit_filter.get("days"),
        )
        return rows[-AUDIT_TAB_ROWS:][::-1]  # newest first, bounded

    @staticmethod
    def _audit_row_label(row: Mapping[str, Any]) -> str:
        stamp = str(row.get(AUDIT_TS_KEY) or "")[5:16].replace("T", " ")
        severity = row.get(AUDIT_SEVERITY_KEY) or "—"
        action = row.get(AUDIT_ACTION_KEY) or "—"
        old = row.get(AUDIT_OLD_KEY) or "—"
        new = row.get(AUDIT_NEW_KEY) or "—"
        return (
            f"{stamp}｜{row.get(AUDIT_ENTITY_KEY, '?')}"
            f"｜{old}→{new}｜{severity}｜{action}｜{row.get(AUDIT_SOURCE_KEY, '?')}"
        )

    async def async_step_audit(self, user_input: dict[str, Any] | None = None):
        """Recent audit rows + filter/export/clear actions (same ledger as
        the export_audit service and the drawer subset)."""
        if user_input is not None:
            action = user_input.get(CONF_AUDIT_ACTION) or ""
            if action == ACTION_AUDIT_FILTER:
                return await self.async_step_audit_filter()
            if action == ACTION_AUDIT_EXPORT:
                await self._export_audit()
                return await self.async_step_audit()
            if action == ACTION_AUDIT_CLEAR:
                self._audit_filter = {
                    "device_id": None,
                    "severity": None,
                    "days": None,
                }
                return await self.async_step_audit()
            if action == ACTION_DONE:
                return self._finish_audit()
            return await self.async_step_audit()  # row:* re-shows (no-op)
        rows = self._audit_rows()
        options: list[dict[str, str]] = []
        if self._audit_last_export:
            options.append({"value": "row:-1", "label": self._audit_last_export})
        options.append(
            {"value": ACTION_AUDIT_FILTER, "label": self._text["audit_filter"]}
        )
        options.append(
            {"value": ACTION_AUDIT_EXPORT, "label": self._text["audit_export"]}
        )
        if any(self._audit_filter.values()):
            options.append(
                {"value": ACTION_AUDIT_CLEAR, "label": self._text["audit_clear"]}
            )
        if rows:
            for index in range(len(rows)):
                options.append(
                    {"value": f"row:{index}", "label": self._audit_row_label(rows[index])}
                )
        else:
            options.append({"value": "row:-2", "label": self._text["no_audit_rows"]})
        options.append({"value": ACTION_DONE, "label": self._text["done"]})
        schema = vol.Schema(
            {
                vol.Required(CONF_AUDIT_ACTION): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options)
                ),
            }
        )
        return self.async_show_form(step_id="audit", data_schema=schema)

    async def async_step_audit_filter(
        self, user_input: dict[str, Any] | None = None
    ):
        """Device/level/days filters + the retention-days setting."""
        audit_filter = self._audit_filter
        if user_input is not None:
            try:
                days = int(user_input.get(CONF_AUDIT_DAYS))
            except (TypeError, ValueError):
                days = None
            try:
                retention = int(user_input.get(CONF_AUDIT_RETENTION))
            except (TypeError, ValueError):
                retention = None
            device = user_input.get(CONF_AUDIT_DEVICE)
            severity = user_input.get(CONF_AUDIT_SEVERITY)
            self._audit_filter = {
                "device_id": device if device not in (None, "", "__all__") else None,
                "severity": (
                    severity if severity not in (None, "", "__all__") else None
                ),
                # 3650 = "show everything" sentinel → no window filter.
                "days": days if days is not None and days < MAX_AUDIT_RETENTION_DAYS else None,
            }
            if retention is not None:
                self._audit_retention = retention
            return await self.async_step_audit()
        runtime = self._audit_runtime()
        devices = getattr(runtime, "devices", {}) if runtime is not None else {}
        text = self._text
        device_options: list[dict[str, str]] = [
            {"value": "__all__", "label": text["all_devices"]}
        ]
        for subentry_id, record in devices.items():
            label = record.name or record.title or subentry_id
            device_options.append({"value": subentry_id, "label": str(label)})
        severity_options: list[dict[str, str]] = [
            {"value": "__all__", "label": text["all_levels"]}
        ]
        severity_options.extend(
            {"value": level, "label": level} for level in SEVERITY_LEVELS
        )
        try:
            current_retention = int(
                self.config_entry.options.get(CONF_AUDIT_RETENTION_DAYS)
            )
        except (TypeError, ValueError):
            current_retention = DEFAULT_AUDIT_RETENTION_DAYS
        if not 1 <= current_retention <= MAX_AUDIT_RETENTION_DAYS:
            current_retention = DEFAULT_AUDIT_RETENTION_DAYS
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_AUDIT_DEVICE,
                    default=audit_filter.get("device_id") or "__all__",
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=device_options)
                ),
                vol.Required(
                    CONF_AUDIT_SEVERITY,
                    default=audit_filter.get("severity") or "__all__",
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=severity_options)
                ),
                vol.Required(
                    CONF_AUDIT_DAYS,
                    default=audit_filter.get("days") or MAX_AUDIT_RETENTION_DAYS,
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        mode="box", min=1, max=MAX_AUDIT_RETENTION_DAYS, step=1
                    )
                ),
                vol.Required(
                    CONF_AUDIT_RETENTION,
                    default=self._audit_retention or current_retention,
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        mode="box", min=1, max=MAX_AUDIT_RETENTION_DAYS, step=1
                    )
                ),
            }
        )
        return self.async_show_form(step_id="audit_filter", data_schema=schema)

    async def _export_audit(self) -> None:
        """One export through the real service — same code path callers use."""
        audit_filter = self._audit_filter
        payload: dict[str, Any] = {CONF_SERVICE_ENTRY_ID: self.config_entry.entry_id}
        if audit_filter.get("device_id"):
            payload[CONF_DEVICE_ID] = audit_filter["device_id"]
        if audit_filter.get("severity"):
            payload[CONF_SERVICE_SEVERITY] = audit_filter["severity"]
        if audit_filter.get("days"):
            payload[CONF_SERVICE_DAYS] = audit_filter["days"]
        try:
            result = await self.hass.services.async_call(
                DOMAIN,
                SERVICE_EXPORT_AUDIT,
                payload,
                blocking=True,
                return_response=True,
            )
        except Exception as err:  # noqa: BLE001 - surfaced as a list row
            _LOGGER.error("audit export failed: %s", err)
            self._audit_last_export = f"📤 {self._text['export_failed']}"
            return
        result = result if isinstance(result, dict) else {}
        self._audit_last_export = self._text["export_done"].format(
            count=result.get("record_count", 0), name=result.get("filename", "")
        )

    def _finish_audit(self):
        options = dict(self.config_entry.options)
        if self._audit_retention is not None:
            options[CONF_AUDIT_RETENTION_DAYS] = self._audit_retention
        return self.async_create_entry(title="", data=options)