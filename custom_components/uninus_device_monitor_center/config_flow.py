"""Config flows: monitoring center entries and device subentries.

Device subentries carry the stable identity (``subentry_id``); the label
list is unbounded and managed through native form steps (dropdown
navigation), per docs/02 §9.1 and the config-flow authoring rules.
All form fields are selector instances (REST-serializable on HA 2026.12).
"""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigSubentryFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import selector

from .const import (
    ACTION_ADD_LABEL,
    ACTION_DELETE_PREFIX,
    ACTION_DONE,
    ACTION_EDIT_PREFIX,
    CONF_DEVICE_ID,
    CONF_LABEL_ACTION,
    CONF_LABEL_ATTRIBUTE,
    CONF_LABEL_ENTITY,
    CONF_LABEL_MODE,
    CONF_LABELS,
    CONF_NAME,
    CONF_REP_ATTRIBUTE,
    CONF_REP_ENTITY,
    CONF_REP_MODE,
    DEFAULT_CENTER_NAME,
    DEFAULT_DEVICE_TITLE_FALLBACK,
    DISPLAY_MODES,
    DOMAIN,
    LABEL_ATTRIBUTE_KEY,
    LABEL_ENTITY_KEY,
    LABEL_MODE_KEY,
    SCHEMA_VERSION,
    SUBENTRY_TYPE_DEVICE,
)
from .records import RecordError, clean_text, validate_core_payload, validate_label_payload

# Canonical record keys -> label-step form fields.
_LABEL_FIELD_MAP = {
    LABEL_ENTITY_KEY: CONF_LABEL_ENTITY,
    LABEL_MODE_KEY: CONF_LABEL_MODE,
    LABEL_ATTRIBUTE_KEY: CONF_LABEL_ATTRIBUTE,
}

# Dynamic dropdown copy; entity rows themselves are language-neutral.
_FLOW_TEXT = {
    "en": {
        "add_label": "＋ Add label",
        "delete": "Delete",
        "done": "✔ Done and save",
    },
    "zh": {
        "add_label": "＋ 新增子標籤",
        "delete": "刪除",
        "done": "✔ 完成並儲存",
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


def _language(hass: HomeAssistant | None) -> str:
    language = getattr(getattr(hass, "config", None), "language", None) or "en"
    return "zh" if str(language).lower().startswith("zh") else "en"


def _mode_options(language: str) -> list[dict[str, str]]:
    labels = _MODE_LABELS[language]
    return [{"value": mode, "label": labels[mode]} for mode in DISPLAY_MODES]


def _core_schema(values: dict[str, Any], language: str) -> vol.Schema:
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
        }
    )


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
        try:
            return int(action[len(prefix) :])
        except ValueError:
            return None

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

    async def _async_core_step(
        self,
        step_id: str,
        user_input: dict[str, Any] | None = None,
        defaults: dict[str, Any] | None = None,
    ):
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                core = validate_core_payload(user_input)
            except RecordError as err:
                errors[err.field] = err.reason
            if not errors:
                errors.update(self._check_core(core))
            if not errors:
                self._core = core
                return await self.async_step_labels()
        schema = _core_schema(defaults or {}, _language(self.hass))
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