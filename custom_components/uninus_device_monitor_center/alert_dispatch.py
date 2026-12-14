"""Backend alert engine (docs/03 §3.2): 24/7, independent of the card.

Dual-track listener per the lineage repo pattern: state-change events
(instant) + a 5-second tick (維持 semantics — a held level keeps matching
its bound rule, gated by cooldown). Firing is match-based: a device whose
evaluated severity EQUALS a rule's bound level fires that rule; entering via
a transition and holding via the tick funnel through the same gate.

Cooldown binds the rule+target identity (docs/01 硬限制 B): the key carries
the rule id, a hash of the rule content (re-saving changed content starts
fresh silence — the lineage repo's stale-cooldown lesson) and the RESOLVED
target entities (dedupe: one dispatch per target per cooldown window,
however many devices feed the rule). Cooldowns are in-memory by design —
a restart clears them, so no stale silence ever survives implicitly.

Service calls go through the real ServiceRegistry with handler-side
re-validation (docs/03 §3.2: UI selectors are not trusted): an unregistered
service is logged and skipped, never crashed on. Target fields (device/area/
label) are expanded to entity ids here because ``async_call`` does not do
that expansion for direct calls.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from datetime import timedelta
from typing import Any

from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_time_interval

from .alert_rules import DEFAULT_COOLDOWN_SECONDS
from .const import (
    ALERT_RULE_COOLDOWN_KEY,
    ALERT_RULE_DATA_KEY,
    ALERT_RULE_ENABLED_KEY,
    ALERT_RULE_ID_KEY,
    ALERT_RULE_SERVICE_KEY,
    ALERT_RULE_SEVERITY_KEY,
    ALERT_RULE_TARGET_KEY,
)
from .runtime import CenterRuntime
from .snapshot import project_device

_LOGGER = logging.getLogger(__name__)
TICK_SECONDS = 5


class CenterAlertEngine:
    """One engine per monitoring center entry."""

    def __init__(self, hass: HomeAssistant, runtime: CenterRuntime) -> None:
        self.hass = hass
        self.runtime = runtime
        self._cooldowns: dict[tuple[str, str, frozenset[str]], float] = {}
        self._eval_pending = False

    def start(self) -> None:
        """Attach the dual-track listeners; entry unload detaches them."""
        entry = self.runtime.entry
        entry.async_on_unload(
            self.hass.bus.async_listen(EVENT_STATE_CHANGED, self._on_state_change)
        )
        entry.async_on_unload(
            async_track_time_interval(
                self.hass, self._on_tick, timedelta(seconds=TICK_SECONDS)
            )
        )

    # -- dual-track listener ------------------------------------------------

    @callback
    def _on_state_change(self, event: Event) -> None:
        entity_id = event.data.get("entity_id")
        if not isinstance(entity_id, str) or entity_id not in self._monitored():
            return
        if self._eval_pending:
            return
        self._eval_pending = True

        async def _run() -> None:
            try:
                await self._evaluate_all()
            finally:
                self._eval_pending = False

        self.hass.async_create_task(_run())

    async def _on_tick(self, now: Any) -> None:  # noqa: ARG002 - interval signature
        await self._evaluate_all()

    def _monitored(self) -> set[str]:
        ids: set[str] = set()
        for record in self.runtime.devices.values():
            ids.add(record.rep_entity)
            ids.update(label.entity_id for label in record.labels)
        return ids

    # -- evaluation + dispatch ------------------------------------------------

    async def _evaluate_all(self) -> None:
        try:
            rules = [
                rule
                for rule in self.runtime.alert_rules
                if isinstance(rule, dict) and rule.get(ALERT_RULE_ENABLED_KEY)
            ]
            if not rules:
                return
            registry = er.async_get(self.hass)

            def meta(entity_id: str) -> dict[str, Any] | None:
                entry = registry.async_get(entity_id)
                if entry is None:
                    return None
                return {"domain": entry.domain, "device_class": entry.device_class}

            for record in self.runtime.devices.values():
                device = project_device(
                    record,
                    lambda did: {},
                    lambda eid: self.hass.states.get(eid),
                    lambda eid: True,  # engine evaluates system-wide (24/7 backend)
                    meta,
                    self.runtime.severity_rules,
                )
                severity = device.get("severity") or {}
                level = severity.get("level")
                for rule in rules:
                    if rule.get(ALERT_RULE_SEVERITY_KEY) != level:
                        continue
                    await self._dispatch(rule, source=record.subentry_id)
        except Exception:  # noqa: BLE001 - never crash the listener
            _LOGGER.exception("alert evaluation failed")

    def _expand_target(self, target: Any) -> dict[str, list[str]]:
        """Resolve target fields to entity ids (async_call does not expand)."""
        if not isinstance(target, dict):
            return {}
        registry = er.async_get(self.hass)
        entities: list[str] = []
        for entity_id in target.get("entity_id") or []:
            if isinstance(entity_id, str) and entity_id not in entities:
                entities.append(entity_id)
        wanted_devices = {item for item in (target.get("device_id") or []) if isinstance(item, str)}
        wanted_areas = {item for item in (target.get("area_id") or []) if isinstance(item, str)}
        wanted_labels = {item for item in (target.get("label_id") or []) if isinstance(item, str)}
        if wanted_devices or wanted_areas or wanted_labels:
            for entry in registry.entities.values():
                hit = (
                    (wanted_devices and entry.device_id in wanted_devices)
                    or (wanted_areas and entry.area_id in wanted_areas)
                    or (
                        wanted_labels
                        and isinstance(entry.labels, (set, frozenset))
                        and bool(entry.labels & wanted_labels)
                    )
                )
                if hit and entry.entity_id not in entities:
                    entities.append(entry.entity_id)
        return {"entity_id": entities} if entities else {}

    def _cooldown_key(self, rule: dict[str, Any], expanded: dict[str, Any]) -> tuple:
        content = json.dumps(rule, sort_keys=True, ensure_ascii=False, default=str)
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]
        return (
            str(rule.get(ALERT_RULE_ID_KEY)),
            digest,
            frozenset(expanded.get("entity_id") or ()),
        )

    async def _dispatch(
        self, rule: dict[str, Any], *, source: str | None = None, bypass_cooldown: bool = False
    ) -> bool:
        """One service call through the real ServiceRegistry; True when fired."""
        rule_id = str(rule.get(ALERT_RULE_ID_KEY))
        service = str(rule.get(ALERT_RULE_SERVICE_KEY) or "")
        expanded = self._expand_target(rule.get(ALERT_RULE_TARGET_KEY))
        key = self._cooldown_key(rule, expanded)
        now = time.monotonic()
        until = self._cooldowns.get(key)
        if not bypass_cooldown and until is not None and until > now:
            return False  # cooldown/靜音 (rule+target identity)
        # Handler-side re-validation: the registry is the allowlist (docs/01 硬限制 B).
        domain, _, name = service.partition(".")
        if not domain or not name or not self.hass.services.has_service(domain, name):
            _LOGGER.error(
                "alert rule %s: service %r is not registered; dispatch skipped",
                rule_id,
                service,
            )
            return False
        cooldown = rule.get(ALERT_RULE_COOLDOWN_KEY, DEFAULT_COOLDOWN_SECONDS)
        seconds = cooldown if isinstance(cooldown, int) else DEFAULT_COOLDOWN_SECONDS
        self._cooldowns[key] = now + seconds
        call_data = {**(rule.get(ALERT_RULE_DATA_KEY) or {}), **expanded}
        try:
            await self.hass.services.async_call(domain, name, call_data, blocking=False)
        except Exception:  # noqa: BLE001 - a failing action must not storm
            _LOGGER.exception("alert dispatch failed: rule=%s service=%s", rule_id, service)
            return False
        _LOGGER.info(
            "alert dispatched: rule=%s source=%s service=%s", rule_id, source or "test", service
        )
        return True

    async def test_rule(self, rule_id: str) -> bool:
        """Execute one rule's call once, bypassing cooldown (test_alert_rule)."""
        rule = next(
            (
                item
                for item in self.runtime.alert_rules
                if isinstance(item, dict) and item.get(ALERT_RULE_ID_KEY) == rule_id
            ),
            None,
        )
        if rule is None:
            raise HomeAssistantError(f"alert rule {rule_id} not found")
        fired = await self._dispatch(rule, source="test", bypass_cooldown=True)
        if not fired:
            raise HomeAssistantError(
                f"alert rule {rule_id}: service is not registered or dispatch failed"
            )
        return True