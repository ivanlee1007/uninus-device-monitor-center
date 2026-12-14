"""WebSocket snapshot feed adapter (HA-side plumbing).

The projection rules live in the pure :mod:`snapshot` builder; this module
only wires Home Assistant providers (registry names, states, per-entity read
permissions) into it and registers the command (docs/03 §3.4). Only the
backend-saved monitoring list is projected — never a full entity scan.
"""

from __future__ import annotations

import logging
from typing import Any

_LOGGER = logging.getLogger(__name__)


def async_register_snapshot_websocket(hass: Any) -> None:
    """Register the authenticated snapshot WebSocket command."""
    import voluptuous as vol
    from homeassistant.auth.permissions.const import POLICY_READ
    from homeassistant.components import websocket_api
    from homeassistant.helpers import config_validation as cv
    from homeassistant.helpers import device_registry as dr
    from homeassistant.helpers import entity_registry as er

    from .const import AUDIT_DRAWER_ROWS, DOMAIN, WS_TYPE_SNAPSHOT
    from .snapshot import build_snapshot

    @websocket_api.websocket_command(
        {
            vol.Required("type"): WS_TYPE_SNAPSHOT,
            vol.Optional("entry_id"): cv.string,
            vol.Optional("device_ids"): [str],
        }
    )
    @websocket_api.async_response
    async def websocket_snapshot(
        hass: Any, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
    ) -> None:
        runtimes = hass.data.get(DOMAIN) or {}
        device_registry = dr.async_get(hass)
        entity_registry = er.async_get(hass)

        def device_name_provider(device_id: str) -> dict[str, Any] | None:
            device = device_registry.async_get(device_id)
            if device is None:
                return None
            return {
                "name": device.name_by_user or device.name,
                "manufacturer": device.manufacturer,
                "model": device.model,
            }

        def entity_meta_provider(entity_id: str) -> dict[str, Any] | None:
            entry = entity_registry.async_get(entity_id)
            if entry is None:
                return None
            return {
                "name": entry.name or entry.original_name,
                "domain": entry.domain,
                "device_class": entry.device_class,
            }

        def state_provider(entity_id: str) -> Any:
            return hass.states.get(entity_id)

        def can_read(entity_id: str) -> bool:
            user = connection.user
            if user is None:
                return False
            try:
                return bool(user.permissions.check_entity(entity_id, POLICY_READ))
            except Exception:  # noqa: BLE001 - fail closed on permission errors
                return False

        centers = []
        groups_by_center: dict[str, Any] = {}
        audit_by_device: dict[str, Any] = {}
        for entry_id, runtime in runtimes.items():
            entry = getattr(runtime, "entry", None)
            if entry is None:
                continue
            centers.append(
                (
                    entry_id,
                    entry.title,
                    list(getattr(runtime, "devices", {}).values()),
                    getattr(runtime, "invalid_records", []),
                    # Each center carries its own ordered rules from its
                    # entry options (absent key → empty list, M3 semantics).
                    getattr(runtime, "severity_rules", []),
                    # Arrange-mode order (M4); absent key → stable default.
                    getattr(runtime, "display_order", []),
                    # Alert rules (M5); absent key → no rules.
                    getattr(runtime, "alert_rules", []),
                )
            )
            # M6: groups + the drawer's recent-audit subset (bounded rows,
            # newest first). Absent attributes degrade to empty.
            groups_by_center[entry_id] = getattr(runtime, "groups", {})
            ring = getattr(runtime, "audit_ring", None)
            audit_by_device[entry_id] = (
                {
                    subentry_id: ring.recent(subentry_id, AUDIT_DRAWER_ROWS)
                    for subentry_id in getattr(runtime, "devices", {})
                }
                if ring is not None
                else {}
            )
        snapshot = build_snapshot(
            centers,
            device_name_provider=device_name_provider,
            state_provider=state_provider,
            can_read=can_read,
            entity_meta_provider=entity_meta_provider,
            entry_id=msg.get("entry_id"),
            device_ids=msg.get("device_ids"),
            groups_by_center=groups_by_center,
            audit_by_device=audit_by_device,
        )
        connection.send_result(msg["id"], snapshot)

    websocket_api.async_register_command(hass, websocket_snapshot)